"""Freeze the five rules from fit_results.json into frozen.json, with a hash of the scoring code.
Usage: python -I freeze.py"""
import datetime as dt
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
import common as C  # noqa: E402


def main():
    fit = json.load(open(os.path.join(C.HERE, "fit_results.json")))
    h = hashlib.sha256()
    for name in ("common.py", "score.py"):
        h.update(open(os.path.join(C.HERE, name), "rb").read())
    frozen = {"frozen_at_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M"),
              "code_sha256_16": h.hexdigest()[:16], "specs": fit["specs"],
              "table_cuts": {w: t["cuts"] for w, t in fit["tables"].items()},
              "costs": {"main_bp_a_side": C.COST * 1e4, "stress_bp_a_side": C.COST_STRESS * 1e4},
              "periods": {"fit": C.FIT, "score": C.SCORE}, "bar": "P_boot < 0.01 and random-days position < 0.01"}
    with open(os.path.join(C.HERE, "frozen.json"), "w") as fh:
        json.dump(frozen, fh, indent=1)
    print(json.dumps(frozen, indent=1))


if __name__ == "__main__":
    main()
