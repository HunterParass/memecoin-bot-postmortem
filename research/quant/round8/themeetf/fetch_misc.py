"""T-bill rates (US Treasury daily bill rates CSV) and BTC/SOL daily closes (Coinbase Exchange), for comparisons.

Usage: R8THEME_RAW=<scratch> python -I fetch_misc.py
  $R8THEME_RAW/treasury/bills_<year>.csv
  $R8THEME_RAW/coinbase/<PAIR>.json   [[unix time, low, high, open, close, volume], ...]
"""
import datetime as dt
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
from common import get, pace, raw  # noqa: E402

TREAS = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{y}/all"
         "?type=daily_treasury_bill_rates&field_tdr_date_value={y}&page&_format=csv")
CB = "https://api.exchange.coinbase.com/products/{p}/candles?granularity=86400&start={a}&end={b}"


def main():
    for y in range(2007, 2027):
        path = raw("treasury", f"bills_{y}.csv")
        if os.path.exists(path):
            continue
        pace("treasury", 2.0)
        code, body = get(TREAS.format(y=y), accept="text/csv")
        if code == 200:
            open(path, "wb").write(body)
        print("treasury", y, code, len(body), flush=True)
    for pair, start in (("BTC-USD", dt.date(2019, 12, 1)), ("SOL-USD", dt.date(2021, 6, 1))):
        path = raw("coinbase", f"{pair}.json")
        if os.path.exists(path):
            continue
        rows, a = [], start
        while a < dt.date(2026, 12, 1):
            b = min(a + dt.timedelta(days=299), dt.date(2026, 11, 30))
            pace("coinbase", 1.5)
            code, body = get(CB.format(p=pair, a=a.isoformat() + "T00:00:00Z", b=b.isoformat() + "T23:59:59Z"))
            if code == 200:
                rows += json.loads(body)
            a = b + dt.timedelta(days=1)
        rows = sorted({r[0]: r for r in rows}.values())
        json.dump(rows, open(path, "w"))
        print(pair, len(rows), flush=True)


if __name__ == "__main__":
    main()
