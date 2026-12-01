"""The fit period only (PLAN.md sections 4-5): every input is cut at 2023-12-01 00:00 UTC before anything is computed.

Writes fit_results.json (every candidate's fit numbers) and frozen.json (one choice per variant, and per coin in
variant 3). Run once, then commit before score.py exists.
"""
import json
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine as E  # noqa: E402
from common import FIT_START, HERE, SPLIT, load_all  # noqa: E402


def first_friday_after(t):
    t = t.ceil("D")
    while t.weekday() != 4:
        t += pd.Timedelta(days=1)
    return t


def main():
    d = load_all(cut=SPLIT)
    prem = E.premia(d, SPLIT)
    starts = {"BTC": FIT_START, "ETH": FIT_START}
    sol_first = prem["SOL"].first_valid_index()
    starts["SOL"] = max(FIT_START, first_friday_after(sol_first + pd.Timedelta(days=90)))
    markets = {"main": E.Market(d, prem, FIT_START, SPLIT)}
    markets["SOL"] = E.Market(d, prem, starts["SOL"], SPLIT)

    results, frozen = {}, {}
    for v, coins in (("V1", ["BTC"]), ("V2", ["BTC"]), ("V3", ["ETH", "SOL"]), ("V4", ["BTC"])):
        for coin in coins:
            m = markets["SOL" if coin == "SOL" else "main"]
            k = "h" if v in ("V1", "V4") else "d"
            hold, _ = E.summarize(m.hold(coin, k), [1.0] * len(m.r[(coin, "spot", k)]), 168 if k == "h" else 7,
                                  start_pos=1.0)
            rows = []
            for cand in E.grid(v):
                pos, r, f, cost, net, pw = m.run(coin, cand, v)
                s, _ = E.summarize(net, pos, pw, form=cand["form"], f=f)
                rows.append({"cand": cand, "name": E.name(cand), **s,
                             "beats_hold_sharpe": s["sharpe"] > hold["sharpe"]})
            pick = E.choose(rows)
            key = f"{v}_{coin}"
            results[key] = {"fit_start": str(m.start), "fit_end": str(m.end), "hold": hold, "candidates": rows}
            frozen[key] = {"variant": v, "coin": coin, "cand": pick["cand"], "name": pick["name"],
                           "fit_sharpe": pick["sharpe"], "fit_cagr": pick["cagr"], "fit_end_2000": pick["end_2000"],
                           "fit_switches_per_year": pick["switches_per_year"],
                           "hold_fit_sharpe": hold["sharpe"], "hold_fit_cagr": hold["cagr"],
                           "hold_fit_end_2000": hold["end_2000"], "fit_start": str(m.start)}
            print(key, pick["name"], f"fit Sharpe {pick['sharpe']:.2f} vs hold {hold['sharpe']:.2f}", flush=True)
    meta = {"split": str(SPLIT), "sol_first_premium_hour": str(sol_first), "fit_starts": {k: str(v) for k, v in
                                                                                         starts.items()}}
    with open(os.path.join(HERE, "fit_results.json"), "w") as f:
        json.dump({"meta": meta, "results": results}, f, indent=1, default=float)
    with open(os.path.join(HERE, "frozen.json"), "w") as f:
        json.dump({"meta": meta, "frozen": frozen}, f, indent=1, default=float)


if __name__ == "__main__":
    main()
