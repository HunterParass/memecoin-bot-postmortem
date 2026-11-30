"""Data checks before any strategy return (PLAN.md section 8, item 7, and Amendment 1). Prices are looked at only as
single-day moves and dollar volumes. Writes checks.json (repo)."""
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
import prepare  # noqa: E402

HERE, PEAD, S = common.HERE, common.PEAD, common.S


def yahoo_close(tick):
    path = S + f'yahoo/{tick.replace(".", "-")}.json.gz'
    if not os.path.exists(path):
        return None
    r = json.load(gzip.open(path))['chart']['result'][0]
    idx = pd.to_datetime(r['timestamp'], unit='s', utc=True).tz_convert('America/New_York').normalize()
    q = r['indicators']['quote'][0]
    df = pd.DataFrame({'close': q['close'], 'volume': q['volume']}, index=idx.tz_localize(None), dtype=float)
    return df[~df.index.duplicated(keep='last')].dropna()


def main():
    p = core.load()
    dates, N = p['dates'], p['N']
    out = {'prep_stats': json.load(open(HERE + 'prep_stats.json'))}

    snaps = [(pd.Timestamp(d), len(t.split(','))) for d, t in csv.reader(gzip.open(PEAD + 'members.csv.gz', 'rt'))
             if d != 'date']
    sd = pd.DatetimeIndex([d for d, _ in snaps])
    listed = np.array([n for _, n in snaps])[sd.searchsorted(dates, side='right') - 1]
    priced = (p['member'] & p['raw_has']).sum(1)
    yr = dates.year
    out['members_per_day_by_year'] = {str(y): {'listed': round(float(listed[yr == y].mean()), 1),
                                               'priced': round(float(priced[yr == y].mean()), 1),
                                               'share': round(float(priced[yr == y].mean() / listed[yr == y].mean()),
                                                              3)}
                                      for y in range(2005, 2027)}
    for name, m in (('2017_2026', yr >= 2017), ('2005_2016', (yr >= 2005) & (yr <= 2016))):
        out[f'priced_share_{name}'] = round(float(priced[m].sum() / listed[m].sum()), 3)

    # Dividend histories (Amendment 4): companies and member-days covered.
    held = p['member'] & p['raw_has']
    out['companies_with_dividend_history'] = int(p['divsrc'].sum())
    out['member_days_with_dividend_history_share'] = round(float(held[:, p['divsrc']].sum() / held.sum()), 3)
    out['exdiv_share_of_member_days_with_history'] = round(float(
        (p['exdiv'] & held)[:, p['divsrc']].sum() / max(1, held[:, p['divsrc']].sum())), 4)
    # Spin-off candidates (Amendment 4), listed by price only.
    st, sj = core.spinoff_days(p)
    out['spinoff_candidates'] = [(str(p['ticks'][jj]), str(dates[t].date()), round(float(p['R'][t, jj]), 3))
                                 for t, jj in sorted(zip(st, sj))]

    # Announcements per company-year (companies with prices, member on the announcement day).
    j, F = p['ch_j'], p['ch_F']
    mem = p['member'][F, j]
    y = dates[F].year
    per = pd.Series(1, index=pd.MultiIndex.from_arrays([j[mem], y[mem]])).groupby(level=[0, 1]).sum()
    per = per[(per.index.get_level_values(1) >= 2005) & (per.index.get_level_values(1) <= 2025)]
    out['announcements_per_member_company_year_2005_2025'] = {str(k): int(v) for k, v in
                                                              per.value_counts().sort_index().items()}

    # Yahoo vs Nasdaq chart: close-to-close price moves and dollar volume on common days, 2003-2026.
    diffs, n_stocks, worst, dv_ratio = [], 0, [], {}
    for t in list(p['ticks']) + ['SPY']:
        nz = prepare.load_nasdaq(t)
        yh = yahoo_close(t)
        if nz is None or yh is None or len(nz) < 50:
            continue
        both = pd.concat([yh.add_prefix('y_'), nz[['close', 'volume']].add_prefix('n_')], axis=1, join='inner')
        if len(both) < 50:
            continue
        r = both[['y_close', 'n_close']].pct_change().dropna()
        dd = (r['y_close'] - r['n_close']).abs()
        diffs.append(dd.values)
        n_stocks += 1
        worst.append((t, int((dd > 0.02).sum())))
        ratio = (both['n_close'] * both['n_volume']) / (both['y_close'] * both['y_volume'])
        for yy, v in ratio.groupby(ratio.index.year).median().items():
            dv_ratio.setdefault(int(yy), []).append(float(v))
    if diffs:
        allv = np.concatenate(diffs)
        out['yahoo_vs_nasdaq'] = {
            'stocks': n_stocks, 'stock_days': int(len(allv)),
            'share_over_0.5pt': round(float((allv > 0.005).mean()), 5),
            'share_over_2pt': round(float((allv > 0.02).mean()), 5),
            'mean_abs_diff': round(float(allv.mean()), 6),
            'stocks_with_most_days_over_2pt': sorted(worst, key=lambda x: -x[1])[:10],
            'dollar_volume_nasdaq_over_yahoo_by_year': {
                yy: {'median': round(float(np.median(v)), 3),
                     'share_off_by_over_25pct': round(float(np.mean(np.abs(np.log(np.array(v))) > 0.223)), 3)}
                for yy, v in sorted(dv_ratio.items())}}

    # Treasury 13-week rate vs Yahoo's ^IRX (the same rate) on common days.
    irx = prepare.load_yahoo('^IRX')
    if irx is not None:
        tb = prepare.treasury_13w()
        both = pd.concat([tb.rename('t'), irx['close'].rename('y')], axis=1, join='inner').dropna()
        out['treasury_vs_yahoo_irx'] = {'days': int(len(both)),
                                        'mean_abs_diff_pct_points': round(float((both['t'] - both['y']).abs().mean()), 4)}

    a = p['adj']
    r = a[1:] / a[:-1] - 1
    big = np.argwhere((np.abs(r) > 0.5) & p['member'][1:])
    out['member_moves_over_50pct'] = [(str(p['ticks'][jj]), str(dates[t + 1].date()), round(float(r[t, jj]), 3))
                                      for t, jj in big]
    gap = 0
    for jj in range(N):
        h = p['raw_has'][:, jj]
        run = 0
        for t in range(p['first_raw'][jj], p['last_raw'][jj] + 1):
            run = run + 1 if not h[t] else 0
            if run == 6 and p['member'][t, jj]:
                gap += 1
    out['member_gaps_over_5_days'] = gap
    json.dump(out, open(HERE + 'checks.json', 'w'), indent=1, default=str)
    print(json.dumps({k: v for k, v in out.items() if k != 'prep_stats'}, indent=1, default=str)[:6000])


if __name__ == '__main__':
    main()
