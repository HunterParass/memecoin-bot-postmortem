"""End states of targets without prices (PLAN.md section 2) -> fates.json, from fates.csv.gz (fetch_sec.py fates).

For each subject: the first of its unpriced events in the group; after that filing date, in this order: acquired
(DEFM14A, DEFM14C, PREM14A, SC 14D9, SC 13E3 or SC TO-T on it), bankrupt (8-K item 1.03), other delisting or
deregistration (Form 25, 25-NSE, 15-12B, 15-12G, 15-15D), still filing in 2026 (10-K/10-Q/20-F/40-F), or unknown.
"""
import csv
import gzip
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
import common  # noqa: E402

ACQ = ('DEFM14A', 'DEFM14C', 'PREM14A', 'SC 14D9', 'SC 13E3', 'SC TO-T')
DEL = ('25', '25-NSE', '15-12B', '15-12G', '15-15D')


def main():
    groups = json.load(open(common.raw('work', 'fate_groups.json')))
    ev = list(csv.DictReader(gzip.open(common.HERE + 'events.csv.gz', 'rt')))
    first = {}
    for u, key in (('act', 'act'), ('all', 'all_sample')):
        for e in ev:
            if e['ev_' + u] == '1' and e['subject_cik'] in groups[key]:
                k = (key, e['subject_cik'])
                if k not in first or e['file_date'] < first[k]:
                    first[k] = e['file_date']
    f = {}
    for r in csv.DictReader(gzip.open(common.HERE + 'fates.csv.gz', 'rt')):
        f.setdefault(r['cik'], []).append(r)
    out = {}
    for key in ('act', 'all_sample'):
        d = {'n': 0, 'acquired': 0, 'bankrupt': 0, 'delisted': 0, 'still_filing': 0, 'unknown': 0}
        for cik in groups[key]:
            start = first.get((key, cik))
            if start is None:
                continue
            rows = f.get(cik, [])
            after = [r for r in rows if r['date'] and r['date'] > start]
            forms = {r['form'].replace('/A', '') for r in after}
            last = max((r['date'] for r in rows if r['form'] == 'LAST_REPORT'), default='')
            d['n'] += 1
            if any(x in forms for x in ACQ):
                d['acquired'] += 1
            elif any(r['form'] == '8-K' for r in after):
                d['bankrupt'] += 1
            elif any(x in forms for x in DEL):
                d['delisted'] += 1
            elif last >= '2026-01-01':
                d['still_filing'] += 1
            else:
                d['unknown'] += 1
        out['ACT, all unpriced' if key == 'act' else 'ALL, 300 random unpriced'] = d
    json.dump(out, open(common.HERE + 'fates.json', 'w'), indent=1)
    print(out)


if __name__ == '__main__':
    main()
