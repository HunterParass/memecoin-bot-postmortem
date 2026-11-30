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
        print('done', n)


if __name__ == '__main__':
    main(sys.argv[1])
