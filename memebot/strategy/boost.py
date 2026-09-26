"""BOOST strategy: buy late on the bonding curve, sell into pump.fun's post-graduation buyback.

Since 2026-07-21 pump.fun buys 17.6 SOL of every coin during the 5 minutes after it graduates. That
is the one structural buyer we found (research/POSTMORTEM.md). The trade:

  entry  the first time a coin's market cap reaches `entry_frac` (60%) of the graduation market cap,
         while it is no more than `max_below_peak_pct` below its all-time high
  exit   3 minutes after graduation (into the buyback), or at a -30% stop, or after 6 hours
         (exit_overrides.boost)

It made +8.7% a trade from Aug 21 to Sep 25 and lost 5.2% in the month before, so it has good and bad
stretches. The bot therefore keeps a shadow book: every trigger is recorded, whether or not it is
traded, and resolved later from pump.fun's 1-minute candles with the same exits and fees. Real entries
are only taken while the shadow trades that closed in the last `shadow_window_hours` averaged above
`shadow_min_avg_pct`. On the Jul-Sep history that switch roughly doubled the total profit.
"""

from __future__ import annotations

import csv
import logging
import statistics
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone

from ..config import BoostStrategyConfig, ShadowVariant
from ..constants import PUMP_CURVE_K, PUMP_GRADUATION_MCAP_SOL, PUMP_TOTAL_SUPPLY_TOKENS
from ..models import Stage
from ..risk.costs import CostModel, price_impact_pct, venue_fee_pct

log = logging.getLogger(__name__)

HOLD_S = 6 * 3600.0
SEEN_TTL_S = 24 * 3600.0
KEEP_S = 30 * 86400.0          # in memory; the store keeps every shadow trade
STORE_KEY = "boost_shadow"     # where shadow trades lived before they got their own table
VARIANT_BACKFILL_S = 14 * 86400.0  # rule variants added later are replayed on this much history


@dataclass
class BoostTrigger:
    mint: str
    symbol: str
    ts: float
    mcap_sol: float
    frac: float                # market cap / graduation market cap
    below_peak_pct: float
    created_at: float | None
    v_sol: float
    features: dict = field(default_factory=dict)  # what pump.fun showed at the trigger (for later study)

    @property
    def price_sol(self) -> float:
        return self.mcap_sol / PUMP_TOTAL_SUPPLY_TOKENS


def standard_curve(coin: dict) -> bool:
    """The usual pump.fun curve (30 virtual SOL x 1.073B virtual tokens). Coins on other curve settings
    graduate at a different market cap, so the trigger math doesn't apply to them."""
    try:
        v_sol = float(coin.get("virtual_sol_reserves") or 0) / 1e9
        v_tok = float(coin.get("virtual_token_reserves") or 0) / 1e6
    except (TypeError, ValueError):
        return False
    return v_sol > 0 and abs(v_sol * v_tok / PUMP_CURVE_K - 1) <= 0.02


def trigger_features(c: dict, now: float) -> dict:
    """What pump.fun's list says about a coin at its trigger: kept with every shadow trade so a few
    weeks of the bot's own unbiased triggers can show which of these predict a BOOST sale."""
    created = (c.get("created_timestamp") or 0) / 1000.0
    last_reply = (c.get("last_reply") or 0) / 1000.0
    return {
        "age_min": round((now - created) / 60, 2) if created else None,
        "replies": c.get("reply_count"),
        "min_since_reply": round((now - last_reply) / 60, 2) if last_reply else None,
        "live": bool(c.get("is_currently_live")),
        "twitter": bool(c.get("twitter")), "telegram": bool(c.get("telegram")), "website": bool(c.get("website")),
        "nsfw": bool(c.get("nsfw")),
        "creator": c.get("creator"),
        "ath_usd": c.get("ath_market_cap"),
        "hour": datetime.fromtimestamp(now, tz=timezone.utc).hour,
    }


