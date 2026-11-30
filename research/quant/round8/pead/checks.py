"""Data checks before any strategy return (PLAN.md section 2). Prices are looked at only as single-day moves.

Writes checks.json (repo).
"""
import csv
import gzip
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core  # noqa: E402

S = '/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r8pead/'
HERE = os.path.dirname(os.path.abspath(__file__)) + '/'


def main():
    p = core.load_panel(S + 'panel/panel.npz')
    dates, T, N = p['dates'], p['T'], p['N']
    out = {'prep_stats': json.load(open(HERE + 'prep_stats.json'))}
    ann = pd.read_csv(HERE + 'announcements.csv.gz', dtype={'cik': str})
    el = ann[ann['eligible'] == 1]

    # Coverage: index members per day in the list vs priced members per day, by year.
    snaps = [(pd.Timestamp(d), len(t.split(','))) for d, t in csv.reader(gzip.open(HERE + 'members.csv.gz', 'rt'))
             if d != 'date']
    sd = pd.DatetimeIndex([d for d, _ in snaps])
    listed = np.array([n for _, n in snaps])[sd.searchsorted(dates, side='right') - 1]
    priced = (p['member'] & p['raw_has']).sum(1)
    yr = dates.year
    cov = {}
    for y in range(2004, 2027):
        m = yr == y
        cov[str(y)] = {'listed_members': round(float(listed[m].mean()), 1),
                       'priced_members': round(float(priced[m].mean()), 1)}
    out['members_per_day_by_year'] = cov

    # Eligible announcements per year and per company-year.
    ly = pd.to_datetime(el['L_date']).dt.year
    out['eligible_announcements_by_year'] = {str(k): int(v) for k, v in ly.value_counts().sort_index().items()}
    per = el.groupby([el['cik'], ly]).size()
    out['announcements_per_company_year'] = {str(k): int(v) for k, v in per.value_counts().sort_index().items()}
    out['timing_share_eligible'] = {k: round(v, 4) for k, v in el['timing'].value_counts(normalize=True).items()}
    out['multi_filing_announcements'] = int((el['n_filings'] > 1).sum())

    # Member-years of priced companies with no announcement at all (a sign of filings under an older CIK).
    memyr = pd.DataFrame(p['member'] & p['raw_has'], index=dates).groupby(yr).sum()
    has_ann = set(zip(el['cik'], ly))
    gaps = []
    for j, c in enumerate(p['ciks']):
        for y in range(2005, 2027):
            if memyr.loc[y, j] >= 200 and (c, y) not in has_ann:
                gaps.append((str(p['ticks'][j]), y))
    out['priced_member_years_without_announcement'] = len(gaps)
    out['priced_member_years'] = int((memyr.loc[2005:2026] >= 200).values.sum())
    gap_t = pd.Series([g[0] for g in gaps]).value_counts()
    out['tickers_with_most_missing_years'] = {k: int(v) for k, v in gap_t.head(25).items()}

    # Single-day moves above +-50% while a member (price only).
    a = p['adj']
    r = a[1:] / a[:-1] - 1
    big = np.argwhere((np.abs(r) > 0.5) & p['member'][1:])
    out['member_moves_over_50pct'] = [(str(p['ticks'][j]), str(dates[t + 1].date()), round(float(r[t, j]), 3))
                                      for t, j in big]
    # Internal gaps (no close for more than 5 days while a member, inside the series).
    gap_count = 0
    for j in range(N):
        h = p['raw_has'][:, j]
        lo, hi = p['first_raw'][j], p['last_raw'][j]
        if hi <= lo:
            continue
        run = 0
        for t in range(lo, hi + 1):
            run = run + 1 if not h[t] else 0
            if run == 6 and p['member'][t, j]:
                gap_count += 1
    out['member_gaps_over_5_days'] = gap_count
    json.dump(out, open(HERE + 'checks.json', 'w'), indent=1)
    print(json.dumps({k: v for k, v in out.items() if k not in ('prep_stats',)}, indent=1)[:6000])


if __name__ == '__main__':
    main()
