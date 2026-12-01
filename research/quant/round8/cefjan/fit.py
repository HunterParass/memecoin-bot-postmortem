"""In-sample year-ends (January 2003 - January 2016, PLAN.md section 6): all five rules and the placebo months.

Usage: python -I -B fit.py <scratch-root>
Nothing is chosen here (every date and count is fixed in PLAN.md); the results are written to fit_results.json and
committed, with frozen.json, before any test year-end return is computed.
"""
import json
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine as E  # noqa: E402


def main(root):
    dd = E.Data(root)
    res = {"period": "year-ends Dec 2002 - Jan 2003 ... Dec 2015 - Jan 2016", "rules": {}}
    for name in E.VARIANTS:
        wins, s = E.run_rule(dd, name, E.FIT_YEARS)
        res["rules"][name] = {"summary": s, "years": [E.public(w) for w in wins], "span": E.span(dd, wins)}
        print(name, json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in s.items()}), flush=True)
    res["placebo"] = {}
    for name in ("V1_widening_all", "V2_widest_all"):
        pl = E.placebo(dd, name, "2002-12", "2016-11")
        res["placebo"][name] = E.placebo_table(pl)
        print("placebo", name, {m: round(v["excess_basket"], 4) for m, v in res["placebo"][name].items()}, flush=True)
    res["run_at"] = E.now()
    E.dump(res, "fit_results.json")
    fz = {"note": "Nothing is fitted: dates, signals, counts, costs and the bar are fixed in PLAN.md. The in-sample "
                  "year-ends (Jan 2003 - Jan 2016) were scored and committed before any test year-end return.",
          "variants": {k: {kk: vv for kk, vv in v.items()} for k, v in E.VARIANTS.items()},
          "fit_years": E.FIT_YEARS, "test_years": E.TEST_YEARS, "top_n": E.TOPN, "alpha": E.ALPHA,
          "seed": E.SEED, "fit_run_at": res["run_at"]}
    E.dump(fz, "frozen.json")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
