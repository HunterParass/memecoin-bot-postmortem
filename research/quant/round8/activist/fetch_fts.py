"""Every Schedule 13D filing (initial and amendments) from EDGAR full-text search, Jan 2004 - Nov 2026, month by month.

Usage: fetch_fts.py fetch   -> raw pages in the scratch folder (fts/<YYYY-MM>_<from>.json.gz)
       fetch_fts.py parse   -> <scratch>/work/filings.csv.gz (one row per initial filing; 1.7 MB, so not committed)
                               and fts_counts.json (counts by year)
Metadata only (dates, forms, names, CIKs): no price is read. Forms "SC 13D" (to Dec 2024) and "SCHEDULE 13D" (the
structured form since Dec 2024); the search's form filter also returns the amendments, which are counted and dropped.
"""
import csv
import datetime as dt
import glob
import gzip
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
import common  # noqa: E402

INITIAL = {'SC 13D', 'SCHEDULE 13D'}
NAME = re.compile(r'^(.*?)\s*(?:\(([^()]*)\))?\s*\(CIK (\d{10})\)\s*$')


def months():
    d = dt.date(2004, 1, 1)
    while d <= dt.date(2026, 11, 30):
        nxt = (d.replace(day=28) + dt.timedelta(days=4)).replace(day=1)
        yield d, min(nxt - dt.timedelta(days=1), dt.date(2026, 11, 30))
        d = nxt


def fetch():
    for a, b in months():
        frm, total = 0, None
        while True:
            p = common.raw('fts', f'{a:%Y-%m}_{frm}.json.gz')
            if not os.path.exists(p):
                code, body = common.get(common.fts_url(a.isoformat(), b.isoformat(), frm=frm), 'efts', 0.6)
                if code != 200:
                    print('FAIL', a, frm, code, flush=True)
                    break
                common.save_gz(p, body)
            d = common.load_gz_json(p)
            total = d['hits']['total']['value']
            n = len(d['hits']['hits'])
            frm += 100
            if n == 0 or frm >= total or frm >= 10000:
                break
        if total and total >= 10000:
            print('CAP', a, total, flush=True)
        if a.month == 1:
            print(a, total, flush=True)


def split_name(s):
    m = NAME.match(s or '')
    if not m:
        return s, '', ''
    return m.group(1).strip(), (m.group(2) or '').strip(), m.group(3)


def parse():
    rows, seen, counts = {}, set(), {}
    for p in sorted(glob.glob(common.raw('fts', '*.json.gz'))):
        for h in common.load_gz_json(p)['hits']['hits']:
            s = h['_source']
            adsh, form = s['adsh'], s.get('form') or ''
            y = (s.get('file_date') or '')[:4]
            if (adsh, 'any') not in seen:
                seen.add((adsh, 'any'))
                c = counts.setdefault(y, {})
                c[form] = c.get(form, 0) + 1
            if form not in INITIAL:
                continue
            ciks = s.get('ciks') or []
            names = s.get('display_names') or []
            main = (s.get('file_type') or '') == form
            if adsh in rows and not main:
                continue
            sn, st, sc = split_name(names[0] if names else '')
            fn, ft, fc = split_name(names[1] if len(names) > 1 else '')
            rows[adsh] = {'adsh': adsh, 'form': form, 'file_date': s.get('file_date'),
                          'subject_cik': sc or (ciks[0] if ciks else ''), 'subject_name': sn, 'subject_tickers': st,
                          'filer_cik': fc or (ciks[1] if len(ciks) > 1 else ''), 'filer_name': fn,
                          'filer_tickers': ft, 'n_ciks': len(ciks), 'sics': ' '.join(s.get('sics') or []),
                          'inc_states': ' '.join(x for x in (s.get('inc_states') or []) if x),
                          'biz_states': ' '.join(x for x in (s.get('biz_states') or []) if x),
                          'file_num': ' '.join(s.get('file_num') or [])}
    out = sorted(rows.values(), key=lambda r: (r['file_date'], r['adsh']))
    with gzip.open(common.raw('work', 'filings.csv.gz'), 'wt', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
        w.writeheader()
        w.writerows(out)
    json.dump({'filings_by_year_and_form': counts, 'initial_rows': len(out)},
              open(common.HERE + 'fts_counts.json', 'w'),
              indent=1, sort_keys=True)
    print('initial filings', len(out))


if __name__ == '__main__':
    {'fetch': fetch, 'parse': parse}[sys.argv[1]]()
