"""Data checks before any return (PLAN.md section 2 and 8.5): coverage, completeness by year, sizes, the survivorship
gap, timing, price-data rules. Writes checks.json and hand_check_sample.csv (repo). Prices are looked at only as
single-day moves (the data rules), never as event or strategy returns."""
import csv
import gzip
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import core  # noqa: E402
import events as evmod  # noqa: E402


def by_year(s):
    return {int(k): int(v) for k, v in s.items()}


def main():
    out = {}
    p = core.load_panel(common.S + 'panel/panel.npz')
    cal = p['dates']
    ev = pd.read_csv(common.HERE + 'events.csv', dtype={'cik': str})
    is_member = evmod.member_lookup()

    st = list(csv.DictReader(open(common.S + 'yahoo/_status.csv')))
    out['yahoo_symbols'] = {'asked': len(st), 'ok': sum(r['http'] in ('200', '-1') for r in st)}

    h = pd.read_csv(common.HERE + 'buyback_hits.csv.gz', dtype=str).fillna('')
    ok = h[[common.doc_ok(a, b, c) for a, b, c in zip(h['form'], h['file_type'], h['file_description'])]]
    out['buyback_search'] = {'hit_rows': len(h), 'companies': int(h['cik'].nunique()),
                             'acceptable_docs': len(ok), 'filings': int(ok['adsh'].nunique()),
                             'filings_by_year': by_year(ok.groupby(ok['file_date'].str[:4].astype(int))['adsh']
                                                        .nunique())}

    sc = pd.read_csv(common.HERE + 'split_candidates.csv', dtype=str).fillna('')
    sc['year'] = sc['ex_date'].str[:4].astype(int)
    sc['member'] = [is_member(c, d) for c, d in zip(sc['cik'], sc['ex_date'])]
    sc['found'] = sc['adsh'] != ''
    sc['gap_days'] = [(pd.Timestamp(e) - pd.Timestamp(f)).days if f else np.nan
                      for e, f in zip(sc['ex_date'], sc['file_date'])]
    m = sc[sc['member']]
    out['splits'] = {
        'yahoo_forward_splits_usable_tickers': len(sc), 'of_which_member_at_ex_date': int(len(m)),
        'member_splits_with_announcement_found': int(m['found'].sum()),
        'by_year_member_splits_found': {int(y): [int(len(g)), int(g['found'].sum())] for y, g in m.groupby('year')},
        'search_incomplete': int((sc['search_ok'] != '1').sum()),
        'ratio_words_found_share': round(float((m.loc[m['found'], 'ratio_found'] == '1').mean()), 3),
        'announcement_to_ex_days': {q: float(np.nanpercentile(m['gap_days'], q)) for q in (5, 25, 50, 75, 95)},
        'ratios': m['num'].astype(float).div(m['den'].astype(float)).round(3).value_counts().to_dict()}

    ev['year'] = ev['file_date'].str[:4].astype(int)
    tab = {}
    for t, g in ev.groupby('type'):
        tab[t] = {int(y): {'events': int(len(x)), 'priced': int(x['priced'].sum()),
                           'member': int(x['member'].sum()),
                           'member_unpriced': int(((x['member'] == 1) & (x['priced'] == 0)).sum()),
                           'eligible': int(x['eligible'].sum()),
                           'eligible_with_size': int(((x['eligible'] == 1) & x['size_pct'].notna()).sum())}
                  for y, x in g.groupby('year')}
    out['events_by_year'] = tab
    # The bigger survivorship gap: S&P 500 members the PEAD study could not map to an SEC CIK (most of them taken
    # over or bankrupt long ago) are not searched at all. Share of member-days covered, by year.
    usable = {r['ticker'] for r in common.usable_tickers()}
    snaps = [(d, t.split(',')) for d, t in csv.reader(gzip.open(common.PEAD + 'members.csv.gz', 'rt')) if d != 'date']
    days = pd.Series([pd.Timestamp(d) for d, _ in snaps])
    cover = {}
    for k, (d, ts) in enumerate(snaps):
        if d < '2004-01-01':
            continue
        nxt = days[k + 1] if k + 1 < len(snaps) else pd.Timestamp('2026-11-30')
        w = (nxt - days[k]).days
        y = int(d[:4])
        a = cover.setdefault(y, [0.0, 0.0])
        a[0] += w * len(ts)
        a[1] += w * sum(t in usable for t in ts)
    out['member_days_covered_by_searched_companies'] = {y: round(v[1] / v[0], 3) for y, v in sorted(cover.items())}
    mem = ev[ev['member'] == 1]
    out['survivorship_gap'] = {t: {'member_events': int(len(g)), 'without_prices': int((g['priced'] == 0).sum()),
                                   'share': round(float((g['priced'] == 0).mean()), 4)}
                               for t, g in mem.groupby('type')}
    el = ev[ev['eligible'] == 1]
    out['eligible'] = {t: {'n': int(len(g)), 'earnings_release_share': round(float(g['earnings'].mean()), 3),
                           'timing': g['timing'].value_counts().to_dict()} for t, g in el.groupby('type')}
    b = el[el['type'] == 'B']
    out['buyback_sizes'] = {
        'eligible': int(len(b)), 'with_size': int(b['size_pct'].notna().sum()),
        'size_source': b['size_source'].value_counts().to_dict(),
        'size_pct_quantiles': {q: round(float(np.nanpercentile(b['size_pct'], q)), 3) for q in (5, 25, 50, 75, 95)}
        if b['size_pct'].notna().any() else {},
        'share_ge_grid': {str(x): int((b['size_pct'] >= x).sum()) for x in core.GRID},
        'with_size_by_year': {int(y): [int(len(g)), int(g['size_pct'].notna().sum())] for y, g in b.groupby('year')}}

    # XBRL completeness check (from 2011): authorised-amount changes vs events.
    f = pd.read_csv(common.HERE + 'xbrl_facts.csv.gz', dtype={'cik': str})
    f = f[f['concept'].isin(['StockRepurchaseProgramAuthorizedAmount1', 'StockRepurchaseProgramAuthorizedAmount'])
          & (f['unit'] == 'USD')]
    f['end'] = pd.to_datetime(f['end'], errors='coerce')
    bev = ev[ev['type'] == 'B'].copy()
    bev['fd'] = pd.to_datetime(bev['file_date'])
    rec = {}
    for cik, g in f.groupby('cik'):
        g = g.groupby('end')['val'].max().sort_index()
        prev = None
        for end, val in g.items():
            if prev is not None and val != prev and end >= pd.Timestamp('2011-01-01') and \
                    is_member(cik, str(end.date())):
                e = bev[(bev['cik'] == cik) & (bev['fd'] >= end - pd.Timedelta(days=100)) &
                        (bev['fd'] <= end + pd.Timedelta(days=15))]
                rec.setdefault(end.year, [0, 0])
                rec[end.year][0] += 1
                rec[end.year][1] += int(len(e) > 0)
            prev = val
    out['xbrl_changes_with_event_nearby'] = {int(y): v for y, v in sorted(rec.items())}

    # price-data rules
    ps = json.load(open(common.HERE + 'prep_stats.json'))
    out['prices'] = {k: ps[k] for k in ('calendar', 'companies_with_prices', 'companies_without_prices',
                                        'member_days_without_prices_share')}
    out['prices']['stitch_cuts'] = ps['stitch_cuts']
    out['prices']['adjust_flags'] = sum(1 for _ in open(common.HERE + 'adjust_flags.csv')) - 1
    a = p['adj']
    r = a[1:] / a[:-1] - 1
    big = np.argwhere((np.abs(r) > 0.5) & p['member'][1:])
    out['prices']['member_moves_over_50pct'] = [[p['ticks'][j], str(cal[t + 1].date()), round(float(r[t, j]), 3)]
                                                for t, j in big]
    # split ex-days: a wrong split ratio shows up as a big adjusted move on the ex-date
    col = {c: j for j, c in enumerate(p['ciks'])}
    exm = []
    for row in sc.itertuples():
        j = col.get(row.cik)
        k = cal.searchsorted(pd.Timestamp(row.ex_date))
        if j is None or k <= 0 or k >= p['T']:
            continue
        mv = a[k, j] / a[k - 1, j] - 1
        if np.isfinite(mv) and abs(mv) > 0.25:
            exm.append([row.ticker, row.ex_date, round(float(mv), 3)])
    out['prices']['split_exday_moves_over_25pct'] = exm

    # hand-check sample (metadata only)
    rng = np.random.default_rng(core.SEED)
    rows = []
    for t in ('S', 'B'):
        g = el[el['type'] == t]
        for k in rng.choice(len(g), size=min(20, len(g)), replace=False):
            x = g.iloc[k]
            rows.append({c: x[c] for c in ('type', 'ticker', 'cik', 'file_date', 'accepted_ny', 'entry_date', 'items',
                                           'file_type', 'desc', 'ex_date', 'ratio', 'ratio_found', 'auth_size',
                                           'auth_prev', 'auth_new', 'size_source', 'size_pct', 'adsh')})
    pd.DataFrame(rows).to_csv(common.HERE + 'hand_check_sample.csv', index=False)
    json.dump(out, open(common.HERE + 'checks.json', 'w'), indent=1, default=str)
    print(json.dumps({k: v for k, v in out.items() if k != 'prices'}, indent=1, default=str)[:6000])
    print('prices', {k: (v if not isinstance(v, list) else len(v)) for k, v in out['prices'].items()})


if __name__ == '__main__':
    main()
