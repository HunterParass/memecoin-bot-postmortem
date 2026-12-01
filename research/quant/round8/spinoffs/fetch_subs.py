"""EDGAR submissions JSON for every candidate filer from fetch_fts.py (PLAN.md section 3): name, tickers, exchanges,
SIC, entity type, former names and the full filing list (form, date, 8-K items). The older filing files are fetched
when they cover dates up to 400 days after the filer's first spin-off Form 10. About one request a second to
data.sec.gov. Writes <scratch>/subs/<cik>.json (compact) and nothing to the repo."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

KEEP = ('name', 'tickers', 'exchanges', 'sic', 'sicDescription', 'entityType', 'category', 'formerNames',
        'stateOfIncorporation', 'stateOfIncorporationDescription')
COLS = ('filingDate', 'form', 'items', 'acceptanceDateTime', 'reportDate', 'accessionNumber')


def first_form10():
    out = {}
    for r in common.jl_read(common.raw('fts', 'hits.jsonl')):
        for c in r['ciks']:
            out[c] = min(out.get(c, '9999'), r['file_date'])
    return out


def add_days(d, n):
    import datetime as dt
    return (dt.date.fromisoformat(d) + dt.timedelta(days=n)).isoformat()


def main():
    ff = first_form10()
    bad = 0
    for k, (cik, d0) in enumerate(sorted(ff.items())):
        path = common.raw('subs', f'{cik}.json')
        if os.path.exists(path):
            continue
        code, body = common.get(f'https://data.sec.gov/submissions/CIK{cik}.json', gap=1.0, host='sec')
        if code != 200:
            bad += 1
            print('FAIL', cik, code, flush=True)
            continue
        d = json.loads(body)
        rec = {k2: d.get(k2) for k2 in KEEP}
        rec['cik'] = cik
        rc = d['filings']['recent']
        rows = [list(t) for t in zip(*[rc.get(c, [''] * len(rc['form'])) for c in COLS])]
        rec['older_files'] = d['filings'].get('files') or []
        lim = add_days(d0, 400)
        for fmeta in rec['older_files']:
            if fmeta.get('filingFrom', '9999') > lim:
                continue
            c2, b2 = common.get('https://data.sec.gov/submissions/' + fmeta['name'], gap=1.0, host='sec')
            if c2 != 200:
                rec.setdefault('older_failed', []).append(fmeta['name'])
                continue
            o = json.loads(b2)
            rows += [list(t) for t in zip(*[o.get(c, [''] * len(o['form'])) for c in COLS])]
        rows.sort(key=lambda r: (r[0], r[3] or ''))
        rec['cols'] = COLS
        rec['filings'] = rows
        with open(path + '.part', 'w') as f:
            json.dump(rec, f, separators=(',', ':'))
        os.replace(path + '.part', path)
        if k % 50 == 0:
            print(k, len(ff), cik, len(rows), flush=True)
    print('done; failed', bad, flush=True)


if __name__ == '__main__':
    main()
