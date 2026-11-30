"""Dry run of the whole pipeline on made-up prices (no market data), to catch bugs before the real run.

Usage: python -I dryrun.py <scratch-root>
Writes a random panel to <root>/dryrun/panel/panel.npz; then run fit.py, test.py, describe.py and report.py with
CEF_OUT=<root>/dryrun/out and <root>/dryrun as the root. Uses the real tickers and types (so the 13D dates line
up) but random prices, so its numbers mean nothing.
"""
import csv
import json
import os
import shutil
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def main(root):
    rng = np.random.default_rng(7)
    rows = list(csv.DictReader(open(os.path.join(HERE, "universe.csv"))))
    N = len(rows)
    days = np.arange(np.datetime64("2000-01-03"), np.datetime64("2026-11-26"))
    days = [str(d) for d in days if d.astype("datetime64[D]").item().weekday() < 5]
    T = len(days)
    start = rng.integers(0, T // 2, N)
    start[: N // 4] = 0
    nav = np.exp(np.cumsum(rng.normal(0.0002, 0.01, (N, T)), axis=1)) * 15
    disc = np.zeros((N, T))
    for t in range(1, T):
        disc[:, t] = 0.995 * disc[:, t - 1] + 0.995 * 0.005 * (-0.07) + rng.normal(0, 0.006, N)
    P = nav * (1 + disc)
    DV = np.exp(rng.normal(13.5, 1.0, (N, 1))) * np.exp(rng.normal(0, 0.3, (N, T)))
    DIST = np.zeros((N, T))
    me = [j for j in range(T - 1) if days[j][:7] != days[j + 1][:7]]
    for j in me:
        DIST[:, j] = 0.005 * nav[:, j]
    adj = np.cumprod(1 + DIST / np.maximum(nav, 1e-9), axis=1)
    ANAV = nav * adj / adj[:, -1:]
    for i in range(N):
        P[i, :start[i]] = np.nan
        nav[i, :start[i]] = np.nan
        ANAV[i, :start[i]] = np.nan
        DV[i, :start[i]] = np.nan
    first_px = start.copy()
    d = os.path.join(root, "dryrun")
    os.makedirs(os.path.join(d, "panel"), exist_ok=True)
    np.savez_compressed(os.path.join(d, "panel", "panel.npz"), days=np.array(days), P=P, DV=DV, NAV=nav, ANAV=ANAV,
                        DIST=DIST, YDIV=DIST, DISC=P / nav - 1, first_px=first_px, start_after=np.full(N, -1),
                        tb_daily=np.full(T, 0.02 / 252), SPY=np.exp(np.cumsum(rng.normal(3e-4, 0.01, T))),
                        AGG=np.exp(np.cumsum(rng.normal(1e-4, 0.003, T))),
                        MUB=np.exp(np.cumsum(rng.normal(1e-4, 0.003, T))),
                        tickers=np.array([r["ticker"] for r in rows]), types=np.array([r["type"] for r in rows]))
    out = os.path.join(d, "out")
    os.makedirs(out, exist_ok=True)
    fz = json.load(open(os.path.join(HERE, "frozen.json")))
    for k in ("L", "H", "note_L_H"):
        fz.pop(k, None)
    json.dump(fz, open(os.path.join(out, "frozen.json"), "w"), indent=2)
    shutil.copy(os.path.join(HERE, "checks.json"), os.path.join(out, "checks.json"))
    print("dry-run panel written:", N, "funds,", T, "days")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
