"""Comparisons over the scored period (Mar 1, 2024 - Oct 31, 2026): T-bills (US Treasury daily bill rates), SPY
(Nasdaq's public quote API, price only), holding BTC and SOL (Binance spot closes from the downloaded minutes).
Writes bench.json.

Usage: python -I bench.py fetch | calc
"""
import json
import os
import subprocess
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
from common import HERE, get, raw_dir  # noqa: E402

START, END = "2024-03-01", "2026-10-31"
TSY = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{y}/all"
       "?type=daily_treasury_bill_rates&field_tdr_date_value={y}&page&_format=csv")
NASDAQ = ("https://api.nasdaq.com/api/quote/SPY/historical?assetclass=etf&fromdate=2024-02-20&limit=9999"
          "&todate=2026-11-05")


def fetch():
    d = raw_dir("treasury")
    for y in (2024, 2025, 2026):
        f = d / f"bills_{y}.csv"
        if not f.exists():
            f.write_bytes(get(TSY.format(y=y)))
    d = raw_dir("nasdaq")
    f = d / "spy.json"
    if not f.exists():
        # the API refuses Python's HTTP client (403) but answers curl; same generic User-Agent, one request
        subprocess.run(["curl", "-s", "-A", "research-script", "-H", "Accept: */*", "-o", str(f), NASDAQ], check=True)
    print("fetched")


def hold(sym, start, end):
    from fetch import SCORED_MONTHS
    base = raw_dir("min1_spot") / sym
    first = last = None
    for mo in SCORED_MONTHS:
        p = base / f"{mo}.npz"
        if not p.exists():
            return None
        c = np.load(p)["close"]
        c = c[np.isfinite(c)]
        if first is None:
            first = float(c[0])
        last = float(c[-1])
    return first, last


def calc():
    yrs = (pd.Timestamp(END) - pd.Timestamp(START)).days / 365.25 + 1 / 365.25
    out = {"start": START, "end": END, "years": yrs}
    frames = []
    for y in (2024, 2025, 2026):
        frames.append(pd.read_csv(raw_dir("treasury") / f"bills_{y}.csv"))
    t = pd.concat(frames)
    t["Date"] = pd.to_datetime(t["Date"])
    t = t[(t["Date"] >= START) & (t["Date"] <= END)]
    col = [c for c in t.columns if "13 WEEKS COUPON EQUIVALENT" in c.upper()][0]
    r = float(t[col].astype(float).mean())
    out["tbill_13w_avg_pct"] = r
    out["tbill_usd_2000_end"] = 2000 * (1 + r / 100) ** yrs
    j = json.loads((raw_dir("nasdaq") / "spy.json").read_text())
    rows = j["data"]["tradesTable"]["rows"]
    s = pd.DataFrame(rows)
    s["date"] = pd.to_datetime(s["date"])
    s["close"] = s["close"].str.replace("$", "").str.replace(",", "").astype(float)
    s = s.sort_values("date")
    a = s[s["date"] < START].iloc[-1]["close"]
    b = s[s["date"] <= END].iloc[-1]["close"]
    out["spy_price_change_pct"] = 100 * (b / a - 1)
    out["spy_usd_2000_end_price_only"] = 2000 * b / a
    out["spy_note"] = "price only; SPY's dividends add about 1.2-1.3% a year"
    for sym in ("BTCUSDT", "SOLUSDT"):
        h = hold(sym, START, END)
        if h:
            out[f"{sym}_hold_pct"] = 100 * (h[1] / h[0] - 1)
            out[f"{sym}_usd_2000_end"] = 2000 * h[1] / h[0] * (1 - 0.0012) ** 2
    if "SOLUSDT_usd_2000_end" in out:
        out["SOL_staked_5pct_usd_2000_end"] = out["SOLUSDT_usd_2000_end"] * 1.05 ** yrs
    (HERE / "bench.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    {"fetch": fetch, "calc": calc}[sys.argv[1]]()
