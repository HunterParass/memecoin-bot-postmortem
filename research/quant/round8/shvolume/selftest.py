"""Synthetic self-test of the code (PLAN.md section 8, item 6), run before any real data is used.

Made-up prices and short volumes for 300 stocks over 1,500 days. (1) With a planted signal (a high 10-day ratio is
followed by lower returns), the long-short and the basket rules must find it (P < 0.01, better than 99% of random
portfolios). (2) With no signal, over 20 seeds, the rules' positions among random portfolios should average about 0.5
and rarely pass. (3) The signal on a day must not change when later data are cut off (no look-ahead).
Writes selftest.json."""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import core  # noqa: E402


def synthetic(seed, a, T=1500, N=300):
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range('2012-01-02', periods=T)
    fe = rng.normal(0, 0.04, N)  # each stock's own typical ratio
    x = np.zeros((T, N))
    for t in range(1, T):
        x[t] = 0.9 * x[t - 1] + rng.normal(0, 0.03, N)
    ratio = np.clip(0.5 + fe + x, 0.05, 0.95)
    tv = np.exp(rng.normal(14, 0.5, (T, N)))
    sv = tv * ratio
    roll = dict(window=10, min_periods=1)
    s10 = pd.DataFrame(sv).rolling(**roll).sum().values / pd.DataFrame(tv).rolling(**roll).sum().values
    z = (s10 - s10.mean(1, keepdims=True)) / s10.std(1, keepdims=True)
    drift = np.zeros((T, N))
    drift[2:] = -a * np.nan_to_num(z[:-2])  # the ratio known two days earlier moves the return
    mkt = rng.normal(0.0004, 0.01, T)
    r = mkt[:, None] + rng.normal(0, 0.015, (T, N)) + drift
    px = 50 * np.cumprod(1 + r, 0)
    P = {'dates': dates, 'ticks': np.array([f'S{i}' for i in range(N)]), 'ciks': np.arange(N).astype(str),
         'px': px, 'real': np.ones((T, N), bool), 'member': np.ones((T, N), bool),
         'med63': np.full((T, N), 2e8), 'spy': 100 * np.cumprod(1 + mkt), 'tbill': np.full(T, 2.0),
         'sv': sv.astype(np.float32), 'tv': tv.astype(np.float32)}
    return core.prepare(P)


def evaluate(P, test, cfg, paths=200):
    first = P['dates'][300]
    tr = core.rule_masks(P, test, cfg, first=first)
    t0 = tr[0][0]
    E, _ = core.run(P, [(t, lm, sm) for t, lm, sm, _ in tr])
    r, me = core.monthly(E, P, t0)
    if test in ('T2', 'T3'):
        b = core.bench_monthly(core.rf_index(P), P, t0)
    else:
        ix = core.index_masks(P, first=first)
        Eb, _ = core.run(P, [(t, lm, sm) for t, lm, sm, _ in ix])
        b = core.monthly(Eb, P, ix[0][0])[0][0]
    idx = core.block_index(len(b), reps=2000)
    c = core.compare(r[0], b, idx)
    rt = core.random_trades(tr, test, paths=paths)
    Er, _ = core.run(P, rt)
    rr, _ = core.monthly(Er, P, t0)
    gaps = (np.log1p(rr) - np.log1p(b)[None, :]).mean(1)
    c['position'] = core.position(c['gap_month'], gaps)
    c['random_median_gap_year'] = float(np.median(gaps) * 12)
    return c


def main():
    out = {}
    P = synthetic(1, a=0.0003)
    for test, cfg in [('T2', dict(L=10, kind='weekly', dir='high_bad')),
                      ('T5', dict(L=10, kind='weekly', dir='high_bad', N=20)),
                      ('T1', dict(L=10, kind='weekly', dir='high_bad'))]:
        out[f'planted_{test}'] = evaluate(P, test, cfg)
        print('planted', test, {k: round(v, 4) for k, v in out[f'planted_{test}'].items()}, flush=True)
    rows = []
    for seed in range(2, 22):
        P = synthetic(seed, a=0.0)
        for test, cfg in [('T2', dict(L=10, kind='weekly', dir='high_bad')),
                          ('T4', dict(L=5, kind='monthly', dir='high_bad', N=20))]:
            c = evaluate(P, test, cfg)
            rows.append([seed, test, round(c['gap_year'], 4), round(c['p_centred'], 4), round(c['position'], 3)])
            print('null', rows[-1], flush=True)
    out['null_runs'] = {'cols': ['seed', 'test', 'gap a year', 'P centred', 'position'], 'rows': rows}
    out['null_mean_position'] = float(np.mean([r[4] for r in rows]))
    out['null_passes'] = int(sum(r[3] < 0.01 and r[4] < 0.01 for r in rows))
    # (3) look-ahead: the signal on day s from a panel cut right after s equals the signal from the full panel
    P = synthetic(11, a=0.0)
    s = 900
    Q = {k: (v[:s + 2] if isinstance(v, np.ndarray) and v.ndim >= 1 and len(v) == len(P['dates']) else v)
         for k, v in P.items() if k in core.FIELDS or k in ('dates', 'ticks', 'ciks')}
    Q['dates'] = P['dates'][:s + 2]
    Q = core.prepare(Q)
    same = all(np.allclose(f(P, s, L), f(Q, s, L), equal_nan=True) for f in (core.level, core.jump) for L in core.LS)
    out['no_lookahead'] = bool(same)
    print('no look-ahead:', same, ' null mean position:', round(out['null_mean_position'], 3),
          ' null passes:', out['null_passes'], flush=True)
    json.dump(out, open(common.HERE + 'selftest.json', 'w'), indent=1)


if __name__ == '__main__':
    main()
