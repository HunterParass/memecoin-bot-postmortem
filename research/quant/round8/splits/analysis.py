"""The split and buyback test itself (PLAN.md sections 5-8).

  analysis.py fit    fitting events only (entries 2004-2014): writes train_results.json and frozen.json (X)
  analysis.py score  scored events (entries from 2015), once, with X from frozen.json: writes results.json
Options: --panel PATH (default: scratch panel/panel.npz), --events PATH (default: repo events.csv).
"""
import argparse
import hashlib
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import core  # noqa: E402

VARIANTS = ['V1', 'V2', 'V3', 'V4', 'V5']
K = 5


def setup(panel_path, ev_path):
    p = core.load_panel(panel_path)
    ev = pd.read_csv(ev_path, dtype={'cik': str, 'adsh': str})
    col = {c: j for j, c in enumerate(p['ciks'])}
    di = {d: i for i, d in enumerate(p['dates'].strftime('%Y-%m-%d'))}
    ev['j'] = ev['cik'].map(col)
    ev['E'] = ev['entry_date'].map(di)
    ev['pre'] = ev['pre_date'].map(di)
    ev = ev[ev['j'].notna() & ev['E'].notna()].copy()
    ev['j'] = ev['j'].astype(int)
    ev['E'] = ev['E'].astype(int)
    ev['pre'] = ev['pre'].fillna(-1).astype(int)
    return p, ev


def evaluate(p, sel, H, which, rng, mult=1.0, uncentred=True, B=10000):
    """Per-trade results and summary for one selection in one window."""
    s = core.window(p, sel, H, which).sort_values(['E', 'j'], kind='stable')
    if len(s) == 0:
        return {'n': 0}, s, None
    j, E = s['j'].values, s['E'].values
    r = core.trade(p, j, E, E + H, mult)
    res = core.null_same(p, j, E, E + H, rng, mult=mult, keep=uncentred)
    null, lev = res[0], res[1]
    pools = res[2] if uncentred else None
    x_spy = r['net'] - r['spy']
    x_null = r['net'] - null
    months = core.month_int(p['dates'][E])
    if which == 'fit':
        lo = 2004 * 12
        hi = 2014 * 12 + 11
    else:
        lo = 2015 * 12
        hi = core.month_int(p['dates'][[p['T'] - 1 - H]])[0]
    years = (hi - lo + 1) / 12
    out = {'n': int(len(s)), 'trades_a_year': round(len(s) / years, 1), 'months': [int(lo), int(hi)],
           'mean_net': round(float(np.nanmean(r['net'])), 5), 'median_net': round(float(np.nanmedian(r['net'])), 5),
           'mean_gross': round(float(np.nanmean(r['gross'])), 5), 'mean_spy': round(float(np.nanmean(r['spy'])), 5),
           'mean_null_net': round(float(np.nanmean(null)), 5),
           'share_beat_spy': round(float(np.nanmean(x_spy > 0)), 4),
           'mean_cost_round_trip': round(float(np.nanmean(r['cE'] + r['cX'])), 5),
           'exited_early': int((r['Xe'] < E + H).sum()),
           'null_fallback_levels': {str(k): int((lev == k).sum()) for k in (0, 1, 2)},
           'earnings_release_share': round(float(s['earnings'].mean()), 4)}
    blk = core.BLOCK[H]
    for name, x in (('x_spy', x_spy), ('x_null', x_null)):
        m, P, q5, q95 = core.boot_p(months, x, lo, hi, rng, B=B, block=blk)
        out[name] = {'mean': round(m, 5), 'P': round(P, 4), 'boot_5': round(q5, 5), 'boot_95': round(q95, 5),
                     'median': round(float(np.nanmedian(x)), 5)}
    if uncentred:
        u, med = core.uncentred(pools, r['spy'], float(np.nanmean(x_spy)), rng)
        out['uncentred_share_random_at_least_as_good'] = round(u, 4)
        out['random_portfolio_median_x_spy'] = round(med, 5)
    per = s.assign(net=r['net'], gross=r['gross'], spy=r['spy'], null=null, x_spy=x_spy, x_null=x_null, Xe=r['Xe'],
                   cE=r['cE'], cX=r['cX'])
    return out, per, r


def passes(o):
    a, b = o.get('x_spy', {}), o.get('x_null', {})
    return bool(o.get('n', 0) > 0 and a['mean'] > 0 and b['mean'] > 0 and a['P'] < 0.05 / K and b['P'] < 0.05 / K)


