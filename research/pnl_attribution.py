"""Why does the bot lose? A per-trade P&L attribution of the migration strategy on real data.

Replays the migration rule's entries on unbiased pump.fun graduations and splits the average result
into parts by switching one thing at a time:

  market drift     hold the coin from our entry for 6 hours, no exits, no costs
  exit effect      the bot's exits instead of holding (still no costs)
  selection        our entries vs random entries in the same window (both with exits, no costs)
  costs            each cost component on its own: pool/creator fee, Jupiter, network, impact, slippage
  latency          entering 1 or 2 minutes later than we do
  size             0.07 SOL vs larger trades

  python research/pnl_attribution.py --dir data/calls_all/grad --sol-prices sol_daily.json
"""

from __future__ import annotations

import argparse
import json
import random
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from entry_features_study import load_sol  # noqa: E402

from memebot.backtest.candles import O, TS, MigrationRule, PoolHistory, _simulate_trade  # noqa: E402
from memebot.config import Config  # noqa: E402
from memebot.constants import PUMP_GRADUATION_MCAP_SOL  # noqa: E402
from memebot.risk.costs import CostBreakdown, CostModel  # noqa: E402

COMPONENTS = ("venue", "aggregator", "fixed", "impact", "slippage")


class Costs(CostModel):
    """The real cost model with chosen components set to zero."""

    def __init__(self, exe, zero: set[str] | None = None) -> None:
        super().__init__(exe)
        self.zero = zero or set()

    def round_trip(self, *a, **k) -> CostBreakdown:
        rt = super().round_trip(*a, **k)
        z = self.zero
        return CostBreakdown(0.0 if "venue" in z else rt.venue_pct, 0.0 if "aggregator" in z else rt.aggregator_pct,
                             0.0 if "fixed" in z else rt.fixed_pct, 0.0 if "impact" in z else rt.impact_pct,
                             0.0 if "slippage" in z else rt.slippage_pct)

    def fixed_cost_sol(self, stage=None) -> float:
        return 0.0 if "fixed" in self.zero else super().fixed_cost_sol(stage)


def load(pool_dir: Path, sol_at) -> list[PoolHistory]:
    out = []
    for f in sorted(pool_dir.glob("*.json")):
        ph = PoolHistory.load(f)
        if not ph.created_at or not ph.candles or ph.candles[0][TS] - ph.created_at > 120:
            continue
        if ph.candles[0][O] * 1e9 < 0.3 * PUMP_GRADUATION_MCAP_SOL * sol_at(ph.created_at):
            continue  # odd units
        out.append(ph)
    return out


def migration_entries(pools, cfg: Config) -> list[tuple[PoolHistory, int]]:
    """(pool, index of the entry candle) exactly as backtest_pools would enter."""
    exits, costs = cfg.exits_for("migration"), CostModel(cfg.execution)
    out = []
    for ph in pools:
        rule, c = MigrationRule(min_minutes=7), ph.candles
        if len(c) < 8 or not rule.prepare(ph):
            continue
        streak, i = 0, rule.lookback_long
        while i < len(c) - 1:
            streak = streak + 1 if rule.signal(c, i) else 0
            if streak >= rule.confirmations:
                out.append((ph, i + 1))
                tr = _simulate_trade(c, i + 1, exits, costs, 0.07, 117.0, ph.liquidity_usd, "migration",
                                     dex_id="pumpswap")
                i += (max(1, int(tr.hold_minutes)) + 30) if tr else len(c)
                streak = 0
                continue
            i += 1
    return out


def random_entries(pools, n_per_pool: int, rng: random.Random) -> list[tuple[PoolHistory, int]]:
    """Random candles in the same 7-90 minute window the migration rule trades in."""
    out = []
    for ph in pools:
        idx = [k for k, x in enumerate(ph.candles[:-1]) if 7 * 60 <= x[TS] - ph.created_at <= 90 * 60]
        for k in rng.sample(idx, min(n_per_pool, len(idx))):
            out.append((ph, k))
    return out


def run(entries, exits, costs, sol_at, size=0.07, shift=0) -> list:
    trades = []
    for ph, k in entries:
        if k + shift >= len(ph.candles):
            continue
        tr = _simulate_trade(ph.candles, k + shift, exits, costs, size, sol_at(ph.created_at), ph.liquidity_usd,
                             "migration", dex_id="pumpswap")
        if tr is not None:
            trades.append(tr)
    return trades


