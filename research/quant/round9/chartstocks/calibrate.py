"""Fix the kernel bandwidth on synthetic random walks only (PLAN.md section 3), before any real price is read.

The paper's rule (0.3 x the cross-validated bandwidth) cannot be reproduced literally: on random-walk prices,
leave-one-out cross-validation picks the smallest bandwidth on any grid (the best guess for a missing day of a random
walk is the average of its two neighbours), so 0.3 x that bandwidth smooths nothing and finds 5-40 times the pattern
counts the paper reports. The paper's Table I also counts patterns in simulated geometric Brownian motion ("Sim.
GBM", 423,556 windows). This script picks the fixed bandwidth (in trading days) whose counts on simulated random walks
come closest to that row (root-mean-square of the log ratios over the ten patterns). Writes calibration.json.
"""
import collections
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)) + '/'
sys.path.insert(0, HERE)
import patterns as P  # noqa: E402

PAPER_GBM = dict(HS=577, IHS=578, BTOP=1227, BBOT=1028, TTOP=1049, TBOT=1176, RTOP=122, RBOT=113, DTOP=535, DBOT=574)
PAPER_WINDOWS = 423556
H_CAND = [1.0, 1.25, 1.5, 1.75, 2.0, 2.25, 2.5]
# Daily volatilities standing in for the paper's five size quintiles of 1962-1996 stocks (small stocks wilder).
SIGMAS = [0.015, 0.02, 0.025, 0.035, 0.05]
N_SERIES, T, MU, SEED = 40, 1260, 0.0003, 20261201


def main():
    paper = np.array([PAPER_GBM[k] / PAPER_WINDOWS * 1000 for k in P.NAMES])
    rows = []
    for h in H_CAND:
        rng = np.random.default_rng(SEED)
        cnt = collections.Counter()
        nw = 0
        for sig in SIGMAS:
            for _ in range(N_SERIES):
                px = 20 * np.exp(np.cumsum(rng.normal(MU, sig, T)))
                cnt.update(n for _, n, _, _ in P.detect(px, h=h))
                nw += T - P.W + 1
        mine = np.array([cnt[k] / nw * 1000 for k in P.NAMES])
        rms = float(np.sqrt(np.mean(np.log(np.maximum(mine, 1e-3) / paper) ** 2)))
        rows.append({'h': h, 'per_1000_windows': dict(zip(P.NAMES, np.round(mine, 3).tolist())), 'rms_log_ratio': rms})
        print(h, np.round(mine, 2), round(rms, 3), flush=True)
    best = min(rows, key=lambda r: r['rms_log_ratio'])
    # The literal rule, for the record: 0.3 x the per-window cross-validated bandwidth, same random walks.
    rng = np.random.default_rng(SEED)
    cnt = collections.Counter()
    nw = 0
    hcv = []
    for sig in SIGMAS:
        for _ in range(N_SERIES // 4):
            px = 20 * np.exp(np.cumsum(rng.normal(MU, sig, T)))
            hcv += list(P.H_GRID[P._cv_bandwidths(np.ascontiguousarray(
                np.lib.stride_tricks.sliding_window_view(px, P.W)))])
            cnt.update(n for _, n, _, _ in P.detect_cv(px))
            nw += T - P.W + 1
    literal = {'per_1000_windows': {k: round(cnt[k] / nw * 1000, 3) for k in P.NAMES},
               'cv_bandwidth_median_p10_p90': np.round(np.percentile(hcv, [50, 10, 90]), 3).tolist(),
               'grid_min': float(P.H_GRID[0])}
    print('literal', literal, flush=True)
    out = {'paper_sim_gbm_per_1000_windows': dict(zip(P.NAMES, np.round(paper, 3).tolist())),
           'sigmas': SIGMAS, 'series_per_sigma': N_SERIES, 'days': T, 'seed': SEED, 'rows': rows,
           'literal_rule': literal, 'chosen_h': best['h']}
    json.dump(out, open(HERE + 'calibration.json', 'w'), indent=1)
    print('chosen h', best['h'])


if __name__ == '__main__':
    main()
