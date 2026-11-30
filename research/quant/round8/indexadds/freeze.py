"""Write frozen.json: every choice the scoring run uses, and a hash of each script, committed before score.py runs
(PLAN.md section 6). Usage: python -I freeze.py"""
import hashlib
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as C  # noqa: E402


def main():
    files = ["common.py", "score.py", "report.py", "checks.py", "events.py", "events.csv", "pool.csv"]
    out = {
        "written_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "score_period": [str(C.SCORE_START.date()), str(C.END.date())],
        "rules_tested": {k: list(v) for k, v in C.RULES.items()},
        "rules_descriptive": {k: list(v) for k, v in C.DESC_RULES.items()},
        "k": C.K, "level": C.LEVEL, "block_months": C.BLOCK, "n_boot": C.NBOOT, "seed": C.SEED,
        "cost_tiers_per_side": C.COST_TIERS, "open_slippage": C.OPEN_SLIP, "rel_volume_min": C.REL_VOL_MIN,
        "n_match": C.N_MATCH,
        "bar": "net mean > 0 and P(edge vs SPY) < level and P(edge vs random stock) < level, blocks of 3 months",
        "sha256": {f: hashlib.sha256(open(os.path.join(HERE, f), "rb").read()).hexdigest()[:16] for f in files},
    }
    with open(os.path.join(HERE, "frozen.json"), "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
