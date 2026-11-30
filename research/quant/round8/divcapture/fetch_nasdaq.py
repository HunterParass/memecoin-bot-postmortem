"""Step 1: Nasdaq's public API: each company's dividend list, then daily prices for those Nasdaq serves.

Raw JSON goes to scratch nasdaq_div/ and nasdaq_px/ (never the repo). Also SPY's prices and the V5 ETFs.
Usage: python -I fetch_nasdaq.py
"""
import csv
import json
import os
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

DIV = 'https://api.nasdaq.com/api/quote/{s}/dividends?assetclass={c}'
PX = ('https://api.nasdaq.com/api/quote/{s}/historical?assetclass={c}&fromdate=2016-01-01&limit=9999'
      '&todate=2026-11-30')


def rows_of(path):
    try:
        d = json.load(open(path))
    except (OSError, ValueError):
        return None, 'unreadable'
    dv = ((d.get('data') or {}).get('dividends') or {}).get('rows')
    return dv, d.get('message') or ''


def main():
    S = common.SCRATCH
    os.makedirs(S + 'nasdaq_div', exist_ok=True)
    os.makedirs(S + 'nasdaq_px', exist_ok=True)
    comp, left, n_tick = common.companies()
    print('member tickers', n_tick, 'companies', len(comp), 'left out', len(left), flush=True)
    jobs = [(s, 'stocks') for s in sorted(comp)] + [(s, 'etf') for s in common.ETFS_V5]
    status = []
    for n, (s, cls) in enumerate(jobs):
        q = urllib.parse.quote(s, safe='')
        dpath = S + f'nasdaq_div/{s}.json'
        code = common.get(DIV.format(s=q, c=cls), dpath)
        rows, msg = rows_of(dpath) if code in (200, -1) else (None, f'http {code}')
        recent = [r for r in rows or [] if r.get('type') == 'Cash' and r.get('exOrEffDate', 'N/A')[-4:] >= '2016']
        pcode = ''
        if recent:
            pcode = common.get(PX.format(s=q, c=cls), S + f'nasdaq_px/{s}.json')
        status.append([s, cls, code, len(rows or []), len(recent), pcode, msg[:60]])
        if n % 50 == 0:
            print(n, s, code, len(recent), pcode, flush=True)
    common.get(PX.format(s='SPY', c='etf'), S + 'nasdaq_px/SPY.json')
    with open(S + 'nasdaq_div/_status.csv', 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['symbol', 'class', 'http', 'div_rows', 'cash_since_2016', 'px_http', 'message'])
        w.writerows(status)
    print('done', len(status), 'served', sum(1 for r in status if r[4]), flush=True)


if __name__ == '__main__':
    main()
