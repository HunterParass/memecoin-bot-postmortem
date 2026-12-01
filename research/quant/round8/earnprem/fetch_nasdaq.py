"""Daily split-adjusted closes and volumes from Nasdaq's public chart API, 2003 - Nov 2026, for every used ticker and
SPY (PLAN.md section 2 and Amendment 1). One request per ticker, about 1 a second. Raw gzipped JSON goes to scratch
nasdaq_chart/. Writes nothing to the repo."""
import csv
import os
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402


def main():
    d = common.S + 'nasdaq_chart/'
    os.makedirs(d, exist_ok=True)
    ticks = [('SPY', 'etf')] + [(r['ticker'].replace('.', '/'), 'stocks') for r in common.usable_tickers()]
    status = {}
    for n, (t, cls) in enumerate(dict.fromkeys(ticks)):
        url = (f'https://api.nasdaq.com/api/quote/{urllib.parse.quote(t, safe="")}/chart?assetclass={cls}'
               '&fromdate=2003-01-01&todate=2026-11-30')
        code = common.get_gz(url, d + t.replace('/', '.') + '.json.gz', min_gap=1.1)
        status[t] = code
        if code not in (200, -1):
            print('nasdaq', t, code, flush=True)
        if n % 50 == 0:
            print(n, t, flush=True)
    with open(d + '_status.csv', 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['symbol', 'http'])
        w.writerows(sorted(status.items()))
    print('done', sum(v in (200, -1) for v in status.values()), 'of', len(status), flush=True)


if __name__ == '__main__':
    main()
