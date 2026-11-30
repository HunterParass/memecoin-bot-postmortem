"""Parse the raw Binance downloads into three compact tables in the scratch folder (no returns computed here).

  spot.parquet    sym, date, open, high, low, close, quote_vol   (Binance spot, UTC days)
  perp.parquet    sym, date, high, close, quote_vol              (USD-M perpetual, UTC days)
  funding.parquet sym, time (UTC), rate                          (USD-M funding, each funding time)

Usage: python -I prices.py
"""
import glob
import io
import json
import os
import re
import sys
import zipfile

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import SCRATCH  # noqa: E402

KCOLS = ["open_time", "open", "high", "low", "close", "volume", "close_time", "quote_volume", "count",
         "taker_buy_volume", "taker_buy_quote_volume", "ignore"]


def ms_to_date(ms):
    return pd.to_datetime(ms, unit="ms", utc=True).dt.tz_localize(None).dt.normalize()


def read_zip_csv(path, cols):
    with zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist() if n.endswith(".csv")]
        if not names:
            return None
        raw = z.read(names[0]).decode("utf-8", "replace")
    first = raw.split("\n", 1)[0]
    has_header = bool(re.search(r"[a-z]", first))
    df = pd.read_csv(io.StringIO(raw), header=0 if has_header else None)
    if not has_header:
        df.columns = cols[: df.shape[1]]
    return df


def spot():
    rows = []
    for f in sorted(glob.glob(os.path.join(SCRATCH, "binance_spot", "*_*.json"))):
        sym = os.path.basename(f).rsplit("_", 1)[0]
        k = json.load(open(f))
        if not k:
            continue
        df = pd.DataFrame(k, columns=KCOLS)
        df["sym"] = sym
        rows.append(df)
    df = pd.concat(rows, ignore_index=True)
    out = pd.DataFrame({
        "sym": df["sym"], "date": ms_to_date(df["open_time"].astype("int64")),
        "open": df["open"].astype(float), "high": df["high"].astype(float), "low": df["low"].astype(float),
        "close": df["close"].astype(float), "quote_vol": df["quote_volume"].astype(float),
    })
    out = out.drop_duplicates(["sym", "date"], keep="last").sort_values(["sym", "date"])
    out.to_parquet(os.path.join(SCRATCH, "spot.parquet"), index=False)
    print("spot", out["sym"].nunique(), "symbols", len(out), "rows")


def perp():
    rows, frows = [], []
    for f in sorted(glob.glob(os.path.join(SCRATCH, "binance_um", "*-1d-*.zip"))):
        sym = os.path.basename(f).split("-1d-")[0]
        df = read_zip_csv(f, KCOLS)
        if df is None or df.empty:
            continue
        rows.append(pd.DataFrame({
            "sym": sym, "date": ms_to_date(df["open_time"].astype("int64")), "high": df["high"].astype(float),
            "close": df["close"].astype(float), "quote_vol": df["quote_volume"].astype(float),
        }))
    for f in sorted(glob.glob(os.path.join(SCRATCH, "binance_um", "*-fundingRate-*.zip"))):
        sym = os.path.basename(f).split("-fundingRate-")[0]
        df = read_zip_csv(f, ["calc_time", "funding_interval_hours", "last_funding_rate"])
        if df is None or df.empty:
            continue
        frows.append(pd.DataFrame({
            "sym": sym, "time": pd.to_datetime(df["calc_time"].astype("int64"), unit="ms"),
            "rate": df["last_funding_rate"].astype(float),
        }))
    p = pd.concat(rows, ignore_index=True).drop_duplicates(["sym", "date"], keep="last").sort_values(["sym", "date"])
    p.to_parquet(os.path.join(SCRATCH, "perp.parquet"), index=False)
    fu = pd.concat(frows, ignore_index=True).drop_duplicates(["sym", "time"]).sort_values(["sym", "time"])
    fu.to_parquet(os.path.join(SCRATCH, "funding.parquet"), index=False)
    print("perp", p["sym"].nunique(), "symbols", len(p), "rows; funding", fu["sym"].nunique(), "symbols", len(fu))


if __name__ == "__main__":
    which = sys.argv[1:] or ["spot", "perp"]
    if "spot" in which:
        spot()
    if "perp" in which:
        perp()
