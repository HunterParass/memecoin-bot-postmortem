"""Real-data backtester: replay 1-minute candles through entry rules and the bot's real exit logic.

How it avoids fooling itself:
  - entries fill at the NEXT candle's open (no look-ahead)
  - inside each candle the path is assumed to be open -> low -> high -> close,
    so stop losses are checked before take-profits (the worst case)
  - gaps: if a candle opens below the stop, the fill is at the open, not the stop
  - fees, fixed transaction costs and price impact come from the same
    CostModel the live bot uses
  - a random-entry baseline with identical exits runs on the same pools. If
    the entry rule can't beat random entries, it has no edge

Known limitations (read before trusting any number):
  - candles don't include holder/safety data, so the safety filters can't be
    replayed; real results would skip some of these trades (usually the
    worst ones)
  - pools fetched from "trending" have survivorship bias, since they're
    trending because they pumped. Prefer "new_pools" history
  - liquidity is the value at fetch time, not at trade time
"""

from __future__ import annotations

import json
import random
from dataclasses import dataclass, field
from pathlib import Path

from ..config import Config, ExitConfig
from ..models import Position, Stage
from ..portfolio.exits import (
    ExitDecision,
    crowd_walls_usd,
    decide_exit,
    trailing_distance,
    volatility_5m_pct,
    wall_adjusted_gain,
)
from ..risk.costs import CostModel
from .report import PerfReport, TradeRecord, build_report

TS, O, H, L, C, V = range(6)


@dataclass
class PoolHistory:
    pool: str
    name: str
    base_mint: str | None
    created_at: float | None
    liquidity_usd: float | None
    candles: list[list[float]]  # oldest first: ts, o, h, l, c, v
    dex: str | None = None       # e.g. "pumpswap": sets the pool's trading fee in the cost model

    @classmethod
    def load(cls, path: str | Path) -> "PoolHistory":
        d = json.loads(Path(path).read_text())
        return cls(d["pool"], d.get("name", ""), d.get("base_mint"), d.get("created_at"), d.get("liquidity_usd"),
                   d["candles"], d.get("dex"))

    def save(self, path: str | Path) -> None:
        Path(path).write_text(json.dumps(self.__dict__))


@dataclass
class CandleRule:
    """Momentum entry on candles: short-term breakout with volume, not overextended."""

    lookback_short: int = 5          # minutes
    lookback_long: int = 60
    min_change_short_pct: float = 3.0
    min_change_long_pct: float = 5.0
    max_change_long_pct: float = 150.0
    min_volume_accel: float = 1.5    # last-5m volume rate vs last-60m average rate
    min_volume_5m_usd: float = 3_000
    confirmations: int = 2
    min_age_minutes: int = 10

    def prepare(self, ph: "PoolHistory") -> bool:
        return True

    def signal(self, c: list[list[float]], i: int) -> bool:
        if i < max(self.lookback_long, self.min_age_minutes):
            return False
        close = c[i][C]
        short_ref = c[i - self.lookback_short][C]
        long_ref = c[i - self.lookback_long][C]
        if short_ref <= 0 or long_ref <= 0:
            return False
        ch_s = (close / short_ref - 1) * 100
        ch_l = (close / long_ref - 1) * 100
        if ch_s < self.min_change_short_pct or not (self.min_change_long_pct <= ch_l <= self.max_change_long_pct):
            return False
        v_short = sum(x[V] for x in c[i - self.lookback_short + 1 : i + 1])
        v_long = sum(x[V] for x in c[i - self.lookback_long + 1 : i + 1])
        if v_short < self.min_volume_5m_usd or v_long <= 0:
            return False
        accel = (v_short / self.lookback_short) / (v_long / self.lookback_long)
        return accel >= self.min_volume_accel


