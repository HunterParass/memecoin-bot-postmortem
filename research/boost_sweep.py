"""Mass test of BOOST rules with realistic stop fills, across three independent periods.

Every combination of entry level, stop, curve time stop, exit time, near-the-high filter and exit extras
(break-even, trailing stop, take-profit) is replayed on 1-minute candles:

  H1  called coins, Jul 21 - Aug 21 (the month BOOST lost)
  H2  called coins, Aug 21 - Sep 25 (the month it looked good)
  F   the forward test: every new pump.fun coin since Sep 25 (none picked)

Stops (and trailing and break-even stops) fill halfway between the stop price and the candle's low
(memebot.strategy.boost.STOP_FILL), which matched second-by-second fills; take-profits fill at the
target; scheduled exits at the candle's open. Fees are the bot's own (SideCosts at 0.07 SOL).

A rule is only interesting if it holds in all three periods. The ranking uses H1 and H2 only; F is the
out-of-sample check. With hundreds of rules, the best few always look good by luck; the per-variable
tables (each value averaged over everything else) are the more honest read.

  python research/boost_sweep.py --calls data/call_candles --grad data/calls_all/grad \\
      --sol-prices sol_daily.json --forward data/fwd --out sweep.csv
"""

from __future__ import annotations

import argparse
import bisect
import csv
import itertools
import json
import statistics
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from entry_features_study import load_sol  # noqa: E402

from memebot.config import Config  # noqa: E402
from memebot.constants import PUMP_GRADUATION_MCAP_SOL as GRAD_SOL  # noqa: E402
from memebot.risk.costs import CostModel  # noqa: E402
from memebot.strategy.boost import STOP_FILL, SideCosts  # noqa: E402

BOOST_START = datetime(2026, 7, 21, tzinfo=timezone.utc).timestamp()
SPLIT = datetime(2026, 8, 21, tzinfo=timezone.utc).timestamp()
HOLD_S = 6 * 3600
T, O, H, L, C = range(5)
COSTS = SideCosts.from_model(CostModel(Config().execution), 0.07)


@dataclass
class Coin:
    period: str
    cs: list[tuple]          # (t, o, h, l, c) with prices as a fraction of the graduation price
    g: float | None          # graduation time
    created: float | None


def load_history(calls_dir: Path, grad_dir: Path, sol_at) -> list[Coin]:
    grad = {}
    for f in grad_dir.glob("*.json"):
        d = json.loads(f.read_text())
        grad[d["base_mint"]] = d["created_at"]
    out, seen = [], set()
    for f in sorted(calls_dir.glob("*.json")):
        c = json.loads(f.read_text())
        if c["mint"] in seen or not c["candles"] or c["t"] < BOOST_START:
            continue
        seen.add(c["mint"])
        gp = GRAD_SOL * sol_at(c["t"]) / 1e9
        cs = [(x[0], x[1] / gp, x[2] / gp, x[3] / gp, x[4] / gp) for x in c["candles"]]
        if max(x[C] for x in cs) < 0.35:
            continue
        out.append(Coin("H1" if c["t"] < SPLIT else "H2", cs, grad.get(c["mint"]), None))
    return out


def load_forward(sp: Path) -> list[Coin]:
    coins = {json.loads(x)["mint"]: json.loads(x) for x in (sp / "boost_fwd" / "coins.jsonl").read_text().splitlines()}
    gp = GRAD_SOL / 1e9
    out = []
    for f in (sp / "fwd_cache").glob("*.json"):
        d = json.loads(f.read_text())
        cs = d.get("cs") or []
        if not cs or max(x[4] for x in cs) < 0.35 * gp:
            continue
        meta = coins.get(f.stem, {})
        out.append(Coin("F", [(x[0], x[1] / gp, x[2] / gp, x[3] / gp, x[4] / gp) for x in cs], d.get("g"),
                        meta.get("created_ms", 0) / 1000 or None))
    return out


@dataclass(frozen=True)
class Rule:
    frac: float = 0.6            # enter when a candle closes at this share of the graduation price
    near_high: float | None = 15.0   # ...within this % of the coin's high so far (None: any)
    stop: float | None = 30.0    # stop-loss % below the entry
    curve_ts: float | None = 30.0    # minutes on the curve before giving up
    exit_after: float = 180.0    # seconds after graduation to sell into BOOST
    breakeven: float | None = None   # move the stop to the entry once up this %
    trail: tuple | None = None   # (activate at +%, trail %) from the high
    tp: tuple | None = None      # (+%, share sold)
    min_age: float | None = None     # minutes since launch (forward coins only; history has no launch time)


