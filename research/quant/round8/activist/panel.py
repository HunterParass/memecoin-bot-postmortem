"""The price panel (PLAN.md sections 2-3): every priced symbol on SPY's trading days, with the data rules applied.

Usage: panel.py  -> <scratch>/work/panel.npz (cal, syms, src, C close float32 forward-filled inside each series,
T traded-that-day bool, DV 63-day median dollar volume before each day float32) and prep_stats.json.
Nasdaq first; Yahoo only for symbols Nasdaq lacks (US currency only). Price-only (no dividends).
"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
import common  # noqa: E402


def load_series(src, sym):
    p = common.raw(src, sym.replace('/', '_') + '.npz')
    if not os.path.exists(p):
        return None
    z = np.load(p)
    return {k: z[k] for k in ('date', 'close', 'volume')}


def clean(d, stats):
    """Data rules: positive closes only; a one-day move beyond 10x up or down drops everything before it."""
    ok = np.isfinite(d['close']) & (d['close'] > 0)
    d = {k: v[ok] for k, v in d.items()}
    if len(d['close']) < 2:
        return d
    r = d['close'][1:] / d['close'][:-1]
    bad = np.where((r > 10) | (r < 0.1))[0]
    if len(bad):
        stats['stitch_cut'] += 1
        cut = bad[-1] + 1
        d = {k: v[cut:] for k, v in d.items()}
    if len(d['close']) > 1:
        r = d['close'][1:] / d['close'][:-1] - 1
        stats['moves_over_50pct'] += int(np.sum(np.abs(r) > 0.5))
    return d


def main():
    spy = load_series('nasdaq', 'SPY')
    cal = spy['date'][(spy['date'] >= 20040101) & (spy['date'] <= 20261130)].astype(np.int32)
    nmeta = [json.loads(x) for x in open(common.raw('nasdaq', 'meta.jsonl'))]
    ymeta = [json.loads(x) for x in open(common.raw('yahoo', 'meta.jsonl'))] if os.path.exists(
        common.raw('yahoo', 'meta.jsonl')) else []
    have = {}  # SEC-style symbol (class shares with '-') -> (source, symbol as fetched)
    for m in nmeta:
        if m.get('n', 0) > 0 and m['symbol'] != 'SPY':
            have[m['symbol'].replace('/', '-')] = ('nasdaq', m['symbol'])
    for m in ymeta:
        if (m.get('n', 0) > 0 and m['symbol'] not in have and m.get('currency') == 'USD'
                and m.get('itype') == 'EQUITY'):
            have[m['symbol']] = ('yahoo', m['symbol'])
    syms = ['SPY'] + sorted(have)
    src = ['nasdaq'] + [have[s][0] for s in syms[1:]]
    fetched = ['SPY'] + [have[s][1] for s in syms[1:]]
    nd, ns = len(cal), len(syms)
    C = np.full((nd, ns), np.nan, dtype=np.float32)
    T = np.zeros((nd, ns), dtype=bool)
    DV = np.full((nd, ns), np.nan, dtype=np.float32)
    stats = {'symbols': ns, 'nasdaq': src.count('nasdaq'), 'yahoo': src.count('yahoo'), 'stitch_cut': 0,
             'moves_over_50pct': 0, 'empty_after_rules': 0}
    pos = {d: i for i, d in enumerate(cal)}
    for j, (s, sc) in enumerate(zip(fetched, src)):
        d = load_series(sc, s)
        d = clean(d, stats)
        idx = np.array([pos.get(int(x), -1) for x in d['date']])
        keep = idx >= 0
        if keep.sum() == 0:
            stats['empty_after_rules'] += 1
            continue
        idx, c, v = idx[keep], d['close'][keep], d['volume'][keep]
        col = np.full(nd, np.nan)
        col[idx] = c
        T[idx, j] = True
        first, last = idx.min(), idx.max()
        C[first:last + 1, j] = pd.Series(col[first:last + 1]).ffill().values
        dv = np.full(nd, np.nan)
        good = np.isfinite(v) & (v > 0)
        dv[idx[good]] = c[good] * v[good]
        med = pd.Series(dv).rolling(63, min_periods=40).median().shift(1).values
        DV[:, j] = med
        DV[last + 1:, j] = np.nan
        if j % 1000 == 0:
            print(j, ns, flush=True)
    np.savez(common.raw('work', 'panel.npz'), cal=cal, syms=np.array(syms), src=np.array(src), C=C, T=T, DV=DV)
    json.dump(stats, open(common.HERE + 'prep_stats.json', 'w'), indent=1)
    print(stats)


if __name__ == '__main__':
    main()
