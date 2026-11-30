"""The PEAD test itself (PLAN.md sections 3-8).

  analysis.py fit    fitting years only (trades that exit by 2016-12-30): writes train_results.json, frozen.json
  analysis.py score  scored years (entries from 2017-01-03), once: writes results.json
Options: --panel PATH (default: scratch panel/panel.npz), --ann PATH (default: repo announcements.csv.gz).
"""
import argparse
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core  # noqa: E402

S = '/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r8pead/'
HERE = os.path.dirname(os.path.abspath(__file__)) + '/'
FIT_END, SCORE_START = '2016-12-30', '2017-01-03'


def setup(panel_path, ann_path):
    p = core.load_panel(panel_path)
    ann = pd.read_csv(ann_path, dtype={'cik': str})
    col = {c: j for j, c in enumerate(p['ciks'])}
    ann['J'] = ann['cik'].map(col)
    ann = ann[ann['J'].notna()].copy()
    ann['J'] = ann['J'].astype(int)
    di = {d: i for i, d in enumerate(p['dates'].strftime('%Y-%m-%d'))}
    ann['F'] = ann['F_date'].map(di)
    ann['L'] = ann['L_date'].map(di)
    ann_days = {}
    for j, L in zip(ann['J'].values, ann['L'].values):
        ann_days.setdefault(int(j), []).append(int(L))
    el = ann[ann['eligible'] == 1].copy()
    dec, t10, t5, nwin = core.rolling_ranks(el['L'].values + 1, p['dates'], el['ear'].values)
    el['decile'], el['top10'], el['top5'], el['nwin'] = dec, t10, t5, nwin
    el = el[el['decile'] > 0].copy()
    el['E'] = el['L'] + 2
    return p, el, ann_days


def period_bounds(p, which):
    d = p['dates']
    if which == 'fit':
        return 0, int(d.searchsorted(pd.Timestamp(FIT_END), side='right') - 1)
    return int(d.searchsorted(pd.Timestamp(SCORE_START))), p['T'] - 1


def month_int(dates):
    return (dates.year * 12 + dates.month - 1).values


def stats_block(p, sel, X, rng, ann_days, H, mult=1.0, with_days=True):
    """Trades for one selection: returns per-trade arrays and summary stats with bootstrap P values."""
    order = np.argsort(sel['E'].values, kind='stable')
    s = sel.iloc[order]
    j, E = s['J'].values, s['E'].values
    Xp = E + H
    r = core.trade(p, j, E, Xp, mult)
    null, lev = core.null_same(p, j, E, Xp, rng, mult=mult)
    days = core.null_days(p, j, E, H, ann_days, rng, mult=mult) if with_days else np.full(len(j), np.nan)
    x_spy = r['net'] - r['spy']
    x_null = r['net'] - null
    x_days = x_spy - days
    return s, r, x_spy, x_null, x_days, lev


def summarize(p, s, r, x_spy, x_null, x_days, lev, m_lo, m_hi, rng):
    months = month_int(p['dates'][s['E'].values])
    years = (m_hi - m_lo + 1) / 12
    out = {'n': int(len(s)), 'trades_a_year': round(len(s) / years, 1),
           'mean_net': round(float(np.nanmean(r['net'])), 5), 'median_net': round(float(np.nanmedian(r['net'])), 5),
           'mean_gross': round(float(np.nanmean(r['gross'])), 5),
           'mean_spy': round(float(np.nanmean(r['spy'])), 5),
           'share_beat_spy': round(float(np.nanmean(x_spy > 0)), 4),
           'mean_cost_round_trip': round(float(np.nanmean(r['cE'] + r['cX'])), 5),
           'null_fallback_levels': {str(k): int((lev == k).sum()) for k in (0, 1, 2)}}
    for name, x in (('x_spy', x_spy), ('x_null', x_null), ('x_days', x_days)):
        mean, pv, lo, hi = core.boot_p(months, x, m_lo, m_hi, rng)
        out[name] = {'mean': round(mean, 5), 'P': round(pv, 5), 'ci90': [round(lo, 5), round(hi, 5)]}
    return out


def era_rows(p, s, x_spy, x_null, eras):
    d = p['dates'][s['E'].values]
    rows = {}
    for name, a, b in eras:
        m = (d >= a) & (d <= b)
        if m.sum() == 0:
            continue
        rows[name] = {'n': int(m.sum()), 'x_spy': round(float(np.nanmean(x_spy[m])), 5),
                      'x_null': round(float(np.nanmean(x_null[m])), 5)}
    return rows


