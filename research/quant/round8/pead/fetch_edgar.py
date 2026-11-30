"""Step 3: EDGAR submissions files (company filing lists) for every CIK in ticker_cik.csv, then extract the 8-Ks.

Raw files (gzipped) go to scratch edgar/. Writes (repo): filings_8k.csv.gz (cik, accession, filing date, acceptance
time UTC, items) for every form 8-K listing Item 2.02 or Item 12, and companies.csv (cik, name, sic, tickers).
"""
import csv
import gzip
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mapping  # noqa: E402
import net  # noqa: E402

S = '/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r8pead/'
HERE = os.path.dirname(os.path.abspath(__file__)) + '/'


def keep(cols, i):
    if cols['form'][i] != '8-K':
        return False
    items = {x.strip() for x in (cols['items'][i] or '').split(',')}
    return '2.02' in items or '12' in items


def main():
    os.makedirs(S + 'edgar', exist_ok=True)
    ciks = sorted({r['cik'] for r in mapping.usable()})
    print('ciks', len(ciks), flush=True)
    rows, comps = [], []
    for n, cik in enumerate(ciks):
        main_gz = S + f'edgar/CIK{cik}.json.gz'
        code = net.get_gz(f'https://data.sec.gov/submissions/CIK{cik}.json', main_gz)
        if code not in (200, -1):
            print('edgar', cik, code, flush=True)
            continue
        d = json.load(gzip.open(main_gz))
        comps.append([cik, d.get('name', ''), d.get('sic', ''), ','.join(d.get('tickers', []) or [])])
        pages = [d['filings']['recent']]
        for fdesc in d['filings'].get('files', []):
            if fdesc.get('filingTo', '9999') < '2003-01-01':
                continue
            p_gz = S + 'edgar/' + fdesc['name'] + '.gz'
            code = net.get_gz('https://data.sec.gov/submissions/' + fdesc['name'], p_gz)
            if code not in (200, -1):
                print('edgar page', fdesc['name'], code, flush=True)
                continue
            pages.append(json.load(gzip.open(p_gz)))
        for cols in pages:
            for i in range(len(cols['form'])):
                if keep(cols, i):
                    rows.append([cik, cols['accessionNumber'][i], cols['filingDate'][i],
                                 cols['acceptanceDateTime'][i], cols['items'][i]])
        if n % 50 == 0:
            print(n, cik, len(rows), flush=True)
    rows = sorted(set(map(tuple, rows)))
    with gzip.open(HERE + 'filings_8k.csv.gz', 'wt', newline='') as f:
        w = csv.writer(f)
        w.writerow(['cik', 'accession', 'filing_date', 'accepted_utc', 'items'])
        w.writerows(rows)
    with open(HERE + 'companies.csv', 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['cik', 'name', 'sic', 'tickers'])
        w.writerows(comps)
    print('done', len(comps), 'companies', len(rows), '8-K rows')


if __name__ == '__main__':
    main()