def simulate(coin: Coin, r: Rule) -> tuple[float, float, float] | None:
    """(entry time, exit time, net return %) or None if the rule doesn't buy this coin."""
    cs, g = coin.cs, coin.g
    i = next((k for k, x in enumerate(cs[:-1]) if x[C] >= r.frac and (g is None or x[T] + 60 <= g)), None)
    if i is None:
        return None
    if r.near_high is not None and cs[i][C] < (1 - r.near_high / 100) * max(x[H] for x in cs[:i + 1]):
        return None
    if r.min_age is not None and coin.created is not None and (cs[i][T] + 60 - coin.created) / 60 < r.min_age:
        return None
    e, t0 = cs[i + 1][O], cs[i + 1][T]
    if e <= 0 or e > 1.05:
        return None
    rem, proceeds, sells = 1.0, 0.0, 0
    peak, be_on, trail_on, tp_done = e, False, False, False
    stop = e * (1 - r.stop / 100) if r.stop is not None else None

    def sell(share: float, px: float, amm: bool) -> None:
        nonlocal rem, proceeds, sells
        side = COSTS.sell_amm_pct if amm else COSTS.sell_curve_pct
        proceeds += share * px / e * (1 - COSTS.buy_pct / 100) * (1 - side / 100)
        rem -= share
        sells += 1

    exit_t = None
    for x in cs[i + 1:]:
        t, o, h, lo, c = x
        amm = g is not None and t >= g
        if g is not None and t + 60 > g + r.exit_after:
            # the candle holding the sell moment: interpolate, rather than taking the next candle's open
            # (up to a minute late, while the buyback is still lifting the price)
            at = max(0.0, min(1.0, (g + r.exit_after - t) / 60))
            sell(rem, o + (c - o) * at, True); exit_t = t; break
        if r.curve_ts is not None and not amm and t >= t0 + r.curve_ts * 60:
            sell(rem, o, False); exit_t = t; break
        if t >= t0 + HOLD_S:
            sell(rem, o, amm); exit_t = t; break
        levels = [x for x in (stop, e if be_on else None,
                              peak * (1 - r.trail[1] / 100) if trail_on else None) if x is not None]
        level = max(levels) if levels else None
        if level is not None and lo <= level:
            sell(rem, min(o, level - STOP_FILL * (level - lo)), amm); exit_t = t; break
        if r.tp is not None and not tp_done and h >= e * (1 + r.tp[0] / 100):
            sell(rem * r.tp[1], max(o, e * (1 + r.tp[0] / 100)), amm)
            tp_done = True
        peak = max(peak, h)
        if r.breakeven is not None and peak >= e * (1 + r.breakeven / 100):
            be_on = True
        if r.trail is not None and peak >= e * (1 + r.trail[0] / 100):
            trail_on = True
    if exit_t is None:
        sell(rem, cs[-1][C], g is not None)
        exit_t = cs[-1][T]
    ret = (proceeds - COSTS.fixed_pct / 100 - max(0, sells - 1) * COSTS.extra_sell_pct / 100 - 1) * 100
    return t0, exit_t, ret


def switch_avg(rows: list[tuple[float, float, float]], window_s: float = 86400, min_n: int = 20,
               bar: float = 5.0) -> tuple[int, float | None]:
    """Trades taken by the shadow switch (no look-ahead), in O(n log n)."""
    rows = sorted(rows)
    by_exit = sorted((ex, r) for _, ex, r in rows)
    exits = [x for x, _ in by_exit]
    pref = [0.0]
    for _, r in by_exit:
        pref.append(pref[-1] + r)
    taken = []
    for ts, _, r in rows:
        lo, hi = bisect.bisect_left(exits, ts - window_s), bisect.bisect_left(exits, ts)
        n = hi - lo
        if n >= min_n and (pref[hi] - pref[lo]) / n > bar:
            taken.append(r)
    return len(taken), (statistics.mean(taken) if taken else None)


COINS: list[Coin] = []


def evaluate(r: Rule) -> dict:
    per: dict[str, list] = {"H1": [], "H2": [], "F": []}
    for coin in COINS:
        res = simulate(coin, r)
        if res is not None:
            per[coin.period].append(res)
    out = {**{k: v for k, v in r.__dict__.items()}}
    for p, rows in per.items():
        rets = [x[2] for x in rows]
        out[f"{p}_n"] = len(rets)
        out[f"{p}_avg"] = statistics.mean(rets) if rets else None
        out[f"{p}_se"] = statistics.stdev(rets) / len(rets) ** 0.5 if len(rets) > 1 else None
    hist = per["H1"] + per["H2"]
    out["hist_switch_n"], out["hist_switch_avg"] = switch_avg([x for x in hist])
    return out


