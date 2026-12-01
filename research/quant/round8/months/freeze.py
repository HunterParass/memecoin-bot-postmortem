"""Write frozen.json: every choice fixed before scoring, and the code's hash. Run: python -I freeze.py"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I leaves the script folder off the path
import common as c  # noqa: E402

FIT = json.load(open(os.path.join(c.HERE, "fit_results.json")))
FROZEN = {
    "written_utc": "2026-12-01 02:10",
    "tests_k": 5,
    "alpha": 0.01,
    "bootstrap": {"resamples": 10000, "block_months": 12, "circular": True, "paired": True,
                  "p": "one-sided, centred: (1 + #{d* - d >= d}) / 10001"},
    "random_null": {"paths": 10000, "p": "(1 + #{random net total >= rule net total}) / 10001",
                    "keeps": "the rule's stretches (number and lengths) and time in market; random order and places, "
                             "not touching; each path pays for its own switches"},
    "pass": "P_ret, P_sharpe and P_rand all < 0.01; crypto tests on each of BTC, ETH and SOL",
    "costs_a_side": c.COST,
    "cash": "T-bills (Ken French RF; the Treasury 4-week rate after Sep 2026); crypto sensitivity at 0%",
    "rules": {"T1": "crypto in Nov-Apr", "T2": "crypto in Oct-Dec", "T3": "crypto out in Sep",
              "T4": "SPY in Nov-Apr",
              "T5": "SPY in from the close of December's 6th-to-last trading day to January's last close",
              "F1c (no verdict)": FIT["crypto"]["best6"], "F1s (no verdict)": FIT["stocks"]["best6"],
              "V_oct, V_santa, V_jan (no verdict)": "October only; Hirsch's 7 days; January only"},
    "scored": {"T1-T3, F1c, V_oct": "BTC, ETH, SOL on Binance, 2021-12-01 to 2026-11-30",
               "T4, F1s": "SPY 2002-11-01 to 2026-10-31", "T5, V_santa, V_jan": "SPY 1993-02-01 to 2026-11-30"},
    "seeds": "fixed in score.py",
    "code_hash_common_score": c.code_hash(["common.py", "score.py"]),
    "code_hash_all": c.code_hash(["common.py", "score.py", "fit.py", "checks.py", "fetch.py", "selftest.py",
                                  "report.py"]),
}

if __name__ == "__main__":
    c.dump(FROZEN, "frozen.json")
    print(FROZEN["code_hash_common_score"])
