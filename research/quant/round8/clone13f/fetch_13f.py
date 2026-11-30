"""Step 2: holdings of 13F-HR filings from 13f.info's public per-filing data (gzipped JSON in scratch 13finfo/).

Usage: fetch_13f.py q3_2015          the candidates' filings for the concentration test (PLAN section 1)
       fetch_13f.py listed           every original 13F-HR (Q4 2013 on) of the listed managers, plus Vanguard's
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import fetch_sub  # noqa: E402
import net  # noqa: E402

EXTRA = ['0000950123-15-011453', '0000919574-19-005406', '0001039565-26-000006', '0001039565-19-000008',
         '0001039565-17-000009', '0001567619-18-006456', '0000949377-18-000041', '0000949377-14-000152',
         '0002043585-26-000012', '0001404599-16-000024']


def get(acc):
    os.makedirs(common.S + '13finfo', exist_ok=True)
    code = net.get_gz('https://13f.info/data/13f/' + acc.replace('-', ''), common.acc_path(acc), min_gap=1.1)
    if code not in (200, -1):
        print('13f.info', acc, code, flush=True)
    return code


def main(what):
    if what == 'q3_2015':
        for m in common.candidates():
            fl = common.originals(m['cik'])
            pick = [f for f in fl if f['reportDate'] == '2015-09-30'] or fl[:1]
            for f in pick:
                print(m['filer'], f['reportDate'], f['accessionNumber'], get(f['accessionNumber']), flush=True)
    elif what == 'listed':
        frozen = json.load(open(common.HERE + 'frozen.json'))
        ciks = [m['cik'] for m in frozen['listed_managers']]
        fetch_sub.fetch(common.VANGUARD)
        ciks.append(common.VANGUARD)
        n = 0
        for c in ciks:
            for f in common.originals(c):
                code = get(f['accessionNumber'])
                n += 1
                if n % 50 == 0:
                    print(n, c, f['reportDate'], code, flush=True)
        # Vanguard's Q3 2015 restatement (Amendment 5) and the managers' pre-deadline amendments that were compared
        # with the originals (PLAN note); build.py reads every downloaded file for other tickers (Amendment 6)
        for acc in EXTRA:
            get(acc)
        print('done', n)


if __name__ == '__main__':
    main(sys.argv[1])
