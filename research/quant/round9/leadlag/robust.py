"""Post-hoc, descriptive only (written after the scored run; no P values, changes no test): how much of each rule's
result comes from a few crash days. For a few grid points (1-minute signal, K = 3, M = 10) in the fit and scored
months: trades, mean and median gross a trade, the share of the gross from the best day and best 3 days, and the net
result without the best day. Writes robust.json.

Usage: python -I robust.py
"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
import engine as E  # noqa: E402
from common import HERE  # noqa: E402
from fetch import FIT_MONTHS, SCORED_MONTHS  # noqa: E402

POINTS = [(0.005, 10, 3), (0.0075, 10, 3), (0.010, 10, 3), (0.015, 10, 3)]


def stats(trades):
    """trades: [(day, gross simple, net log)]."""
    if not trades:
        return {"trades": 0}
    g = np.array([t[1] for t in trades])
    by_day = {}
    for d, gr, nl in trades:
        by_day.setdefault(d, [0.0, 0.0])
        by_day[d][0] += gr
        by_day[d][1] += nl
    days = sorted(by_day.items(), key=lambda x: -x[1][0])
    tot_g = g.sum()
    tot_net = sum(v[1] for _, v in days)
    return {"trades": len(g), "gross_mean_pct": 100 * float(g.mean()), "gross_median_pct": 100 * float(np.median(g)),
            "share_of_gross_from_best_day": float(days[0][1][0] / tot_g) if tot_g > 0 else None,
            "share_of_gross_from_best_3_days": float(sum(v[0] for _, v in days[:3]) / tot_g) if tot_g > 0 else None,
            "best_days": [(d, round(100 * v[0], 2)) for d, v in days[:3]],
            "total_net_log": float(tot_net), "total_net_log_without_best_day": float(tot_net - days[0][1][1]),
            "net_mean_pct_without_best_day": 100 * float(np.mean([np.expm1(t[2]) for t in trades
                                                                  if t[0] != days[0][0]])) if len(days) > 1 else None}


def main():
    out = {}
    for period, months in (("fit", FIT_MONTHS), ("scored", SCORED_MONTHS)):
        acc = {p: [] for p in POINTS}
        by_year = {p: {} for p in POINTS}
        for mo in months:
            m = E.load_month(mo, "spot")
            for (X, M, K) in POINTS:
                for t in E.run_rule(m, X, M, K, N=1, step=1, sides="long", kind="spot", scen="base"):
                    day = str((pd.Timestamp(mo + "-01") + pd.Timedelta(minutes=t[0])).date())
                    acc[(X, M, K)].append((day, t[2], t[1]))
                    by_year[(X, M, K)].setdefault(mo[:4], []).append(t[2])
        out[period] = {f"X={100 * X:.2f}% M={M} K={K}": dict(stats(acc[(X, M, K)]), gross_mean_pct_by_year={
            y: (len(v), round(100 * float(np.mean(v)), 3), round(100 * float(np.median(v)), 3))
            for y, v in sorted(by_year[(X, M, K)].items())}) for (X, M, K) in POINTS}
        print(period, "done", flush=True)
    (HERE / "robust.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
