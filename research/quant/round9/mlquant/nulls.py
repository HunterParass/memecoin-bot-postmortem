"""Shuffled-target nulls (PLAN.md section 12, null 2): the whole scored walk-forward with the training labels
permuted at each refit, traded with the test's rule at doubled costs. One small json per run in the scratch folder.

Usage: python -I nulls.py T1 0 39    (test, first run, number of runs)
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
import backtest as bt
from common import raw_dir
from features import build
from model import months, walk_forward, xs_zscore
from run import OWN, SCORED, TESTS, log, period_bounds, rule_weights, score_matrix


def main():
    n, first, count = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    kind, fam, h = TESTS[n]
    p, dense = build(h, None)
    Z = xs_zscore(p, OWN).to_numpy() if (kind, fam) == ("xs", "lin") else None
    t0, t1 = period_bounds("scored")
    rows = (dense["times"] >= t0) & (dense["times"] < t1)
    C = bt.cost_per_side(dense["avgvol"][rows], 2.0)
    out = raw_dir("nulls")
    for r in range(first, first + count):
        f = out / f"{n}_{r:03d}.json"
        if f.exists():
            continue
        pred, _, _ = walk_forward(p, kind, fam, h, months(*SCORED), shuffle_seed=900_000 + r, Z=Z)
        W = rule_weights(kind, dense, score_matrix(p, dense, pred), rows)
        ret, turn, _, _ = bt.simulate(W, dense["ret"][rows], dense["fnext"][rows], C)
        daily = bt.daily_log(dense["times"][rows], ret)
        f.write_text(json.dumps({"run": r, "mean_daily_log": float(daily.mean()), "turnover": float(turn.sum()),
                                 "time_in_market": float(np.mean(np.abs(W).sum(1) > 0))}))
        log(f"{n} shuffled run {r}: mean daily log {daily.mean():.6f}")


if __name__ == "__main__":
    main()
