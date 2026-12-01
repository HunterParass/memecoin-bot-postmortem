"""Daily prices and split/dividend events from Yahoo's public chart API for every usable ticker (the PEAD study's
mapping), plus SPY, ^IRX, BTC-USD and SOL-USD. One request about every 1.5 s. Raw gzipped JSON goes to scratch
yahoo/. Writes nothing to the repo."""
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
    ticks = ['SPY', '^IRX', 'BTC-USD', 'SOL-USD'] + [r['ticker'].replace('.', '-') for r in common.usable_tickers()]
    status = {}
    for n, t in enumerate(dict.fromkeys(ticks)):
        url = (f'https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(t)}?period1={P1}&period2={P2}'
               '&interval=1d&events=div%2Csplit&includeAdjustedClose=true')
        # Yahoo's limit is shared with other agents: on a refusal (429) wait 5, 10, 15 ... minutes (at most 15) and
        # ask again for the same symbol, up to 8 times; nothing else about the request changes.
        for k in range(9):
            code = common.get_gz(url, d + f'{t}.json.gz', min_gap=2.0, tries=1)
            if code != 429:
                break
            print('429 on', t, 'waiting', min(5 * (k + 1), 15), 'min', flush=True)
            time.sleep(60 * min(5 * (k + 1), 15))
        status[t] = code
        if code not in (200, -1):
            print('yahoo', t, code, flush=True)
        if n % 100 == 0:
            print(n, t, flush=True)
    with open(d + '_status.csv', 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['symbol', 'http'])
        w.writerows(sorted(status.items()))
    print('done', sum(v in (200, -1) for v in status.values()), 'of', len(status), flush=True)


if __name__ == '__main__':
    main()