class BoostScanner:
    """Turns pump.fun's "recently traded" list into triggers. Each coin is judged once: the first
    time it is seen at or above the entry level."""

    def __init__(self, cfg: BoostStrategyConfig, already_seen: dict[str, float] | None = None) -> None:
        self.cfg = cfg
        # mints judged before a restart (from the shadow book) are not judged again
        self.seen: dict[str, float] = dict(already_seen or {})

    def scan(self, coins: list[dict], now: float) -> list[BoostTrigger]:
        cfg, out = self.cfg, []
        for c in coins:
            mint = c.get("mint")
            if not mint or c.get("complete") or mint in self.seen or not standard_curve(c):
                continue
            mcap = float(c.get("market_cap") or 0.0)
            frac = mcap / PUMP_GRADUATION_MCAP_SOL
            if frac < cfg.entry_frac:
                continue
            self.seen[mint] = now
            if frac > cfg.max_frac:
                continue  # first seen too close to graduation: the entry would be a chase
            created = (c.get("created_timestamp") or 0) / 1000.0 or None
            if created is not None and now - created > cfg.max_age_hours * 3600:
                continue
            usd, ath = c.get("usd_market_cap"), c.get("ath_market_cap")
            below = max(0.0, (1 - float(usd) / float(ath)) * 100) if usd and ath else 0.0
            if below > cfg.max_below_peak_pct:
                continue
            out.append(BoostTrigger(mint, c.get("symbol") or mint[:6], now, mcap, frac, below, created,
                                    float(c.get("virtual_sol_reserves") or 0) / 1e9, trigger_features(c, now)))
        for m in [m for m, t in self.seen.items() if now - t > SEEN_TTL_S]:
            del self.seen[m]
        return out


@dataclass
class SideCosts:
    buy_pct: float        # curve buy: venue + router fee + slippage + impact
    sell_amm_pct: float   # after graduation (PumpSwap)
    sell_curve_pct: float  # stopped out before graduation
    fixed_pct: float      # network fees + token-account close, both trades
    extra_sell_pct: float = 0.0  # the network fees of one more sell (split exits)

    @classmethod
    def from_model(cls, costs: CostModel, size_sol: float, sol_price_usd: float = 150.0,
                   buy_priority_fee_sol: float | None = None) -> "SideCosts":
        curve_impact = min(10.0, 100.0 * size_sol / 60.0)
        pool_liq = 2 * 85.0 * sol_price_usd  # a fresh PumpSwap pool holds ~85 SOL
        amm_impact = price_impact_pct(size_sol, pool_liq, sol_price_usd)
        grad_mcap_usd = PUMP_GRADUATION_MCAP_SOL * sol_price_usd
        curve_side = venue_fee_pct(Stage.CURVE, None) + costs.aggregator_fee_pct(Stage.CURVE, 0.0) + 2.0
        amm_side = (venue_fee_pct(Stage.MIGRATED, grad_mcap_usd, "pumpswap", sol_price_usd)
                    + costs.aggregator_fee_pct(Stage.MIGRATED, 0.0) + 1.0 + amm_impact)
        fixed = (costs.fixed_cost_sol(Stage.CURVE, buy_priority_fee_sol) + costs.fixed_cost_sol(Stage.MIGRATED)
                 + costs.account_cost_sol()) / max(size_sol, 1e-6) * 100
        extra_sell = costs.fixed_cost_sol(Stage.MIGRATED) / max(size_sol, 1e-6) * 100
        return cls(curve_side + curve_impact, amm_side, curve_side + curve_impact, fixed, extra_sell)