def drift_table(p, el, lo_idx, hi_idx):
    """Mean abnormal return (stock minus SPY, buy and hold) over days 2-5, 2-20, 2-60 by rolling decile."""
    a, spy, last = p['adj'], p['spy'], p['last_raw']
    sel = el[(el['L'] + 2 >= lo_idx) & (el['L'] + 60 <= hi_idx)]
    j, L = sel['J'].values, sel['L'].values
    base = L + 1
    out = {}
    ab = {}
    for k in (5, 20, 60):
        end = np.minimum(L + k, last[j])
        ab[k] = (a[end, j] / a[base, j] - 1) - (spy[end] / spy[base] - 1)
    for d in range(1, 11):
        m = sel['decile'].values == d
        out[str(d)] = {'n': int(m.sum()), 'ear': round(float(np.nanmean(sel['ear'].values[m])), 5),
                       **{f'd2_{k}': round(float(np.nanmean(ab[k][m])), 5) for k in (5, 20, 60)}}
    top, bot = sel['decile'].values == 10, sel['decile'].values == 1
    out['top_minus_bottom'] = {f'd2_{k}': round(float(np.nanmean(ab[k][top]) - np.nanmean(ab[k][bot])), 5)
                               for k in (5, 20, 60)}
    return out, sel, ab


def drift_by_era(p, el, eras, hi_idx):
    rows = {}
    d = p['dates']
    for name, a0, b0 in eras:
        lo = int(d.searchsorted(pd.Timestamp(a0)))
        hi = min(int(d.searchsorted(pd.Timestamp(b0), side='right') - 1), hi_idx)
        tab, sel, ab = drift_table(p, el, lo, hi)
        rows[name] = {'n': int(len(sel)), 'top': tab['10'], 'bottom': tab['1'],
                      'top_minus_bottom': tab['top_minus_bottom']}
    return rows


