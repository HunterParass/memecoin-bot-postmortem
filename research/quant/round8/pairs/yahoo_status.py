"""Download status only (no prices): which member tickers Yahoo answered for, by group."""
import csv
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import PEAD, raw_dir  # noqa: E402
from fetch_stocks import member_tickers  # noqa: E402

sys.path.insert(0, PEAD)
import mapping as pead_mapping  # noqa: E402

used = {r['ticker'] for r in pead_mapping.usable()}
tc = {r['ticker']: r['name_check'] for r in csv.DictReader(open(PEAD + 'ticker_cik.csv'))}
d = raw_dir('yahoo')
c = Counter()
for t in member_tickers():
    y = t.replace('.', '-')
    st = 'data' if os.path.exists(d + y + '.json.gz') else 'none' if os.path.exists(d + y + '.none') else 'todo'
    grp = 'pead_used' if t in used else tc.get(t, 'pre2004_only')
    c[(grp, st)] += 1
for k in sorted(c):
    print(k, c[k])
