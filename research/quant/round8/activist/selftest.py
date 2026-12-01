"""Synthetic self-test of the scoring code (PLAN.md section 8.6), run before any scored result.

Fake market: 600 stocks with a common market factor and their own noise (centred so a stock has no drift of its own)
over 12 years of business days, a fake SPY, dollar volumes spread over the cost tiers. 350 fake 13D trades
(12-month holds, overlapping) on random days.
1. Planted drift: each target gains an extra +12% over its 12 months -> the code must find it (P < 0.01 vs SPY
   and vs the null).
2. No drift: 100 fresh fake markets -> how often the monthly block bootstrap gives P < 0.01 (false alarms) against
   SPY and against the null.
Writes selftest.json. Reads no real data.
"""
import datetime as dt
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
import common  # noqa: E402
import core  # noqa: E402


def fake(rng, n=600, plant=None):
    days = []
    d = dt.date(2005, 1, 3)
    while d < dt.date(2017, 1, 1):
        if d.weekday() < 5:
            days.append(d.year * 10000 + d.month * 100 + d.day)
        d += dt.timedelta(days=1)
    nd = len(days)
    mkt = rng.normal(0.0003, 0.011, nd)
    beta = rng.uniform(0.6, 1.4, n)
    sd = rng.uniform(0.01, 0.035, n)
    # t(4) noise scaled to variance sd^2, centred so that each stock's simple (not log) return has no drift of its own
    eps = rng.standard_t(4, (nd, n)) * sd / np.sqrt(2) - 0.5 * sd ** 2
    lr = mkt[:, None] * beta[None, :] + eps
    lr[:, 0] = mkt
    if plant is not None:
        for t0, j, amt in plant:
            lr[t0 + 1:t0 + 253, j] += np.log1p(amt) / 252
    C = np.exp(np.cumsum(lr, axis=0)).astype(np.float32) * 20
    dv = np.exp(rng.uniform(np.log(2e6), np.log(5e8), n))
    DV = np.repeat(dv[None, :], nd, axis=0).astype(np.float32)
    z = {'cal': np.array(days, dtype=np.int32), 'syms': np.array(['SPY'] + [f'S{i}' for i in range(1, n)]),
         'C': C, 'T': np.ones((nd, n), dtype=bool), 'DV': DV}
    return core.Panel(z)


def trades(rng, nd, n, k=350):
    t0 = np.sort(rng.integers(70, nd - 260, k))
    j = rng.integers(1, n, k)
    return t0, j


def main():
    rng = np.random.default_rng(common.SEED)
    out = {}
    t0, j = trades(rng, 3100, 600)
    P = fake(np.random.default_rng(1), plant=[(a, b, 0.12) for a, b in zip(t0, j)])
    t0 = t0[t0 + 252 < P.nd]
    j = j[:len(t0)]
    res = core.build(P, (t0, j), 252, P.spy, P.spy, np.random.default_rng(2))
    e1, e2 = res['m_port'] - res['m_spy'], res['m_port'] - res['m_null']
    out['planted'] = {'month_excess_spy': float(e1.mean()), 'P_spy': core.mbb_p(e1, 12),
                      'month_excess_null': float(e2.mean()), 'P_null': core.mbb_p(e2, 12)}
    print(out['planted'], flush=True)
    fa_spy = fa_null = 0
    ps = []
    for rep in range(100):
        r = np.random.default_rng(100 + rep)
        t0, j = trades(r, 3100, 600)
        P = fake(r)
        res = core.build(P, (t0, j), 252, P.spy, P.spy, r)
        p1 = core.mbb_p(res['m_port'] - res['m_spy'], 12, n=2000)
        p2 = core.mbb_p(res['m_port'] - res['m_null'], 12, n=2000)
        fa_spy += p1 < 0.01
        fa_null += p2 < 0.01
        ps.append((p1, p2))
    out['no_drift_100'] = {'false_alarm_spy_P_below_0.01': fa_spy / 100, 'false_alarm_null_P_below_0.01':
                           fa_null / 100, 'median_P_spy': float(np.median([p[0] for p in ps])),
                           'median_P_null': float(np.median([p[1] for p in ps]))}
    out['pass'] = bool(out['planted']['P_spy'] < 0.01 and out['planted']['P_null'] < 0.01
                       and fa_null <= 5)
    print(out, flush=True)
    json.dump(out, open(common.HERE + 'selftest.json', 'w'), indent=1)


if __name__ == '__main__':
    main()
