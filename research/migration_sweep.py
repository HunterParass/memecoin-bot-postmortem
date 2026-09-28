"""Mass test of buying pump.fun coins after they graduate, with realistic stop fills.

2,408 graduations with 16 hours of 1-minute candles each (from research/calls_study.py's grad folder),
split by date into three periods. Entry types: at a fixed time after graduation, on a dip from the
post-graduation high, or on a pump. Exits: stop-loss (fills halfway between the stop and the candle's
low, as in memebot.strategy.boost), take-profit (fills at the target), trailing stop, time limit. Both
sides pay the bot's PumpSwap costs at 0.07 SOL. A rule is only interesting if it holds in all three
periods; with hundreds of rules, a few always look good by luck.

  python research/migration_sweep.py --grad data/calls_all/grad --out migration_sweep.csv
"""

from __future__ import annotations

import argparse
import csv
import itertools
import json
import statistics
import sys
from dataclasses import dataclass
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from memebot.config import Config  # noqa: E402
from memebot.risk.costs import CostModel  # noqa: E402
from memebot.strategy.boost import STOP_FILL, SideCosts  # noqa: E402

T, O, H, L, C = range(5)
COSTS = SideCosts.from_model(CostModel(Config().execution), 0.07)
POOLS: list[tuple[str, float, list]] = []   # (period, graduated at, candles)


def load(grad_dir: Path) -> list[tuple[str, float, list]]:
    rows = []
    for f in grad_dir.glob("*.json"):
        d = json.loads(f.read_text())
        cs = [tuple(x[:5]) for x in d.get("candles") or []]
        if len(cs) < 30 or not d.get("created_at") or cs[0][T] - d["created_at"] > 120:
            continue
        rows.append((d["created_at"], cs))
    rows.sort()
    n = len(rows)
    return [("P1" if k < n / 3 else "P2" if k < 2 * n / 3 else "P3", g, cs) for k, (g, cs) in enumerate(rows)]


@dataclass(frozen=True)
class Rule:
    entry: str = "time"          # time | dip | pump
    minutes: float = 10.0        # time: minutes after graduation; dip/pump: earliest minute
    size: float = 0.0            # dip: % below the high since graduation; pump: % up over 5 minutes
    stop: float | None = 25.0
    tp: float | None = None      # sell all at +%
    trail: tuple | None = None   # (activate at +%, trail %)
    hold_min: float = 120.0


def entry_index(cs: list, g: float, r: Rule) -> int | None:
    start = g + r.minutes * 60
    last = g + 6 * 3600
    if r.entry == "time":
        return next((k for k, x in enumerate(cs[:-1]) if x[T] >= start), None)
    high = 0.0
    for k, x in enumerate(cs[:-1]):
        high = max(high, x[H])
        if x[T] < start:
            continue
        if x[T] > last:
            return None
        if r.entry == "dip" and x[C] <= high * (1 - r.size / 100):
            return k + 1
        if r.entry == "pump" and k >= 5 and x[C] >= cs[k - 5][O] * (1 + r.size / 100):
            return k + 1
    return None


def simulate(cs: list, g: float, r: Rule) -> float | None:
    k = entry_index(cs, g, r)
    if k is None or k >= len(cs):
        return None
    e, t0 = cs[k][O], cs[k][T]
    if e <= 0:
        return None
    stop = e * (1 - r.stop / 100) if r.stop is not None else None
    peak, trail_on, px = e, False, None
    for x in cs[k:]:
        t, o, h, lo, c = x
        if t >= t0 + r.hold_min * 60:
            px = o
            break
        level = max([v for v in (stop, peak * (1 - r.trail[1] / 100) if trail_on else None) if v is not None],
                    default=None)
        if level is not None and lo <= level:
            px = min(o, level - STOP_FILL * (level - lo))
            break
        if r.tp is not None and h >= e * (1 + r.tp / 100):
            px = max(o, e * (1 + r.tp / 100))
            break
        peak = max(peak, h)
        if r.trail is not None and peak >= e * (1 + r.trail[0] / 100):
            trail_on = True
    if px is None:
        px = cs[-1][C]
    side = COSTS.sell_amm_pct / 100
    return (px / e * (1 - side) * (1 - side) - COSTS.fixed_pct / 100 - 1) * 100


def evaluate(r: Rule) -> dict:
    per: dict[str, list[float]] = {"P1": [], "P2": [], "P3": []}
    for period, g, cs in POOLS:
        x = simulate(cs, g, r)
        if x is not None:
            per[period].append(x)
    out = dict(r.__dict__)
    for p, xs in per.items():
        out[f"{p}_n"] = len(xs)
        out[f"{p}_avg"] = statistics.mean(xs) if xs else None
        out[f"{p}_se"] = statistics.stdev(xs) / len(xs) ** 0.5 if len(xs) > 1 else None
    return out


def grid() -> list[Rule]:
    entries = ([("time", m, 0.0) for m in (0.0, 2.0, 5.0, 10.0, 30.0, 60.0, 180.0)]
               + [("dip", m, s) for m in (5.0, 30.0) for s in (40.0, 60.0, 80.0)]
               + [("pump", m, s) for m in (5.0, 30.0) for s in (20.0, 50.0)])
    exits = [(stop, tp, None, hold) for stop, tp, hold in itertools.product(
        (15.0, 25.0, 40.0, None), (20.0, 50.0, 100.0, None), (30.0, 120.0, 360.0))]
    exits += [(stop, None, trail, 360.0) for stop in (25.0, None) for trail in ((20.0, 15.0), (50.0, 25.0), (100.0, 40.0))]
    return [Rule(e, m, s, stop, tp, trail, hold) for (e, m, s), (stop, tp, trail, hold) in itertools.product(entries, exits)]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--grad", required=True)
    ap.add_argument("--out", default="migration_sweep.csv")
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    global POOLS
    POOLS = load(Path(args.grad))
    rules = grid()
    print(f"{len(POOLS)} graduations, {len(rules)} rules", flush=True)
    with Pool(args.workers) as pool:
        rows = pool.map(evaluate, rules, chunksize=4)
    with open(args.out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    ok = [x for x in rows if all(x[p + "_n"] >= 50 for p in ("P1", "P2", "P3"))]
    ok.sort(key=lambda x: min(x["P1_avg"], x["P2_avg"], x["P3_avg"]), reverse=True)
    print(f"\nRules positive in all three periods: {sum(min(x['P1_avg'], x['P2_avg'], x['P3_avg']) > 0 for x in ok)}"
          f" of {len(ok)} with 50+ trades in each")
    print("Top 15 by the worst period:")
    for x in ok[:15]:
        desc = ", ".join(f"{k}={x[k]}" for k in Rule.__dataclass_fields__)
        print(f"  {desc}\n    " + "  ".join(f"{p} {x[p + '_avg']:+6.1f}±{x[p + '_se']:.1f} ({x[p + '_n']})"
                                          for p in ("P1", "P2", "P3")))
    print("\nEach variable, averaged over the grid (P1 / P2 / P3):")
    for var in ("entry", "minutes", "stop", "tp", "trail", "hold_min"):
        cells = []
        for v in sorted({x[var] for x in ok}, key=lambda v: (v is None, str(v))):
            sel = [x for x in ok if x[var] == v]
            m = [statistics.mean(x[p + "_avg"] for x in sel) for p in ("P1", "P2", "P3")]
            cells.append(f"{v}: {m[0]:+.1f}/{m[1]:+.1f}/{m[2]:+.1f}")
        print(f"  {var:9} " + " | ".join(cells))


if __name__ == "__main__":
    main()
