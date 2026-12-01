"""Filing times and XBRL facts for the companies with candidate events (PLAN.md sections 2-3).

1. EDGAR submissions files (data.sec.gov/submissions/CIK##########.json and the older pages that reach back to
   2003-07): the acceptance time of every candidate filing -> repo acceptance.csv.gz (cik, adsh, accepted, sic).
2. EDGAR XBRL company facts (data.sec.gov/api/xbrl/companyfacts/) for companies with buyback candidates: only the
   buyback-authorisation and shares-outstanding facts are kept -> repo xbrl_facts.csv.gz; each raw file is deleted as
   soon as it is read.
Usage: fetch_sec_meta.py [submissions|facts|both]. Reads no price."""
import csv
import gzip
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

CONCEPTS = [('us-gaap', 'StockRepurchaseProgramAuthorizedAmount1'), ('us-gaap', 'StockRepurchaseProgramAuthorizedAmount'),
            ('us-gaap', 'StockRepurchaseProgramNumberOfSharesAuthorizedToBeRepurchased'),
            # Amendment 1: from the 2023 taxonomy the same tags are also filed under the srt namespace.
            ('srt', 'StockRepurchaseProgramAuthorizedAmount1'),
            ('srt', 'StockRepurchaseProgramNumberOfSharesAuthorizedToBeRepurchased'),
            ('dei', 'EntityCommonStockSharesOutstanding'), ('us-gaap', 'CommonStockSharesOutstanding')]


def candidates():
    """CIK -> set of accession numbers to time; and the CIKs with buyback candidates."""
    want, bb = {}, set()
    with gzip.open(common.HERE + 'buyback_hits.csv.gz', 'rt') as f:
        for r in csv.DictReader(f):
            if common.doc_ok(r['form'], r['file_type'], r['file_description']):
                want.setdefault(r['cik'], set()).add(r['adsh'])
                bb.add(r['cik'])
    if os.path.exists(common.HERE + 'split_candidates.csv'):
        for r in csv.DictReader(open(common.HERE + 'split_candidates.csv')):
            if r['adsh']:
                want.setdefault(r['cik'], set()).add(r['adsh'])
    return want, bb


def submissions(want):
    d = common.S + 'submissions/'
    os.makedirs(d, exist_ok=True)
    out = []
    for n, cik in enumerate(sorted(want)):
        p = d + f'CIK{cik}.json.gz'
        code = common.get_gz(f'https://data.sec.gov/submissions/CIK{cik}.json', p)
        if code not in (200, -1):
            print('submissions', cik, code, flush=True)
            continue
        js = json.load(gzip.open(p))
        sic = js.get('sic', '')
        pages = [js['filings']['recent']]
        for fdesc in js['filings'].get('files', []):
            if fdesc.get('filingTo', '9999') < '2003-07-01':
                continue
            pp = d + fdesc['name'] + '.gz'
            code = common.get_gz('https://data.sec.gov/submissions/' + fdesc['name'], pp)
            if code not in (200, -1):
                print('page', fdesc['name'], code, flush=True)
                continue
            pages.append(json.load(gzip.open(pp)))
        found = set()
        for cols in pages:
            for i, a in enumerate(cols['accessionNumber']):
                if a in want[cik] and a not in found:
                    found.add(a)
                    out.append([cik, a, cols['acceptanceDateTime'][i], cols['form'][i], sic])
        for a in sorted(want[cik] - found):
            out.append([cik, a, '', '', sic])
        if n % 50 == 0:
            print('sub', n, cik, len(out), flush=True)
    with gzip.open(common.HERE + 'acceptance.csv.gz', 'wt', newline='') as f:
        w = csv.writer(f)
        w.writerow(['cik', 'adsh', 'accepted', 'form', 'sic'])
        w.writerows(sorted(out))
    print('acceptance rows', len(out), 'missing', sum(1 for r in out if not r[2]), flush=True)


def facts(ciks):
    d = common.S + 'companyfacts/'
    os.makedirs(d, exist_ok=True)
    out = []
    for n, cik in enumerate(sorted(ciks)):
        p = d + f'CIK{cik}.json.gz'
        code = common.get_gz(f'https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json', p)
        if code == 404:
            continue
        if code not in (200, -1):
            print('facts', cik, code, flush=True)
            continue
        try:
            js = json.load(gzip.open(p))
        except Exception as e:  # noqa: BLE001
            print('facts bad', cik, e, flush=True)
            continue
        for tax, name in CONCEPTS:
            c = js.get('facts', {}).get(tax, {}).get(name)
            if not c:
                continue
            for unit, arr in c.get('units', {}).items():
                for x in arr:
                    out.append([cik, name, unit, x.get('start', ''), x.get('end', ''), x.get('val'), x.get('filed', ''),
                                x.get('form', ''), x.get('accn', '')])
        os.remove(p)
        if n % 50 == 0:
            print('facts', n, cik, len(out), flush=True)
    with gzip.open(common.HERE + 'xbrl_facts.csv.gz', 'wt', newline='') as f:
        w = csv.writer(f)
        w.writerow(['cik', 'concept', 'unit', 'start', 'end', 'val', 'filed', 'form', 'accn'])
        w.writerows(sorted(set(map(tuple, out))))
    print('fact rows', len(out), flush=True)


def main():
    what = sys.argv[1] if len(sys.argv) > 1 else 'both'
    want, bb = candidates()
    print('ciks to time', len(want), 'buyback ciks', len(bb), flush=True)
    if what in ('submissions', 'both'):
        submissions(want)
    if what in ('facts', 'both'):
        facts(bb)


if __name__ == '__main__':
    main()
