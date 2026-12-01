"""The one scoring run on the scored events (PLAN.md section 8): T1-T5, the context variant, the cost stress, the
average path, the $2,000 accounts and the comparisons. Refuses to run unless the frozen files match frozen.json.
Writes results.json.

Usage: nice -n 10 python -I score.py"""
import datetime as dt
import glob
import hashlib
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import core  # noqa: E402
import study  # noqa: E402

FROZEN = ('core.py', 'study.py', 'score.py', 'matched.csv', 'pool.csv', 'candidates.csv')


def digest():
    return {f: hashlib.sha256(open(common.HERE + f, 'rb').read()).hexdigest()[:16] for f in FROZEN}


def clean(d):
    return {k: v for k, v in d.items() if not k.startswith('_')}


def coinbase(pair):
    px = {}
    for p in glob.glob(common.S + f'coinbase/{pair}_*.json'):
        for c in json.load(open(p)):
            px[dt.datetime.utcfromtimestamp(c[0]).date().isoformat()] = c[4]
    return px


def main(D=None, out='results.json'):
    """The scoring run. `D` and `out` are only for dryrun.py (a fit-years copy of the data, nothing written here)."""
    if D is None:
        fz = json.load(open(common.HERE + 'frozen.json'))
        if fz['digest'] != digest():
            sys.exit('frozen files changed since frozen.json: ' + json.dumps(digest()))
        D = study.Data()
    fit = json.load(open(common.HERE + 'fit_results.json'))
    cal = D.cal
    res = {'digest': digest(), 'path': study.path_table(D, 'scored')}
    pos_by = {}
    for v in study.VARIANTS:
        r, pos = study.summarize(D, 'scored', v)
        pos_by[v] = (r, pos)
        res[v] = clean(r)
        print(v, json.dumps({k: res[v][k] for k in ('positions', 'months', 'mean_month', 'excess_SPY', 'excess_IWM',
                                                     'null', 'trade_mean', 'passes') if k in res[v]}), flush=True)
    # T5: the spin-off ETF over the scored months (from the month of the first scored day 1)
    m0 = min(cal.month_of[e['d1']] for e in D.events if e['period'] == 'scored')
    ms = np.arange(m0, len(cal.months))
    ends = cal.month_end
    t5 = {'first_month': str(cal.months[m0]), 'months': int(len(ms))}
    mret = {}
    for b in ('CSD', 'SPY', 'IWM', 'IJH'):
        c = D.bench[b]
        mret[b] = np.array([c[ends[m]] / c[ends[m - 1]] - 1 for m in ms])
        t5[f'growth_{b}'] = core.growth(mret[b])
    for b in ('SPY', 'IWM'):
        x = mret['CSD'] - mret[b]
        ex = {}
        for bl in (6, 3, 12):
            p, pu, obs = core.block_boot(x, block=bl)
            ex[f'b{bl}'] = {'mean': obs, 'P': p, 'P_uncentred': pu, 'P_bar': max(p, pu)}
        t5[f'excess_{b}'] = ex
    t5['passes'] = bool(all(t5[f'excess_{b}']['b6']['mean'] > 0 and t5[f'excess_{b}']['b6']['P_bar'] < 0.01
                            for b in ('SPY', 'IWM')))
    t5['max_drawdown'] = core.max_drawdown(mret['CSD'])
    t5['max_drawdown_SPY'] = core.max_drawdown(mret['SPY'])
    res['T5'] = t5
    print('T5', json.dumps(t5), flush=True)
    # CSD over its whole life (context)
    c = D.bench['CSD']
    i0 = int(np.nonzero(~np.isnan(c))[0][0])
    res['CSD_life'] = {'start': str(cal.dates[i0]), 'growth_CSD': float(c[-1] / c[i0]),
                       'growth_SPY': float(D.bench['SPY'][-1] / D.bench['SPY'][i0]),
                       'growth_IWM': float(D.bench['IWM'][-1] / D.bench['IWM'][i0])}
    # $2,000 accounts (scored months of each variant)
    acc = {}
    for v in ('T1', 'T2', 'T3', 'T4', 'C6'):
        r, pos = pos_by[v]
        M = max(1.0, fit[v]['open_positions_mean'])
        first_m = cal.months.tolist().index(r['first_month'])
        final, nmean, nmax = study.account_bh(D, pos, M, first_m)
        acc[v] = {'M_from_fit': M, 'buy_and_hold_final': final, 'open_mean': nmean, 'open_max': nmax,
                  'monthly_portfolio_final': 2000 * r['growth_monthly_portfolio'],
                  'per_position_dollars': 2000 / M}
        # share of entries whose share price was above the per-position amount (whole shares impossible)
        acc[v]['share_price_above_slice'] = float(np.mean([p['c'][p['e']] > 2000 / M for p in pos]))
    res['accounts'] = acc
    # cost stress: every stock cost doubled (no verdict)
    D.cost_mult = 2.0
    res['cost_x2'] = {}
    for v in ('T1', 'T2', 'T3', 'T4'):
        r, _ = study.summarize(D, 'scored', v, null=False)
        res['cost_x2'][v] = {'mean_month': r['mean_month'], 'excess_SPY': r['excess_SPY'],
                             'excess_IWM': r['excess_IWM'], 'trade_mean': r.get('trade_mean')}
    D.cost_mult = 1.0
    # comparisons over the scored months (from the end of the month before the first scored day 1)
    i0 = ends[m0 - 1]
    d0, d1 = str(cal.dates[i0]), str(cal.dates[-1])
    years = (dt.date.fromisoformat(d1) - dt.date.fromisoformat(d0)).days / 365.25
    comp = {'start': d0, 'end': d1, 'years': years}
    for b in ('SPY', 'IWM', 'IJH', 'CSD'):
        comp[b] = 2000 * float(D.bench[b][-1] / D.bench[b][i0])
    comp['T-bills'] = 2000 * float(np.prod(1 + D.tbill[i0 + 1:]))
    btc, sol = coinbase('BTC-USD'), coinbase('SOL-USD')
    if d0 in btc and d1 in btc:
        comp['BTC'] = 2000 * btc[d1] / btc[d0]
    s0 = d0 if d0 in sol else min(sol)
    if d1 in sol and s0 < d1:
        comp['SOL_from'] = s0
        comp['SOL'] = 2000 * sol[d1] / sol[s0]
        ys = (dt.date.fromisoformat(d1) - dt.date.fromisoformat(s0)).days / 365.25
        comp['SOL_staked_5pct'] = comp['SOL'] * 1.05 ** ys
    comp['memecoin_rule_20_trades'] = 2000 * 0.95 ** 20
    res['comparisons'] = comp
    json.dump(res, open(out, 'w'), indent=1, default=float)
    print(json.dumps(comp, indent=1))


if __name__ == '__main__':
    main(out=common.HERE + 'results.json')
