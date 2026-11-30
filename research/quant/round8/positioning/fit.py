"""Tuning years only: the panel is cut at 2023-11-30 before anything is computed (PLAN sections 4-5).

Writes fit_results.json (every variant, both rules, holding) and frozen.json (one pick per family).
"""
import json
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
import engine as E
from common import COINS, HERE


def main():
    panels = {c: E.load_panel(c, cut=E.FIT_END) for c in COINS}
    start = pd.Timestamp("2019-12-01")
    res, frozen = {}, {}
    for fam in ("FUND", "OI", "BASIS"):
        res[fam] = {}
        for v in E.GRID[fam]:
            row = {}
            gains = []
            for c in COINS:
                ev = E.evaluate(fam, v, panels[c], None, start, E.FIT_END)
                ev.pop("series")
                row[c] = ev
                gains.append(ev["LO"]["sharpe"] - ev["hold"]["sharpe"])
            row["avg_LO_sharpe_gain"] = sum(gains) / len(gains)
            res[fam][E.vname(v)] = row
            print(fam, E.vname(v), "avg LO Sharpe gain vs holding: %.3f" % row["avg_LO_sharpe_gain"], flush=True)
        best = max(E.GRID[fam], key=lambda v: res[fam][E.vname(v)]["avg_LO_sharpe_gain"])
        d = E.DEFAULT[fam]
        gain = {E.vname(v): res[fam][E.vname(v)]["avg_LO_sharpe_gain"] for v in E.GRID[fam]}
        frozen[fam] = d if gain[E.vname(d)] >= gain[E.vname(best)] - 0.05 else best
    frozen["ETF"] = E.DEFAULT["ETF"]  # no tuning years exist for the ETFs
    # the raw predictive link in the tuning years, for the frozen picks (decisions whose next week ends by the cut)
    deciles = {}
    for fam, c in E.PAIRS:
        if fam == "ETF":
            continue
        x, pct, crowded = E.signal(fam, frozen[fam], panels[c])
        deciles[f"{fam}_{c}"] = E.decile_table(panels[c], pct, crowded, pct.first_valid_index(),
                                               E.FIT_END - pd.Timedelta(days=7))
    res["deciles_fit"] = deciles
    res["frozen"] = frozen
    (HERE / "fit_results.json").write_text(json.dumps(res, indent=1) + "\n")
    (HERE / "frozen.json").write_text(json.dumps(frozen, indent=1) + "\n")
    print("frozen:", frozen)


if __name__ == "__main__":
    main()
