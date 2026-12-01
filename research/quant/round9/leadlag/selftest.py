"""Self-test of the engine on synthetic minutes (no real data): a planted one-minute lag must be found and pass the
nulls; with no lag the rule must lose its costs and fail. Writes selftest.json.

Usage: python -I selftest.py
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
import engine as E  # noqa: E402
from common import HERE  # noqa: E402


def synth_month(rng, lag_share, n=30 * 1440, A=12, noise=0.0008):
    """BTC: fat-tailed minute returns (~0.08% a minute). Altcoins: beta 1, of which `lag_share` arrives one minute
    late, plus their own noise. Open of a minute = the previous close (plus a tiny jitter)."""
    rb = 0.0006 * rng.standard_t(3, size=n)
    btc = np.log(30000.0) + np.cumsum(rb)
    lc = np.empty((n, A), dtype="float32")
    lo = np.empty((n, A), dtype="float32")
    for j in range(A):
        e = noise * rng.standard_normal(n)
        ra = (1 - lag_share) * rb + lag_share * np.concatenate([[0.0], rb[:-1]]) + e
        c = np.log(10.0) + np.cumsum(ra)
        lc[:, j] = c
        lo[:, j] = np.concatenate([[c[0]], c[:-1]]) + 0.00001 * rng.standard_normal(n)
    return {"month": "synthetic", "n": n, "btc": btc, "syms": [f"A{j}" for j in range(A)], "lc": lc, "lo": lo,
            "tr": np.ones((n, A), dtype=bool), "slip": np.full(A, 0.0002), "fund": None}


def run(lag_share, seed, noise=0.0008):
    rng = np.random.default_rng(seed)
    months = {f"m{i}": synth_month(rng, lag_share, noise=noise) for i in range(3)}
    kw = dict(X=0.005, M=2, K=3, N=1, step=1, sides="long", delay=0, kind="spot", scen="base")
    trades = {k: E.run_rule(m, with_detail=True, **kw) for k, m in months.items()}
    gross = [t[2] for v in trades.values() for t in v]
    tot = sum(t[1] for v in trades.values() for t in v)
    d = E.daily(trades, [(k, m["n"] // 1440) for k, m in months.items()])
    pc, pu = E.block_boot(d, draws=4000, seed=seed)
    flat = [(k, t[0], t[5], t[4]) for k, v in trades.items() for t in v]
    n1 = E.null_random_times(months, flat, kw["M"], 0, "spot", "base", draws=2000, seed=seed)
    n2 = E.null_shuffled_btc(months, kw, draws=40, seed=seed)
    return {"lag_share": lag_share, "trades": len(gross), "gross_mean_pct": 100 * float(np.mean(gross)),
            "net_total_log": tot, "boot_p_centred": pc, "boot_p_uncentred": pu,
            "p_n1": float((1 + np.sum(n1 >= tot)) / (len(n1) + 1)),
            "p_n2": float((1 + np.sum(n2 >= tot)) / (len(n2) + 1))}


def lagstats_check(seed):
    """The distributed-lag regression must recover b_0 = 0.5, b_1 = 0.5 on a planted half-lag."""
    rng = np.random.default_rng(seed)
    m = synth_month(rng, 0.5)
    r = E.lag_stats_month(m["btc"], m["lc"])
    b = np.linalg.solve(r["xx"][0], r["xy"][0])
    return {"b0": float(b[1]), "b1": float(b[2]), "b2": float(b[3])}


if __name__ == "__main__":
    out = {"planted_lag_0.8": run(0.8, 1), "no_lag_noisy_alts": run(0.0, 2, noise=0.004),
           "lagstats_planted_half": lagstats_check(3)}
    print(json.dumps(out, indent=1))
    (HERE / "selftest.json").write_text(json.dumps(out, indent=1))