def grid(name: str = "1") -> list[Rule]:
    if name == "2":  # around sweep 1's best region: late entry, wide or no stop, later BOOST sale
        return [Rule(frac, nh, stop, cts, ex) for frac, nh, stop, cts, ex in itertools.product(
            (0.7, 0.75, 0.8, 0.85), (15.0, None), (None, 50.0, 60.0, 70.0), (None, 30.0, 60.0, 120.0),
            (210.0, 240.0, 270.0, 300.0, 330.0, 360.0, 420.0))] + [Rule()]
    rules = []
    for frac, nh, stop, cts, ex in itertools.product(
            (0.4, 0.5, 0.6, 0.7, 0.8, 0.9), (15.0, None), (15.0, 25.0, 30.0, 40.0, 50.0, None),
            (5.0, 10.0, 30.0, None), (60.0, 180.0, 270.0)):
        rules.append(Rule(frac, nh, stop, cts, ex))
    base = dict(frac=0.6, near_high=15.0, curve_ts=30.0, exit_after=180.0)
    for stop in (30.0, 50.0, None):
        for be in (10.0, 25.0, 50.0):
            rules.append(Rule(**base, stop=stop, breakeven=be))
        for trail in ((20.0, 15.0), (30.0, 20.0), (50.0, 25.0), (100.0, 30.0)):
            rules.append(Rule(**base, stop=stop, trail=trail))
        for tp in ((30.0, 0.5), (50.0, 0.5), (100.0, 0.5), (50.0, 1.0)):
            rules.append(Rule(**base, stop=stop, tp=tp))
    for age in (1.0, 2.0, 5.0):
        rules.append(Rule(min_age=age))
    return rules


def fmt(x, pct=True) -> str:
    return "   -   " if x is None else (f"{x:+6.1f}%" if pct else f"{x:5d}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--calls", required=True)
    ap.add_argument("--grad", required=True)
    ap.add_argument("--sol-prices", required=True)
    ap.add_argument("--forward", required=True, help="folder with boost_fwd/coins.jsonl and fwd_cache/")
    ap.add_argument("--out", default="boost_sweep.csv")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--grid", default="1", help="1: the broad sweep; 2: around sweep 1's best region")
    args = ap.parse_args()
    global COINS
    COINS = load_history(Path(args.calls), Path(args.grad), load_sol(args.sol_prices)) + load_forward(Path(args.forward))
    counts = {p: sum(c.period == p for c in COINS) for p in ("H1", "H2", "F")}
    rules = grid(args.grid)
    print(f"{len(COINS)} coins that got near the curve's end ({counts}); {len(rules)} rules", flush=True)
    with Pool(args.workers) as pool:
        rows = pool.map(evaluate, rules, chunksize=8)
    with open(args.out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    def score(row):
        a, b = row["H1_avg"], row["H2_avg"]
        return min(a, b) if a is not None and b is not None and row["H1_n"] >= 100 and row["H2_n"] >= 100 else -1e9

    ranked = sorted(rows, key=score, reverse=True)
    cur = next(x for x in rows if Rule(**{k: x[k] for k in Rule.__dataclass_fields__}) == Rule())
    print("\nThe current rules:")
    show = lambda x: (f"  H1 {fmt(x['H1_avg'])} ({x['H1_n']:4d})  H2 {fmt(x['H2_avg'])} ({x['H2_n']:4d})  "  # noqa: E731
                      f"F {fmt(x['F_avg'])} ({x['F_n']:3d})  history with switch {fmt(x['hist_switch_avg'])} "
                      f"({x['hist_switch_n']})")
    print(show(cur))
    print("\nTop 15 by the worse of H1 and H2 (F is out of sample):")
    for x in ranked[:15]:
        desc = ", ".join(f"{k}={x[k]}" for k in Rule.__dataclass_fields__ if x[k] != getattr(Rule(), k))
        print(f"{desc or 'current rules'}\n{show(x)}")
    print(f"\nRules positive in H1, H2 and F (F with 20+ trades): "
          f"{sum(1 for x in rows if all(x[p + '_avg'] is not None and x[p + '_avg'] > 0 for p in ('H1', 'H2', 'F')) and x['F_n'] >= 20)}"
          f" of {len(rows)}")
    print("\nEach variable, averaged over the main grid (H1 / H2 / F):")
    main_rows = [x for x in rows if x["breakeven"] is None and x["trail"] is None and x["tp"] is None
                 and x["min_age"] is None]
    for var in ("frac", "near_high", "stop", "curve_ts", "exit_after"):
        vals = sorted({x[var] for x in main_rows}, key=lambda v: (v is None, v))
        cells = []
        for v in vals:
            sel = [x for x in main_rows if x[var] == v]
            m = [statistics.mean(y for y in (x[p + "_avg"] for x in sel) if y is not None) for p in ("H1", "H2", "F")]
            cells.append(f"{v}: {m[0]:+.1f} / {m[1]:+.1f} / {m[2]:+.1f}")
        print(f"  {var:10} " + " | ".join(cells))
    extras = [x for x in rows if x not in main_rows]
    if args.grid != "1":
        return
    print("\nExit extras and coin age (entry 60%, near the high, 30-min curve time stop, sell 180 s after):")
    for x in extras:
        desc = ", ".join(f"{k}={x[k]}" for k in ("stop", "breakeven", "trail", "tp", "min_age") if x[k] is not None)
        print(f"  {desc:38}{show(x)}")


if __name__ == "__main__":
    main()
