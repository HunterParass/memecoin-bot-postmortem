"""Download the public, keyless inputs (PLAN.md section 2) into the scratch folder, one new folder per source.

Usage: python -I fetch.py [nasdaq] [treasury] [yahoo] [french]   (default: all). About one request a second.
Nasdaq: one request per used ticker (~620) plus SPY, ~12 minutes. Writes nothing to the repo."""
import csv
import os
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

S = common.S


def nasdaq():
    d = S + 'nasdaq_chart/'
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
    print('nasdaq done', sum(v in (200, -1) for v in status.values()), 'of', len(status), flush=True)


def treasury():
    d = S + 'treasury/'
    os.makedirs(d, exist_ok=True)
    for y in range(2004, 2027):
        url = ('https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/'
               f'{y}/all?type=daily_treasury_bill_rates&field_tdr_date_value={y}&page&_format=csv')
        print('treasury', y, common.get(url, d + f'{y}.csv', min_gap=1.5), flush=True)


def yahoo():
    d = S + 'yahoo/'
    os.makedirs(d, exist_ok=True)
    url = ('https://query1.finance.yahoo.com/v8/finance/chart/SPY?period1=1041379200&period2=1796083200'
           '&interval=1d&events=div,split')
    print('yahoo SPY', common.get(url, d + 'SPY.json', min_gap=2, tries=3, wait_429=120), flush=True)


def french():
    d = S + 'french/'
    os.makedirs(d, exist_ok=True)
    base = 'https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/'
    for f in ['F-F_ST_Reversal_Factor_CSV.zip', '25_Portfolios_ME_Prior_1_0_CSV.zip',
              'F-F_Research_Data_Factors_CSV.zip']:
        print('french', f, common.get(base + f, d + f, min_gap=2), flush=True)


if __name__ == '__main__':
    want = sys.argv[1:] or ['nasdaq', 'treasury', 'yahoo', 'french']
    for w in want:
        globals()[w]()
