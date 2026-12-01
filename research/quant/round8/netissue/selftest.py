"""Synthetic self-test before any real return (PLAN.md section 8, item 7). Writes selftest.json.

1. A panel with a planted issuance effect (shrinkers drift up, issuers down): V2 and V4 must find it (P < 0.0125
   and fewer than 1.25% of random paths as good).
2. Panels with no effect: the rules must not pass, and their positions among random paths should average ~0.5.
3. The random null adds as many names at each trade as the rule does."""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import core  # noqa: E402


def fake_panel(seed, effect):
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range('2014-01-01', '2021-12-31')
    T, N = len(dates), 250
    P = {'dates': dates, 'ticks': np.array([f'S{j}' for j in range(N)]), 'ciks': np.array([f'{j:010d}' for j in
                                                                                        range(N)])}
    P['src'] = np.array(['N'] * N)
    # Issuance: a persistent stock trait plus monthly noise.
    trait = rng.normal(0, 1, N)
    z = np.full((T, N), np.nan)
    s = pd.Series(np.arange(T), index=dates)
    me = np.sort(s.groupby([dates.year, dates.month]).last().values)
    zz = trait.copy()
    for i in me:
        zz = 0.9 * zz + 0.1 * trait + 0.3 * rng.normal(0, 1, N)
        z[i] = zz
    # Daily returns: market + noise + drift against issuance (known at the month-end, used the month after).
    mkt = rng.normal(0.0004, 0.01, T)
    eps = rng.normal(0, 0.018, (T, N))
    drift = np.zeros((T, N))
    k = np.searchsorted(me, np.arange(T), side='left') - 1
    ok = k >= 0
    drift[ok] = -effect * z[me[k[ok]]]
    r = mkt[:, None] + eps + drift
    px = 50 * np.cumprod(1 + r, axis=0)
    P['px'] = px
    P['real'] = np.ones((T, N), bool)
    P['member'] = np.ones((T, N), bool)
    P['med63'] = np.full((T, N), 1e9, np.float32)
    P['ydiv'] = np.zeros((T, N), np.float32)
    P['spy'] = 100 * np.cumprod(1 + mkt)
    P['spy_tr'] = P['spy']
    P['rsp'] = P['spy']
    P['rsp_tr'] = P['spy']
    P['tbill'] = np.full(T, 2.0)
    P['i12'] = z
    P['i36'] = z
    return core.prepare(P)


def evaluate(P, variant, paths=300):
    d0 = int(P['me'][0])
    sel, short, ew, fifth = core.selections(P, variant, 'i12', 'monthly', d0, n=20)
    t0 = sel[0][0]
    V, _ = core.run(P, sel)
    r, _ = core.monthly(V, P, t0)
    Ve, _ = core.run(P, ew)
    e, _ = core.monthly(Ve, P, t0)
    idx = core.block_index(len(r[0]), reps=2000)
    if variant == 'V4':
        Vs, _ = core.run(P, short)
        s, _ = core.monthly(Vs, P, t0)
        x = r[0] - s[0] - core.BORROW / 12
        test = core.spread_test(x, idx)
        L = core.random_sets(P, sel, [len(c) for _, c in sel], paths=paths)
        Sh = core.random_sets(P, short, [len(c) for _, c in short], paths=paths, exclude=L)
        rl, _ = core.monthly(core.run(P, L)[0], P, t0)
        rs, _ = core.monthly(core.run(P, Sh)[0], P, t0)
        nx = (rl - rs - core.BORROW / 12).mean(1)
        pos = float((nx >= x.mean()).mean())
        reps_ok = core.added([(t, H[0]) for t, H in L]) == core.added(sel)
        return {'p': test['p'], 'mean_year': test['mean_year'], 'null_position': pos, 'added_match': reps_ok}
    test = core.gap_test(r[0], e[0], idx)
    R = core.random_sets(P, sel, [len(c) for _, c in sel], paths=paths)
    rr, _ = core.monthly(core.run(P, R)[0], P, t0)
    pos = float((np.log1p(rr).mean(1) >= core.growth(r[0])).mean())
    reps_ok = all(core.added([(t, H[p]) for t, H in R]) == core.added(sel) for p in range(5))
    return {'p': test['p'], 'gap_year': test['gap_year'], 'null_position': pos, 'added_match': reps_ok}


def main():
    out = {'planted': {}, 'none': []}
    P = fake_panel(1, 0.00015)
    for v in ('V2', 'V4'):
        out['planted'][v] = evaluate(P, v)
    for sd in range(2, 10):
        P = fake_panel(sd, 0.0)
        out['none'].append({v: evaluate(P, v, paths=200) for v in ('V2', 'V4')})
    pos = [x[v]['null_position'] for x in out['none'] for v in ('V2', 'V4')]
    fp = [x[v]['p'] < core.ALPHA and x[v]['null_position'] < core.ALPHA for x in out['none'] for v in ('V2', 'V4')]
    out['none_mean_position'] = float(np.mean(pos))
    out['none_false_passes'] = int(sum(fp))
    pl = out['planted']
    out['PASS'] = bool(all(pl[v]['p'] < core.ALPHA and pl[v]['null_position'] < core.ALPHA and pl[v]['added_match']
                           for v in pl) and out['none_false_passes'] == 0)
    json.dump(out, open(common.HERE + 'selftest.json', 'w'), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
