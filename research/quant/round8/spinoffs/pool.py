"""The random-stock pool (PLAN.md section 7): today's listed US common stocks from Nasdaq's screener (downloaded to
<scratch>/screener/screener.json), minus every spin-off candidate's ticker, warrants, units, rights, preferreds,
notes, funds and blank-check companies; a seeded sample of 1,500 (300 from each fifth by today's market value, so
large stocks are not too rare for size matching). Writes pool.csv."""
import csv
import json
import os
import re
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

BAD = re.compile(r'warrant|\bunits?\b|\bright(s)?\b|preferred|depositary|\bnotes?\b|debenture|acquisition|'
                 r'\bfund\b|\btrust\b|\betf\b|\betn\b|subordinated|perpetual|%', re.I)


def main():
    rows = json.load(open(common.raw('screener', 'screener.json')))['data']['rows']
    spin = set()
    for r in csv.DictReader(open(common.HERE + 'candidates.csv')):
        for t in (r.get('tickers') or '').split():
            spin.add(t.upper())
    elig = []
    for r in rows:
        s = r['symbol'].strip().upper()
        try:
            mc = float(r.get('marketCap') or 0)
        except ValueError:
            mc = 0
        if r.get('country') != 'United States' or mc <= 0 or not re.fullmatch(r'[A-Z]{1,5}', s):
            continue
        if BAD.search(r.get('name') or '') or s in spin:
            continue
        elig.append((s, r['name'].strip(), mc, r.get('ipoyear') or '', r.get('sector') or ''))
    elig.sort(key=lambda x: x[2])
    rng = np.random.default_rng(common.SEED)
    q = np.array_split(np.arange(len(elig)), 5)
    pick = []
    for k, ix in enumerate(q):
        for i in sorted(rng.choice(ix, size=min(300, len(ix)), replace=False)):
            pick.append(elig[i] + (k + 1,))
    with open(common.HERE + 'pool.csv', 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['symbol', 'name', 'market_cap_today', 'ipo_year', 'sector', 'size_fifth'])
        w.writerows(pick)
    print('eligible', len(elig), 'picked', len(pick), 'excluded spin tickers', len(spin))


if __name__ == '__main__':
    main()
