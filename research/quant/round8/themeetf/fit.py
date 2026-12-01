"""Fit launches only (2008-2019): every number on them, and the one frozen choice X (PLAN.md section 4).

Usage: R8THEME_RAW=<scratch> nice -n 10 python -I fit.py   -> fit_results.json, frozen.json
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
from common import HERE, dump_json  # noqa: E402
from core import FIT_END, START_LAUNCH, get_panel  # noqa: E402
from study import evaluate  # noqa: E402


def main():
    P = get_panel()
    res = evaluate(P, START_LAUNCH, FIT_END, 200802, x_runup=None)
    dump_json({"X": res["X_fitted"], "rule": "67th percentile of known theme run-ups, fit specialized launches",
               "runup_known": res["runup_known"], "runup_unknown": res["runup_unknown"]},
              os.path.join(HERE, "frozen.json"))
    res["T4"].pop("series", None)
    res["T4"].pop("month_list", None)
    dump_json(res, os.path.join(HERE, "fit_results.json"))
    print("X =", res["X_fitted"], "| launches", res["launches"])
    for t in ("T1", "T2", "T3", "T4"):
        print(t, {k: v for k, v in res[t].items() if not isinstance(v, (list, dict))})


if __name__ == "__main__":
    main()
