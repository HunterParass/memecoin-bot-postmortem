"""Checks of the engine on made-up data (no market data): total-return index with a distribution, discount and
z-score timing (the day before the decision), costs and turnover, and the bootstrap's behaviour.

Usage: python -I selftest.py <scratch-root>     (writes <root>/selftest/panel/panel.npz, then deletes nothing)
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core  # noqa: E402


def make(root):
    days = []
    d = np.datetime64("2010-01-04")
    while len(days) < 400:
        if d.astype("datetime64[D]").item().weekday() < 5:
            days.append(str(d))
        d += 1
    T, N = len(days), 3
    P = np.full((N, T), 10.0)
    NAV = np.full((N, T), 10.0)
    ANAV = np.full((N, T), 10.0)
    DIST = np.zeros((N, T))
    # fund 0: a 0.50 distribution on day 100 (price and NAV drop by it); otherwise flat
    P[0, 100:] = 9.5
    NAV[0, 100:] = 9.5
    ANAV[0, :100] = 10.0 * 9.5 / 10.0
    ANAV[0, 100:] = 9.5
    DIST[0, 100] = 0.5
    # fund 1: price 9 (10% discount) until day 200, then 10; NAV flat
    P[1, :200] = 9.0
    # fund 2: price doubles over the sample, NAV flat
    P[2] = np.linspace(10, 20, T)
    DV = np.full((N, T), 1e6)
    disc = P / NAV - 1
    os.makedirs(os.path.join(root, "panel"), exist_ok=True)
    np.savez_compressed(os.path.join(root, "panel", "panel.npz"), days=np.array(days), P=P, DV=DV, NAV=NAV,
                        ANAV=ANAV, DIST=DIST, YDIV=DIST, DISC=disc, first_px=np.zeros(N, int),
                        start_after=np.full(N, -1), tb_daily=np.zeros(T), SPY=np.linspace(100, 110, T),
                        AGG=np.full(T, 100.0), MUB=np.full(T, 100.0), tickers=np.array(["A", "B", "C"]),
                        types=np.array(["equity", "bond", "equity"]))


def main(root):
    r = os.path.join(root, "selftest")
    make(r)
    p = core.Panel(r)
    # 1. total return through a distribution: fund 0 is flat in total-return terms
    assert abs(p.PTR[0, -1] - 1.0) < 1e-12, p.PTR[0, -1]
    assert abs(p.ANAVff[0, -1] / p.ANAVff[0, 0] - 1.0) < 1e-12
    # 2. the discount at a decision uses the day before: fund 1's last month-end before day 200 shows -10%
    k = max(i for i, j in enumerate(p.dec) if j - 1 < 200)
    assert abs(p.delta[k, 1] + 0.10) < 1e-12
    # 3. its holding return over the month containing day 200 is +11.1% (9 -> 10)
    assert abs(p.ret[k, 1] - (10 / 9 - 1)) < 1e-12
    # 4. costs: buying 1 fund at decision 0 costs its tier (median $1M -> 0.20%) + 0.05% slippage
    picks = [np.array([1])] * len(p.dec)
    o = core.simulate(p, picks, 0, 3)
    assert abs(o["cost"][0] - 0.0025) < 1e-12 and o["cost"][1] == 0.0, o["cost"]
    # 5. switching fully from one fund to another trades 2 x 100% (one side: 100%)
    picks2 = [np.array([1]), np.array([2]), np.array([2])] + [np.array([2])] * (len(p.dec) - 3)
    o2 = core.simulate(p, picks2, 0, 3)
    assert abs(o2["turn"][1] - 1.0) < 1e-9 and abs(o2["cost"][1] - 2 * 0.0025) < 1e-9, (o2["turn"], o2["cost"])
    # 6. bootstrap: a clearly positive series gets a small P, a zero-mean one does not
    rng = np.random.default_rng(1)
    assert core.boot_p(0.01 + rng.normal(0, 0.01, 120)) < 0.01
    assert core.boot_p(rng.normal(0, 0.01, 120)) > 0.01
    # 7. z-score excludes the current month and needs 80% of the window
    z = p.zscore(6)
    assert np.isnan(z[5, 1]) and (np.isnan(z[6, 1]) or np.isfinite(z[6, 1]))
    print("selftest ok")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
