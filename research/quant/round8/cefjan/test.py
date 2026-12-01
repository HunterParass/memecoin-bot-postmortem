"""The one-time score of the test year-ends (Dec 2016 - Jan 2017 ... Dec 2025 - Jan 2026, PLAN.md sections 6-7).

Usage: python -I -B test.py <scratch-root>
Refuses to run if results.json already exists (scored once). Writes results.json and picks.csv here.
"""
import csv
import json
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine as E  # noqa: E402


def main(root):
    if os.path.exists(os.path.join(E.OUT, "results.json")):
        sys.exit("results.json exists: the test is scored once")
    if not os.path.exists(os.path.join(E.OUT, "frozen.json")):
        sys.exit("run fit.py (and commit) first")
    dd = E.Data(root)
    res = {"period": "year-ends Dec 2016 - Jan 2017 ... Dec 2025 - Jan 2026", "rules": {}}
    rows = []
    for name in E.VARIANTS:
        wins, s = E.run_rule(dd, name, E.TEST_YEARS)
        res["rules"][name] = {"summary": s, "years": [E.public(w) for w in wins], "span": E.span(dd, wins)}
        print(name, json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in s.items()}), flush=True)
        for w in wins:
            for pk in w["picks"]:
                rows.append({"rule": name, "year_end": w["year"], "entry": w["entry"], "exit": w["exit"], **pk})
    res["placebo"] = {}
    for name in ("V1_widening_all", "V2_widest_all"):
        pl = E.placebo(dd, name, "2016-12", "2026-11")
        res["placebo"][name] = E.placebo_table(pl)
        print("placebo", name, {m: round(v["excess_basket"], 4) for m, v in res["placebo"][name].items()}, flush=True)
    res["run_at"] = E.now()
    E.dump(res, "results.json")
    with open(os.path.join(E.OUT, "picks.csv"), "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0]))
        wr.writeheader()
        for r in rows:
            wr.writerow({k: (round(v, 6) if isinstance(v, float) else v) for k, v in r.items()})


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
