"""Exit rules. In memecoins, exits matter more than entries.

Checks run in priority order:
  1. emergency  - liquidity pulled, price crash in one update, creator selling
  2. sell into BOOST (optional) - a bonding-curve position that just graduated sells part of
     itself while pump.fun's post-graduation buyback is still buying
  3. stop loss  - hard floor; moves to break-even after the first take-profit
  4. take-profit ladder - e.g. sell 50% at 2x (initial stake back), 25% at 4x; optionally moved
     just below the crowd's take-profit walls
  5. trailing stop - arms once in profit, tightens as the gain grows
  6. time stop  - dead money gets recycled
  7. max hold time
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from ..config import ExitConfig
from ..constants import BOOST_WINDOW_S, PUMP_GRADUATION_MCAP_SOL, PUMP_TOTAL_SUPPLY_TOKENS
from ..models import MarketSnapshot, Position, Stage


@dataclass
class ExitDecision:
    sell_fraction: float  # fraction of the REMAINING position to sell (0..1]
    reason: str
    urgent: bool = False
    tp_level: int | None = None
    boost: bool = False


ROUND_MCAP_STEPS = (1.0, 2.0, 2.5, 5.0)
GRADUATION_MULTIPLES = (2.0, 3.0, 5.0, 10.0)
# the hybrid exit (#265) judges a coin within this long after boost_hybrid_at_s, or leaves it to the normal sale
HYBRID_LATE_S = 30.0


def crowd_walls_usd(sol_price_usd: float | None) -> list[float]:
    """Market caps where the crowd's take-profit orders cluster: round numbers ($50k, $100k,
    $250k, $500k, $1M ...) and 2x/3x/5x/10x the graduation market cap (where migration snipers
    and curve flippers bought)."""
    walls = [step * 10**k for k in range(4, 10) for step in ROUND_MCAP_STEPS]
    if sol_price_usd:
        grad = PUMP_GRADUATION_MCAP_SOL * sol_price_usd
        walls += [grad * m for m in GRADUATION_MULTIPLES]
    return sorted(walls)


def wall_adjusted_gain(gain_pct: float, entry_mcap_usd: float | None, walls: list[float] | None,
                       window_pct: float, buffer_pct: float) -> float:
    """If the take-profit's target market cap lands just above a wall, return the (smaller) gain
    that sells just below the wall instead. Never moves a target up or below 70% of the gain."""
    if not walls or not entry_mcap_usd or entry_mcap_usd <= 0 or gain_pct <= 0:
        return gain_pct
    target = entry_mcap_usd * (1 + gain_pct / 100)
    for wall in walls:
        if wall < target <= wall * (1 + window_pct / 100):
            adjusted = (wall * (1 - buffer_pct / 100) / entry_mcap_usd - 1) * 100
            return max(adjusted, 0.7 * gain_pct) if adjusted < gain_pct else gain_pct
    return gain_pct


def volatility_5m_pct(samples) -> float | None:
    """Realised volatility of recent price samples, scaled to a 5-minute horizon (in %)."""
    pts = [(t, p) for t, p in samples if p and p > 0]
    if len(pts) < 8:
        return None
    norm = []
    for (t0, p0), (t1, p1) in zip(pts, pts[1:]):
        dt = t1 - t0
        if dt > 0:
            norm.append(math.log(p1 / p0) / math.sqrt(dt))
    if len(norm) < 6:
        return None
    mean = sum(norm) / len(norm)
    sd = math.sqrt(sum((x - mean) ** 2 for x in norm) / (len(norm) - 1))
    return sd * math.sqrt(300.0) * 100.0


def trailing_distance(cfg: ExitConfig, high_gain_pct: float, vol_5m_pct: float | None = None) -> float:
    """Trail distance (%) that tightens by `trailing_tighten` per doubling above activation.

    With `trailing_vol_mult` > 0 and enough price history, the starting distance is
    mult x the token's own 5-minute volatility (clamped). A calm token gets a tight trail,
    a wild one gets room to breathe instead of being shaken out by normal noise."""
    base = cfg.trailing_distance_pct
    if cfg.trailing_vol_mult > 0 and vol_5m_pct is not None:
        base = max(cfg.min_trailing_distance_pct, min(cfg.trailing_vol_max_pct, cfg.trailing_vol_mult * vol_5m_pct))
    if high_gain_pct <= cfg.trailing_activate_pct:
        return base
    doublings = math.log2((1 + high_gain_pct / 100) / (1 + cfg.trailing_activate_pct / 100))
    return max(cfg.min_trailing_distance_pct, base * (cfg.trailing_tighten**doublings))


def curve_price_free(pos: Position, cfg: ExitConfig) -> bool:
    """Whether decide_exit acts on a position still on the bonding curve only by its clock (the time stop, the max
    hold): no emergency, creator, dead-coin, stop, take-profit or trailing exit can fire there at any price, as on
    BOOST's defaults. A drop, crash or stop of 100% needs a zero price, which is never judged; 1e9 is how a config
    turns the trail off. The engine then needn't price it at every fast pass (RPC budget, Oct 26)."""
    return (cfg.emergency_liquidity_drop_pct > 100 and cfg.emergency_price_crash_pct >= 100
            and not cfg.exit_on_creator_sell and cfg.dead_coin_pct <= 0 and not cfg.take_profits
            and cfg.stop_loss_pct >= 100 and not (cfg.breakeven_after_first_tp and pos.tp_levels_hit)
            and cfg.trailing_activate_pct >= 1e9)


