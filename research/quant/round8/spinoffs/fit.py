"""The fit events only (PLAN.md section 8): data checks, the average path and every variant, with the random null.
Nothing here reads a scored event's return. Writes checks.json and fit_results.json.

Usage: nice -n 10 python -I fit.py"""
import collections
import csv
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import study  # noqa: E402


def clean(d):
    return {k: v for k, v in d.items() if not k.startswith('_')}


def checks(D):
    cal = D.cal
    m = list(csv.DictReader(open(common.HERE + 'matched.csv')))
    out = {'events_kept': len(m), 'matched': sum(1 for r in m if r['ticker'])}
    gaps = []
    import datetime as dt
    for r in m:
        if r['ticker']:
            gaps.append((dt.date.fromisoformat(r['day1']) - dt.date.fromisoformat(r['proxy'])).days)
    g = np.array(gaps)
    out['day1_minus_proxy_days'] = {'n': len(g), 'p10': float(np.percentile(g, 10)), 'median': float(np.median(g)),
                                    'p90': float(np.percentile(g, 90)), 'min': int(g.min()), 'max': int(g.max())}
    out['why_unmatched'] = dict(collections.Counter(
        (r['why'].split(' for ')[0].split(' of ')[0] if r['why'] else 'matched') for r in m))
    out['priced_events_loaded'] = len(D.events)
    out['spin_fixes'] = [(e['ticker'], f[0], str(cal.dates[f[1]]), round(f[2], 3)) for e in D.events
                         for f in e['fixes']]
    out['own_distribution_days_zeroed'] = [(e['ticker'], d) for e in D.events for d in e['own']]
    out['pool_loaded'] = len(D.pool)
    out['pool_fixes'] = sum(len(q['fixes']) for q in D.pool)
    # single-day moves beyond +-50% inside the longest held window (day 1 to day 524), by price only
    big = []
    for e in D.events:
        c = e['close']
        for t in range(e['d1'] + 1, min(e['d1'] + 524, e['last']) + 1):
            if not np.isnan(c[t]) and not np.isnan(c[t - 1]) and abs(c[t] / c[t - 1] - 1) > 0.5:
                big.append((e['ticker'], e['period'], str(cal.dates[t]), round(float(c[t] / c[t - 1] - 1), 3)))
    out['moves_beyond_50pct_in_windows'] = big
    out['small_flag'] = dict(collections.Counter(str(e['small']) for e in D.events))
    out['events_by_period'] = dict(collections.Counter(e['period'] for e in D.events))
    return out


def main():
    D = study.Data()
    ch = checks(D)
    json.dump(ch, open(common.HERE + 'checks.json', 'w'), indent=1)
    print(json.dumps({k: v for k, v in ch.items() if not isinstance(v, list)}, indent=1), flush=True)
    res = {'path': study.path_table(D, 'fit')}
    print(json.dumps(res['path'], indent=1), flush=True)
    for v in study.VARIANTS:
        r, pos = study.summarize(D, 'fit', v)
        res[v] = clean(r)
        print(v, json.dumps({k: res[v][k] for k in ('positions', 'months', 'open_positions_mean', 'mean_month',
                                                     'excess_SPY', 'excess_IWM', 'null', 'trade_mean',
                                                     'trade_median', 'passes') if k in res[v]}), flush=True)
    # T5 context on the fit years: CSD from its start to the split
    json.dump(res, open(common.HERE + 'fit_results.json', 'w'), indent=1, default=float)


if __name__ == '__main__':
    main()
