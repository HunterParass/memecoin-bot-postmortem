"""The comparison lines over the holdout (2023-12-01 - 2026-10-31): $2,000 in BTC, in SOL, in T-bills, and at 5% a
year (SOL staking's rate, ignoring SOL's price).

Usage: python -I bench.py --misc <scratch>/store_misc --out bench.json
"""
import argparse
import csv
import datetime as dt
import json
import os

T0 = dt.datetime(2023, 12, 1, tzinfo=dt.timezone.utc)
T1 = dt.datetime(2026, 10, 31, tzinfo=dt.timezone.utc)


def close_on(path, when):
    rows = [(int(r["t"]), float(r["c"])) for r in csv.DictReader(open(path, encoding="utf-8"))]
    ts = int(when.timestamp())
    return [c for t, c in rows if t <= ts][-1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--misc", required=True)
    ap.add_argument("--out", default="bench.json")
    a = ap.parse_args()
    out = dict(start=T0.date().isoformat(), end=T1.date().isoformat())
    for sym in ("BTCUSDT", "SOLUSDT"):
        p = os.path.join(a.misc, f"{sym}_1d.csv")
        out[sym] = 2000 * close_on(p, T1) / close_on(p, T0)
    rates = [(dt.datetime.fromisoformat(r["date"]).replace(tzinfo=dt.timezone.utc), float(r["rate"]) / 100)
             for r in csv.DictReader(open(os.path.join(a.misc, "tbill_13w.csv"), encoding="utf-8"))]
    v, d = 2000.0, T0
    while d < T1:
        r = [x for t, x in rates if t <= d][-1]
        v *= 1 + r / 365
        d += dt.timedelta(days=1)
    out["tbills"] = v
    years = (T1 - T0).days / 365
    out["staking_5pct"] = 2000 * 1.05 ** years
    out["years"] = years
    json.dump(out, open(a.out, "w"), indent=1)
    print(out)


if __name__ == "__main__":
    main()
