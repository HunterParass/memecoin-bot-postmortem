"""Step 6b: frozen.json, written after the fitting months and committed before the scored months are computed.
Nothing in PLAN.md's tests is chosen on the fitting months; this file records what the data fixed: the fitting
window's first month, the universe after the price-level check, and the five tests as run.

  python -I freeze.py
"""
import json
import sys

sys.path.insert(0, __import__("os").path.dirname(__file__))
from common import HERE, SCRATCH  # noqa: E402

fit = json.loads((HERE / "results_fit.json").read_text())
checks = json.loads((HERE / "checks.json").read_text())
meta = json.loads((SCRATCH / "work" / "meta.json").read_text())
frozen = {
    "tests": {
        "T1": "top 5 by 90-day holder yield over market value (yield > 0)",
        "T2": "top 10 by 90-day holder yield over market value (yield > 0)",
        "T3": "top 5 by 90-day holder yield over fully diluted value (yield > 0)",
        "T4": "5 lowest net supply growth (365-day supply growth minus 365-day holder yield)",
        "T5": "top 5 by combined percentile rank (90-day yield high, supply growth low)",
    },
    "k": 5, "bar_p": 0.01, "costs": "0.10% fee + slippage by 30-day median volume, per side",
    "fit_first_month": fit["first_month"], "fit_last_month": fit["last_month"],
    "scored_months": "2024-12-01 to 2026-11-01 (24 rebalances, last close 2026-11-30)",
    "universe_after_price_check": [t["symbol"] for t in meta["tokens"]],
    "dropped_by_price_check": checks["dropped"],
    "bootstrap": {"block_weeks": 4, "resamples": 10000, "seed_mean": 20261201, "seed_sharpe": 20261202,
                  "random_portfolios": 1000, "random_seed": 20261201},
}
(HERE / "frozen.json").write_text(json.dumps(frozen, indent=1))
print("frozen:", frozen["fit_first_month"], len(frozen["universe_after_price_check"]), "tokens")
