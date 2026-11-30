"""The fit (tuning) period only: every series is cut at Nov 30, 2022 before anything is computed (PLAN section 5).
Writes fit_results.json and frozen.json. python -I fit.py"""
import json
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
import runs
from common import FIT_END, HERE
from load import binance, deribit, rates

FIT_START = pd.Timestamp("2020-02-01")  # BTC and ETH have 31 days of funding by then (the 30-day look-back)


def clean(s):
    return {k: v for k, v in s.items() if not k.startswith("_")}


def main():
    A, AD, R = binance(FIT_END), deribit(FIT_END), rates(FIT_END)
    assert A["days"][-1] <= FIT_END and R["days"][-1] <= FIT_END and AD["days"][-1] <= FIT_END
    out = {"fit_start": str(FIT_START.date()), "fit_end": str(FIT_END.date()), "V3": {}, "V4": {}, "fixed": {}}
    # PLAN section 4: liquidations flagged on last-price highs are decided by mark-price candles; fetch them first
    allruns = [runs.run(v, None, A, R, FIT_START, FIT_END) for v in ("V1", "V2")]
    allruns += [runs.run(v, p, A, R, FIT_START, FIT_END) for v, g in (("V3", runs.GRID3), ("V4", runs.GRID4))
                for p in g]
    need = runs.need_mark(allruns, A)
    if need:
        print("NEED MARK-PRICE FILES (PLAN section 4):", need)
        sys.exit(2)
    for v, A_ in (("V1", A), ("V2", A), ("V5", AD)):
        out["fixed"][v] = clean(runs.summarise(runs.run(v, None, A_, R, FIT_START, FIT_END)))
        print(v, round(out["fixed"][v]["sharpe_excess_weekly"], 3), out["fixed"][v]["liquidations"], flush=True)
    for v, grid in (("V3", runs.GRID3), ("V4", runs.GRID4)):
        for p in grid:
            s = clean(runs.summarise(runs.run(v, p, A, R, FIT_START, FIT_END)))
            out[v][str(p)] = s
            print(v, p, round(s["sharpe_excess_weekly"], 3), s["liquidations"], flush=True)
    frozen = {}
    for v, default in (("V3", runs.DEFAULT3), ("V4", runs.DEFAULT4)):
        best = max(out[v], key=lambda k: out[v][k]["sharpe_excess_weekly"])
        pick = str(default) if out[v][best]["sharpe_excess_weekly"] - out[v][str(default)]["sharpe_excess_weekly"] \
            <= 0.05 else best
        frozen[v] = {"params": list(eval(pick)), "best_in_fit": best, "default": str(default),  # noqa: S307
                     "sharpe_excess_pick": out[v][pick]["sharpe_excess_weekly"],
                     "sharpe_excess_best": out[v][best]["sharpe_excess_weekly"]}
    frozen["V1"] = frozen["V2"] = frozen["V5"] = {"params": None}
    frozen["note"] = ("Selected on Feb 1, 2020 - Nov 30, 2022 only; V3 params = [N, D], V4 params = [threshold a "
                      "year, D]. Scored once on Dec 1, 2022 - Nov 29, 2026.")
    (HERE / "fit_results.json").write_text(json.dumps(out, indent=1, default=float) + "\n")
    (HERE / "frozen.json").write_text(json.dumps(frozen, indent=1) + "\n")
    print(json.dumps(frozen, indent=1))


if __name__ == "__main__":
    main()
