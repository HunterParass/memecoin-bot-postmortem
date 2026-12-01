"""Score the 5 frozen rules once on the scored years (Dec 2016 - Nov 2026: SPY, IEF, TLT, T-bills), PLAN.md section 7.
Reads frozen.json; writes results.json. `--debug-fit` runs the same code on the fit years (already read) to check it
reproduces fit.py, and writes results_debug_fit.json instead. Usage: nice -n 10 python -I score.py [--debug-fit]"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
import common as C  # noqa: E402

BAR = 0.05 / 5
SUBS = {"in the paper's sample (Dec 2016 - Mar 2023)": ("2016-12-01", "2023-03-31"),
        "after the paper's sample (Apr 2023 - Nov 2026)": ("2023-04-01", "2026-11-30"),
        "after its first public version (Mar 2025 - Nov 2026)": ("2025-03-01", "2026-11-30")}


def main():
    debug = "--debug-fit" in sys.argv
    frozen = json.load(open(os.path.join(C.HERE, "frozen.json")))
    specs = frozen["specs"]
    frame = C.cut(C.proxies(), C.FIT) if debug else C.cut(C.scored_frame(), C.SCORE)
    out = {"period": [str(frame.index[0].date()), str(frame.index[-1].date())], "days": len(frame),
           "months": int(len(C.month_ends(frame))), "bar": BAR, "rules": {}}
    for k, spec in specs.items():
        r = C.evaluate(frame, spec)
        r["pass"] = bool(r["p_boot"] < BAR and r.get("p_rand_days", 1.0) < BAR and r["diff_end_2000"] > 0)
        sens = {}
        sens["stress_5bp"] = C.evaluate(frame, spec, cost=C.COST_STRESS, nulls=False)
        if spec["kind"] in ("tbills", "reverse"):
            sens["cash_at_0"] = C.evaluate(frame, spec, cash_zero=True, nulls=False)
        sens["signal_one_day_earlier"] = C.evaluate(frame, spec, lag=1, nulls=False)
        for b in (3, 24):
            sens[f"block_{b}"] = {"p_boot": C.evaluate(frame, spec, block=b, nulls=False)["p_boot"]}
        if spec["kind"] == "bonds" and "tlt" in frame:
            sens["tlt_instead_of_ief"] = C.evaluate(frame, spec, bond="tlt", nulls=False)
        for s in sens.values():
            s.pop("event_dates", None)
            s.pop("unconditional", None)
        r["sensitivities"] = sens
        if not debug:
            subs = {}
            for name, per in SUBS.items():
                sub = C.evaluate(C.cut(frame, per), spec, nulls=False)
                sub.pop("unconditional")
                subs[name] = sub
            r["subperiods"] = subs
        out["rules"][k] = r
        print(k, spec["name"], {x: r.get(x) for x in ("events", "diff_end_2000", "p_boot", "p_rand_days",
                                                       "p_rand_months", "pass")}, flush=True)
    tables = {}
    for w, t in frozen["table_cuts"].items():
        q = w.endswith("_quarter")
        tables[w] = C.window_table(frame, w.replace("_quarter", ""), t, quarter=q)
    out["tables"] = tables
    name = "results_debug_fit.json" if debug else "results.json"
    with open(os.path.join(C.HERE, name), "w") as fh:
        json.dump(out, fh, indent=1)
    print("passed:", [k for k, r in out["rules"].items() if r["pass"]])


if __name__ == "__main__":
    main()
