"""Fetch the comparison series into the scratch store: the US Treasury's daily 13-week bill rate (2019-2026) and
BTCUSDT / SOLUSDT daily closes (Binance spot monthly 1d klines).

Usage: python -I fetch_misc.py --work <scratch>/work_misc --store <scratch>/store_misc
"""
import argparse
import io
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder; ours is trusted
from fetch_prices import binance_klines, fetch  # noqa: E402

TSY = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{y}/all"
       "?type=daily_treasury_bill_rates&field_tdr_date_value={y}&page&_format=csv")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", required=True)
    ap.add_argument("--store", required=True)
    a = ap.parse_args()
    os.makedirs(a.work, exist_ok=True)
    os.makedirs(a.store, exist_ok=True)
    rows = []
    for y in range(2018, 2027):
        b = fetch(TSY.format(y=y), a.work, sleep=1.0)
        if b is None:
            print("no treasury file", y)
            continue
        df = pd.read_csv(io.BytesIO(b))
        col = [c for c in df.columns if "13 WEEKS" in c.upper() and "COUPON" not in c.upper()]
        col = col[0] if col else [c for c in df.columns if "13" in c][0]
        rows.append(pd.DataFrame(dict(date=pd.to_datetime(df["Date"]), rate=df[col].astype(float))))
        print("treasury", y, len(df), col)
    tb = pd.concat(rows).sort_values("date")
    tb.to_csv(os.path.join(a.store, "tbill_13w.csv"), index=False)
    for sym in ("BTCUSDT", "SOLUSDT"):
        k = binance_klines("spot", sym, "1d", 1546300800, 1764460800 + 86400 * 365, a.work)
        k[["t", "c"]].to_csv(os.path.join(a.store, f"{sym}_1d.csv"), index=False)
        print(sym, len(k))


if __name__ == "__main__":
    main()
