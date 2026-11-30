"""Training months only: the intervals amendment 3 changes (floor or closure with a gain), for intervals starting
with >= $100k, old and new return side by side, to judge whether the change removes artefacts or real gains.
Usage: python -I diag_amend3.py --raw <scratch>/r7vaults/raw
"""
import argparse
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import TEST_START, load_details, load_list, ms, window  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    a = ap.parse_args()
    cut = ms(TEST_START)
    rows = []
    for m in load_list(a.raw):
        if m["rel"] != "normal":
            continue
        ts, av, pn = window(load_details(a.raw, m["addr"]), "allTime")
        k = ts <= cut
        ts, av, pn = ts[k], av[k], pn[k]
        for i in range(1, len(av)):
            a0, a1, dp = av[i - 1], av[i], pn[i] - pn[i - 1]
            if a0 < 100_000 or dp <= 0:
                continue
            f = (a1 - a0) - dp
            if a1 < 0.01 * a0:
                old, new, kind = dp / a0, dp / max(a0, abs(f)), "closure"
            elif a0 + 0.5 * f < 0.25 * max(a0, a1):
                old, new, kind = dp / (0.25 * max(a0, a1)), dp / max(a0, a1, abs(f)), "floor"
            else:
                continue
            rows.append((old, new, kind, a0, a1, dp, f, (ts[i] - ts[i - 1]) / 864e5))
    rows.sort(reverse=True)
    old = np.array([x[0] for x in rows])
    new = np.array([x[1] for x in rows])
    print("changed intervals (start >= $100k, gain):", len(rows),
          "| closures", sum(x[2] == "closure" for x in rows), "floors", sum(x[2] == "floor" for x in rows))
    print(f"old median {100 * np.median(old):+.1f}% p90 {100 * np.quantile(old, 0.9):+.1f}% | new median "
          f"{100 * np.median(new):+.1f}% p90 {100 * np.quantile(new, 0.9):+.1f}%")
    print("largest (old r, new r, kind, AV before, AV after, pnl, net flow, days):")
    for x in rows[:15]:
        print(f"  {100 * x[0]:+9.1f}% {100 * x[1]:+7.1f}% {x[2]:8s} {x[3]:12,.0f} {x[4]:12,.0f} {x[5]:12,.0f}"
              f" {x[6]:13,.0f} {x[7]:5.1f}")
    print("smallest:")
    for x in rows[-6:]:
        print(f"  {100 * x[0]:+9.1f}% {100 * x[1]:+7.1f}% {x[2]:8s} {x[3]:12,.0f} {x[4]:12,.0f} {x[5]:12,.0f}"
              f" {x[6]:13,.0f} {x[7]:5.1f}")


if __name__ == "__main__":
    main()
