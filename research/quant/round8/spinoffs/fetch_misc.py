"""Context series: the US Treasury's daily T-bill rates (one CSV a year, 2004-2026) and Coinbase Exchange daily
candles for BTC-USD and SOL-USD (300 days a request). Raw files go to <scratch>/treasury/ and <scratch>/coinbase/."""
import datetime as dt
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402


def treasury():
    for y in range(2004, 2027):
        url = (f'https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/'
               f'{y}/all?type=daily_treasury_bill_rates&field_tdr_date_value={y}&page&_format=csv')
        code, _ = common.get(url, common.raw('treasury', f'{y}.csv'), gap=2.0, host='treas', accept='text/csv')
        print('treasury', y, code, flush=True)


def coinbase():
    for pair, start in (('BTC-USD', dt.date(2015, 7, 20)), ('SOL-USD', dt.date(2021, 6, 1))):
        a = start
        while a < dt.date(2026, 12, 1):
            b = min(a + dt.timedelta(days=299), dt.date(2026, 11, 30))
            url = (f'https://api.exchange.coinbase.com/products/{pair}/candles?granularity=86400'
                   f'&start={a}T00:00:00Z&end={b}T23:59:59Z')
            code, _ = common.get(url, common.raw('coinbase', f'{pair}_{a}.json'), gap=1.5, host='cb')
            print(pair, a, code, flush=True)
            a = b + dt.timedelta(days=1)


if __name__ == '__main__':
    treasury()
    coinbase()