def simulate(entry_ts: float, entry_price: float, candles: list[tuple], graduated_at: float | None,
             now: float, costs: SideCosts, stop_pct: float = 30.0, exit_after_s: float = 180.0,
             hold_s: float = HOLD_S, curve_time_stop_s: float | None = None, take_pct: float | None = None,
             take_after_s: float = 120.0) -> tuple[float, float, str] | None:
    """Replay one BOOST trade on 1-minute (t, open, high, low, close) candles, as the research did.
    Checks start with the first candle after the entry minute. Returns (exit time, net return %,
    reason), or None while the trade is still open. `take_pct`: sell early, from `take_after_s` after
    graduation, once the price is up that much (a candle that reaches both the stop and the target
    counts as the stop)."""
    stop = entry_price * (1 - stop_pct / 100)
    take = entry_price * (1 + take_pct / 100) if take_pct is not None else None
    exit_px = exit_t = None
    reason, amm = "6 h", graduated_at is not None
    last = None
    for t, o, hi, lo, c in candles:
        if t <= entry_ts:
            continue
        last = (t, c)
        if graduated_at is not None and t >= graduated_at + exit_after_s:
            exit_px, exit_t, reason = o, t, "sold into BOOST"
            break
        if lo <= stop:
            exit_px, exit_t, reason = min(o, stop), t, "stop"  # a gap below the stop fills at the open
            amm = graduated_at is not None and t >= graduated_at
            break
        if take is not None and graduated_at is not None and t >= graduated_at + take_after_s and hi >= take:
            exit_px, exit_t, reason = max(o, take), t, "took the pop"
            break
        if t >= entry_ts + hold_s:
            exit_px, exit_t = o, t
            break
        if curve_time_stop_s is not None and t >= entry_ts + curve_time_stop_s \
                and (graduated_at is None or t < graduated_at):
            exit_px, exit_t, reason = o, t, "time stop"
            break
    if exit_px is None:
        limit = hold_s if curve_time_stop_s is None or graduated_at is not None else curve_time_stop_s
        if now < entry_ts + limit + 120 or last is None:
            return None
        exit_t, exit_px = last
    sell = costs.sell_amm_pct if amm else costs.sell_curve_pct
    ret = (exit_px / entry_price * (1 - costs.buy_pct / 100) * (1 - sell / 100) - costs.fixed_pct / 100 - 1) * 100
    return exit_t, ret, reason


def replay_variant(ts: float, price_sol: float, frac: float, features: dict, v: ShadowVariant,
                   candles: list[tuple], graduated_at: float | None, now: float, costs: SideCosts,
                   stop_pct: float, exit_after_s: float, curve_time_stop_s: float | None) -> dict | None:
    """One shadow trade under another rule set (#152). Returns {"ret": net %, or None when the variant
    wouldn't have bought, "reason": ...}, or None while it is still open. Unset fields keep the
    current rules, which are passed in."""
    below = features.get("below_peak_pct")
    if v.max_below_peak_pct is not None and below is not None and below > v.max_below_peak_pct:
        return {"ret": None, "reason": "filtered out"}
    if v.min_frac is not None and frac < v.min_frac:
        return {"ret": None, "reason": "filtered out"}
    if v.skip_hours_utc and datetime.fromtimestamp(ts, tz=timezone.utc).hour in v.skip_hours_utc:
        return {"ret": None, "reason": "filtered out"}
    entry_ts, entry_px = ts, price_sol
    if v.confirm_pct is not None:
        # buy at the close of the first full minute after the trigger, if the price held up
        nxt = next((c for c in candles if c[0] > ts), None)
        if nxt is None:
            return None if now < ts + 3600 else {"ret": None, "reason": "no trades after the trigger"}
        entry_ts, entry_px = nxt[0], nxt[4]
        if graduated_at is not None and graduated_at < entry_ts + 60:
            return {"ret": None, "reason": "graduated before the confirmation"}
        if entry_px < price_sol * v.confirm_pct / 100:
            return {"ret": None, "reason": "not confirmed"}
    kw = dict(exit_after_s=exit_after_s if v.exit_after_s is None else v.exit_after_s,
              curve_time_stop_s=curve_time_stop_s if v.curve_time_stop_min is None else v.curve_time_stop_min * 60,
              take_pct=v.take_pct, take_after_s=v.take_after_s)
    stops = v.split_stop or (stop_pct if v.stop_pct is None else v.stop_pct,)
    legs = [simulate(entry_ts, entry_px, candles, graduated_at, now, costs, s, **kw) for s in stops]
    if any(leg is None for leg in legs):
        return None
    ret = statistics.mean(leg[1] for leg in legs)
    if len({leg[0] for leg in legs}) > 1:
        ret -= costs.extra_sell_pct  # the two halves were sold separately
    reasons = list(dict.fromkeys(leg[2] for leg in legs))
    return {"ret": round(ret, 3), "reason": " / ".join(reasons)}


