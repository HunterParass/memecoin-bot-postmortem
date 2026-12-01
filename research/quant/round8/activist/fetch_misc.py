"""T-bill rates (US Treasury daily bill rates CSV) and BTC/SOL daily closes (Coinbase Exchange public candles).

Usage: fetch_misc.py  -> <scratch>/treasury/<year>.csv and <scratch>/coinbase/<PAIR>_<start>.json (comparison only).
"""
import datetime as dt
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
import common  # noqa: E402

TB = ('https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{y}/all'
      '?type=daily_treasury_bill_rates&field_tdr_date_value={y}&page&_format=csv')


def main():
    for y in range(2004, 2027):
        p = common.raw('treasury', f'{y}.csv')
        if not os.path.exists(p):
            code, body = common.get(TB.format(y=y), 'treasury', 1.5)
            print('treasury', y, code, flush=True)
            if code == 200:
                open(p, 'wb').write(body)
    for pair, start in (('BTC-USD', dt.date(2016, 6, 1)), ('SOL-USD', dt.date(2021, 5, 1))):
        d = start
        while d < dt.date(2026, 12, 1):
            e = min(d + dt.timedelta(days=290), dt.date(2026, 11, 30))
            p = common.raw('coinbase', f'{pair}_{d}.json')
            if not os.path.exists(p):
                url = (f'https://api.exchange.coinbase.com/products/{pair}/candles?granularity=86400'
                       f'&start={d}T00:00:00Z&end={e}T00:00:00Z')
                code, body = common.get(url, 'coinbase', 1.0)
                if code == 200:
                    open(p, 'wb').write(body)
                else:
                    print('coinbase', pair, d, code, flush=True)
            d = e + dt.timedelta(days=1)
    print('done')


if __name__ == '__main__':
    main()
