"""Power of the USHOURS bar's "beat holding" part (an upper bound for the whole bar, which also needs both
random-hours nulls), from the seen years Dec 1 2022 - Nov 1 2026 (the registered rule: perpetual, maker cost,
funding). Synthetic test windows of 1, 2 and 5 years are drawn as 4-week blocks of the seen daily (rule, hold) pairs,
optionally shifted to a chosen yearly edge; each is tested with the source's bootstrap (fewer draws). Also the edge
a 1-year test would need for 80% power. Writes power.json.

  python -I power.py --raw <the folder validate.py downloaded into>
"""
import argparse
import datetime as dt
import json
import sys
from pathlib import Path
from statistics import NormalDist

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import lib  # noqa: E402
from read import COST_MAKER, evaluate, fetch_funding, fetch_klines, load_funding, load_prices  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--sims", type=int, default=300)
    a = ap.parse_args()
    raw = Path(a.raw)
    s0, e0 = dt.date(2022, 12, 1), dt.date(2026, 11, 1)
    lp, _ = load_prices(fetch_klines(raw, "perp", s0, e0), e0)
    fp, fr = load_funding(fetch_funding(raw, s0, e0))
    r = evaluate(lp, fp, fr, s0, e0, c=COST_MAKER, b=1000)
    rule, hold = np.array(r["_daily"]["rule"]), np.array(r["_daily"]["hold"])
    diff = rule - hold
    n = len(diff)
    obs_edge = float(365 * diff.mean())
    rng = np.random.default_rng(20261201)
    out = {"seen_years": [str(s0), str(e0)], "seen_edge_ann_log": obs_edge,
           "seen_diff_sd_ann": float(diff.std(ddof=1) * np.sqrt(365)), "alpha": 0.05, "sims": a.sims, "power": {}}
    for edge in (obs_edge, 0.05, 0.10, 0.20):
        shift = (edge - obs_edge) / 365
        for years in (1, 2, 5):
            L = 365 * years
            wins = 0
            for _ in range(a.sims):
                st = rng.integers(0, n, size=-(-L // 28))
                idx = ((st[:, None] + np.arange(28)) % n).ravel()[:L]
                t = lib.vs_hold_test(rule[idx] + shift, hold[idx], B=500, seed=int(rng.integers(1 << 30)))
                wins += t["d_ann_log"] > 0 and t["d_sharpe"] > 0 and t["p_ret"] < 0.05 and t["p_sharpe"] < 0.05
            out["power"][f"edge {edge:+.3f}, {years} y"] = wins / a.sims
            print(f"edge {edge:+.3f} a year, {years} year(s): {wins / a.sims:.2f}", flush=True)
    z = NormalDist().inv_cdf(0.95) + NormalDist().inv_cdf(0.80)
    out["edge_needed_for_80pct_in_1y_iid"] = float(z * diff.std(ddof=1) * np.sqrt(365))
    out["years_needed_at_10pct_edge_iid"] = float((z * diff.std(ddof=1) * np.sqrt(365) / 0.10) ** 2)
    (HERE / "power.json").write_text(json.dumps(out, indent=1))
    print(json.dumps({k: v for k, v in out.items() if k != "power"}, indent=1))


if __name__ == "__main__":
    main()
