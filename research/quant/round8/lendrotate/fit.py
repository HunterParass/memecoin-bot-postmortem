"""Fit period only (weeks ending by Sun Dec 1, 2024): choose V3's gap X, fix V5's three lenders, and show the
other variants in-sample. Writes frozen.json and fit_results.json. Touches no week after Dec 1, 2024.

Usage: nice -n 10 .venv/bin/python -I research/quant/round8/lendrotate/fit.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (  # noqa: E402
    FIT_END,
    GROUPS,
    LABEL,
    SCORE_START,
    bench_jito,
    bench_tbill,
    load_jito,
    load_market,
    load_tbills,
    mondays,
    save_json,
    simulate,
    stay_start,
    top3_split,
    yearly,
)

GRID = [0.25, 0.5, 1.0, 2.0]
DEFAULT_X = 1.0
CAP_USD, CAP_SOL = 2000.0, 10.0


def summary(run, cap: float) -> dict:
    yrs = run.days / 365
    return {"yield_pct_yr": round(yearly(run, cap), 3), "end_value": round(run.value_end, 2),
            "switches_per_yr": round(len(run.switches) / yrs, 1), "costs_total": round(run.costs, 4),
            "weeks": len(run.weekly_log),
            "weeks_in": {LABEL.get(k, k): int(v) for k, v in zip(*np.unique(run.held, return_counts=True))}}


def main() -> None:
    tb, jr = load_tbills(), load_jito()
    res: dict = {}
    # V3's fit (Ethereum USDC)
    eth = load_market("usdc_eth")
    start = stay_start(eth, FIT_END)
    weeks = mondays(start, FIT_END)
    assert weeks[-1] + np.timedelta64(6, "D") <= FIT_END
    grid = {}
    for x in [0.0] + GRID:
        grid[x] = summary(simulate(eth, weeks, CAP_USD, "rotate", x=x), CAP_USD)
    best = max(GRID, key=lambda x: grid[x]["yield_pct_yr"])
    chosen = DEFAULT_X if grid[best]["yield_pct_yr"] - grid[DEFAULT_X]["yield_pct_yr"] <= 0.05 else best
    res["usdc_eth"] = {"fit_start": str(start.date()), "weeks": len(weeks),
                       "grid_X": {str(k): v for k, v in grid.items()},
                       "stay_aave": summary(simulate(eth, weeks, CAP_USD, "stay"), CAP_USD),
                       "tbills": summary(bench_tbill(tb, weeks, CAP_USD), CAP_USD)}
    split = top3_split(eth, SCORE_START)
    # the other groups, in-sample context only
    for g, cap in (("usdc_sol", CAP_USD), ("sol_sol", CAP_SOL)):
        m = load_market(g)
        st = stay_start(m, FIT_END)
        w = mondays(st, FIT_END)
        res[g] = {"fit_start": str(st.date()), "weeks": len(w),
                  "rotate": summary(simulate(m, w, cap, "rotate"), cap),
                  "stay": summary(simulate(m, w, cap, "stay"), cap)}
        res[g]["jitosol" if g == "sol_sol" else "tbills"] = summary(
            bench_jito(jr, w, cap) if g == "sol_sol" else bench_tbill(tb, w, cap), cap)
    frozen = {"V3_X_points": chosen, "V3_best_on_grid": best, "V3_default": DEFAULT_X,
              "V5_split": split, "V5_split_labels": [LABEL[p] for p in split],
              "floors": {g: GROUPS[g]["floor"] for g in GROUPS}, "fit_end": str(FIT_END.date()),
              "score": "2024-12-02 .. 2026-11-29 (104 weeks)"}
    save_json("frozen.json", frozen)
    save_json("fit_results.json", res)
    print("frozen:", frozen)
    for g, v in res.items():
        print(g, {k: v[k] for k in v if k not in ("grid_X",)})
    for x, v in res["usdc_eth"]["grid_X"].items():
        print("  X", x, v)


if __name__ == "__main__":
    main()
