"""The fit ("before") period only (PLAN.md section 6): every price series is cut at Apr 30, 2015 and only events
announced (additions) or traded by index funds (deletions) up to Dec 31, 2014 are used. Nothing is tuned: this checks
the pipeline and gives the "before" numbers. Writes train_results.json and train_trades.csv.

Usage: python -I train.py
"""
import json
import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as C  # noqa: E402


def main():
    P = C.Panel(cut=C.FIT_PRICE_CUT)
    ev = pd.read_csv(os.path.join(HERE, "events.csv"))
    pool = pd.read_csv(os.path.join(HERE, "pool.csv"))
    L = C.locate(P, ev)
    start = pd.Timestamp("1996-01-01")
    out = {"price_cut": str(C.FIT_PRICE_CUT.date()), "fit_end": str(C.FIT_END.date()),
           "status_counts": {f"{t}|{s}": int(n) for (t, s), n in L.groupby(["type", "status"]).size().items()},
           "rules": {}}
    trades = []
    for rule in C.ALL_RULES:
        res, ok = C.evaluate(P, L, pool, rule, start, C.FIT_END)
        res["verdict_applies"] = rule in C.RULES
        out["rules"][rule] = res
        if len(ok):
            trades.append(ok.assign(period="fit"))
        print(rule, {k: (round(v, 4) if isinstance(v, float) else v) for k, v in res.items()
                     if k in ("n", "mean_net", "median_net", "edge_spy", "edge_null", "P_spy_b3", "P_null_b3")},
              flush=True)
    with open(os.path.join(HERE, "train_results.json"), "w") as f:
        json.dump(out, f, indent=1, default=str)
    pd.concat(trades).round(6).to_csv(os.path.join(HERE, "train_trades.csv"), index=False)


if __name__ == "__main__":
    main()
