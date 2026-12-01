"""The five frozen rules (PLAN.md sections 5-8): fitting events first, then the scored events once.

Usage: analysis.py fit    -> fit_results.json (fitting events: coverage, the jump, the drift, the five rules)
       analysis.py score  -> results.json and trades_V*.csv.gz (scored events, once)
Reads events.csv.gz, the boundary in frozen.json, the scratch price panel and SPY's dividends.
"""
import csv
import gzip
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
import common  # noqa: E402
import core  # noqa: E402

VARIANTS = {  # name: (universe, hold, filter, entry delay)
    'V1': ('act', 252, 'all', 0), 'V2': ('act', 126, 'all', 0), 'V3': ('all', 252, 'all', 0),
    'V4': ('act', 252, 'small', 0), 'V5': ('act', 252, 'all', 5)}
CONTEXT = {'ALL_6m': ('all', 126, 'all', 0), 'ACT_large_12m': ('act', 252, 'large', 0),
           'ACT_groupA_12m': ('act', 252, 'groupA', 0), 'ACT_3m': ('act', 63, 'all', 0),
           'ALL_3m': ('all', 63, 'all', 0)}


def load():
    z = np.load(common.raw('work', 'panel.npz'))
    P = core.Panel(z)
    spy_tr = spy_total_return(P)
    ev = list(csv.DictReader(gzip.open(common.HERE + 'events.csv.gz', 'rt')))
    return P, spy_tr, ev


# SPY's approximate dividend yield by calendar year (trailing distributions / price, rounded; public fund data).
# Amendment 5: Nasdaq has no dividend history for SPY (an NYSE Arca fund) and Yahoo refused requests, so SPY's
# dividends accrue daily at these yields (about 0.1-0.2% a month) for the stricter SPY check.
SPY_YIELD = {2004: 0.017, 2005: 0.017, 2006: 0.018, 2007: 0.018, 2008: 0.022, 2009: 0.022, 2010: 0.019, 2011: 0.020,
             2012: 0.021, 2013: 0.019, 2014: 0.019, 2015: 0.021, 2016: 0.021, 2017: 0.019, 2018: 0.019, 2019: 0.019,
             2020: 0.017, 2021: 0.013, 2022: 0.015, 2023: 0.015, 2024: 0.013, 2025: 0.012, 2026: 0.011}