def sha(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()[:16]


def fit(p, ev):
    rng = np.random.default_rng(core.SEED)
    res = {'note': 'fitting events: entries 2004-01-01 .. 2014-12-31', 'variants': {}, 'grid': {}}
    for v in ('V1', 'V2', 'V4'):
        o, _, _ = evaluate(p, core.select(ev, v), core.HOLD[v], 'fit', rng)
        res['variants'][v] = o
    b = ev[(ev['type'] == 'B') & (ev['eligible'] == 1)]
    fw = core.window(p, b, 252, 'fit')
    res['sized_fitting_buybacks'] = {'all': int(len(fw)), 'with_size': int(fw['size_pct'].notna().sum()),
                                     'by_year': fw.assign(y=p['dates'][fw['E'].values].year)
                                     .groupby('y')['size_pct'].apply(lambda s: [int(len(s)), int(s.notna().sum())])
                                     .to_dict()}
    best, cand = None, []
    for X in core.GRID:
        o, _, _ = evaluate(p, core.select(ev, 'V3', X), 252, 'fit', rng, uncentred=False)
        o5, _, _ = evaluate(p, core.select(ev, 'V5', X), 252, 'fit', rng, uncentred=False)
        res['grid'][str(X)] = {'V3': o, 'V5': o5}
        if o.get('n', 0) >= 30:
            cand.append((X, o['x_spy']['mean'], o['x_null']['mean']))
    pos = [c for c in cand if c[1] > 0 and c[2] > 0]
    pick = max(pos or cand, key=lambda c: c[2]) if cand else None
    X = pick[0] if pick else None
    res['X'] = X
    res['X_rule'] = ('highest mean excess over the null among X with >= 30 fitting events and both means > 0'
                     if pos else 'no X had both means > 0: highest mean excess over the null')
    res['variants']['V3'] = res['grid'][str(X)]['V3'] if X is not None else {}
    res['variants']['V5'] = res['grid'][str(X)]['V5'] if X is not None else {}
    json.dump(res, open(common.HERE + 'train_results.json', 'w'), indent=1)
    frozen = {'X_percent_of_market_value': X, 'k': K, 'bar': 'both means > 0, each P < 0.01',
              'events_csv_sha256_16': sha(common.HERE + 'events.csv'),
              'code_sha256_16': {f: sha(common.HERE + f) for f in ('core.py', 'analysis.py', 'events.py')}}
    json.dump(frozen, open(common.HERE + 'frozen.json', 'w'), indent=1)
    print(json.dumps({v: {k: res['variants'][v].get(k) for k in ('n', 'mean_net', 'x_spy', 'x_null')}
                      for v in res['variants']}, indent=1))
    print('grid', {x: (g['V3'].get('n'), g['V3'].get('x_spy', {}).get('mean'), g['V3'].get('x_null', {}).get('mean'))
                   for x, g in res['grid'].items()})
    print('X =', X, res['X_rule'])


def path_table(p, sel, rng, eras, horizons=(5, 21, 63, 126, 252)):
    """Mean gross move above SPY and above the null (20 random same-industry, same-size stocks) by era."""
    out = {}
    d = p['dates'][sel['E'].values]
    for name, lo, hi in eras:
        s = sel[(d >= lo) & (d <= hi)]
        row = {'n': int(len(s))}
        pre = s[s['pre'] >= 0]
        if len(pre):
            a = p['adj']
            stock = a[pre['E'].values, pre['j'].values] / a[pre['pre'].values, pre['j'].values] - 1
            spy = p['spy'][pre['E'].values] / p['spy'][pre['pre'].values] - 1
            row['announcement_x_spy'] = round(float(np.nanmean(stock - spy)), 5)
        for h in horizons:
            t = s[s['E'].values + h <= p['T'] - 1]
            if len(t) == 0:
                continue
            j, E = t['j'].values, t['E'].values
            r = core.trade(p, j, E, E + h, mult=0.0)
            nul, _ = core.null_same(p, j, E, E + h, rng, mult=0.0)
            row[f'+{h}'] = {'n': int(len(t)), 'x_spy': round(float(np.nanmean(r['gross'] - r['spy'])), 5),
                            'x_null': round(float(np.nanmean(r['gross'] - nul)), 5),
                            'share_above_spy': round(float(np.nanmean(r['gross'] > r['spy'])), 3)}
        out[name] = row
    return out


def score(p, ev):
    frozen = json.load(open(common.HERE + 'frozen.json'))
    X = frozen['X_percent_of_market_value']
    rng = np.random.default_rng(core.SEED + 1)
    res = {'X': X, 'variants': {}, 'fit': {}, 'stress': {}, 'context': {}}
    pers = {}
    for v in VARIANTS:
        H = core.HOLD[v]
        sel = core.select(ev, v, X)
        o, per, _ = evaluate(p, sel, H, 'score', rng)
        o['passes'] = passes(o)
        res['variants'][v] = o
        pers[v] = per
        of, _, _ = evaluate(p, sel, H, 'fit', rng, uncentred=False, B=2000)
        res['fit'][v] = of
        os_, _, _ = evaluate(p, sel, H, 'score', rng, mult=2.0, uncentred=False, B=2000)
        res['stress'][v] = {'mean_net': os_.get('mean_net'), 'x_spy': os_.get('x_spy'), 'x_null': os_.get('x_null')}
        # context: announcements outside earnings releases only
        o_ne, _, _ = evaluate(p, sel[sel['earnings'] == 0], H, 'score', rng, uncentred=False, B=2000)
        res['context'][v + '_not_in_earnings_release'] = {k: o_ne.get(k) for k in ('n', 'mean_net', 'x_spy', 'x_null')}
    # paths by era
    e = ev[ev['eligible'] == 1]
    res['paths'] = {'splits': path_table(p, e[e['type'] == 'S'], rng, core.ERAS),
                    'buybacks_all': path_table(p, e[e['type'] == 'B'], rng, core.ERAS),
                    f'buybacks_size_ge_{X}': path_table(p, e[(e['type'] == 'B') & (e['size_pct'] >= X)], rng,
                                                        core.ERAS)}
    # portfolios over the scored years
    cal = p['dates']
    s0 = int(cal.searchsorted(pd.Timestamp('2015-01-02')))
    s1 = p['T'] - 1
    res['portfolio'] = {}
    for v in VARIANTS:
        per = pers[v]
        if per is None or len(per) == 0:
            continue
        # all scored entries, including those whose exit would fall after the data end (open at the end)
        sel = core.select(ev, v, X)
        sel = sel[cal[sel['E'].values] >= pd.Timestamp('2015-01-01')]
        H = core.HOLD[v]
        j, E = sel['j'].values, sel['E'].values
        Xp = np.minimum(E + H, s1)
        r = core.trade(p, j, E, Xp)
        Xe = np.where(E + H > s1, s1 + 1, r['Xe'])  # still open at the end: no exit cost
        prio = np.where(sel['type'].values == 'S', 0.0, 1.0 + 1.0 / (1.0 + sel['size_pct'].fillna(-0.5).values))
        tr = {'j': j, 'E': E, 'Xe': Xe, 'cE': r['cE'], 'cX': r['cX'], 'prio': prio}
        rets, cnt = core.daily_portfolio(p, tr, s0, s1)
        d = cal[s0:s1 + 1]
        pf = core.perf(rets, d)
        pf['positions_open_mean'] = round(float(cnt.mean()), 1)
        pf['positions_open_max'] = int(cnt.max())
        vals, taken, skipped, held = core.slot_account(p, tr, s0, s1)
        sa = core.perf_values(vals, d)
        sa.update({'signals_taken': taken, 'signals_skipped': skipped, 'slots_used_mean': round(float(held.mean()), 1)})
        res['portfolio'][v] = {'equal_weight_all_open': pf, 'small_account_10_slots': sa}
    spy_r = p['spy'][s0 + 1:s1 + 1] / p['spy'][s0:s1] - 1
    res['portfolio']['SPY'] = core.perf(spy_r, cal[s0:s1 + 1])
    tb = p['irx'][s0:s1] / 100 / 252
    res['portfolio']['T-bills'] = core.perf(tb, cal[s0:s1 + 1])
    res['scored_span'] = [str(cal[s0].date()), str(cal[s1].date())]
    res['passes'] = [v for v in VARIANTS if res['variants'][v]['passes']]
    json.dump(res, open(common.HERE + 'results.json', 'w'), indent=1, default=float)
    for v in VARIANTS:
        pers[v].drop(columns=['desc'], errors='ignore').to_csv(common.HERE + f'trades_{v}.csv.gz', index=False,
                                                                 compression='gzip', float_format='%.6g')
    print(json.dumps({v: {k: res['variants'][v].get(k) for k in ('n', 'mean_net', 'x_spy', 'x_null', 'passes',
                                                                  'uncentred_share_random_at_least_as_good')}
                      for v in VARIANTS}, indent=1))
    print('passes', res['passes'])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('mode', choices=['fit', 'score'])
    ap.add_argument('--panel', default=common.S + 'panel/panel.npz')
    ap.add_argument('--events', default=common.HERE + 'events.csv')
    a = ap.parse_args()
    p, ev = setup(a.panel, a.events)
    if a.mode == 'fit':
        fit(p, ev)
    else:
        score(p, ev)


if __name__ == '__main__':
    main()