@dataclass
class BaseBreakoutRule:
    """'Base then breakout' entry, quantified by another team from winning trades (2026):
      - the last 10 minutes traded in a tight range (<= 25% of price)
      - at most one collapse candle in the token's life (close/open <= 0.70)
      - price is still >= 60% of its credible peak (peak candles need real volume)
      - 15-minute trend between 0.90x and 1.25x: not bleeding, not mid-spike
    Their (survivor-biased) sample went from 68% to 81% win rate with it. Test it on
    YOUR new_pools history (`memebot backtest --rule base`) before trusting it."""

    base_window_min: int = 10
    max_base_range_pct: float = 25.0
    max_nukes: int = 1
    nuke_body: float = 0.70
    min_frac_of_peak: float = 0.60
    cred_vol_usd: float = 500.0
    trend_window_min: int = 15
    trend_lo: float = 0.90
    trend_hi: float = 1.25
    min_age_minutes: int = 30
    min_cum_volume_usd: float = 8_000.0
    confirmations: int = 1
    lookback_long: int = 30  # minimum history before the first check

    def prepare(self, ph: "PoolHistory") -> bool:
        return True

    def signal(self, c: list[list[float]], i: int) -> bool:
        if i < max(self.min_age_minutes, self.trend_window_min, self.base_window_min):
            return False
        entry = c[i][C]
        if entry <= 0 or sum(x[V] for x in c[: i + 1]) < self.min_cum_volume_usd:
            return False
        base = c[i - self.base_window_min + 1 : i + 1]
        if (max(x[H] for x in base) - min(x[L] for x in base)) / entry * 100 > self.max_base_range_pct:
            return False
        nukes, peak = 0, 0.0
        for x in c[: i + 1]:
            if x[O] > 0 and x[C] / x[O] <= self.nuke_body:
                nukes += 1
            if x[V] >= self.cred_vol_usd and x[C] >= 0.5 * x[H]:
                peak = max(peak, min(x[H], x[C] * 2))
        if nukes > self.max_nukes:
            return False
        if peak and entry < self.min_frac_of_peak * peak:
            return False
        ref = c[i - self.trend_window_min][C]
        return ref > 0 and self.trend_lo <= entry / ref <= self.trend_hi


@dataclass
class MigrationRule:
    """The live migration strategy on candles: a graduated pool, between `min_minutes` and
    `max_minutes` after it opened, not collapsing (<= 45% below its peak so far), and buyers
    stepping back in (green candle, 5-minute change up, real volume).
    Run it with min_minutes=4 and 7 to see whether waiting out pump.fun's 5-minute BOOST
    buyback pays (`memebot backtest --compare`). Needs pools fetched from new_pools, so the
    candles start when the pool opened."""

    min_minutes: float = 7.0
    max_minutes: float = 90.0
    max_drawdown_pct: float = 45.0
    min_volume_5m_usd: float = 2_000.0
    max_drop_from_first_pct: float = 0.0  # same as the live setting; 0 = off
    max_above_first: float = 0.0          # live max_mcap_vs_graduation: close <= first price x this; 0 = off
    confirmations: int = 2
    lookback_long: int = 3
    _created: float | None = None

    def prepare(self, ph: "PoolHistory") -> bool:
        self._created = ph.created_at
        # the candles must start at (or within 2 minutes of) the pool opening
        return bool(ph.created_at and ph.candles and ph.candles[0][TS] - ph.created_at <= 120)

    def signal(self, c: list[list[float]], i: int) -> bool:
        if self._created is None or i < 5:
            return False
        mins = (c[i][TS] + 60 - self._created) / 60.0
        if not (self.min_minutes <= mins <= self.max_minutes):
            return False
        peak = max(x[H] for x in c[: i + 1])
        close = c[i][C]
        if peak <= 0 or (1 - close / peak) * 100 > self.max_drawdown_pct:
            return False
        if self.max_drop_from_first_pct and c[0][O] > 0:
            if min(x[L] for x in c[: i + 1]) < c[0][O] * (1 - self.max_drop_from_first_pct / 100):
                return False
        if self.max_above_first and close > c[0][O] * self.max_above_first:
            return False
        if close <= c[i][O] or close <= c[i - 5][C]:
            return False
        return sum(x[V] for x in c[i - 4 : i + 1]) >= self.min_volume_5m_usd