def spy_total_return(P):
    """SPY's price index with its dividends added (accrued daily at the yearly yield above)."""
    y = np.array([SPY_YIELD[int(c) // 10000] for c in P.cal])
    f = np.ones(P.nd)
    f[1:] = 1 + y[1:] / 252
    return P.spy * np.cumprod(f)


def day0(P, accepted_ny, file_date):
    """Entry index (PLAN.md 3d) and the index of the last close before the filing was accepted."""
    cal = P.cal
    if accepted_ny:
        d = int(accepted_ny[:10].replace('-', ''))
        hm = accepted_ny[11:16]
        i = int(np.searchsorted(cal, d))
        trading = i < len(cal) and cal[i] == d
        t0 = i if (trading and hm < '15:30') else (i + 1 if trading else i)
        pre = i if (trading and hm >= '16:00') else i - 1
    else:
        d = int(file_date.replace('-', ''))
        i = int(np.searchsorted(cal, d))
        trading = i < len(cal) and cal[i] == d
        t0 = i + 1 if trading else i
        pre = i if trading else i - 1
    return t0, pre


def event_rows(P, ev, universe):
    """Every event of a universe with its entry index and the matched price column (or why none)."""
    out = []
    for e in ev:
        if e['ev_' + universe] != '1':
            continue
        t0, pre = day0(P, e['accepted_ny'], e['file_date'])
        r = {'e': e, 't0': t0, 'pre': pre, 'j': -1, 'why': ''}
        if not e['tickers']:
            r['why'] = 'no_ticker'
        elif t0 >= P.nd:
            r['why'] = 'after_data'
        else:
            for tk in e['tickers'].split(','):
                j = P.col.get(tk.strip().upper())
                if j is not None and P.T[t0, j]:
                    r['j'] = j
                    break
            if r['j'] < 0:
                anyj = [P.col.get(tk.strip().upper()) for tk in e['tickers'].split(',')]
                r['why'] = 'no_series' if all(x is None for x in anyj) else 'series_misses_day0'
            elif not P.eligible(t0, r['j']):
                r['why'] = 'below_floor_or_short_history'
        out.append(r)
    return out


def trades_for(P, rows, hold, filt, delay, boundary, period):
    """Trade (t0, j) arrays for one rule and period. Period is set by the event's day 0."""
    t0s, js, keep = [], [], []
    bidx = int(np.searchsorted(P.cal, boundary))
    for r in rows:
        if r['why'] or r['j'] < 0:
            continue
        t0, j = r['t0'] + delay, r['j']
        if t0 + hold > P.nd - 1:
            continue
        if (period == 'fit') != (r['t0'] < bidx):
            continue
        if period == 'fit' and P.cal[r['t0']] < 20050103:
            continue
        if not P.eligible(t0, j):
            continue
        dv = P.DV[t0, j]
        if filt == 'small' and dv >= core.SMALL:
            continue
        if filt == 'large' and dv < core.SMALL:
            continue
        if filt == 'groupA' and r['e']['act_group'] != 'A':
            continue
        t0s.append(t0)
        js.append(j)
        keep.append(r)
    return np.array(t0s, dtype=np.int64), np.array(js, dtype=np.int64), keep


def summarize(P, res, hold, keep, unc=None):
    n = len(res['t0'])
    if n == 0:
        return {'trades': 0}
    L = max(1, hold // 21)
    e_spy = res['m_port'] - res['m_spy']
    e_tr = res['m_port'] - res['m_spy_tr']
    e_null = res['m_port'] - res['m_null']
    years = (P.cal[res['t0'].max()] // 10000 - P.cal[res['t0'].min()] // 10000) + 1
    open_now = np.bincount(np.concatenate([np.arange(a, b + 1) for a, b in zip(res['t0'], res['t1'])]),
                           minlength=P.nd)
    act = open_now[open_now > 0]
    out = {
        'trades': n, 'trades_a_year': round(n / years, 1), 'months': len(res['months']),
        'positions_open_mean': round(float(act.mean()), 1), 'positions_open_max': int(act.max()),
        'mean_net': float(np.mean(res['net'])), 'median_net': float(np.median(res['net'])),
        'mean_gross': float(np.mean(res['gross'])), 'mean_spy': float(np.mean(res['spy'])),
        'mean_null': float(np.mean(res['null_net'])), 'share_beat_spy': float(np.mean(res['net'] > res['spy'])),
        'trade_excess_spy': float(np.mean(res['net'] - res['spy'])),
        'trade_excess_null': float(np.mean(res['net'] - res['null_net'])),
        'month_excess_spy': float(np.mean(e_spy)), 'P_spy': core.mbb_p(e_spy, L),
        'month_excess_spy_tr': float(np.mean(e_tr)), 'P_spy_tr': core.mbb_p(e_tr, L),
        'month_excess_null': float(np.mean(e_null)), 'P_null': core.mbb_p(e_null, L),
        'port_month_mean': float(np.mean(res['m_port'])), 'spy_month_mean': float(np.mean(res['m_spy'])),
        'null_month_mean': float(np.mean(res['m_null'])),
        'port_growth_a_year': float(np.prod(1 + res['m_port']) ** (12 / len(res['months'])) - 1),
        'spy_growth_a_year': float(np.prod(1 + res['m_spy']) ** (12 / len(res['months'])) - 1),
        'null_growth_a_year': float(np.prod(1 + res['m_null']) ** (12 / len(res['months'])) - 1),
        'first_entry': int(P.cal[res['t0'].min()]), 'last_entry': int(P.cal[res['t0'].max()]),
    }
    # per-trade block bootstrap over entry months (context only)
    mk = P.month[res['t0']]
    allm = np.unique(P.month[(P.month >= mk.min()) & (P.month <= mk.max())])
    for nm, x in (('spy', res['net'] - res['spy']), ('null', res['net'] - res['null_net'])):
        s = np.array([x[mk == m].sum() for m in allm])
        c = np.array([(mk == m).sum() for m in allm])
        out['trade_P_' + nm] = trade_boot(s, c, L)
    if unc is not None:
        out['uncentred_share'], out['uncentred_median_random'] = unc
    out['passes'] = bool(unc is not None and out['month_excess_spy'] > 0 and out['P_spy'] < 0.01
                         and out['month_excess_spy_tr'] > 0 and out['P_spy_tr'] < 0.01
                         and out['month_excess_null'] > 0 and out['P_null'] < 0.01 and unc[0] < 0.01)
    return out


def trade_boot(s, c, L, n=10000, seed=common.SEED):
    """Per-trade mean by moving blocks of entry months (sums and counts per month): share of means <= 0."""
    m = len(s)
    L = max(1, min(L, m))
    rng = np.random.default_rng(seed)
    nb = int(np.ceil(m / L))
    st = rng.integers(0, m - L + 1, size=(n, nb))
    idx = (st[:, :, None] + np.arange(L)[None, None, :]).reshape(n, -1)[:, :m]
    tot, cnt = s[idx].sum(1), c[idx].sum(1)
    return float(np.mean(np.where(cnt > 0, tot / np.maximum(cnt, 1), 0) <= 0))


def paths(P, spy_pr, res, rows_t0, pre):
    """Gross moves above SPY: the jump (pre-filing close -> day 0) and days -10..+5 from the close of day -11;
    and the drift from day 0 at +21, +63, +126, +252 (gross and net, vs SPY and the null)."""
    t0, j = res['t0'], res['j']
    out = {}
    jump = P.C[t0, j] / P.C[np.maximum(pre, 0), j] - spy_pr[t0] / spy_pr[np.maximum(pre, 0)]
    out['filing_jump_vs_spy_mean'] = float(np.nanmean(jump))
    out['filing_jump_vs_spy_median'] = float(np.nanmedian(jump))
    base = np.maximum(t0 - 11, 0)
    for k in range(-10, 6):
        tt = np.minimum(t0 + k, P.nd - 1)
        x = P.C[tt, j] / P.C[base, j] - spy_pr[tt] / spy_pr[base]
        out[f'day{k:+d}'] = float(np.nanmean(x))
    vals, nv = res['vals'], res['null_vals']
    gross, _, _ = core.leg_paths(P, t0, j, vals.shape[1] - 1, with_cost=False)
    spy = core.spy_paths(spy_pr, t0, vals.shape[1] - 1, res['t1'])
    for k in (21, 63, 126, 252):
        if k < vals.shape[1]:
            out[f'+{k}_gross_vs_spy'] = float(np.nanmean(gross[:, k] - spy[:, k]))
            out[f'+{k}_net_vs_spy'] = float(np.nanmean(vals[:, k] - spy[:, k]))
            out[f'+{k}_net_vs_null'] = float(np.nanmean(vals[:, k] - nv[:, k]))
            out[f'+{k}_n'] = int(np.sum(np.isfinite(vals[:, k])))
    return out


def coverage(P, rows_all, rows_act, boundary):
    out = {}
    for u, rows in (('all', rows_all), ('act', rows_act)):
        by = {}
        for r in rows:
            y = r['e']['file_date'][:4]
            d = by.setdefault(y, {'events': 0, 'no_ticker': 0, 'no_series': 0, 'series_misses_day0': 0,
                                  'below_floor_or_short_history': 0, 'after_data': 0, 'priced_eligible': 0})
            d['events'] += 1
            d[r['why'] or 'priced_eligible'] += 1
        out[u] = by
    return out


def run(period):
    P, spy_tr, ev = load()
    fz = json.load(open(common.HERE + 'frozen.json'))
    boundary = int(fz['boundary'].replace('-', ''))
    rows = {u: event_rows(P, ev, u) for u in ('all', 'act')}
    res_all = {'period': period, 'boundary': fz['boundary']}
    if period == 'fit':
        res_all['coverage'] = coverage(P, rows['all'], rows['act'], boundary)
    rng = np.random.default_rng(common.SEED)
    specs = dict(VARIANTS)
    specs.update(CONTEXT)
    for name, (u, hold, filt, delay) in specs.items():
        t0, j, keep = trades_for(P, rows[u], hold, filt, delay, boundary, period)
        if len(t0) == 0:
            res_all[name] = {'trades': 0}
            continue
        res = core.build(P, (t0, j), hold, P.spy, spy_tr, rng)
        unc = None
        if name in VARIANTS and period == 'score':
            unc = core.uncentred(P, res, hold, P.spy, np.random.default_rng(common.SEED + 1))
        s = summarize(P, res, hold, keep, unc)
        if name in VARIANTS:
            st = core.build(P, (t0, j), hold, P.spy, spy_tr, np.random.default_rng(common.SEED), cost_mult=2.0)
            e = st['m_port'] - st['m_spy']
            s['stress_month_excess_spy'] = float(np.mean(e))
            s['stress_P_spy'] = core.mbb_p(e, max(1, hold // 21))
            s['stress_month_excess_null'] = float(np.mean(st['m_port'] - st['m_null']))
            s['stress_P_null'] = core.mbb_p(st['m_port'] - st['m_null'], max(1, hold // 21))
        if delay == 0 and hold == 252 and filt == 'all':
            s['paths'] = paths(P, P.spy, res, None, np.array([r['pre'] for r in keep]))
        res_all[name] = s
        print(name, period, {k: (round(v, 4) if isinstance(v, float) else v) for k, v in s.items()
                             if k in ('trades', 'mean_net', 'month_excess_spy', 'P_spy', 'month_excess_null',
                                      'P_null', 'uncentred_share', 'passes')}, flush=True)
        if period == 'score' and name in VARIANTS:
            with gzip.open(common.HERE + f'trades_{name}.csv.gz', 'wt', newline='') as f:
                w = csv.writer(f)
                w.writerow(['adsh', 'subject', 'ticker', 'activist', 'entry', 'exit', 'dv', 'net', 'spy', 'null_net'])
                for i, r in enumerate(keep):
                    w.writerow([r['e']['adsh'], r['e']['subject_name'], P.syms[j[i]], r['e']['activist'],
                                int(P.cal[t0[i]]), int(P.cal[res['t1'][i]]), round(float(P.DV[t0[i], j[i]])),
                                round(float(res['net'][i]), 5), round(float(res['spy'][i]), 5),
                                round(float(res['null_net'][i]), 5)])
        np.savez(common.raw('work', f'{period}_{name}.npz'), months=res['months'], m_port=res['m_port'],
                 m_spy=res['m_spy'], m_spy_tr=res['m_spy_tr'], m_null=res['m_null'], t0=t0, t1=res['t1'], j=j,
                 net=res['net'], spy=res['spy'], null_net=res['null_net'], gross=res['gross'])
    fn = 'fit_results.json' if period == 'fit' else 'results.json'
    json.dump(res_all, open(common.HERE + fn, 'w'), indent=1)


if __name__ == '__main__':
    run(sys.argv[1])