def decide_exit(
    pos: Position,
    price_usd: float,
    cfg: ExitConfig,
    now: float,
    snap: MarketSnapshot | None = None,
    prev_price_usd: float | None = None,
    creator_sold: bool = False,
    walls: list[float] | None = None,
) -> ExitDecision | None:
    if price_usd <= 0 or pos.remaining_tokens <= 0:
        return None
    gain = pos.gain_pct(price_usd)
    high_gain = pos.gain_pct(pos.high_price_usd)

    # 1. Emergencies
    if snap is not None and pos.entry_liquidity_usd and snap.liquidity_usd is not None:
        drop = (1 - snap.liquidity_usd / pos.entry_liquidity_usd) * 100
        if drop >= cfg.emergency_liquidity_drop_pct:
            return ExitDecision(1.0, f"emergency: liquidity down {drop:.0f}%", urgent=True)
    if prev_price_usd and prev_price_usd > 0:
        crash = (1 - price_usd / prev_price_usd) * 100
        if crash >= cfg.emergency_price_crash_pct:
            return ExitDecision(1.0, f"emergency: price crashed {crash:.0f}% in one update", urgent=True)
    if creator_sold and cfg.exit_on_creator_sell:
        return ExitDecision(1.0, "emergency: creator is selling", urgent=True)

    # 1b. A dead coin on the curve (#266): stayed dead_coin_pct below our entry for dead_coin_hold_s
    if cfg.dead_coin_pct > 0 and pos.migrated_at is None and pos.stage == Stage.CURVE:
        if gain <= -cfg.dead_coin_pct:
            if pos.dead_since is None:
                pos.dead_since = now
            elif now - pos.dead_since >= cfg.dead_coin_hold_s:
                return ExitDecision(1.0, f"dead coin: {cfg.dead_coin_pct:.0f}%+ below our buy for "
                                         f"{now - pos.dead_since:.0f}s on the curve ({gain:+.0f}%)")
        else:
            pos.dead_since = None   # back above the line: the clock starts over

    # 2. Sell into pump.fun's post-graduation BOOST buys (known buyer for the first 5 minutes)
    # NONE only counts a minute in: a real buyback starts within seconds (IN_PROGRESS by ~10 s), and a stale record
    # can still say NONE just after graduation (data audit, Oct 6)
    if cfg.sell_when_boost_done and pos.migrated_at is not None and not pos.boost_sold \
            and ((pos.boost_mode == "COMPLETED" and now - pos.migrated_at >= 20.0)
                 or (pos.boost_mode == "NONE" and now - pos.migrated_at >= 60.0)):
        what = "finished" if pos.boost_mode == "COMPLETED" else "not coming for this coin"
        return ExitDecision(1.0, f"BOOST buyback {what} ({now - pos.migrated_at:.0f}s after graduation, {gain:+.0f}%)",
                            boost=True)
    if cfg.sell_into_boost_pct > 0 and pos.migrated_at is not None and not pos.boost_sold:
        since = now - pos.migrated_at
        if cfg.boost_hybrid_at_s > 0 and since >= cfg.boost_hybrid_at_s and not pos.hybrid_held:
            # #265: a coin not already well above its graduation price by now mostly slides: sell it, keep the rest.
            # Judged once (a failed sale is retried, not judged again), on a pool price only (an indexer can still
            # quote the finished curve, which always reads ~1.0x), and only near the moment the research measured:
            # a bot that was off or found no pool price until later leaves the coin to the normal sale (audit, Oct 10)
            if pos.hybrid_sell:
                return ExitDecision(min(1.0, cfg.sell_into_boost_pct / 100.0),
                                    f"hybrid exit (retry, {since:.0f}s after graduation, {gain:+.0f}%)", boost=True)
            on_pool = snap is not None and snap.price_sol and (snap.dex_id or "").lower() != "pumpfun"
            if since > cfg.boost_hybrid_at_s + HYBRID_LATE_S:
                pos.hybrid_held = True
                pos.hybrid_call, pos.hybrid_s, pos.hybrid_moved_s = "late", round(since, 1), pos.migrated_moved_s
            elif on_pool:
                level = snap.price_sol * PUMP_TOTAL_SUPPLY_TOKENS / PUMP_GRADUATION_MCAP_SOL
                pos.hybrid_x, pos.hybrid_s, pos.hybrid_moved_s = round(level, 4), round(since, 1), pos.migrated_moved_s
                if level >= cfg.boost_hybrid_hold_x:
                    pos.hybrid_held = True
                    pos.hybrid_call = "hold"
                else:
                    pos.hybrid_sell = True
                    pos.hybrid_call = "sell"
                    return ExitDecision(min(1.0, cfg.sell_into_boost_pct / 100.0),
                                        f"hybrid exit: {level:.2f}x the graduation price {since:.0f}s after "
                                        f"graduation, under {cfg.boost_hybrid_hold_x:g}x ({gain:+.0f}%)", boost=True)
        if (cfg.boost_sell_on_agent_buy and since < cfg.boost_agent_deadline_s
                and cfg.boost_agent_from_s <= cfg.boost_sell_after_s <= cfg.boost_agent_deadline_s):
            # #263: sell into the lift of the buyback agent's next buy, not at a fixed second of its 12 s cycle (only
            # for a sale set inside the agent's window: a sale moved elsewhere, e.g. 180 s, keeps its own time)
            # Nov 9 (#393): keyed to the SOL the agent's buy left in its vault, from boost_vault_from_s, when that's
            # on and the vault was read; else the clock rule (its first buy from boost_agent_from_s)
            vault = cfg.boost_vault_sale_sol > 0 and pos.boost_vault_sol is not None
            frm = cfg.boost_vault_from_s if vault else cfg.boost_agent_from_s
            seen = pos.agent_buy_at is not None and pos.agent_buy_at >= pos.migrated_at + frm
            if since >= frm and seen and (not vault or pos.boost_vault_sol <= cfg.boost_vault_sale_sol):
                left = f", {pos.boost_vault_sol:.2f} SOL left in its vault" if vault else ""
                return ExitDecision(min(1.0, cfg.sell_into_boost_pct / 100.0),
                                    f"sell into BOOST buyback, after the agent's buy ({since:.0f}s after graduation"
                                    f"{left}, {gain:+.0f}%)", boost=True)
            since = -1.0   # not yet: the fixed-time sale below waits for the agent's buy or the deadline
        # the buyback runs a little past its nominal 5 minutes (it was seen buying until ~340-390 s)
        if cfg.boost_sell_after_s <= since <= max(BOOST_WINDOW_S - 30.0, cfg.boost_sell_after_s + 60.0):
            return ExitDecision(min(1.0, cfg.sell_into_boost_pct / 100.0),
                                f"sell into BOOST buyback ({since:.0f}s after graduation, {gain:+.0f}%)", boost=True)
    if cfg.exit_after_graduation_s > 0 and pos.migrated_at is not None \
            and now - pos.migrated_at >= cfg.exit_after_graduation_s:
        return ExitDecision(1.0, f"graduated {now - pos.migrated_at:.0f}s ago ({gain:+.0f}%)")

    # 3. Stop loss (break-even after the first take-profit)
    if cfg.breakeven_after_first_tp and pos.tp_levels_hit:
        if gain <= 0.0:
            return ExitDecision(1.0, f"break-even stop ({gain:+.1f}%)")
    elif gain <= -cfg.stop_loss_pct:
        return ExitDecision(1.0, f"stop loss ({gain:+.1f}%)")

    # 4. Take-profit ladder
    sold_fraction_of_original = 1.0 - (pos.remaining_tokens / pos.tokens if pos.tokens else 0.0)
    for i, level in enumerate(cfg.take_profits):
        target = level.gain_pct
        if cfg.front_run_walls:
            target = wall_adjusted_gain(target, pos.entry_mcap_usd, walls, cfg.wall_window_pct, cfg.wall_buffer_pct)
        if i in pos.tp_levels_hit or gain < target:
            continue
        target_sold = min(1.0, sum(lv.sell_fraction for j, lv in enumerate(cfg.take_profits) if j <= i))
        to_sell_of_original = max(0.0, target_sold - sold_fraction_of_original)
        remaining_frac = 1.0 - sold_fraction_of_original
        if remaining_frac <= 0 or to_sell_of_original <= 0:
            pos.tp_levels_hit.append(i)
            continue
        frac = min(1.0, to_sell_of_original / remaining_frac)
        return ExitDecision(frac, f"take profit {i + 1} at {gain:+.0f}%", tp_level=i)

    # 5. Trailing stop
    if high_gain >= cfg.trailing_activate_pct:
        vol = volatility_5m_pct(pos.price_samples) if cfg.trailing_vol_mult > 0 else None
        dist = trailing_distance(cfg, high_gain, vol)
        stop_price = pos.high_price_usd * (1 - dist / 100)
        if price_usd <= stop_price:
            return ExitDecision(1.0, f"trailing stop ({dist:.0f}% off high, {gain:+.0f}%)")

    # 6. Time stop
    age_min = (now - pos.opened_at) / 60.0
    boost_pending = cfg.sell_into_boost_pct > 0 and pos.migrated_at is not None  # graduated: the BOOST exit decides
    if age_min >= cfg.time_stop_minutes and not pos.tp_levels_hit and gain < cfg.time_stop_min_gain_pct \
            and not boost_pending:
        return ExitDecision(1.0, f"time stop ({age_min:.0f}m, {gain:+.1f}%)")

    # 7. Max hold
    if age_min >= cfg.max_hold_hours * 60:
        return ExitDecision(1.0, f"max hold time ({age_min / 60:.1f}h)")
    return None
