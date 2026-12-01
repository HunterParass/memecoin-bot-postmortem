"""Dry run of score.py before freezing, on the fit years only: every price array is cut at the split date and the
fit events are labelled 'scored', so the scoring code runs end to end without touching a scored month or event.
Writes <scratch>/dryrun/results_dryrun.json (not committed)."""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import score  # noqa: E402
import study  # noqa: E402


def cut(D, split):
    cal = D.cal
    k = int(np.searchsorted(cal.dates, split))
    cal.dates = cal.dates[:k]
    cal.idx = {x: i for i, x in enumerate(cal.dates)}
    cal.n = k
    months = np.array([x[:7] for x in cal.dates])
    cal.months = np.unique(months)
    cal.month_of = np.searchsorted(cal.months, months)
    cal.month_end = np.array([np.max(np.nonzero(months == m)[0]) for m in cal.months])
    for b in D.bench:
        D.bench[b] = D.bench[b][:k]
    D.tbill = D.tbill[:k]
    ev = []
    for e in D.events:
        if e['period'] != 'fit' or e['d1'] >= k:
            continue
        for f in ('close', 'open', 'dv'):
            e[f] = e[f][:k]
        e['last'] = min(e['last'], k - 1)
        e['period'] = 'scored'
        ev.append(e)
    D.events = ev
    pool = []
    for q in D.pool:
        if q['first'] >= k - 1:
            continue
        for f in ('close', 'dv', 'size20'):
            q[f] = q[f][:k]
        q['last'] = min(q['last'], k - 1)
        pool.append(q)
    D.pool = pool


def main():
    D = study.Data()
    cut(D, json.load(open(common.HERE + 'split.json'))['split_date'])
    out = common.raw('dryrun', 'results_dryrun.json')
    score.main(D=D, out=out)
    r = json.load(open(out))
    print('dry run ok:', sorted(r.keys()))


if __name__ == '__main__':
    main()
