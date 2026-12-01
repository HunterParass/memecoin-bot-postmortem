"""Download prices and context series (PLAN.md section 2) into the scratch folder, one new folder per source.

Usage: python -I fetch_prices.py [spy] [nasdaq] [treasury] [context]   (default: all).
Nasdaq: one request per used ticker (members on or after mid-2009, ~560) plus SPY, 2 s apart (~20 min).
Writes nothing to the repo."""
import csv
import os
import sys
import time
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

S = common.S


def nasdaq_url(t, cls):
    return (f'https://api.nasdaq.com/api/quote/{urllib.parse.quote(t, safe="")}/chart?assetclass={cls}'
            '&fromdate=2009-01-01&todate=2026-11-30')


def spy():
    d = S + 'nasdaq_chart/'
    os.makedirs(d, exist_ok=True)
    print('nasdaq SPY', common.get_gz(nasdaq_url('SPY', 'etf'), d + 'SPY.json.gz', min_gap=2.0), flush=True)


def used_tickers():
    """Usable tickers of companies that were members on or after 2009-06-01 (earlier ones are never eligible)."""
    last = {r['ticker']: r['last_member'] for r in csv.DictReader(open(common.PEAD + 'universe_tickers.csv'))}
    return [r['ticker'] for r in common.usable_tickers() if last.get(r['ticker'], '9999') >= '2009-06-01']


def nasdaq():
    spy()
    d = S + 'nasdaq_chart/'
    status = {}
    ticks = list(dict.fromkeys(t.replace('.', '/') for t in used_tickers()))
    for n, t in enumerate(ticks):
        code = common.get_gz(nasdaq_url(t, 'stocks'), d + t.replace('/', '.') + '.json.gz', min_gap=2.0)
        status[t] = code
        if code not in (200, -1):
            print('nasdaq', t, code, flush=True)
        if n % 50 == 0:
            print(n, 'of', len(ticks), t, flush=True)
    with open(d + '_status.csv', 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['symbol', 'http'])
        w.writerows(sorted(status.items()))
    print('nasdaq done', sum(v in (200, -1) for v in status.values()), 'of', len(status), flush=True)


def treasury():
    d = S + 'treasury/'
    os.makedirs(d, exist_ok=True)
    for y in range(2009, 2027):
        url = ('https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/'
               f'{y}/all?type=daily_treasury_bill_rates&field_tdr_date_value={y}&page&_format=csv')
        print('treasury', y, common.get(url, d + f'{y}.csv', min_gap=1.5), flush=True)


def context():
    """BTC from Coinbase's public candles (300 days a request); SPY with dividends and SOL from Yahoo (one request
    each, context only; on a 429 it waits 5 minutes before the one retry)."""
    d = S + 'coinbase/'
    os.makedirs(d, exist_ok=True)
    t0 = 1606780800  # 2020-12-01
    end = 1796083200  # 2026-12-01
    k = 0
    while t0 < end:
        t1 = min(t0 + 299 * 86400, end)
        a = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(t0))
        b = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(t1))
        url = f'https://api.exchange.coinbase.com/products/BTC-USD/candles?granularity=86400&start={a}&end={b}'
        print('coinbase BTC', a, common.get(url, d + f'BTC-USD_{k:02d}.json', min_gap=2.0), flush=True)
        t0 = t1
        k += 1
    d = S + 'yahoo/'
    os.makedirs(d, exist_ok=True)
    for sym in ('SPY', 'SOL-USD'):
        url = (f'https://query1.finance.yahoo.com/v8/finance/chart/{sym}?period1=1606780800&period2=1796083200'
               '&interval=1d&events=div,split')
        print('yahoo', sym, common.get(url, d + f'{sym}.json', min_gap=10, tries=2, wait_429=300), flush=True)


if __name__ == '__main__':
    want = sys.argv[1:] or ['nasdaq', 'treasury', 'context']
    for w in want:
        globals()[w]()
