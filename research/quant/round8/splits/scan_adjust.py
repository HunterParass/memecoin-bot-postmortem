"""Data check (prices only; the PEAD study's rule, rerun on these downloads): days where Yahoo's adjusted-close return
disagrees with its own close plus the dividend paid that day by more than 3 percentage points (a broken spin-off
adjustment). Writes adjust_flags.csv (repo): symbol, date, adjusted return, close+dividend return."""
import csv
import glob
import gzip
import json
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402


def flags(path):
    r = json.load(gzip.open(path))['chart']['result'][0]
    if not r.get('timestamp') or 'adjclose' not in r['indicators']:
        return []
    idx = pd.to_datetime(r['timestamp'], unit='s', utc=True).tz_convert('America/New_York').normalize()
    idx = idx.tz_localize(None)
    df = pd.DataFrame({'close': r['indicators']['quote'][0]['close'],
                       'adj': r['indicators']['adjclose'][0]['adjclose']}, index=idx)
    df = df[~df.index.duplicated(keep='last')].dropna()
    div = pd.Series(0.0, index=df.index)
    for v in r.get('events', {}).get('dividends', {}).values():
        d = pd.Timestamp(v['date'], unit='s', tz='UTC').tz_convert('America/New_York').normalize().tz_localize(None)
        if d in div.index:
            div[d] += v['amount']
    ra = df['adj'].pct_change()
    rc = (df['close'] + div) / df['close'].shift(1) - 1
    bad = (ra - rc).abs() > 0.03
    return [(str(d.date()), round(ra[d], 4), round(rc[d], 4)) for d in df.index[bad]]


def main():
    out = []
    for p in sorted(glob.glob(common.S + 'yahoo/*.json.gz')):
        sym = os.path.basename(p)[:-8]
        if sym in ('BTC-USD', 'SOL-USD', '^IRX'):
            continue
        try:
            for d, ra, rc in flags(p):
                out.append([sym, d, ra, rc])
        except Exception as e:  # noqa: BLE001
            print('skip', sym, e)
    with open(common.HERE + 'adjust_flags.csv', 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['symbol', 'date', 'r_adjusted', 'r_close_plus_dividend'])
        w.writerows(out)
    print(len(out), 'flagged days')
    for row in out:
        print(row)


if __name__ == '__main__':
    main()
