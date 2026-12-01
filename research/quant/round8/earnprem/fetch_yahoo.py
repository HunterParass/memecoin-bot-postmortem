"""Daily prices from Yahoo's public chart API for every used ticker, plus SPY and ^IRX (PLAN.md section 2).

One request per ticker, at least 2.5 s apart. Yahoo's limit is shared with other agents: on a refusal (429) the
script waits 5 minutes and asks again for the same ticker, changing nothing about the request (gives up after 3 hours
of refusals). Raw gzipped JSON goes to scratch yahoo/. Writes nothing to the repo.
"""
import csv
import os
import sys
import time
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

P1, P2 = 1041379200, 1796083200  # 2003-01-01 .. 2026-12-01 UTC


def main():
    d = common.S + 'yahoo/'
    os.makedirs(d, exist_ok=True)
    ticks = ['SPY'] + [r['ticker'].replace('.', '-') for r in common.usable_tickers()]
    status = {}
    refused = 0.0
    for n, t in enumerate(dict.fromkeys(ticks)):
        url = (f'https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(t)}?period1={P1}&period2={P2}'
               '&interval=1d&events=div%2Csplit&includeAdjustedClose=true')
        while True:
            code = common.get_gz(url, d + f'{t}.json.gz', min_gap=2.5, tries=1)
            if code != 429 or refused > 3 * 3600:
                break
            print(time.strftime('%H:%M:%S'), 'refused (429) at', t, '- waiting 5 min', flush=True)
            time.sleep(300)
            refused += 300
        status[t] = code
        if code not in (200, -1):
            print('yahoo', t, code, flush=True)
        if n % 50 == 0:
            print(n, t, flush=True)
    with open(d + '_status.csv', 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['symbol', 'http'])
        w.writerows(sorted(status.items()))
    print('done', sum(v in (200, -1) for v in status.values()), 'of', len(status), flush=True)


if __name__ == '__main__':
    main()
