"""Does our bot need to be faster? Today's rule replayed with faster and slower buys (Oct 3, Ideas #220).

Speed enters today's rule in two places: how long a buy takes to land after the look at +15 s decides it (the
research assumes 7 s: up to 5 s for the scan plus the transaction), and how late the look itself comes when
the scanner sees the touch late (it polls every 5 s, plus pump.fun's lag). This replays the rule with the buy
landing 1 / 3 / 7 / 12 s after the look, and with the look at +18 / +20 / +25 s, on every coin that touched 85%
(never-graduated coins at their real share, small-buy climbs skipped), per period, against today's +15 s / 7 s.
Entering at first sight instead is research/jackpot_capture_study.py (#219).

  python research/speed_study.py --forward data/fwd --climbs data/climb_trades --calls data/call_candles \\
      --grad data/calls_all/grad --sol-prices sol_daily.json [--mayhem mayhem.json]
"""

from __future__ import annotations

import argparse
import json
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from coin_types_study import features  # noqa: E402
from entry_rules_study import fill_after, first_in_range, price_at  # noqa: E402
from first_sight_study import CAP  # noqa: E402
from jackpot_capture_study import PERIODS, small, summary  # noqa: E402
from realtime_entry_study import GP, candle_price, coins_touching_85, covers_touch, net  # noqa: E402

TS, WALLET, BUY, SOL, TOK = range(5)
TODAY = (15, 7)
GRID = [(15, r) for r in (1, 3, 7, 12)] + [(s, 7) for s in (18, 20, 25)]   # (look after first sight, fill delay)


def decide(times, prices, t85, g, check_s, react) -> float | None:
    """Fill of today's rule with the look `check_s` after first sight and the buy landing `react` s later."""
    t = first_in_range(times, prices, t85, g)
    if t is None:
        return None
    m = t + check_s
    while (g is None or m < g) and m <= t + 3600 and m <= times[-1]:
        p = price_at(times, prices, m)
        if p >= 0.85:
            return None if p > CAP else fill_after(times, prices, m, g, react)
        m += 60
    return None


def main() -> None:
    ap = argparse.ArgumentParser()
    for a in ("--forward", "--climbs", "--calls", "--grad", "--sol-prices", "--mayhem"):
        ap.add_argument(a)
    args = ap.parse_args()
    may = json.loads(Path(args.mayhem).read_text()) if args.mayhem else {}
    population, downloaded = defaultdict(int), defaultdict(int)
    coins = []
    for period, mint, cs, g, _ in coins_touching_85(args, may):
        key = (period, g is not None)
        population[key] += 1
        cf = Path(args.climbs) / f"{mint}.json"
        if not cf.exists():
            continue
        data = json.loads(cf.read_text())
        if g is None and not covers_touch(data, cs):
            continue
        downloaded[key] += 1
        tr = sorted((x for x in data["trades"] if x[TOK] > 0 and (g is None or x[TS] < g)), key=lambda x: x[TS])
        if not tr:
            continue
        times = [x[TS] for x in tr]
        prices = [x[SOL] / x[TOK] / GP for x in tr]
        i85 = next((i for i, p in enumerate(prices) if p >= 0.85), None)
        if not i85:
            continue
        t85 = times[i85]
        ratios = [p / cp for t, p in zip(times, prices) if (cp := candle_price(cs, t))]
        k = st.median(ratios) if ratios else 1.0
        exit_px = candle_price(cs, g + 300) if g is not None else candle_price(cs, t85 + 7200) or cs[-1][4]
        if exit_px is None:
            continue
        skip = small(features(tr, prices, i85, t85, 0))
        res = {}
        for s, r in GRID:
            f = None if skip else decide(times, prices, t85, g, s, r)
            res[(s, r)] = None if f is None else net(f, exit_px * k, g is not None)
        coins.append({"period": period, "grad": g is not None, "mult": exit_px * k if g is not None else 0.0,
                      "res": res})
    weight = {key: population[key] / max(1, downloaded[key]) for key in population}
    rng = np.random.default_rng(2)
    for p in PERIODS:
        sel = [c for c in coins if c["period"] == p]
        base = [c["res"][TODAY] for c in sel]
        print(f"== {p}")
        for x in GRID:
            label = f"look +{x[0]} s, buy lands {x[1]} s later" + (" (today)" if x == TODAY else "")
            print(f"   {label:38} " + summary(sel, weight, p, [c["res"][x] for c in sel], base, rng))


if __name__ == "__main__":
    main()
