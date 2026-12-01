"""EDGAR submissions files for 13D subjects (PLAN.md sections 2-3): acceptance times, SIC, tickers and later filings.

Usage: fetch_sec.py timing  -> for every subject of an initial 13D (2005 on) with a current ticker in the search hit:
                               subjects.csv.gz (cik, name, sic, tickers, exchanges, state of incorporation) and
                               acceptance.csv.gz (adsh, cik, accepted, filing date, form) for its initial 13Ds
       fetch_sec.py fates CIKFILE -> fates.csv.gz: for the CIKs listed in CIKFILE, the dates of their filings of the
                               forms that mark an end state (PLAN.md section 2), and their last 10-K/10-Q/20-F/40-F date
Raw files are kept gzipped in the scratch folder (secsub/). Metadata only: no price is read.
"""
import csv
import gzip
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
import common  # noqa: E402

GAP = 0.35
END_FORMS = {'DEFM14A', 'DEFM14C', 'PREM14A', 'SC 14D9', 'SC 13E3', 'SC TO-T', '25', '25-NSE', '15-12B', '15-12G',
             '15-15D', 'SC 14D9/A', 'SC TO-T/A', 'SC 13E3/A'}
REPORTS = {'10-K', '10-Q', '20-F', '40-F', '10-K/A', '10-Q/A'}


def load(cik, need_before=None):
    """The submissions file (and, if need_before is given, the older pages reaching back to that date)."""
    p = common.raw('secsub', f'CIK{cik}.json.gz')
    if not os.path.exists(p):
        code, body = common.get(f'https://data.sec.gov/submissions/CIK{cik}.json', 'sec', GAP)
        if code != 200:
            return None, []
        common.save_gz(p, body)
    js = common.load_gz_json(p)
    pages = [js['filings']['recent']]
    for f in js['filings'].get('files', []):
        if need_before is None or f.get('filingFrom', '0000') > need_before:
            continue
        pp = common.raw('secsub', f['name'] + '.gz')
        if not os.path.exists(pp):
            code, body = common.get('https://data.sec.gov/submissions/' + f['name'], 'sec', GAP)
            if code != 200:
                continue
            common.save_gz(pp, body)
        pages.append(common.load_gz_json(pp))
    return js, pages


def filings_rows():
    with gzip.open(common.raw('work', 'filings.csv.gz'), 'rt') as f:
        return list(csv.DictReader(f))


def timing():
    want = {}
    for r in filings_rows():
        if r['file_date'] >= '2005-01-01' and r['subject_tickers'] and r['subject_cik']:
            want.setdefault(r['subject_cik'], set()).add((r['adsh'], r['file_date']))
    print('subjects', len(want), flush=True)
    subj, acc = [], []
    for n, cik in enumerate(sorted(want)):
        oldest = min(d for _, d in want[cik])
        js, pages = load(cik)
        if js is None:
            subj.append({'cik': cik, 'name': '', 'sic': '', 'tickers': '', 'exchanges': '', 'inc': '', 'ok': 0})
            continue
        found = {}
        for cols in pages:
            for i, a in enumerate(cols['accessionNumber']):
                found[a] = (cols['acceptanceDateTime'][i], cols['filingDate'][i], cols['form'][i])
        if any(a not in found for a, _ in want[cik]):
            js, pages = load(cik, need_before=oldest)
            for cols in pages[1:]:
                for i, a in enumerate(cols['accessionNumber']):
                    found[a] = (cols['acceptanceDateTime'][i], cols['filingDate'][i], cols['form'][i])
        subj.append({'cik': cik, 'name': js.get('name', ''), 'sic': js.get('sic', ''),
                     'tickers': ' '.join(js.get('tickers') or []), 'exchanges': ' '.join(x or '' for x in
                                                                                      js.get('exchanges') or []),
                     'inc': js.get('stateOfIncorporation', ''), 'ok': 1})
        for a, d in sorted(want[cik]):
            x = found.get(a)
            acc.append({'adsh': a, 'cik': cik, 'accepted': x[0] if x else '', 'filing_date': x[1] if x else d,
                        'form': x[2] if x else ''})
        if n % 250 == 0:
            print(n, cik, flush=True)
    for name, rows in (('subjects.csv.gz', subj), ('acceptance.csv.gz', acc)):
        with gzip.open(common.HERE + name, 'wt', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
    print('done', len(subj), len(acc), 'no time', sum(1 for r in acc if not r['accepted']), flush=True)


def fates(cikfile):
    ciks = [x.strip() for x in open(cikfile) if x.strip()]
    out = []
    for n, cik in enumerate(ciks):
        js, pages = load(cik, need_before='2005-01-01')
        if js is None:
            out.append({'cik': cik, 'form': 'NO_FILE', 'date': '', 'items': ''})
            continue
        last_rep = ''
        for cols in pages:
            for i, fm in enumerate(cols['form']):
                d = cols['filingDate'][i]
                items = cols.get('items', [''] * len(cols['form']))[i] or ''
                if fm in END_FORMS or (fm == '8-K' and '1.03' in items):
                    out.append({'cik': cik, 'form': fm, 'date': d, 'items': items if fm == '8-K' else ''})
                if fm in REPORTS and d > last_rep:
                    last_rep = d
        out.append({'cik': cik, 'form': 'LAST_REPORT', 'date': last_rep, 'items': ''})
        out.append({'cik': cik, 'form': 'NAME', 'date': '', 'items': js.get('name', '')})
        if n % 100 == 0:
            print(n, flush=True)
    with gzip.open(common.HERE + 'fates.csv.gz', 'wt', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['cik', 'form', 'date', 'items'])
        w.writeheader()
        w.writerows(out)
    print('fates rows', len(out))


if __name__ == '__main__':
    if sys.argv[1] == 'timing':
        timing()
    else:
        fates(sys.argv[2])
