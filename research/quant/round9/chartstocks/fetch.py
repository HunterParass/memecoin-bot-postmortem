"""Download the public, keyless inputs (PLAN.md section 2) into the scratch folder, one new folder per source.

Usage: R9CS_SCRATCH=<folder> python -I fetch.py [reach] [nasdaq] [treasury] [yahoo]   (default: all but reach).
Nasdaq: one request per used ticker (~625) plus SPY, QQQ, IWM, at least 2 s apart (~25 minutes)."""
import csv
import datetime
import gzip
import json
import os
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402


def reach():
    """How far back does the chart endpoint go? Prints the first and last dates only (PLAN.md section 2)."""
    d = common.need_scratch() + 'nasdaq_reach/'
    os.makedirs(d, exist_ok=True)
    url = 'https://api.nasdaq.com/api/quote/SPY/chart?assetclass=etf&fromdate=1993-01-01&todate=2026-11-30'
    print('http', common.get_gz(url, d + 'SPY.json.gz'))
    rows = json.load(gzip.open(d + 'SPY.json.gz'))['data']['chart']
    dates = sorted(datetime.datetime.strptime(r['z']['dateTime'], '%m/%d/%Y').date().isoformat() for r in rows)
    print('rows', len(rows), 'first', dates[0], 'last', dates[-1])


def nasdaq():
    d = common.need_scratch() + 'nasdaq_chart/'
    os.makedirs(d, exist_ok=True)
    ticks = [(t, 'etf') for t in common.ETFS] + [(r['ticker'].replace('.', '/'), 'stocks')
                                                 for r in common.usable_tickers()]
    status = {}
    for n, (t, cls) in enumerate(dict.fromkeys(ticks)):
        url = (f'https://api.nasdaq.com/api/quote/{urllib.parse.quote(t, safe="")}/chart?assetclass={cls}'
               '&fromdate=2003-01-01&todate=2026-11-30')
        code = common.get_gz(url, d + t.replace('/', '.') + '.json.gz', min_gap=2.1)
        status[t] = code
        if code not in (200, -1):
            print('nasdaq', t, code, flush=True)
        if n % 50 == 0:
            print(n, flush=True)
    with open(d + '_status.csv', 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['symbol', 'http'])
        w.writerows(sorted(status.items()))
    print('nasdaq done', sum(v in (200, -1) for v in status.values()), 'of', len(status), flush=True)


def treasury():
    d = common.need_scratch() + 'treasury/'
    os.makedirs(d, exist_ok=True)
    for y in range(2003, 2027):
        url = ('https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/'
               f'{y}/all?type=daily_treasury_bill_rates&field_tdr_date_value={y}&page&_format=csv')
        print('treasury', y, common.get(url, d + f'{y}.csv', min_gap=2.1), flush=True)


def yahoo():
    d = common.need_scratch() + 'yahoo/'
    os.makedirs(d, exist_ok=True)
    for sym in ['SPY', 'BTC-USD']:
        url = (f'https://query1.finance.yahoo.com/v8/finance/chart/{sym}?period1=1514764800&period2=1796083200'
               '&interval=1d&events=div,split')
        print('yahoo', sym, common.get(url, d + f'{sym}.json', min_gap=5, tries=2, wait_429=300), flush=True)


if __name__ == '__main__':
    for w in sys.argv[1:] or ['nasdaq', 'treasury', 'yahoo']:
        globals()[w]()
