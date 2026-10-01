"""How soon can a paper run show the BOOST rule is broken, and what graduation share does it need? (Oct 1, #212)

The average of a lottery-shaped trade (one trade swings about +-117%) needs thousands of trades to settle. This
resamples today's rule's historical trades (research/coin_types_study.py: look again at +15 s, small-buy climbs
skipped) to find numbers that settle sooner:

  1. the break-even graduation share: avg = g * (graduates' avg) + (1 - g) * (the others' avg), per period
  2. which statistic catches a broken run soonest (average, median, middle 80%, graduation share) under
     "fills 15 points worse", "no BOOST pop (graduates -20 points)" and "fewer graduations"
  3. the cuts the scorecard uses (memebot/strategy/boost.py FAILFAST_CUTS): with the graduation share set to
     every new coin's ~75% (the called coins of H1/H2 graduate 84-90%, every new coin in F 74%), the middle-80%
     average and the graduation share at each trade count that fewer than 1 in 10 healthy runs fall below

  python research/failfast_study.py --forward data/fwd --climbs data/climb_trades --calls data/call_candles \\
      --grad data/calls_all/grad --sol-prices sol_daily.json --mayhem mayhem.json
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from coin_types_study import PERIODS, collect  # noqa: E402

SIMS = 40000
LIVE_GRAD = 0.75


def middle(r: np.ndarray) -> np.ndarray:
    s = np.sort(r, axis=1)
    n = r.shape[1]
    k = max(1, n // 10)
    return s[:, k:n - k].mean(1)


def regrad(g: np.ndarray, w: np.ndarray, share: float) -> np.ndarray:
    return np.where(g, w * (share / w[g].sum()), w * ((1 - share) / w[~g].sum()))


def main() -> None:
    ap = argparse.ArgumentParser()
    for a in ("--forward", "--climbs", "--calls", "--grad", "--sol-prices", "--mayhem"):
        ap.add_argument(a)
    args = ap.parse_args()
    rows, weight, _ = collect(args)
    keep = [r for r in rows if not (r[3].get("climb_seen") and r[3].get("climb_avg_buy", 1e9) < 0.3)]
    rng = np.random.default_rng(7)
    data = {}
    for p in PERIODS + ("all",):
        sel = [r for r in keep if p == "all" or r[0] == p]
        w = np.array([weight[(r[0], r[1])] for r in sel])
        data[p] = (np.array([r[1] for r in sel]), np.array([r[2] for r in sel], float), w / w.sum())

    print("1. break-even graduation share (graduates' avg, the others' avg):")
    for p, (g, r, w) in data.items():
        mg, mn = (r[g] * w[g]).sum() / w[g].sum(), (r[~g] * w[~g]).sum() / w[~g].sum()
        print(f"  {p:4} {len(r):3} trades, graduated {w[g].sum():.0%}: graduates {mg:+.1f}%, others {mn:+.1f}% -> "
              f"break-even {-mn / (mg - mn):.0%}")

    g, r, w = data["all"]
    live = regrad(g, w, LIVE_GRAD)
    broken = {"fills 15 pts worse": (g, r - 15, live), "no BOOST pop": (g, np.where(g, r - 20, r), live),
              "graduation 60%": (g, r, regrad(g, w, 0.60))}
    print(f"\n2./3. with {LIVE_GRAD:.0%} graduating (healthy): cuts with a 5% false alarm each, and how often a broken "
          f"run is caught")
    for n in (50, 75, 100, 150, 200, 300, 500):
        idx = rng.choice(len(r), size=(SIMS, n), p=live)
        cut = {"average": np.quantile(r[idx].mean(1), .05), "median": np.quantile(np.median(r[idx], 1), .05),
               "middle 80%": np.quantile(middle(r[idx]), .05), "graduated": np.quantile(g[idx].mean(1), .05)}
        both = ((middle(r[idx]) < cut["middle 80%"]) | (g[idx].mean(1) < cut["graduated"])).mean()
        line = (f"  {n:4} trades: middle 80% < {cut['middle 80%']:+.1f}% or graduated < {cut['graduated']:.0%} "
                f"(false alarm {both:.0%}) catches ")
        cells = []
        for name, (gg, rr, ww) in broken.items():
            j = rng.choice(len(rr), size=(SIMS // 4, n), p=ww)
            hit = (middle(rr[j]) < cut["middle 80%"]) | (gg[j].mean(1) < cut["graduated"])
            avg_hit = rr[j].mean(1) < cut["average"]
            cells.append(f"{name} {hit.mean():.0%} (the average alone {avg_hit.mean():.0%})")
        print(line + ", ".join(cells))


if __name__ == "__main__":
    main()
