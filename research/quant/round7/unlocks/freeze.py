"""Freeze each rule's pick from the fitting period (PLAN.md section 6) into frozen.json, before any scoring.

Pick = the variant with the highest fitting mean net gain among those whose fitting mean D1 and D2 are both above 0;
if none, the highest mean of D1 and D2.

Usage: python -I freeze.py
"""
import json
import os
import subprocess
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import HERE  # noqa: E402
from study import BAR, RULES, VARIANTS, K  # noqa: E402


def main():
    fit = json.load(open(os.path.join(HERE, "train_results.json")))["variants"]
    picks, why = {}, {}
    for rule in RULES:
        names = [f"{r}-{f}-{w}" for r, f, w in VARIANTS if r == rule]
        both = [n for n in names if (fit[n].get("mean_D1_boot") or -1) > 0 and (fit[n].get("mean_D2_boot") or -1) > 0
                and fit[n].get("n", 0) > 0]
        if both:
            picks[rule] = max(both, key=lambda n: fit[n]["mean_G"])
            why[rule] = "highest fitting mean net gain among variants beating both nulls on average"
        else:
            ok = [n for n in names if fit[n].get("mean_D1_boot") is not None and fit[n].get("mean_D2_boot") is not None]
            picks[rule] = max(ok, key=lambda n: (fit[n]["mean_D1_boot"] + fit[n]["mean_D2_boot"]) / 2)
            why[rule] = "no variant beat both nulls on average in the fitting period: highest mean of D1 and D2"
    head = subprocess.run(["git", "-C", HERE, "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout
    out = {"frozen_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"), "git_head_before": head.strip(),
           "K": K, "bar": BAR, "picks": picks, "why": why,
           "pick_fit_numbers": {r: {k: fit[n].get(k) for k in ("n", "mean_G", "mean_D1_boot", "P_D1", "mean_D2_boot",
                                                               "P_D2")} for r, n in picks.items()},
           "note": "Pass rule (PLAN.md section 6) applies to all 50 variants; the picks are reported first."}
    json.dump(out, open(os.path.join(HERE, "frozen.json"), "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
