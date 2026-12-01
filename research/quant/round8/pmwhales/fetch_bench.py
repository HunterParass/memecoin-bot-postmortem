"""Comparison data: 3-month T-bill (US Treasury daily bill rates), SPY (Yahoo chart), BTC and SOL (Coinbase). Keyless.

    python -I fetch_bench.py --out <empty scratch folder>

Writes DTB3.csv (date, 13-week bill rate), spy.json, BTC-USD.json, SOL-USD.json and prints each one's return over
the test window (2025-12-01 to 2026-11-25) and the average T-bill rate.
"""
import argparse
import csv
import io
import json
import os
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder; ours is trusted
import common  # noqa: E402
import net  # noqa: E402


def text(url):
    time.sleep(1)
    req = urllib.request.Request(url, headers={"User-Agent": net.UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    lo, hi = common.TEST_START, common.CUTOFF
    tb = []
    for y in (2023, 2024, 2025, 2026):
        t = text("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/"
                 f"{y}/all?type=daily_treasury_bill_rates&field_tdr_date_value={y}&page&_format=csv")
        rows = list(csv.reader(io.StringIO(t)))
        col = next(i for i, h in enumerate(rows[0]) if "13 WEEKS" in h.upper() and "BANK DISCOUNT" in h.upper())
        for r in rows[1:]:
            if len(r) > col and r[col]:
                m, d_, y_ = r[0].split("/")
                tb.append((f"{y_}-{m}-{d_}", r[col]))
    tb.sort()
    with open(os.path.join(a.out, "DTB3.csv"), "w") as f:
        f.write("observation_date,DTB3\n" + "".join(f"{d},{v}\n" for d, v in tb))
    day = lambda s: time.mktime(time.strptime(s, "%Y-%m-%d"))  # noqa: E731
    vals = [float(v) for d, v in tb if lo <= day(d) <= hi]
    print(f"T-bill (13-week) average over the test window: {sum(vals) / len(vals):.2f}% a year ({len(vals)} days)")
    try:
        d = json.loads(text(f"https://query1.finance.yahoo.com/v8/finance/chart/SPY?period1={lo - 5 * common.DAY}"
                            f"&period2={hi + common.DAY}&interval=1d&events=div"))
        json.dump(d, open(os.path.join(a.out, "spy.json"), "w"))
        r = d["chart"]["result"][0]
        px = [(t_, c) for t_, c in zip(r["timestamp"], r["indicators"]["adjclose"][0]["adjclose"]) if c]
        inw = [p for p in px if lo - 4 * common.DAY <= p[0] <= hi]
        print(f"SPY (with dividends) {inw[0][1]:.2f} -> {inw[-1][1]:.2f}: {100 * (inw[-1][1] / inw[0][1] - 1):+.1f}%")
    except Exception as e:  # noqa: BLE001
        print("SPY unavailable:", str(e)[:100])
    for prod in ("BTC-USD", "SOL-USD"):
        candles = []
        for s0 in range(lo, hi, 290 * common.DAY):
            s1 = min(s0 + 290 * common.DAY, hi)
            iso = lambda x: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(x))  # noqa: E731
            candles += net.get(f"https://api.exchange.coinbase.com/products/{prod}/candles",
                               {"granularity": 86400, "start": iso(s0), "end": iso(s1)})
        candles = sorted({c[0]: c for c in candles}.values())
        json.dump(candles, open(os.path.join(a.out, f"{prod}.json"), "w"))
        print(f"{prod} {candles[0][3]:.2f} -> {candles[-1][4]:.2f}: {100 * (candles[-1][4] / candles[0][3] - 1):+.1f}%")


if __name__ == "__main__":
    main()
