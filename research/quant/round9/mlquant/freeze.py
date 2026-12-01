"""Write frozen.json: the settings fixed in PLAN.md and a hash of every script, committed after the development run
and before the scored run (PLAN.md section 13). Usage: python -I freeze.py"""
import hashlib
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
import backtest as bt
import model as mdl
from common import HERE
from features import FEATURES
from run import DEV, SCORED, TESTS


def main():
    files = sorted(f for f in os.listdir(HERE) if f.endswith(".py") or f == "banned_hashes.txt")
    out = {
        "written_utc": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime()),
        "note": "Nothing was chosen from the development results; every setting is the plan's.",
        "tests": {k: {"kind": v[0], "family": v[1], "horizon_hours": 4 * v[2]} for k, v in TESTS.items()},
        "features": FEATURES,
        "gbm_params_daily": mdl.gbm_params("xs", 6), "gbm_params_4h": mdl.gbm_params("xs", 1),
        "logistic_C_grid": mdl.C_GRID, "ridge_alpha_grid": mdl.ALPHA_GRID, "validation_days": mdl.VAL_DAYS,
        "fee_per_side": bt.FEE, "slippage": {">=1e9": 0.0005, "2e8-1e9": 0.001, "<2e8": 0.002},
        "bar": {"cost_multiplier": 2.0, "level": 0.01, "bootstrap_block_days": 20, "bootstrap_resamples": 10000,
                "shuffled_runs": {"T1": 39, "T2": 39, "T3": 19, "T4": 39, "T5": 39}, "P_shuf_max": 0.05,
                "random_paths": {"ts": 10000, "xs": 2000}},
        "development_refits": DEV, "scored_refits": SCORED,
        "code_sha256": {f: hashlib.sha256((HERE / f).read_bytes()).hexdigest() for f in files},
    }
    (HERE / "frozen.json").write_text(json.dumps(out, indent=1))
    print("wrote frozen.json")


if __name__ == "__main__":
    main()
