"""Synthetic self-test (PLAN.md section 8.6): the code must find a planted drift and must not find one without it.

Builds a fake market (300 stocks in 12 industries, 3,000 days) with 200 random events and
runs the same functions as analysis.py (trade, null 2, block bootstrap, uncentred position). With drift: event stocks
gain +0.05% a day for 252 days after entry (about +3% over 63 days, +13% over 252 days).
"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core  # noqa: E402


def fake(drift, seed):
    rng = np.random.default_rng(seed)
    T, N = 3000, 300
    dates = pd.bdate_range('2004-01-02', periods=T)
    m = rng.normal(0.0004, 0.01, T)
    m[0] = 0
    ret = m[:, None] + rng.normal(0, 0.018, (T, N))
    n_ev = 200  # a realistic event count, spread over all stocks and days
    ev_j = rng.integers(0, N, n_ev)
    ev_E = rng.integers(70, T - 260, n_ev)
    if drift:
        for j, E in zip(ev_j, ev_E):
            ret[E + 1:E + 253, j] += 0.0005
    ret[0] = 0
    adj = 50 * np.cumprod(1 + ret, axis=0)
    spy = 100 * np.cumprod(1 + m)
    sizes = np.exp(rng.normal(np.log(3e8), 1.0, N))
    p = {'dates': dates, 'T': T, 'N': N, 'adj': adj, 'spy': spy, 'last_raw': np.full(N, T - 1),
         'first_raw': np.zeros(N, int), 'raw_has': np.ones((T, N), bool), 'member': np.ones((T, N), bool),
         'vdays': np.full((T, N), 63.0), 'med63': np.tile(sizes, (T, 1)), 'ind': rng.integers(0, 12, N).astype(str),
         'irx': np.full(T, 2.0)}
    return p, ev_j, ev_E


def run(drift, seed=1):
    p, J, E0 = fake(drift, seed)
    rng = np.random.default_rng(core.SEED)
    out = {}
    for H in (63, 252):
        o = np.argsort(E0, kind='stable')
        j, E = J[o], E0[o]
        r = core.trade(p, j, E, E + H)
        null, _, pools = core.null_same(p, j, E, E + H, rng, keep=True)
        months = core.month_int(p['dates'][E])
        lo, hi = months.min(), months.max()
        a = core.boot_p(months, r['net'] - r['spy'], lo, hi, rng, B=2000, block=core.BLOCK[H])
        b = core.boot_p(months, r['net'] - null, lo, hi, rng, B=2000, block=core.BLOCK[H])
        u, _ = core.uncentred(pools, r['spy'], a[0], rng, R=1000)
        out[H] = (len(j), round(a[0], 4), round(a[1], 4), round(b[0], 4), round(b[1], 4), round(u, 4))
    return out


def main():
    ok = True
    with_drift = run(True)
    print('planted drift: H -> (trades, x_spy, P, x_null, P, uncentred)', with_drift)
    for H, (n, xs, ps, xn, pn, u) in with_drift.items():
        planted = 0.0005 * H
        if not (0.5 * planted < xn < 1.6 * planted and ps < 0.01 and pn < 0.01 and u < 0.01):
            ok = False
            print('FAIL: planted drift not found at H =', H)
    for seed in (1, 2, 3, 4):
        none = run(False, seed)
        print('no drift, seed', seed, none)
        for H, (n, xs, ps, xn, pn, u) in none.items():
            if (ps < 0.01 and xs > 0) or (pn < 0.01 and xn > 0):
                ok = False
                print('FAIL: drift found where there is none at H =', H)
    print('SELFTEST', 'PASS' if ok else 'FAIL')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
