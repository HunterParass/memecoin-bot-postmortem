"""Synthetic self-test before scoring (PLAN.md section 8, item 6). Made-up prices only: no real data is read.

1. The engine's accounting: with no costs, one buy-and-hold period equals the stocks' average growth.
2. A planted signal (a tenth of the stocks drift up 25% a year more than the rest) must be found by 12-1 momentum:
   growth and Sharpe above "SPY" (the average stock) with P < 0.01, and above almost all random paths.
3. The same panel with no planted drift must not pass.
4. The random null must replace as many names per rebalance as the strategy.
Writes selftest.json."""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import core  # noqa: E402


def panel(seed, drift):
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range('2003-01-02', '2016-12-30')
    T, N = len(dates), 300
    mkt = rng.normal(0.0003, 0.01, T)
    mu = np.zeros(N)
    if drift:
        mu[rng.choice(N, N // 10, replace=False)] = 0.001
    r = mkt[:, None] + mu[None, :] + rng.normal(0, 0.015, (T, N))
    r[0] = 0
    px = 50 * np.cumprod(1 + r, axis=0)
    spy = 100 * np.cumprod(1 + r.mean(1))
    real = np.ones((T, N), bool)
    return {'dates': dates, 'ticks': np.array([f'S{j}' for j in range(N)]), 'ciks': np.arange(N), 'px': px,
            'real': real, 'member': real.copy(), 'med63': np.full((T, N), 1e9, np.float32), 'spy': spy,
            'tbill': np.full(T, 2.0)}


def evaluate(P, paths=300):
    core.prepare(P)
    tr, repl = core.strategy_trades(P, 'V2', 10, 'monthly')
    V, _ = core.run(P, tr)
    t0 = tr[0][0]
    r, _ = core.monthly(V, P, t0)
    s = core.spy_monthly(P, t0)
    rf = core.rf_monthly(P, t0)
    idx = core.block_index(len(s))
    c = core.compare(r[0], s, rf, idx)
    rt = core.random_trades(P, tr, repl, paths=paths)
    Vr, _ = core.run(P, rt)
    rr, _ = core.monthly(Vr, P, t0)
    g = (np.log1p(rr)).mean(1)
    sh = core.sharpe(rr, rf)
    c['random_share_growth'] = float((g >= np.log1p(r[0]).mean()).mean())
    c['random_share_sharpe'] = float((sh >= c['sharpe']).mean())
    # names replaced per trade by the random paths vs the strategy
    rep = [len(cols) for _, cols in tr[:1]]
    for k in range(1, len(rt)):
        a, b = rt[k - 1][1], rt[k][1]
        rep.append(float(np.mean([len(np.setdiff1d(b[p], a[p])) for p in range(a.shape[0])])))
    c['replaced_strategy_mean'] = float(np.mean(repl))
    c['replaced_random_mean'] = float(np.mean(rep))
    c['replaced_max_abs_diff'] = float(np.max(np.abs(np.array(rep) - np.array(repl))))
    c['passes'] = bool(c['growth_gap_month'] > 0 and c['p_growth'] < 0.01 and c['sharpe_gap'] > 0
                       and c['p_sharpe'] < 0.01 and c['random_share_growth'] < 0.01
                       and c['random_share_sharpe'] < 0.01)
    return c


def accounting():
    P = panel(1, False)
    core.prepare(P)
    P['cost'][:] = 0
    t = 300
    V, _ = core.run(P, [(t, np.array([0, 1, 2]))])
    want = (P['px'][-1, :3] / P['px'][t, :3]).mean()
    return {'engine_value': float(V[0, -1]), 'expected': float(want), 'ok': bool(abs(V[0, -1] - want) < 1e-9)}


def uniformity(reps=12, paths=100):
    """No look-ahead: on panels with no signal, each variant's share of random paths at least as good should be
    spread evenly between 0 and 1 (mean about 0.5)."""
    out = {}
    shares = {v: [] for v in core.VARIANTS}
    for k in range(reps):
        P = panel(common.SEED + 100 + k, False)
        core.prepare(P)
        for v in core.VARIANTS:
            kind = 'weekly' if v == 'V4' else 'monthly'
            tr, repl = core.strategy_trades(P, v, 10, kind)
            V, _ = core.run(P, tr)
            t0 = tr[0][0]
            r, _ = core.monthly(V, P, t0)
            Vr, _ = core.run(P, core.random_trades(P, tr, repl, paths=paths))
            rr, _ = core.monthly(Vr, P, t0)
            shares[v].append(float((np.log1p(rr).mean(1) >= np.log1p(r[0]).mean()).mean()))
    for v, x in shares.items():
        out[v] = {'mean_share': round(float(np.mean(x)), 3), 'below_0.05': int(np.sum(np.array(x) < 0.05)),
                  'shares': [round(a, 2) for a in x]}
    allx = np.concatenate([shares[v] for v in shares])
    out['all_mean'] = round(float(allx.mean()), 3)
    out['ok'] = bool(0.35 < allx.mean() < 0.65)
    return out


def main():
    out = {'accounting': accounting(), 'planted': evaluate(panel(common.SEED, True)),
           'no_signal': evaluate(panel(common.SEED + 1, False)), 'uniformity': uniformity()}
    out['ok'] = bool(out['accounting']['ok'] and out['planted']['passes'] and not out['no_signal']['passes']
                     and out['planted']['replaced_max_abs_diff'] == 0 and out['no_signal']['replaced_max_abs_diff'] == 0
                     and out['uniformity']['ok'])
    json.dump(out, open(core.common.HERE + 'selftest.json', 'w'), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
