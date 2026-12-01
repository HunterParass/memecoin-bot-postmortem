"""The event list's size by year, price coverage by year and the end states of the unpriced spin-offs (PLAN.md
section 9.1). Reads candidates.csv and matched.csv only (no prices). Writes coverage.json."""
import collections
import csv
import datetime as dt
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402


def main():
    cand = list(csv.DictReader(open(common.HERE + 'candidates.csv')))
    m = list(csv.DictReader(open(common.HERE + 'matched.csv')))
    out = {'candidates': len(cand), 'drops': dict(collections.Counter(r['drop'] or 'kept' for r in cand))}
    out['kept_2005_on'] = len(m)
    by = collections.defaultdict(lambda: {'events': 0, 'priced': 0})
    for r in m:
        y = r['proxy'][:4]
        by[y]['events'] += 1
        by[y]['priced'] += bool(r['ticker'])
    out['by_year'] = dict(sorted(by.items()))
    for per in ('fit', 'scored'):
        sub = [r for r in m if r['period'] == per]
        out[per] = {'events': len(sub), 'priced': sum(bool(r['ticker']) for r in sub)}
    un = [r for r in m if not r['ticker']]
    out['unpriced'] = len(un)
    out['unpriced_why'] = dict(collections.Counter(r['why'].split(' for ')[0].split(' of ')[0] for r in un))
    out['end_state_unpriced'] = dict(collections.Counter(r['end_state'] for r in un))
    out['end_state_priced'] = dict(collections.Counter(r['end_state'] for r in m if r['ticker']))
    soon = collections.Counter()
    for r in un:
        if r['end_date']:
            days = (dt.date.fromisoformat(r['end_date']) - dt.date.fromisoformat(r['proxy'])).days
            band = 'within 1 year' if days <= 365 else 'within 2 years' if days <= 730 else 'after 2 years'
            soon[(r['end_state'], band)] += 1
    out['unpriced_end_timing'] = {f'{a} | {b}': n for (a, b), n in sorted(soon.items())}
    for per in ('fit', 'scored'):
        out[f'end_state_unpriced_{per}'] = dict(collections.Counter(r['end_state'] for r in un if r['period'] == per))
    json.dump(out, open(common.HERE + 'coverage.json', 'w'), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
