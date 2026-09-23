"""Exit rules. In memecoins, exits matter more than entries.

Checks run in priority order:
  1. emergency  - liquidity pulled, price crash in one update, creator selling
  2. stop loss  - hard floor; moves to break-even after the first take-profit
  3. take-profit ladder - e.g. sell 50% at 2x (initial stake back), 25% at 4x
  4. trailing stop - arms once in profit, tightens as the gain grows
  5. time stop  - dead money gets recycled
  6. max hold time
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from ..config import ExitConfig
from ..models import MarketSnapshot, Position


@dataclass
class ExitDecision:
    sell_fraction: float  # fraction of the REMAINING position to sell (0..1]
    reason: str
    urgent: bool = False
    tp_level: int | None = None


def trailing_distance(cfg: ExitConfig, high_gain_pct: float) -> float:
    """Trail distance (%) that tightens by `trailing_tighten` per doubling above activation."""
    if high_gain_pct <= cfg.trailing_activate_pct:
        return cfg.trailing_distance_pct
    doublings = math.log2((1 + high_gain_pct / 100) / (1 + cfg.trailing_activate_pct / 100))
    return max(cfg.min_trailing_distance_pct, cfg.trailing_distance_pct * (cfg.trailing_tighten**doublings))


def decide_exit(
    pos: Position,
    price_usd: float,
    cfg: ExitConfig,
    now: float,
    snap: MarketSnapshot | None = None,
    prev_price_usd: float | None = None,
    creator_sold: bool = False,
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

    # 2. Stop loss (break-even after the first take-profit)
    if cfg.breakeven_after_first_tp and pos.tp_levels_hit:
        if gain <= 0.0:
            return ExitDecision(1.0, f"break-even stop ({gain:+.1f}%)")
    elif gain <= -cfg.stop_loss_pct:
        return ExitDecision(1.0, f"stop loss ({gain:+.1f}%)")

    # 3. Take-profit ladder
    sold_fraction_of_original = 1.0 - (pos.remaining_tokens / pos.tokens if pos.tokens else 0.0)
    for i, level in enumerate(cfg.take_profits):
        if i in pos.tp_levels_hit or gain < level.gain_pct:
            continue
        target_sold = min(1.0, sum(lv.sell_fraction for j, lv in enumerate(cfg.take_profits) if j <= i))
        to_sell_of_original = max(0.0, target_sold - sold_fraction_of_original)
        remaining_frac = 1.0 - sold_fraction_of_original
        if remaining_frac <= 0 or to_sell_of_original <= 0:
            pos.tp_levels_hit.append(i)
            continue
        frac = min(1.0, to_sell_of_original / remaining_frac)
        return ExitDecision(frac, f"take profit {i + 1} at {gain:+.0f}%", tp_level=i)

    # 4. Trailing stop
    if high_gain >= cfg.trailing_activate_pct:
        dist = trailing_distance(cfg, high_gain)
        stop_price = pos.high_price_usd * (1 - dist / 100)
        if price_usd <= stop_price:
            return ExitDecision(1.0, f"trailing stop ({dist:.0f}% off high, {gain:+.0f}%)")

    # 5. Time stop
    age_min = (now - pos.opened_at) / 60.0
    if age_min >= cfg.time_stop_minutes and not pos.tp_levels_hit and gain < cfg.time_stop_min_gain_pct:
        return ExitDecision(1.0, f"time stop ({age_min:.0f}m, {gain:+.1f}%)")

    # 6. Max hold
    if age_min >= cfg.max_hold_hours * 60:
        return ExitDecision(1.0, f"max hold time ({age_min / 60:.1f}h)")
    return None
