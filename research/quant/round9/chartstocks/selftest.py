"""Synthetic self-test before any real price (PLAN.md section 10, item 6). Writes selftest.json.

1. No look-ahead: cutting a series at day D gives the same detections up to D.
2. No signal: on random walks the tests' positions among the random-entry nulls average about 0.5, and the bar is
   rarely met.
3. A planted signal (after bullish patterns +0.3% a day for 5 days, after bearish ones -0.3%) is found.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)) + '/'
sys.path.insert(0, HERE)
import common  # noqa: E402,F401  (sets one thread)
import core  # noqa: E402
import patterns as PT  # noqa: E402

N_ST, T = 80, 2520
BULL = {'IHS', 'DBOT', 'BBOT'}
BEAR = {'HS', 'DTOP', 'BTOP'}


def make_panel(lr):
    """A panel from a T x N matrix of daily log returns (last 3 columns = ETFs); every stock a member, all real."""
    px = 30 * np.exp(np.cumsum(lr, 0))
    n = lr.shape[1]
    dates = np.busday_offset(np.datetime64('2010-01-04'), np.arange(T), roll='forward')
    is_etf = np.arange(n) >= n - 3
    return core.Panel(dates, px, np.ones_like(px, bool), np.ones_like(px, bool),
                      np.full(px.shape, 1e9, np.float32), is_etf, np.full(T, 0.0001))


def detect_all(P):
    cols, Ds, pats, ups, los = [], [], [], [], []
    for j in range(P.N):
        for (D, name, up, lo) in PT.detect(P.px[:, j]):
            cols.append(j)
            Ds.append(D)
            pats.append(PT.NAMES.index(name))
            ups.append(up)
            los.append(lo)
    return {'col': np.array(cols), 'D': np.array(Ds), 'pat': np.array(pats), 'up': np.array(ups),
            'lo': np.array(los)}


def main():
    res = {}
    rng = np.random.default_rng(common.SEED)
    # 1. look-ahead
    px = 30 * np.exp(np.cumsum(rng.normal(0.0003, 0.02, 800)))
    full = PT.detect(px)
    same = True
    for D in [200, 333, 500, 650]:
        cut = [d for d in PT.detect(px[:D + 1])]
        if sorted(cut) != sorted(d for d in full if d[0] <= D):
            same = False
    res['no_lookahead'] = same
    print('no look-ahead:', same, flush=True)

    # 2. no signal
    e_mid = T // 2
    pos = {t: [] for t in core.TESTS}
    passes = {t: 0 for t in core.TESTS}
    for rep in range(12):
        lr = rng.normal(0.0003, 0.018, (T, N_ST + 3))
        lr[0] = 0
        P = make_panel(lr)
        det = detect_all(P)
        for t in core.TESTS:
            o, tr, r = core.evaluate(P, det, t, 5, e_mid, T - 1, seed=rep, n_paths=200, n_boot=2000, extras=False)
            pos[t].append(o['null_same_stock_share_at_least_as_good'])
            passes[t] += o['passes']
        print('no-signal rep', rep, {t: round(pos[t][-1], 2) for t in pos}, flush=True)
    res['no_signal'] = {'reps': 12, 'mean_position': {t: float(np.mean(v)) for t, v in pos.items()},
                        'passes': passes, 'note': 'position = share of random-entry paths at least as good'}

    # 3. planted signal
    lr = rng.normal(0.0003, 0.018, (T, N_ST + 3))
    lr[0] = 0
    det0 = detect_all(make_panel(lr))
    for j, D, k in zip(det0['col'], det0['D'], det0['pat']):
        name = PT.NAMES[k]
        if name in BULL or name in BEAR:
            lr[D + 2:D + 7, j] += 0.003 if name in BULL else -0.003
    P = make_panel(lr)
    det = detect_all(P)
    planted = {}
    for t in ['T1', 'T2', 'T4', 'T5']:
        o, tr, r = core.evaluate(P, det, t, 5, e_mid, T - 1, seed=99, n_paths=200, n_boot=2000, extras=False)
        planted[t] = {'P_beats_holding': o['P_beats_holding'],
                      'null_share_at_least_as_good': o['null_same_stock_share_at_least_as_good'],
                      'growth_a_year': o['strategy']['growth_a_year'],
                      'benchmark_growth': o['benchmark']['growth_a_year'], 'passes': o['passes'], 'trades': o['trades']}
        print('planted', t, planted[t], flush=True)
    res['planted'] = planted
    json.dump(res, open(HERE + 'selftest.json', 'w'), indent=1)


if __name__ == '__main__':
    main()
