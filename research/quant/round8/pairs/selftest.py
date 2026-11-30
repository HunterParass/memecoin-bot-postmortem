"""Synthetic self-test before scoring (PLAN.md section 9.7). No market data is read.

1. A hand-checked trade: the engine's one-day wait, costs and slot accounting give the exact profit.
2. Planted mean-reverting pairs among random walks: the distance method finds them and profits before costs.
3. Pure random walks: no profit before costs (mean near 0, not significant).
4. The cointegration test passes planted pairs and rejects most random-walk pairs at about its 5% size.
Writes selftest.json.
"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine  # noqa: E402
import study  # noqa: E402
from common import HERE  # noqa: E402


def hand_trade():
    # Two assets, 8 days (t = 0..7). A jumps 10% on day 2, stays, comes back on day 5.
    pa = np.array([1, 1, 1.1, 1.1, 1.1, 1.0, 1.0, 1.0])
    pb = np.ones(8)
    P = np.column_stack([pa, pb])
    r = np.full_like(P, np.nan)
    r[1:] = P[1:] / P[:-1] - 1
    c = np.full_like(P, 0.001)
    carry = np.zeros_like(P)
    legs = engine.Legs(r, r, c, c, carry, np.array([7, 7]))
    gap = (P[:, 0] - P[:, 1])[:, None]
    pnl, val, opened, trades = engine.simulate(gap, np.array([0.05]), np.array([0]), np.array([1]), legs,
                                               record=True)
    # Signal at the close of day 2 (gap 0.1 > 0.05) -> open at day 3's close: short A at 1.1, long B at 1.0,
    # $1 each, cost 0.002. Day 5: A falls to 1.0 -> short gains 1 - 1.0/1.1 = 0.0909...; the gap crosses at day 5
    # -> close at day 6's close, cost 0.001 x (L + S).
    short_gain = 1 - 1.0 / 1.1
    S_end = 1.0 / 1.1
    expect = -0.002 + short_gain - 0.001 * (1.0 + S_end)
    got = val[-1, 0] - 1
    return {'expected': expect, 'got': got, 'ok': abs(expect - got) < 1e-12 and trades[0][1] == 3
            and trades[0][2] == 6 and trades[0][5]}


def synth_panel(planted, seed):
    rng = np.random.default_rng(seed)
    days = pd.bdate_range('2000-01-03', '2005-12-30')
    T, N = len(days), 60
    mkt = np.cumsum(rng.normal(0.0003, 0.01, T))
    beta = rng.uniform(0.5, 1.5, N)
    logp = mkt[:, None] * beta + np.cumsum(rng.normal(0, 0.015, (T, N)), axis=0)
    if planted:
        for k in range(5):  # assets 2k+1 follow 2k with an AR(1) gap (half-life about 7 days, sd about 2%)
            u = np.zeros(T)
            for t in range(1, T):
                u[t] = 0.9 * u[t - 1] + rng.normal(0, 0.009)
            logp[:, 2 * k + 1] = logp[:, 2 * k] + u
    adj = np.exp(logp)
    return {'dates': days.values, 'adj': adj, 'real': np.ones((T, N), bool), 'member': np.ones((T, N), bool),
            'price': adj * 50, 'ind': np.array(['A', 'B'] * (N // 2)), 'names': np.array([f'S{i}' for i in range(N)]),
            'spy': np.exp(mkt), 'irx': np.zeros(T)}


def gross_run(planted, seed):
    mk = study.Stocks(synth_panel(planted, seed), cost=0.0, borrow=0.0)
    months = [m for m in mk.months if m >= '2001-01']
    res = study.run_variant(mk, {'method': 'distance', 'top': 5}, months, draws=50, context=False)
    s = study.strategy_months(res['port'], months)
    x = np.array(list(s.values()))
    p, _ = engine.block_bootstrap_p(x)
    hits = np.mean([sorted((int(a[1:]), int(b[1:]))) in [[2 * k, 2 * k + 1] for k in range(5)]
                    for ps in res['pairs'].values() for a, b in ps])
    return {'mean_monthly': float(x.mean()), 'p_time': p, 'planted_share_of_chosen_pairs': float(hits),
            'trades': len(res['trades'])}


def coint_size(seed):
    rng = np.random.default_rng(seed)
    T, K = 252, 2000
    x = np.cumsum(rng.normal(0, 0.01, (T, K)), axis=0)
    y = np.cumsum(rng.normal(0, 0.01, (T, K)), axis=0)
    t_rw, *_ = engine.eg_fit(y, x)
    u = np.zeros((T, K))
    for t in range(1, T):
        u[t] = 0.85 * u[t - 1] + rng.normal(0, 0.01, K)
    t_co, *_ = engine.eg_fit(x + u, x)
    return {'random_walk_pass_rate': float((t_rw < engine.EG_CRIT).mean()),
            'cointegrated_pass_rate': float((t_co < engine.EG_CRIT).mean())}


def main():
    out = {'hand_trade': hand_trade(), 'planted': gross_run(True, 1), 'random_walks': gross_run(False, 2),
           'coint': coint_size(3)}
    out['ok'] = bool(out['hand_trade']['ok'] and out['planted']['mean_monthly'] > 0 and out['planted']['p_time'] < 0.01
                     and out['planted']['planted_share_of_chosen_pairs'] > 0.8
                     and out['random_walks']['p_time'] > 0.01
                     and 0.02 < out['coint']['random_walk_pass_rate'] < 0.09
                     and out['coint']['cointegrated_pass_rate'] > 0.9)
    json.dump(out, open(HERE + 'selftest.json', 'w'), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
