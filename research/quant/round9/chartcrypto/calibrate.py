"""Calibrate the kernel bandwidth on synthetic random walks only (no market data): the fixed bandwidth (bars) whose
random-walk frequency of the four volatility-free patterns (broadening and triangle tops and bottoms: order
conditions only) matches the paper's own simulated-GBM count (Lo-Mamaysky-Wang 2000, Table I, "Sim. GBM":
1,227 + 1,028 + 1,049 + 1,176 = 4,480 in 423,556 stock-days). Also shows why the paper's printed CV rule can't be
used (PLAN.md section 2.2). Writes calibration.json next to this file.

Usage: python -I calibrate.py [paths_per_setting]
"""
import json
import os
import sys
from collections import Counter

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)                      # -I leaves the script's folder off the path; this folder is ours
import patterns as P  # noqa: E402

LMW_GBM = {"HS": 577, "IHS": 578, "BTOP": 1227, "BBOT": 1028, "TTOP": 1049, "TBOT": 1176, "RTOP": 122, "RBOT": 113,
           "DTOP": 535, "DBOT": 574}
LMW_N = 423_556
FREE = ("BTOP", "BBOT", "TTOP", "TBOT")
N_DAYS = 1260                                  # five years of trading days, as the paper's subperiods


def rates(h, vol, n_paths, seed):
    rng = np.random.default_rng(seed)
    cnt, nwin, ne = Counter(), 0, []
    for _ in range(n_paths):
        close = 100 * np.exp(np.cumsum(rng.normal(0, vol, N_DAYS)))
        recs, s = P.detect(close, h)
        cnt.update(r["pattern"] for r in recs)
        nwin += s["windows"]
        ne.append(s["extrema_per_window"])
    per = {k: 1e4 * cnt[k] / nwin for k in P.PATTERNS}
    return per, float(np.mean(ne)), nwin


def cv_diag(vol, n_paths, seed, literal):
    rng = np.random.default_rng(seed)
    hs, ne = [], []
    for _ in range(n_paths):
        close = 100 * np.exp(np.cumsum(rng.normal(0, vol, N_DAYS)))
        W, _ = P.windows(close)
        W = W[::5]
        hstar = P.cv_bandwidth(W, literal)
        hs += list(hstar)
        for w, h in zip(W[:50], hstar[:50]):
            _, ds = P.fit_ops(float(P.CV_FACTOR * h))
            sg = np.sign(w @ ds.T)
            ne.append(int(np.sum((sg[1:] != sg[:-1]) & (sg[1:] != 0) & (sg[:-1] != 0))))
    return {"h_star_median": float(np.median(hs)), "h_star_q10_q90": [float(x) for x in np.quantile(hs, [.1, .9])],
            "share_at_grid_top": float(np.mean(np.array(hs) >= P.CV_GRID[-1])),
            "share_at_grid_bottom": float(np.mean(np.array(hs) <= P.CV_GRID[0])),
            "extrema_per_window_at_0.3h": float(np.mean(ne))}


def main():
    n_paths = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    target = 1e4 * sum(LMW_GBM[k] for k in FREE) / LMW_N
    out = {"target_free_per_10k": target, "lmw_gbm_per_10k": {k: 1e4 * v / LMW_N for k, v in LMW_GBM.items()},
           "grid": [], "cv": {}}
    for h in (1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 1.8, 2.0):
        per, ne, nwin = rates(h, 0.02, n_paths, 1)
        free = sum(per[k] for k in FREE)
        out["grid"].append({"h": h, "free_per_10k": free, "extrema_per_window": ne, "windows": nwin,
                            "per_10k_at_2pct_vol": per})
        print(f"h {h}: free {free:.1f} (target {target:.1f}), extrema/window {ne:.2f}", flush=True)
    for vol in (0.02, 0.045):
        for literal in (True, False):
            key = f"vol{vol}_{'printed' if literal else 'leave_one_out'}"
            out["cv"][key] = cv_diag(vol, 6, 3, literal)
            print(key, out["cv"][key], flush=True)
    for vol in (0.02, 0.03, 0.045):
        per, ne, _ = rates(P.H_FIXED, vol, n_paths, 2)
        out[f"at_H_FIXED_vol{vol}"] = per
        print(f"H_FIXED at vol {vol}:", {k: round(v, 1) for k, v in per.items()}, flush=True)
    json.dump(out, open(os.path.join(HERE, "calibration.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
