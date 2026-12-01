"""The lag structure by year over every downloaded month (fit and scored), run after the scored tests (PLAN.md
section 3): 1-minute and 5-minute measures on spot, the event view, and the same 1-minute measures on the perpetuals
(even scored months). Writes describe.json.

Usage: python -I describe.py
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
import engine as E  # noqa: E402
from common import HERE  # noqa: E402
from fetch import FIT_MONTHS, PERP_MONTHS, SCORED_MONTHS  # noqa: E402
from lagsum import Acc, summarise  # noqa: E402


def ev_table(ev):
    return {y: {"all": (v[0, :, 0] / np.maximum(v[0, :, 1], 1) * 100).round(4).tolist(),
                "laggards": (v[1, :, 0] / np.maximum(v[1, :, 1], 1) * 100).round(4).tolist(),
                "n_all": float(v[0, 0, 1]), "n_laggards": float(v[1, 0, 1])} for y, v in sorted(ev.items())}


def main():
    lag1, lag5, ev, ev_big = Acc(1), Acc(5), {}, {}
    months_by_year = {}
    for mo in FIT_MONTHS + SCORED_MONTHS:
        m = E.load_month(mo, "spot")
        y = mo[:4]
        months_by_year[y] = months_by_year.get(y, 0) + 1
        lag1.add(y, m["syms"], E.lag_stats_month(m["btc"], m["lc"], 1))
        lag5.add(y, m["syms"], E.lag_stats_month(m["btc"], m["lc"], 5))
        for store, thr in ((ev, 0.005), (ev_big, 0.01)):
            e = E.event_stats_month(m["btc"], m["lc"], m["tr"], thr=thr)
            store.setdefault(y, np.zeros(e.shape[1:]))
            store[y] += e.sum(axis=0)
        print(mo, flush=True)
    perp1 = Acc(1)
    for mo in PERP_MONTHS:
        m = E.load_month(mo, "perp")
        perp1.add(mo[:4], m["syms"], E.lag_stats_month(m["btc"], m["lc"], 1))
    out = {"months_by_year": months_by_year,
           "lag_1min_by_year": summarise(lag1), "lag_5min_by_year": summarise(lag5),
           "event_view_pct_by_year": {"horizons_min": [1, 2, 5, 10, 30], "threshold_pct": 0.5, **ev_table(ev)},
           "event_view_1pct_by_year": {"horizons_min": [1, 2, 5, 10, 30], "threshold_pct": 1.0, **ev_table(ev_big)},
           "perp_lag_1min_by_year": summarise(perp1)}
    (HERE / "describe.json").write_text(json.dumps(out, indent=1, default=float))
    print("done")


if __name__ == "__main__":
    main()
