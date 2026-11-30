"""Step 4: daily prices from Yahoo's public chart API for every mapped ticker, plus SPY, ^IRX, BTC-USD, SOL-USD.

Raw files (gzipped JSON) go to scratch yahoo/. Writes nothing to the repo (prepare.py builds the panels).
Usage: fetch_yahoo.py [extra tickers...]
"""
import csv
import os
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mapping  # noqa: E402
import net  # noqa: E402

S = '/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r8pead/'
HERE = os.path.dirname(os.path.abspath(__file__)) + '/'
P1, P2 = 1041379200, 1796083200  # 2003-01-01 .. 2026-12-01 UTC


def yahoo_symbol(t):
    return t.replace('.', '-')


def main():
    os.makedirs(S + 'yahoo', exist_ok=True)
    ticks = ['SPY', '^IRX', 'BTC-USD', 'SOL-USD'] + sys.argv[1:]
    if os.path.exists(HERE + 'ticker_cik.csv'):
        for r in mapping.usable():
            ticks.append(yahoo_symbol(r['ticker']))
    else:  # the CIK lookup is still running: current members first
        for r in csv.DictReader(open(HERE + 'universe_tickers.csv')):
            if r['is_current'] == '1':
                ticks.append(yahoo_symbol(r['ticker']))
    status = {}
    for n, t in enumerate(dict.fromkeys(ticks)):
        url = (f'https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(t)}?period1={P1}&period2={P2}'
               '&interval=1d&events=div%2Csplit&includeAdjustedClose=true')
        code = net.get_gz(url, S + f'yahoo/{t}.json.gz', min_gap=1.0)
        status[t] = code
        if code not in (200, -1):
            print('yahoo', t, code, flush=True)
        if n % 100 == 0:
            print(n, t, flush=True)
    with open(S + 'yahoo/_status.csv', 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['symbol', 'http'])
        w.writerows(sorted(status.items()))
    print('done', sum(v in (200, -1) for v in status.values()), 'of', len(status))


if __name__ == '__main__':
    main()
