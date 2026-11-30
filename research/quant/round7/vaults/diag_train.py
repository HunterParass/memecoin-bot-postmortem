"""Training-period diagnosis of the return formula (amendment 2): the most extreme intervals for vaults with >= $1M,
raw numbers side by side. Histories are cut at Dec 1, 2025: no test data is read. Prints no vault name or address.

Usage: python -I diag_train.py --raw <scratch>/r7vaults/raw
"""
import argparse
import datetime as dt
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import TEST_START, interval_returns, load_details, load_list, ms, window  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    a = ap.parse_args()
    cut = ms(TEST_START)
    rows, neg_idx, n_big = [], 0, 0
    for m in load_list(a.raw):
        if m["rel"] != "normal":
            continue
        ts, av, pn = window(load_details(a.raw, m["addr"]), "allTime")
        k = ts <= cut
        ts, av, pn = ts[k], av[k], pn[k]
        r = interval_returns(av, pn)
        idx = np.cumprod(1 + r) if len(r) else r
        neg_idx += bool(len(idx) and (idx < 0).any())
        for i in range(1, len(av)):
            if av[i - 1] >= 1e6:
                n_big += 1
                rows.append((r[i - 1], av[i - 1], av[i], pn[i] - pn[i - 1], ts[i] - ts[i - 1]))
    rows.sort()
    print("vaults whose index went negative:", neg_idx, "| intervals starting >= $1M:", n_big)
    rr = np.array([x[0] for x in rows])
    for q in (0.01, 0.05, 0.25, 0.5, 0.75, 0.95, 0.99):
        print(f"  quantile {q}: {100 * np.quantile(rr, q):+.2f}%")
    print("most negative (r, AV before, AV after, pnl in interval, days):")
    for x in rows[:12]:
        print(f"  {100 * x[0]:+8.1f}%  {x[1]:14,.0f} {x[2]:14,.0f} {x[3]:14,.0f} {x[4] / 864e5:5.1f}")
    print("most positive:")
    for x in rows[-8:]:
        print(f"  {100 * x[0]:+8.1f}%  {x[1]:14,.0f} {x[2]:14,.0f} {x[3]:14,.0f} {x[4] / 864e5:5.1f}")
    print("training cut", dt.datetime.fromtimestamp(cut / 1000, dt.timezone.utc).date())


if __name__ == "__main__":
    main()