def long_short(p, el, lo_idx, hi_idx, rng, ann_days, m_lo, m_hi):
    out = {}
    for H in (5, 20, 60):
        legs = {}
        for name, mask in (('top', el['top10'].values), ('bottom', el['decile'].values == 1)):
            sel = el[mask & (el['E'] >= lo_idx) & (el['E'] + H <= hi_idx)]
            j, E = sel['J'].values, sel['E'].values
            r = core.trade(p, j, E, E + H)
            legs[name] = (sel, r)
        (st, rt), (sb, rb) = legs['top'], legs['bottom']
        gross = float(np.nanmean(rt['gross'] - rt['spy']) - np.nanmean(rb['gross'] - rb['spy']))
        net = float(np.nanmean(rt['net']) - np.nanmean(rb['gross'] + rb['cE'] + rb['cX']))
        x = np.r_[rt['gross'] - rt['spy'], -(rb['gross'] - rb['spy'])]
        months = np.r_[month_int(p['dates'][st['E'].values]), month_int(p['dates'][sb['E'].values])]
        mean, pv, _, _ = core.boot_p(months, x, m_lo, m_hi, rng)
        xn = np.r_[rt['net'] - rt['spy'], -(rb['gross'] + rb['cE'] + rb['cX'] - rb['spy'])]
        _, pn, _, _ = core.boot_p(months, xn, m_lo, m_hi, rng)
        out[str(H)] = {'n_top': int(len(st)), 'n_bottom': int(len(sb)), 'spread_gross': round(gross, 5),
                       'spread_net': round(net, 5), 'P_gross': round(pv, 5), 'P_net': round(pn, 5),
                       'bottom_long_x_spy_net': round(float(np.nanmean(rb['net'] - rb['spy'])), 5)}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('which', choices=['fit', 'score'])
    ap.add_argument('--panel', default=S + 'panel/panel.npz')
    ap.add_argument('--ann', default=HERE + 'announcements.csv.gz')
    ap.add_argument('--out', default=None)
    args = ap.parse_args()
    p, el, ann_days = setup(args.panel, args.ann)
    lo, hi = period_bounds(p, args.which)
    if args.which == 'fit':
        lo = int(el['E'].min())
    m_lo, m_hi = month_int(p['dates'][[lo]])[0], month_int(p['dates'][[hi]])[0]
    rng = np.random.default_rng(core.SEED)
    eras = [e for e in core.ERAS if (e[0] < '2017') == (args.which == 'fit')]
    res = {'period': args.which, 'first_day': str(p['dates'][lo].date()), 'last_day': str(p['dates'][hi].date()),
           'ranked_announcements': int(len(el)), 'variants': {}, 'eras': {}}
    keep = {}
    for v, (sig, H) in core.VARIANTS.items():
        sel = el[el[sig].values & (el['E'] >= lo) & (el['E'] + H <= hi)]
        s, r, x_spy, x_null, x_days, lev = stats_block(p, sel, None, rng, ann_days, H)
        res['variants'][v] = {'signal': sig, 'hold': H,
                              **summarize(p, s, r, x_spy, x_null, x_days, lev, m_lo, m_hi, rng)}
        res['eras'][v] = era_rows(p, s, x_spy, x_null, eras)
        keep[v] = (s, r, x_spy, x_null)
        print(v, json.dumps({k: res['variants'][v][k] for k in ('n', 'x_spy', 'x_null')}), flush=True)
    tab, _, _ = drift_table(p, el, lo, hi)
    res['drift_by_decile'] = tab
    res['drift_by_era'] = drift_by_era(p, el, eras, hi)
    res['long_short'] = long_short(p, el, lo, hi, rng, ann_days, m_lo, m_hi)

    if args.which == 'fit':
        good = [v for v, x in res['variants'].items() if x['x_spy']['mean'] > 0 and x['x_null']['mean'] > 0]
        pool = good or list(res['variants'])
        head = max(pool, key=lambda v: res['variants'][v]['x_null']['mean'])
        res['headline'] = head
        json.dump({'headline_rule': head, 'chosen_from': 'fitting years, highest mean excess over the null',
                   'both_means_positive_on_fit': good, 'bar_P': 0.01},
                  open(HERE + 'frozen.json', 'w'), indent=1)
        json.dump(res, open(args.out or HERE + 'train_results.json', 'w'), indent=1)
        print('headline', head)
        return

    # Scored years: the verdict, the stress test, portfolios, comparisons.
    frozen = json.load(open(HERE + 'frozen.json'))
    res['headline'] = frozen['headline_rule']
    for v, x in res['variants'].items():
        x['passes'] = bool(x['x_spy']['mean'] > 0 and x['x_null']['mean'] > 0 and x['x_spy']['P'] < 0.01
                           and x['x_null']['P'] < 0.01)
    res['stress_costs_x2'] = {}
    for v, (sig, H) in core.VARIANTS.items():
        s = keep[v][0]
        r2 = core.trade(p, s['J'].values, s['E'].values, s['E'].values + H, mult=2.0)
        null2, _ = core.null_same(p, s['J'].values, s['E'].values, s['E'].values + H, np.random.default_rng(core.SEED),
                                  mult=2.0)
        months = month_int(p['dates'][s['E'].values])
        a = core.boot_p(months, r2['net'] - r2['spy'], m_lo, m_hi, rng)
        b = core.boot_p(months, r2['net'] - null2, m_lo, m_hi, rng)
        res['stress_costs_x2'][v] = {'x_spy': [round(a[0], 5), round(a[1], 5)],
                                     'x_null': [round(b[0], 5), round(b[1], 5)]}

    dates = p['dates']
    res['portfolio'] = {}
    for v, (sig, H) in core.VARIANTS.items():
        sel = el[el[sig].values & (el['E'] >= lo) & (el['E'] <= hi - 1)]
        j, E = sel['J'].values, sel['E'].values
        X = E + H
        Xc = np.minimum(X, hi)
        r = core.trade(p, j, E, Xc)
        Xe = np.where(X > hi, np.minimum(X, p['last_raw'][j]), r['Xe'])
        ok = Xe > E
        tr = {'j': j[ok], 'E': E[ok], 'Xe': Xe[ok], 'cE': r['cE'][ok], 'cX': r['cX'][ok], 'ear': sel['ear'].values[ok]}
        rets, cnt = core.daily_portfolio(p, tr, lo, hi)
        pf = core.perf(rets, dates[lo:hi + 1])
        pf['positions_open_mean'] = round(float(cnt.mean()), 1)
        pf['positions_open_max'] = int(cnt.max())
        pf['days_with_no_position'] = round(float((cnt == 0).mean()), 3)
        vals, taken, skipped = core.slot_account(p, tr, lo, hi)
        sa = core.perf_values(vals, dates[lo:hi + 1])
        sa.update({'taken': taken, 'skipped': skipped})
        res['portfolio'][v] = {'all_signals_equal_weight': pf, 'ten_slots_2000': sa}
    spy = p['spy'][lo:hi + 1]
    res['benchmarks'] = {'SPY': core.perf(spy[1:] / spy[:-1] - 1, dates[lo:hi + 1])}
    tb = p['irx'][lo:hi] / 100 / 252
    res['benchmarks']['T-bills'] = core.perf(tb, dates[lo:hi + 1])
    json.dump(res, open(args.out or HERE + 'results.json', 'w'), indent=1)
    print(json.dumps({v: (x['passes'], x['x_spy'], x['x_null']) for v, x in res['variants'].items()}, indent=1))


if __name__ == '__main__':
    main()
