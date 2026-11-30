"""Step 2: the US Treasury's daily bill rates, and the small Yahoo sample (SPY's dividends and the cross-checks).

Usage: python -I fetch_other.py treasury | yahoo | check SYM [SYM...]
Raw files go to scratch treasury/, yahoo/ and yahoo_check/. Yahoo: one request per symbol, at least 3 s apart.
'check' fetches the stocks whose trade windows hold a move beyond +-25% (the data rule in PLAN.md section 2).
"""
import csv
import json
import os
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

TREASURY = ('https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/'
            '{y}/all?type=daily_treasury_bill_rates&field_tdr_date_value={y}&page&_format=csv')
YAHOO = ('https://query1.finance.yahoo.com/v8/finance/chart/{t}?period1=946684800&period2=1796083200'
         '&interval=1d&events=div%2Csplit&includeAdjustedClose=true')


def served():
    """Tickers of the companies Nasdaq serves dividends for (from step 1's status file)."""
    comp, _, _ = common.companies()
    out = set()
    for r in csv.DictReader(open(common.SCRATCH + 'nasdaq_div/_status.csv')):
        if r['class'] == 'stocks' and int(r['div_rows'] or 0) > 0 and r['symbol'] in comp:
            out.update(comp[r['symbol']]['tickers'])
        elif r['class'] == 'stocks' and 'Non-Nasdaq' not in r['message'] and r['symbol'] in comp:
            out.update(comp[r['symbol']]['tickers'])  # Nasdaq-listed, no dividends
    return out


def yahoo(symbols, folder):
    """One request per symbol, 15 s apart; on a 429 wait 3 minutes and try once more, then move on (amendment 7)."""
    os.makedirs(common.SCRATCH + folder, exist_ok=True)
    for t in symbols:
        code = common.get(YAHOO.format(t=urllib.parse.quote(t.replace('.', '-'), safe='')),
                          common.SCRATCH + f'{folder}/{t}.json', min_gap=15.0, tries=2, wait_429=180)
        print('yahoo', t, code, flush=True)


def main():
    what = sys.argv[1]
    if what == 'treasury':
        os.makedirs(common.SCRATCH + 'treasury', exist_ok=True)
        for y in range(2016, 2027):
            print(y, common.get(TREASURY.format(y=y), common.SCRATCH + f'treasury/bills_{y}.csv', min_gap=3.0))
    elif what == 'yahoo':
        nyse = common.nyse_sample(served())
        json.dump({'nyse_sample': nyse}, open(common.HERE + 'yahoo_sample.json', 'w'), indent=1)
        print('NYSE sample', nyse, flush=True)
        yahoo(['SPY'] + nyse + common.YAHOO_ETFS + ['SRET'] + common.YAHOO_NASDAQ, 'yahoo')
    elif what == 'some':  # named symbols into yahoo/ (amendment 7: SRET and the brief's named funds first)
        yahoo(sys.argv[2:], 'yahoo')
    elif what == 'check':
        yahoo(sys.argv[2:], 'yahoo_check')


if __name__ == '__main__':
    main()