@dataclass
class FlushReversalRule:
    """Buy the end of a forced-selling flush (auto stop-losses cascading): price fell >= 30%
    from its recent high within 3 candles on >= 3x normal volume, and the current candle is
    green and has won back at least a third of the drop. Untested on memecoins: run
    `memebot backtest --rule flush` on your own data before trusting it."""

    peak_window: int = 10
    flush_window: int = 3
    min_drop_pct: float = 30.0
    vol_mult: float = 3.0
    recover_frac: float = 0.33
    max_recover_frac: float = 0.8
    min_flush_volume_usd: float = 2_000.0
    confirmations: int = 1
    lookback_long: int = 30

    def prepare(self, ph: "PoolHistory") -> bool:
        return True

    def signal(self, c: list[list[float]], i: int) -> bool:
        if i < self.lookback_long:
            return False
        flush = c[i - self.flush_window : i]
        before = c[i - self.flush_window - self.peak_window : i - self.flush_window]
        peak = max(x[H] for x in before)
        low = min(x[L] for x in flush + [c[i]])
        if peak <= 0 or low <= 0 or (1 - low / peak) * 100 < self.min_drop_pct:
            return False
        normal = sorted(x[V] for x in c[i - self.flush_window - 20 : i - self.flush_window])
        median = normal[len(normal) // 2] if normal else 0.0
        flush_vol = sum(x[V] for x in flush)
        if flush_vol < self.min_flush_volume_usd or flush_vol < self.vol_mult * median * self.flush_window:
            return False
        close = c[i][C]
        won_back = (close - low) / (peak - low)
        return c[i][C] > c[i][O] and self.recover_frac <= won_back <= self.max_recover_frac


@dataclass
class SurvivorRule:
    """Idea #62, from 41,470 real graduations: the ~13% that never fell 22% below their opening
    price in the first 20 minutes had a median +50% later; the rest mostly died. Enter once,
    at minute `watch_minutes`, only if the pool never traded more than `max_drop_pct` below its
    first price and hasn't already run more than `max_run` x. Needs candles that start when the
    pool opened (new_pools history)."""

    watch_minutes: int = 20
    max_drop_pct: float = 22.0
    max_run: float = 3.0
    min_volume_usd: float = 5_000.0
    confirmations: int = 1
    lookback_long: int = 3
    _created: float | None = None

    def prepare(self, ph: "PoolHistory") -> bool:
        self._created = ph.created_at
        return bool(ph.created_at and ph.candles and ph.candles[0][TS] - ph.created_at <= 120)

    def signal(self, c: list[list[float]], i: int) -> bool:
        if self._created is None:
            return False
        mins = (c[i][TS] + 60 - self._created) / 60.0
        if not (self.watch_minutes <= mins < self.watch_minutes + 1):
            return False  # one decision, right at the end of the watch window
        first = c[0][O]
        if first <= 0:
            return False
        window = c[: i + 1]
        if min(x[L] for x in window) < first * (1 - self.max_drop_pct / 100):
            return False
        if c[i][C] > first * self.max_run:
            return False
        return sum(x[V] for x in window) >= self.min_volume_usd


def _ema(values: list[float], n: int) -> list[float]:
    k = 2 / (n + 1)
    out: list[float] = []
    e: float | None = None
    for v in values:
        e = v if e is None else e + k * (v - e)
        out.append(e)
    return out


@dataclass
class MacdRule:
    """The viral "86% win rate" MACD strategy: the MACD line crosses above its signal line while
    both are below zero, with price above the 200-period moving average. Kept so the claim can be
    re-checked (`memebot backtest --rule macd`); on 462 real graduations it won 21-38% of trades
    and lost money with every exit tried (research/REAL_DATA_RESULTS.md)."""

    fast: int = 12
    slow: int = 26
    signal_len: int = 9
    trend: int = 200                 # moving-average trend filter length (0 = off)
    below_zero: bool = True
    min_volume_5m_usd: float = 2_000.0
    confirmations: int = 1
    lookback_long: int = 35
    _macd: list[float] = field(default_factory=list)
    _sig: list[float] = field(default_factory=list)
    _trend: list[float] = field(default_factory=list)

    def prepare(self, ph: "PoolHistory") -> bool:
        closes = [x[C] for x in ph.candles]
        self._macd = [f - s for f, s in zip(_ema(closes, self.fast), _ema(closes, self.slow))]
        self._sig = _ema(self._macd, self.signal_len)
        self._trend = _ema(closes, self.trend) if self.trend else []
        return True

    def signal(self, c: list[list[float]], i: int) -> bool:
        if i < max(self.slow + self.signal_len, self.trend, 5):
            return False
        m, s = self._macd, self._sig
        if not (m[i - 1] <= s[i - 1] and m[i] > s[i]):
            return False
        if self.below_zero and m[i] >= 0:
            return False
        if self._trend and c[i][C] <= self._trend[i]:
            return False
        return sum(x[V] for x in c[i - 4 : i + 1]) >= self.min_volume_5m_usd


RULES = {
    "momentum": CandleRule,
    "base": BaseBreakoutRule,
    "migration": MigrationRule,
    "flush": FlushReversalRule,
    "survivor": SurvivorRule,
    "macd": MacdRule,
}


@dataclass
class BacktestResult:
    rule: PerfReport
    baseline: PerfReport
    trades: list[TradeRecord] = field(default_factory=list)
    baseline_trades: list[TradeRecord] = field(default_factory=list)


def _exit_fill_price(pos: Position, d: ExitDecision, price: float, exits: ExitConfig, path_idx: int,
                     walls: list[float] | None = None) -> float:
    """Price the exit at the rule's trigger level when the path crossed it
    continuously. At the candle open (path_idx 0) a gap fills at the open."""
    r = d.reason
    level: float | None = None
    if d.tp_level is not None:
        gain = exits.take_profits[d.tp_level].gain_pct
        if exits.front_run_walls:
            gain = wall_adjusted_gain(gain, pos.entry_mcap_usd, walls, exits.wall_window_pct, exits.wall_buffer_pct)
        level = pos.entry_price_usd * (1 + gain / 100)
        return min(price, level) if path_idx > 0 else price
    if r.startswith("stop loss"):
        level = pos.entry_price_usd * (1 - exits.stop_loss_pct / 100)
    elif r.startswith("break-even"):
        level = pos.entry_price_usd
    elif r.startswith("trailing"):
        high_gain = pos.gain_pct(pos.high_price_usd)
        vol = volatility_5m_pct(pos.price_samples) if exits.trailing_vol_mult > 0 else None
        level = pos.high_price_usd * (1 - trailing_distance(exits, high_gain, vol) / 100)
    if level is None or path_idx == 0:
        return price
    return max(price, level)


def _simulate_trade(
    candles: list[list[float]],
    entry_idx: int,
    exits: ExitConfig,
    costs: CostModel,
    size_sol: float,
    sol_price: float,
    liquidity_usd: float | None,
    strategy: str,
    supply: float = 1_000_000_000.0,
    dex_id: str | None = None,
) -> TradeRecord | None:
    """Enter at candles[entry_idx] open and walk forward until fully exited or data ends.
    `dex_id` picks the pool fee: PumpSwap charges up to ~1.25% a side on small market caps
    (pump.fun's creator fee), other AMMs ~0.25%."""
    if entry_idx >= len(candles):
        return None
    entry_price = candles[entry_idx][O]
    if entry_price <= 0:
        return None
    rt = costs.round_trip(size_sol, Stage.MIGRATED, liquidity_usd, sol_price, entry_price * supply, dex_id)
    per_side_pct = (rt.venue_pct + rt.aggregator_pct + rt.impact_pct + rt.slippage_pct) / 2
    fixed_sol = costs.fixed_cost_sol()
    fill_price = entry_price * (1 + per_side_pct / 100)
    tokens = (size_sol * sol_price) / fill_price
    t0 = candles[entry_idx][TS]
    pos = Position(mint="bt", symbol="bt", strategy=strategy, stage=Stage.MIGRATED, entry_price_usd=entry_price,
                   entry_sol=size_sol + fixed_sol, tokens=tokens, opened_at=t0, entry_mcap_usd=entry_price * supply)
    walls = crowd_walls_usd(sol_price) if exits.front_run_walls else None
    realized = 0.0
    exit_reason = "end of data"
    exit_ts = candles[-1][TS]
    prev_close = None
    for k in range(entry_idx, len(candles)):
        row = candles[k]
        path = [row[O], row[L], row[H], row[C]]  # worst case: low before high
        for idx, price in enumerate(path):
            if price <= 0:
                continue
            for _ in range(3):
                d = decide_exit(pos, price, exits, row[TS] + 59, prev_price_usd=prev_close if idx == 0 else None,
                                walls=walls)
                if d is None:
                    break
                sell_tokens = pos.remaining_tokens * d.sell_fraction
                px = _exit_fill_price(pos, d, price, exits, idx, walls) * (1 - per_side_pct / 100)
                realized += sell_tokens * px / sol_price - fixed_sol
                pos.remaining_tokens -= sell_tokens
                if d.tp_level is not None:
                    pos.tp_levels_hit.append(d.tp_level)
                if pos.remaining_tokens <= pos.tokens * 0.005:
                    pos.remaining_tokens = 0
                    exit_reason, exit_ts = d.reason, row[TS]
                    break
            if pos.remaining_tokens <= 0:
                break
            pos.high_price_usd = max(pos.high_price_usd, price)
        pos.price_samples.append((row[TS] + 59, row[C]))
        prev_close = row[C]
        if pos.remaining_tokens <= 0:
            break
    if pos.remaining_tokens > 0:  # mark to market at the last close
        realized += pos.remaining_tokens * candles[-1][C] * (1 - per_side_pct / 100) / sol_price - fixed_sol
    pnl = realized - pos.entry_sol
    return TradeRecord(strategy, pnl, pos.entry_sol, exit_reason, (exit_ts - t0) / 60)


def backtest_pools(
    pools: list[PoolHistory],
    cfg: Config,
    rule=None,
    size_sol: float = 0.25,
    sol_price: float = 117.0,
    seed: int = 1,
    strategy: str = "migration",
) -> BacktestResult:
    rule = rule or CandleRule()
    exits = cfg.exits_for(strategy)
    costs = CostModel(cfg.execution)
    rng = random.Random(seed)
    trades: list[TradeRecord] = []
    base: list[TradeRecord] = []
    for ph in pools:
        c = ph.candles
        if len(c) < rule.lookback_long + 5 or not rule.prepare(ph):
            continue
        # graduated pump.fun tokens trade on PumpSwap; older files don't record the pool type
        dex = ph.dex or ("pumpswap" if strategy == "migration" else None)
        streak = 0
        i = rule.lookback_long
        while i < len(c) - 1:
            streak = streak + 1 if rule.signal(c, i) else 0
            if streak >= rule.confirmations:
                tr = _simulate_trade(c, i + 1, exits, costs, size_sol, sol_price, ph.liquidity_usd, strategy,
                                     dex_id=dex)
                if tr is None:
                    break
                trades.append(tr)
                # skip ahead past this trade (one position per pool at a time) plus a cooldown
                i += max(1, int(tr.hold_minutes)) + 30
                streak = 0
                continue
            i += 1
        # random-entry baseline: one random entry per pool, same exits and costs
        j = rng.randint(rule.lookback_long, len(c) - 2)
        tr = _simulate_trade(c, j, exits, costs, size_sol, sol_price, ph.liquidity_usd, "random", dex_id=dex)
        if tr:
            base.append(tr)
    return BacktestResult(build_report(trades), build_report(base), trades, base)


@dataclass
class CompareRow:
    name: str
    trades: int
    win_rate: float
    avg_ret_pct: float
    total_pnl_sol: float
    random_avg_ret_pct: float
    profit_factor: float

    @property
    def edge_pct(self) -> float:
        """Average return per trade minus the random-entry average on the same pools."""
        return self.avg_ret_pct - self.random_avg_ret_pct


def default_rule_set() -> dict[str, object]:
    return {
        "momentum": CandleRule(),
        "base": BaseBreakoutRule(),
        "migration (min 4)": MigrationRule(min_minutes=4),
        "migration (min 7)": MigrationRule(min_minutes=7),
        "flush": FlushReversalRule(),
        "survivor (min 20)": SurvivorRule(),
        "macd (viral 86%)": MacdRule(),
    }


def _avg_ret(trades: list[TradeRecord]) -> float:
    return sum(t.ret_pct for t in trades) / len(trades) if trades else 0.0


def compare_rules(pools: list[PoolHistory], cfg: Config, rules: dict[str, object] | None = None,
                  size_sol: float = 0.25, sol_price: float = 117.0, strategy: str = "migration",
                  seed: int = 1) -> list[CompareRow]:
    """Every entry rule against random entries on the same pools, with the same exits and costs."""
    rows = []
    for name, rule in (rules or default_rule_set()).items():
        res = backtest_pools(pools, cfg, rule, size_sol=size_sol, sol_price=sol_price, seed=seed, strategy=strategy)
        rows.append(CompareRow(name, res.rule.trades, res.rule.win_rate, _avg_ret(res.trades),
                               res.rule.total_pnl_sol, _avg_ret(res.baseline_trades), res.rule.profit_factor))
    return rows


def load_dir(path: str | Path) -> list[PoolHistory]:
    return [PoolHistory.load(p) for p in sorted(Path(path).glob("*.json"))]