@dataclass
class ShadowTrade:
    mint: str
    symbol: str
    ts: float
    price_sol: float
    frac: float
    created_at: float | None
    traded: bool = False
    exit_ts: float | None = None
    ret_pct: float | None = None
    reason: str | None = None
    checks: int = 0
    graduated_at: float | None = None
    features: dict = field(default_factory=dict)
    variants: dict = field(default_factory=dict)  # rule-set name -> {"ret": %, or None for no trade, "reason"}

    @property
    def closed(self) -> bool:
        return self.ret_pct is not None


@dataclass
class ShadowStats:
    closed: int
    open: int
    avg_pct: float | None
    win_rate: float | None


class ShadowBook:
    """Every BOOST trigger, traded or not, resolved from candles. Kept in the bot's key-value store
    so a restart doesn't reset the on/off switch."""

    def __init__(self, cfg: BoostStrategyConfig, store=None, api=None, costs: CostModel | None = None,
                 sol_price_usd: float = 150.0, stop_pct: float = 30.0, exit_after_s: float = 180.0,
                 curve_time_stop_s: float | None = None) -> None:
        self.cfg = cfg
        self.stop_pct = stop_pct
        self.exit_after_s = exit_after_s
        self.curve_time_stop_s = curve_time_stop_s
        self.store = store
        self.api = api  # PumpSwapApi
        self.costs = (SideCosts.from_model(costs, cfg.shadow_size_sol, sol_price_usd, cfg.priority_fee_sol)
                      if costs else None)
        self.trades: list[ShadowTrade] = []
        self._grad: dict[str, float] = {}
        self.last_resolved_at: float | None = None   # last successful candle lookup (caller's clock)
        if store is not None:
            old = store.kv_get(STORE_KEY)
            if old:  # move shadow trades kept in the key-value store into their own table
                store.shadow_upsert(old)
                store.kv_set(STORE_KEY, None)
            for d in store.shadow_load(time.time() - KEEP_S):
                try:
                    self.trades.append(ShadowTrade(**d))
                except TypeError:
                    continue

    def _persist(self, trades: list[ShadowTrade]) -> None:
        if self.store is not None and trades:
            self.store.shadow_upsert([asdict(t) for t in trades])

    def save(self, now: float | None = None) -> None:
        """Drop trades older than KEEP_S from memory (the store keeps them)."""
        now = now or time.time()
        self.trades = [t for t in self.trades if now - t.ts <= KEEP_S]

    def seen(self) -> dict[str, float]:
        """mint -> trigger time, for the scanner after a restart."""
        return {t.mint: t.ts for t in self.trades}

    def record(self, trig: BoostTrigger, traded: bool) -> ShadowTrade:
        st = ShadowTrade(trig.mint, trig.symbol, trig.ts, trig.price_sol, trig.frac, trig.created_at, traded,
                         features={"below_peak_pct": round(trig.below_peak_pct, 2), **trig.features})
        self.trades.append(st)
        self._persist([st])
        self.save(trig.ts)
        return st

    def stats(self, now: float, hours: float | None = None) -> ShadowStats:
        hours = self.cfg.shadow_window_hours if hours is None else hours
        rets = [t.ret_pct for t in self.trades if t.closed and t.exit_ts is not None
                and now - t.exit_ts <= hours * 3600]
        return ShadowStats(len(rets), sum(1 for t in self.trades if not t.closed),
                           statistics.mean(rets) if rets else None,
                           sum(r > 0 for r in rets) / len(rets) if rets else None)

    def gate(self, now: float) -> tuple[bool, str]:
        """(may trade, why). Needs enough recent shadow trades, averaging above the floor."""
        cfg = self.cfg
        if not cfg.shadow_gate:
            return True, "shadow gate off"
        s = self.stats(now)
        window = f"last {cfg.shadow_window_hours:.0f} h"
        if s.closed < cfg.shadow_min_trades:
            return False, f"warming up: {s.closed}/{cfg.shadow_min_trades} shadow trades closed in the {window}"
        if s.avg_pct is None or s.avg_pct <= cfg.shadow_min_avg_pct:
            return False, f"shadow trades averaged {s.avg_pct:+.1f}% over the {window} ({s.closed} trades)"
        return True, f"shadow trades averaged {s.avg_pct:+.1f}% over the {window} ({s.closed} trades)"

    def _pending_variants(self, t: ShadowTrade) -> list[str]:
        return [n for n in self.cfg.shadow_variants if n not in t.variants]

    async def resolve_once(self, now: float, max_checks: int = 20) -> int:
        """Look up open shadow trades that are at least 90 seconds old, and the rule variants not yet
        settled. Returns how many shadow trades closed (under the current rules)."""
        if self.api is None or self.costs is None:
            return 0
        todo = [t for t in self.trades if now - t.ts >= 90 and (
            not t.closed or (now - t.ts <= VARIANT_BACKFILL_S and self._pending_variants(t)))]
        todo.sort(key=lambda t: (t.closed, t.checks))  # open trades first: the switch depends on them
        closed = 0
        touched = todo[:max_checks]
        for t in touched:
            t.checks += 1
            try:
                g = self._grad.get(t.mint, t.graduated_at)
                if g is None:
                    g = await self.api.graduated_at(t.mint)
                    if g is not None:
                        self._grad[t.mint] = g
                # only the candles after the trigger matter; a short window stays under the 1,000-candle limit
                created_ms = int(max(t.created_at or 0.0, t.ts - 3600) * 1000)
                candles = await self.api.candles(t.mint, created_ms, min(now, t.ts + HOLD_S + 120))
            except Exception as exc:
                log.debug("shadow trade %s: lookup failed: %s", t.symbol, exc)
                continue
            self.last_resolved_at = now
            if not t.closed:
                res = simulate(t.ts, t.price_sol, candles, g, now, self.costs, self.stop_pct, self.exit_after_s,
                               curve_time_stop_s=self.curve_time_stop_s)
                if res is not None:
                    t.exit_ts, t.ret_pct, t.reason = res
                    t.graduated_at = g
                    closed += 1
            for name in self._pending_variants(t):
                r = replay_variant(t.ts, t.price_sol, t.frac, t.features, self.cfg.shadow_variants[name], candles,
                                   g, now, self.costs, self.stop_pct, self.exit_after_s, self.curve_time_stop_s)
                if r is not None:
                    t.variants[name] = r
        self._persist(touched)
        self.save(now)
        return closed

    def all_trades(self) -> list[ShadowTrade]:
        """Every shadow trade ever recorded (the store's full history, or memory without a store)."""
        if self.store is None:
            return list(self.trades)
        by_mint: dict[str, ShadowTrade] = {}
        for d in self.store.shadow_load(0.0):
            try:
                by_mint[d["mint"]] = ShadowTrade(**d)
            except (TypeError, KeyError):
                continue
        by_mint.update({t.mint: t for t in self.trades})  # memory is at least as fresh as the store
        return sorted(by_mint.values(), key=lambda t: t.ts)

    def readiness(self, now: float) -> tuple[bool, str]:
        """May BOOST trade real money? Only after enough shadow trades, over enough days, came out ahead."""
        cfg = self.cfg
        closed = [t for t in self.trades if t.closed and t.exit_ts is not None]
        if not closed:
            return False, "no shadow trades have closed yet"
        days = cfg.live_min_shadow_days
        span = (now - min(t.ts for t in closed)) / 86400
        if span < days:
            return False, f"{span:.1f} of {days:.0f} days of shadow trades so far"
        window = [t.ret_pct for t in closed if now - t.exit_ts <= days * 86400]
        if len(window) < cfg.live_min_shadow_trades:
            return False, f"{len(window)} of {cfg.live_min_shadow_trades} shadow trades in the last {days:.0f} days"
        avg = statistics.mean(window)
        if avg <= cfg.live_min_shadow_avg_pct:
            return False, f"shadow trades averaged {avg:+.1f}% over the last {days:.0f} days"
        return True, f"{len(window)} shadow trades over the last {days:.0f} days averaged {avg:+.1f}%"

    def export_csv(self, path: str) -> int:
        """Every shadow trade with its trigger features, one row each. Returns the row count."""
        trades = self.all_trades()
        feats = sorted({k for t in trades for k in t.features})
        names = list(dict.fromkeys(n for t in trades for n in t.variants))
        base = ["mint", "symbol", "time_utc", "frac", "traded", "closed", "ret_pct", "reason", "graduated",
                "minutes_to_graduation"]

        def var(t: ShadowTrade, n: str):
            r = t.variants.get(n)
            return None if r is None else ("no trade" if r["ret"] is None else round(r["ret"], 2))

        with open(path, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(base + feats + [f"variant: {n}" for n in names])
            for t in sorted(trades, key=lambda t: t.ts):
                w.writerow([t.mint, t.symbol, datetime.fromtimestamp(t.ts, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
                            round(t.frac, 3), t.traded, t.closed, None if t.ret_pct is None else round(t.ret_pct, 2),
                            t.reason, t.graduated_at is not None,
                            None if t.graduated_at is None else round((t.graduated_at - t.ts) / 60, 2)]
                           + [t.features.get(k) for k in feats] + [var(t, n) for n in names])
        return len(trades)

    def breakdown(self, now: float, hours: float = 168.0) -> list[str]:
        """Where the shadow results come from, in plain lines (report and daily email)."""
        rows = [t for t in self.trades if t.closed and t.exit_ts is not None and now - t.exit_ts <= hours * 3600]
        if not rows:
            return []
        m = lambda xs: statistics.mean(xs) if xs else 0.0  # noqa: E731

        def part(name: str, sel) -> str | None:
            xs = [t.ret_pct for t in rows if sel(t)]
            if not xs:
                return None
            return f"{name} {len(xs)} ({len(xs) / len(rows):.0%}) avg {m(xs):+.0f}%"

        grad = [t for t in rows if t.graduated_at is not None]
        out = [f"  where the last {hours / 24:.0f} days' {len(rows)} shadow trades came from: "
               f"{len(grad) / len(rows):.0%} of the coins graduated"]
        out.append("    " + ", ".join(p for p in (
            part("sold into BOOST", lambda t: t.reason == "sold into BOOST"),
            part("stopped, then graduated anyway", lambda t: t.reason == "stop" and t.graduated_at is not None),
            part("stopped, never graduated", lambda t: t.reason == "stop" and t.graduated_at is None),
            part("time stop", lambda t: t.reason == "time stop"),
            part("6 h", lambda t: t.reason == "6 h")) if p))
        boost = [t.ret_pct for t in rows if t.reason == "sold into BOOST"]
        if boost:
            wins = [x for x in boost if x > 0]
            out.append(f"    BOOST sales: {len(wins)} of {len(boost)} in profit, the winners averaged {m(wins):+.0f}%")

        def bucket(name: str, key, edges, fmt) -> None:
            cells = []
            for lo, hi in zip(edges, edges[1:]):
                xs = [t.ret_pct for t in rows if key(t) is not None and lo <= key(t) < hi]
                if xs:
                    cells.append(f"{fmt(lo, hi)}: {m(xs):+.0f}% ({len(xs)})")
            if cells:
                out.append(f"    by {name}: " + ", ".join(cells))

        bucket("coin age", lambda t: t.features.get("age_min"), (0, 5, 30, 120, 1e9),
               lambda lo, hi: f"{lo:g}-{hi:g} min" if hi < 1e9 else f"{lo / 60:g} h+")
        bucket("hour (UTC)", lambda t: datetime.fromtimestamp(t.ts, tz=timezone.utc).hour, (0, 6, 12, 18, 24),
               lambda lo, hi: f"{lo:02d}-{hi:02d}")
        bucket("entry level", lambda t: t.frac, (0, 0.65, 0.70, 2.0),
               lambda lo, hi: f"{lo:.0%}-{hi:.0%}" if hi < 2 else f"{lo:.0%}+")
        return out

    def variant_lines(self, now: float, days: float = 14.0, min_triggers: int = 50) -> list[str]:
        """The rule variants next to the current rules, on the same closed triggers (#152).

        "vs current" is the average difference per trigger, with a variant that skips a trigger
        counting 0 for it, so it compares total profit. The noise band is two standard errors of that
        paired difference; a variant only "leads" or "trails" outside it, on `min_triggers`+ triggers."""
        names = list(self.cfg.shadow_variants)
        rows = [t for t in self.trades if t.closed and now - t.ts <= days * 86400
                and all(n in t.variants for n in names)]
        if not names or not rows:
            return []
        base = [t.ret_pct for t in rows]
        out = [f"  rule variants on the same {len(rows)} shadow triggers (last {days:.0f} days); the current "
               f"rules averaged {statistics.mean(base):+.1f}% a trade:"]
        width = max(len(n) for n in names)
        for n in names:
            taken = [t.variants[n]["ret"] for t in rows if t.variants[n]["ret"] is not None]
            diffs = [(t.variants[n]["ret"] or 0.0) - t.ret_pct for t in rows]
            d = statistics.mean(diffs)
            noise = 2 * statistics.stdev(diffs) / len(diffs) ** 0.5 if len(diffs) > 1 else float("inf")
            line = f"    {n:<{width}}  {len(taken):3d} trades"
            if taken:
                line += f", avg {statistics.mean(taken):+6.1f}%, win {sum(x > 0 for x in taken) / len(taken):4.0%}"
            line += f"; vs current {d:+.1f} points a trigger (noise ±{noise:.1f})"
            if len(rows) >= min_triggers and abs(d) > noise:
                line += "  LEADS" if d > 0 else "  TRAILS"
            out.append(line)
        if len(rows) < min_triggers:
            out.append(f"    (too few triggers to call a leader: {len(rows)} of {min_triggers})")
        return out

    def paper_vs_shadow(self, closed_positions) -> str | None:
        """Paper BOOST trades next to their shadow twins (same coin). If paper keeps trailing, fills are worse
        than the shadow replay assumes and the switch is too optimistic."""
        shadow = {t.mint: t.ret_pct for t in self.trades if t.closed}
        pairs = []
        for r in closed_positions:
            if r["strategy"] == "boost" and r["mint"] in shadow and r["entry_sol"]:
                pairs.append(((r["pnl_sol"] or 0.0) / r["entry_sol"] * 100, shadow[r["mint"]]))
        if not pairs:
            return None
        paper, twin = statistics.mean(p for p, _ in pairs), statistics.mean(s for _, s in pairs)
        return (f"  paper vs shadow: {len(pairs)} paper BOOST trades averaged {paper:+.1f}%, their shadow twins "
                f"{twin:+.1f}% (gap {paper - twin:+.1f} points)")

    def summary_line(self, now: float) -> str:
        s = self.stats(now)
        day = self.stats(now, 24.0)
        if not day.closed:
            return f"BOOST shadow trades: none closed in the last 24 h ({s.open} open)"
        return (f"BOOST shadow trades, last 24 h: {day.closed} closed, avg {day.avg_pct:+.1f}%, "
                f"win rate {day.win_rate:.0%} ({s.open} open)")