def avg(trades) -> float:
    return statistics.mean(t.ret_pct for t in trades) if trades else float("nan")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--sol-prices", required=True)
    ap.add_argument("--json", help="also write the numbers here")
    args = ap.parse_args()
    sol_at = load_sol(args.sol_prices)
    cfg = Config()
    exe = cfg.execution
    bot_exits = cfg.exits_for("migration")
    hold = bot_exits.model_copy(update={
        "stop_loss_pct": 99.9, "take_profits": [], "trailing_activate_pct": 1e9, "time_stop_minutes": 1e9,
        "max_hold_hours": 6.0, "breakeven_after_first_tp": False, "emergency_price_crash_pct": 1e9,
        "emergency_liquidity_drop_pct": 1e9})
    free, real = Costs(exe, set(COMPONENTS)), Costs(exe)
    pools = load(Path(args.dir), sol_at)
    ours = migration_entries(pools, cfg)
    rand = random_entries(pools, 1, random.Random(7))
    out: dict[str, float] = {}

    hold_ours = run(ours, hold, free, sol_at)
    exit_ours = run(ours, bot_exits, free, sol_at)
    exit_rand = run(rand, bot_exits, free, sol_at)
    hold_rand = run(rand, hold, free, sol_at)
    net_ours = run(ours, bot_exits, real, sol_at)
    out["trades"] = len(net_ours)
    out["drift_hold_6h_ours"] = avg(hold_ours)
    out["drift_hold_6h_random"] = avg(hold_rand)
    out["gross_with_exits_ours"] = avg(exit_ours)
    out["gross_with_exits_random"] = avg(exit_rand)
    out["net_ours"] = avg(net_ours)
    print(f"{len(pools)} graduated pools, {len(ours)} migration entries, {len(rand)} random entries (7-90 min)\n")
    print("1. What the coins do after our entry (no exits, no costs, hold up to 6 h)")
    print(f"   our entries:    avg {avg(hold_ours):+7.1f}%   median {statistics.median(t.ret_pct for t in hold_ours):+7.1f}%")
    print(f"   random entries: avg {avg(hold_rand):+7.1f}%   median {statistics.median(t.ret_pct for t in hold_rand):+7.1f}%")
    print("2. With the bot's exits (still no costs)")
    print(f"   our entries:    avg {avg(exit_ours):+7.1f}%   -> exits add {avg(exit_ours) - avg(hold_ours):+.1f} points")
    print(f"   random entries: avg {avg(exit_rand):+7.1f}%   -> selection skill {avg(exit_ours) - avg(exit_rand):+.1f} points")
    print("3. Costs (each component alone, 0.07 SOL trades)")
    total_cost = avg(exit_ours) - avg(net_ours)
    for comp in COMPONENTS:
        only = run(ours, bot_exits, Costs(exe, set(COMPONENTS) - {comp}), sol_at)
        pts = avg(exit_ours) - avg(only)
        out[f"cost_{comp}"] = pts
        print(f"   {comp:11s} {pts:5.2f} points")
    out["cost_total"] = total_cost
    print(f"   all costs   {total_cost:5.2f} points  ->  net {avg(net_ours):+.1f}% a trade")
    wins = [t.ret_pct for t in net_ours if t.ret_pct > 0]
    losses = [t.ret_pct for t in net_ours if t.ret_pct <= 0]
    stops = [t for t in net_ours if t.exit_reason.startswith("stop loss")]
    out.update(win_rate=len(wins) / len(net_ours), avg_win=statistics.mean(wins), avg_loss=statistics.mean(losses),
               stopped_share=len(stops) / len(net_ours), stopped_avg=avg(stops))
    print("4. Shape of the results (net)")
    print(f"   win rate {len(wins) / len(net_ours):.0%}, avg win {statistics.mean(wins):+.1f}%, "
          f"avg loss {statistics.mean(losses):+.1f}%; break-even win rate at these sizes "
          f"{-statistics.mean(losses) / (statistics.mean(wins) - statistics.mean(losses)):.0%}")
    print(f"   {len(stops) / len(net_ours):.0%} of trades hit the 22% stop, and they average {avg(stops):+.1f}% "
          f"(gaps through the stop + costs)")
    top = sorted((t.ret_pct for t in net_ours), reverse=True)
    k = max(1, len(top) // 10)
    print(f"   the best 10% of trades average {statistics.mean(top[:k]):+.1f}%; without them the average is "
          f"{statistics.mean(top[k:]):+.1f}%")
    print("5. Latency: entering later than the bot does")
    for shift in (1, 2, 5):
        later = run(ours, bot_exits, real, sol_at, shift=shift)
        out[f"net_later_{shift}min"] = avg(later)
        print(f"   {shift} min later: {avg(later):+.1f}% a trade ({avg(later) - avg(net_ours):+.1f})")
    print("6. Trade size (real costs)")
    for size in (0.03, 0.07, 0.25, 1.0):
        v = run(ours, bot_exits, real, sol_at, size=size)
        out[f"net_size_{size}"] = avg(v)
        print(f"   {size:5.2f} SOL: {avg(v):+.1f}% a trade")
    if args.json:
        Path(args.json).write_text(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
