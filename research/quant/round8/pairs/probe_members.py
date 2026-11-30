"""Probe (no prices): how many tickers were S&P 500 members in Dec 1998 - 2003 but not since 2004."""
import csv
import gzip
import os

PEAD = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'pead') + '/'
rows = list(csv.reader(gzip.open(PEAD + 'members.csv.gz', 'rt')))[1:]
u = {r['ticker'] for r in csv.DictReader(open(PEAD + 'universe_tickers.csv'))}
pre = set()
for d, t in rows:
    if '1998-12-01' <= d < '2004-01-01':
        pre |= set(t.split(','))
print('members Dec 1998-2003:', len(pre), ' not in the since-2004 list:', len(pre - u))
print(' '.join(sorted(pre - u)))
print('last snapshot', rows[-1][0], len(rows[-1][1].split(',')))
