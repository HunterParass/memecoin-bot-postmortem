"""Data checks before any return (PLAN.md sections 3 and 8.5) -> checks.json; and the fates sample list.

Usage: checks.py         -> checks.json: Nasdaq volume on known split days (is it split-adjusted like the closes?),
                            price coverage of events by year, acceptance times found, hand-check sample of ACT events
       checks.py fatelist -> <scratch>/work/fate_ciks.txt: subjects of all unpriced ACT events and of 300 random
                            unpriced ALL events (seed 20261201), for fetch_sec.py fates
Reads volumes and whether a close exists on a day; computes no return.
"""
import csv
import json
import os
import random
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
import analysis  # noqa: E402
import common  # noqa: E402

SPLITS = [('AAPL', 20140609, 7), ('AAPL', 20200831, 4), ('NVDA', 20210720, 4), ('NVDA', 20240610, 10),
          ('TSLA', 20200831, 5), ('AMZN', 20220606, 20)]


def volume_check():
    out = []
    for sym, day, ratio in SPLITS:
        p = common.raw('nasdaq', sym + '.npz')
        if not os.path.exists(p):
            continue
        z = np.load(p)
        i = int(np.searchsorted(z['date'], day))
        before = float(np.median(z['volume'][i - 20:i]))
        after = float(np.median(z['volume'][i:i + 20]))
        out.append({'symbol': sym, 'split_day': day, 'ratio': ratio, 'median_volume_after_over_before':
                    round(after / before, 2)})
    return out


def main(fatelist=False):
    P, spy_tr, ev = analysis.load()
    rows = {u: analysis.event_rows(P, ev, u) for u in ('all', 'act')}
    if fatelist:
        unp = {u: [r for r in rows[u] if r['why'] in ('no_ticker', 'no_series', 'series_misses_day0')]
               for u in rows}
        act = sorted({r['e']['subject_cik'] for r in unp['act']})
        rng = random.Random(common.SEED)
        pool = sorted({r['e']['subject_cik'] for r in unp['all']})
        sample = sorted(rng.sample(pool, min(300, len(pool))))
        json.dump({'act': act, 'all_sample': sample}, open(common.raw('work', 'fate_groups.json'), 'w'))
        open(common.raw('work', 'fate_ciks.txt'), 'w').write('\n'.join(sorted(set(act) | set(sample))) + '\n')
        print('fate subjects', len(act), len(sample))
        return
    out = {'nasdaq_volume_on_splits': volume_check()}
    acc = sum(1 for e in ev if e['accepted_ny'])
    out['events_rows'] = len(ev)
    out['acceptance_time_found'] = acc
    cov = {}
    for u in rows:
        for r in rows[u]:
            y = r['e']['file_date'][:4]
            d = cov.setdefault(u, {}).setdefault(y, {})
            k = r['why'] or 'eligible'
            d[k] = d.get(k, 0) + 1
    out['coverage'] = cov
    srcs = np.load(common.raw('work', 'panel.npz'))['src']
    src = {}
    for u in rows:
        for r in rows[u]:
            if r['j'] > 0 and not r['why']:
                k = str(srcs[r['j']])
                src.setdefault(u, {}).setdefault(k, 0)
                src[u][k] += 1
    out['eligible_by_source'] = src
    rng = random.Random(common.SEED)
    act_ev = [r for r in rows['act']]
    hand = rng.sample(act_ev, min(20, len(act_ev)))
    with open(common.HERE + 'hand_check_sample.csv', 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['file_date', 'accepted_ny', 'subject', 'tickers', 'filer', 'activist', 'priced', 'verdict'])
        for r in sorted(hand, key=lambda x: x['e']['file_date']):
            e = r['e']
            w.writerow([e['file_date'], e['accepted_ny'], e['subject_name'], e['tickers'], e['filer_name'],
                        e['activist'], 'yes' if not r['why'] else r['why'], ''])
    json.dump(out, open(common.HERE + 'checks.json', 'w'), indent=1, sort_keys=True)
    print(json.dumps(out['nasdaq_volume_on_splits']))


if __name__ == '__main__':
    main(len(sys.argv) > 1 and sys.argv[1] == 'fatelist')
