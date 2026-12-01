"""Fit period only (odd months Jan 2019 - Jan 2024): the lead-lag statistics by year, the rule grids and the frozen
choices (PLAN.md sections 3-4). Reads no scored month. Writes fit_results.json and frozen.json.

Usage: python -I fit.py
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
import engine as E  # noqa: E402
from common import HERE  # noqa: E402
from fetch import FIT_MONTHS  # noqa: E402
from lagsum import Acc, summarise  # noqa: E402

GRID1 = [(X, M, K) for X in (0.003, 0.005, 0.0075, 0.010, 0.015) for M in (1, 2, 3, 5, 10, 15, 30) for K in (3, 10)]
GRID5 = [(X, M, K) for X in (0.005, 0.0075, 0.010, 0.015, 0.020) for M in (5, 10, 15, 30, 60) for K in (3, 10)]
MIN_TRADES = 100


def grid_acc():
    return {"n": 0, "net": 0.0, "gross": 0.0, "wins": 0, "days": 0}


def add(acc, trades):
    for t in trades:
        acc["n"] += 1
        acc["net"] += t[1]
        acc["gross"] += t[2]
        acc["wins"] += t[1] > 0


def finish(acc, days):
    n = acc["n"]
    return {"trades": n, "trades_per_day": n / days, "net_mean_pct": 100 * acc["net"] / n if n else None,
            "gross_mean_pct": 100 * acc["gross"] / n if n else None, "win_share": acc["wins"] / n if n else None,
            "net_log_per_year": acc["net"] / days * 365}


def main():
    lag1, lag5, ev = Acc(1), Acc(5), {}
    g1 = {(k, side): grid_acc() for k in GRID1 for side in ("long_spot", "both_perpcost")}
    g5 = {(k, side): grid_acc() for k in GRID5 for side in ("long_spot", "both_perpcost")}
    days = 0
    months_by_sym = {}
    for month in FIT_MONTHS:
        m = E.load_month(month, "spot")
        days += m["n"] // 1440
        year = month[:4] if month < "2024" else "2024-01"
        for s in m["syms"]:
            months_by_sym[s] = months_by_sym.get(s, 0) + 1
        lag1.add(year, m["syms"], E.lag_stats_month(m["btc"], m["lc"], 1))
        lag5.add(year, m["syms"], E.lag_stats_month(m["btc"], m["lc"], 5))
        e = E.event_stats_month(m["btc"], m["lc"], m["tr"])
        ev.setdefault(year, np.zeros(e.shape[1:]))
        ev[year] += e.sum(axis=0)
        for (X, M, K) in GRID1:
            add(g1[((X, M, K), "long_spot")], E.run_rule(m, X, M, K, N=1, step=1, sides="long", kind="spot"))
            add(g1[((X, M, K), "both_perpcost")], E.run_rule(m, X, M, K, N=1, step=1, sides="both", kind="perp"))
        for (X, M, K) in GRID5:
            add(g5[((X, M, K), "long_spot")], E.run_rule(m, X, M, K, N=5, step=5, sides="long", kind="spot"))
            add(g5[((X, M, K), "both_perpcost")], E.run_rule(m, X, M, K, N=5, step=5, sides="both", kind="perp"))
        print(month, len(m["syms"]), "altcoins", flush=True)

    def table(g, grid):
        return [{"X_pct": 100 * X, "M": M, "K": K, "side": side, **finish(g[((X, M, K), side)], days)}
                for (X, M, K) in grid for side in ("long_spot", "both_perpcost")]

    def choose(rows):
        ok = [r for r in rows if r["side"] == "long_spot" and r["trades"] >= MIN_TRADES]
        ok.sort(key=lambda r: (-r["net_mean_pct"], -r["trades"]))
        return ok[0]

    t1 = table(g1, GRID1)
    t5 = table(g5, GRID5)
    c1, c5 = choose(t1), choose(t5)
    # T4: the 10 altcoins with the largest pooled fit-period lagged response L5 (at least 6 fit months)
    per_sym = lag1.per_symbol()
    elig = [(s, v["L5"]) for s, v in per_sym.items() if months_by_sym.get(s, 0) >= 6 and v["L5"] is not None]
    elig.sort(key=lambda x: -x[1])
    t4 = [s for s, _ in elig[:10]]
    ev_out = {y: {"all": (v[0, :, 0] / np.maximum(v[0, :, 1], 1) * 100).round(4).tolist(),
                  "laggards": (v[1, :, 0] / np.maximum(v[1, :, 1], 1) * 100).round(4).tolist(),
                  "n_all": v[0, 0, 1], "n_laggards": v[1, 0, 1]} for y, v in ev.items()}
    res = {"fit_months": FIT_MONTHS, "fit_days": days,
           "lag_1min_by_year": summarise(lag1), "lag_5min_by_year": summarise(lag5),
           "event_view_pct_by_year": {"horizons_min": [1, 2, 5, 10, 30], "threshold_pct": 0.5, **ev_out},
           "per_symbol_L5_fit": {s: per_sym[s] for s in sorted(per_sym)}, "fit_months_by_symbol": months_by_sym,
           "grid_1min": t1, "grid_5min": t5}
    (HERE / "fit_results.json").write_text(json.dumps(res, indent=1, default=float))
    frozen = {"T1": {"X": c1["X_pct"] / 100, "M": c1["M"], "K": c1["K"], "N": 1, "step": 1, "fit": c1},
              "T2": {"X": c5["X_pct"] / 100, "M": c5["M"], "K": c5["K"], "N": 5, "step": 5, "fit": c5},
              "T3": "T1's X, M, K on perpetuals, both sides, even scored months",
              "T4_altcoins": t4, "T4_L5": dict(elig[:10]),
              "T5": "T1 with entry at the close of minute t+1 and exit at the close of minute t+1+M"}
    (HERE / "frozen.json").write_text(json.dumps(frozen, indent=1, default=float))
    print(json.dumps(frozen, indent=1, default=float))


if __name__ == "__main__":
    main()
