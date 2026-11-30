"""Synthetic self-test (PLAN.md section 8.6): the code must find a planted drift and must not find one without it.

Builds a fake market (300 stocks, 3,000 days, an announcement every 63 days per stock with a random jump) and runs
the same functions as analysis.py. With drift: the top-10% shocks gain +0.3% a day for 60 days after day +1
(EAR ranks catch about 2 in 3 of them).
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
    dates = pd.bdate_range('2005-01-03', periods=T)
    m = rng.normal(0.0004, 0.01, T)
    m[0] = 0
    ret = m[:, None] + rng.normal(0, 0.015, (T, N))
    ann_j, ann_L, shocks = [], [], []
    for j in range(N):
        for L in range(5 + rng.integers(0, 63), T - 5, 63):
            s = rng.normal(0, 0.05)
            ret[L, j] += s
            ann_j.append(j)
            ann_L.append(L)
            shocks.append(s)
            if drift and s > 1.2816 * 0.05:
                ret[L + 2:L + 62, j] += 0.003
    ret[0] = 0
    adj = 50 * np.cumprod(1 + ret, axis=0)
    spy = 100 * np.cumprod(1 + m)
    sizes = np.exp(rng.normal(np.log(3e8), 1.0, N))
    p = {'dates': dates, 'T': T, 'N': N, 'adj': adj, 'spy': spy, 'last_raw': np.full(N, T - 1),
         'first_raw': np.zeros(N, int), 'raw_has': np.ones((T, N), bool), 'member': np.ones((T, N), bool),
         'vdays': np.full((T, N), 63.0), 'med63': np.tile(sizes, (T, 1)), 'ind': rng.integers(0, 12, N).astype(str),
         'irx': np.full(T, 2.0)}
    ann_j, ann_L = np.array(ann_j), np.array(ann_L)
    ear = (adj[ann_L + 1, ann_j] / adj[ann_L - 2, ann_j] - 1) - (spy[ann_L + 1] / spy[ann_L - 2] - 1)
    return p, ann_j, ann_L, ear


def run(drift, seed=1):
    p, J, L, ear = fake(drift, seed)
    dec, t10, t5, nwin = core.rolling_ranks(L + 1, p['dates'], ear)
    rng = np.random.default_rng(core.SEED)
    out = {}
    for H in (5, 20, 60):
        m = t10 & (dec > 0) & (L + 2 + H < p['T'])
        j, E = J[m], L[m] + 2
        o = np.argsort(E, kind='stable')
        j, E = j[o], E[o]
        r = core.trade(p, j, E, E + H)
        null, _ = core.null_same(p, j, E, E + H, rng)
        months = (p['dates'][E].year * 12 + p['dates'][E].month - 1).values
        lo, hi = months.min(), months.max()
        a = core.boot_p(months, r['net'] - r['spy'], lo, hi, rng, B=2000)
        b = core.boot_p(months, r['net'] - null, lo, hi, rng, B=2000)
        out[H] = (len(j), round(a[0], 4), round(a[1], 4), round(b[0], 4), round(b[1], 4))
    return out


def main():
    ok = True
    with_drift = run(True)
    print('planted drift: H -> (trades, x_spy, P, x_null, P)', with_drift)
    for H, (n, xs, ps, xn, pn) in with_drift.items():
        planted = 0.003 * min(H, 59)  # drift days the trade can hold (entry at the close of day +2)
        if not (0.3 * planted < xs < planted and ps < 0.01 and 0.3 * planted < xn < planted and pn < 0.01):
            ok = False
            print('FAIL: planted drift not found at H =', H)
    for seed in (1, 2, 3):
        none = run(False, seed)
        print('no drift, seed', seed, none)
        for H, (n, xs, ps, xn, pn) in none.items():
            if ps < 0.01 and xs > 0 or pn < 0.01 and xn > 0:
                ok = False
                print('FAIL: drift found where there is none at H =', H)
    print('SELFTEST', 'PASS' if ok else 'FAIL')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
