"""Descriptive extras for RESULTS.md (not part of the bar): how much one bet drove each test result, the nowcast's
test-period errors, event volumes, and how far prices moved between the day before and the release morning.

    python -I extra.py --rows <scratch>/work/rows_test.jsonl --jobs <scratch>/jobs/jobs.jsonl --out extra.json
"""
import argparse
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from score import bets_for, fnum, load_nowcast  # noqa: E402

RULES = {"V1": ("headline", "db", 0.05), "V2": ("core", "db", 0.05), "V3": ("headline", "mo", 0.05),
         "V4": ("headline", "db", 0.12)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", required=True)
    ap.add_argument("--jobs", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    rows = [json.loads(x) for x in open(a.rows)]
    out = {"rules": {}}
    for name, (k, d, X) in RULES.items():
        b = bets_for(rows, k, d, X)
        p = sorted(x["pnl"] for x in b)
        # the $2,000 account (score.account's rule) with and without the single best bet
        acc = {}
        best = max(b, key=lambda x: x["pnl"])
        for drop in (False, True):
            v, by = 2000.0, {}
            for x in b:
                if not (drop and x is best):
                    by.setdefault(x["R"], []).append(x)
            for R in sorted(by):
                v0 = v
                for x in by[R]:
                    v += min(0.10 * v0, x["cap_usd"]) * x["pnl"]
            acc["without_best" if drop else "all"] = round(v, 2)
        out.setdefault("acct2000", {})[name] = acc
        out["rules"][name] = {"bets": len(b), "R": float(np.mean(p)), "R_without_best": float(np.mean(p[:-1])),
                              "best_pnl": p[-1], "win_rate": float(np.mean([x["won"] for x in b])),
                              "mean_price": float(np.mean([x["p"] for x in b])),
                              "mean_model_P": float(np.mean([x["P"] for x in b])),
                              "share_bets_on_no_side": float(np.mean(
                                  [(x["side"] == "no") for x in b]))}
    rel, _ = load_nowcast()
    out["nowcast_test"] = {}
    for col in ("cpi", "core"):
        e, hit = [], []
        for r in rel.values():
            if not r["release"] or r["release"] < "2025-01-01" or r["month"] in ("2025-10", "2025-11"):
                continue
            act, now = fnum(r["actual_" + col]), fnum(r["nowcast_" + col])
            if act is None or now is None:
                continue
            e.append(act - now)
            hit.append(round(act + 1e-9, 1) == round(now + 1e-9, 1))
        out["nowcast_test"][col] = {"months": len(e), "mean_error": float(np.mean(e)),
                                    "sd": float(np.std(e, ddof=1)), "mean_abs": float(np.mean(np.abs(e))),
                                    "rounded_exact": int(sum(hit))}
    vol = {}
    for x in open(a.jobs):
        j = json.loads(x)
        if j["period"] == "test":
            vol.setdefault(j["kind"], {}).setdefault(j["R"], 0.0)
            vol[j["kind"]][j["R"]] += j["volume"]
    out["event_volume_test"] = {k: {"median": float(np.median(list(v.values()))), "min": min(v.values()),
                                    "max": max(v.values())} for k, v in vol.items()}
    # price moves toward the outcome between the two decision times (markets traded in both hours)
    by = {}
    for r in rows:
        if r["last_trade"] is not None and r["result"] in ("yes", "no"):
            by.setdefault((r["ticker"], r["kind"]), {})[r["dec"]] = (r["last_trade"], r["result"])
    mv = {}
    for (tk, kind), v in by.items():
        if "db" in v and "mo" in v:
            y = 1.0 if v["db"][1] == "yes" else 0.0
            mv.setdefault(kind, []).append(abs(v["db"][0] - y) - abs(v["mo"][0] - y))
    out["move_toward_outcome_db_to_mo"] = {k: {"markets": len(x), "mean_points": 100 * float(np.mean(x))}
                                           for k, x in mv.items()}
    json.dump(out, open(a.out, "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
