"""Compact Yahoo files (fetch_yahoo.py) -> one price panel (adjusted opens, dollar volume) and a metadata table.

Usage: python -I build_prices.py --yahoo DIR --out-panel panel.npz --out-meta meta.csv

As in round 5's politicians study (its build_prices.py), on SPY's trading days from 2003: for each symbol the
adjusted open (open x adjclose / close: total return, dividends reinvested) and the dollar volume (close x volume),
stored as float32 to keep the panel small. A lone one-day spike that reverses the next day (x3 then /3, or the
reverse) is treated as a bad print and blanked (counted in meta.csv).
"""
import argparse
import csv
import json
import os

import numpy as np


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--yahoo", required=True)
    ap.add_argument("--out-panel", required=True)
    ap.add_argument("--out-meta", required=True)
    a = ap.parse_args()
    metas = {}
    for line in open(os.path.join(a.yahoo, "meta.jsonl")):
        r = json.loads(line)
        metas[r["symbol"]] = r
    spy = np.load(os.path.join(a.yahoo, "SPY.npz"))
    days = spy["days"].astype(np.int64)
    days = np.unique(days[days >= np.datetime64("2003-01-01").astype("datetime64[D]").astype(np.int64)])
    T = len(days)
    have = [s for s in sorted(metas) if os.path.exists(os.path.join(a.yahoo, s + ".npz"))]
    OP = np.full((T, len(have)), np.nan, dtype=np.float32)
    DV = np.full((T, len(have)), np.nan, dtype=np.float32)
    rows = []
    syms = []
    for s, m in sorted(metas.items()):
        ft = m.get("first_trade")
        row = {"symbol": s, "status": m.get("status", ""), "type": m.get("type", ""),
               "long_name": m.get("long_name", ""), "short_name": m.get("short_name", ""),
               "first_trade": str(np.datetime64(int(ft) // 86400, "D")) if isinstance(ft, (int, float)) else "",
               "exchange": m.get("exchange", ""), "currency": m.get("currency", ""), "n_days": 0, "spikes": 0}
        p = os.path.join(a.yahoo, s + ".npz")
        if not os.path.exists(p):
            rows.append(row)
            continue
        z = np.load(p)
        d = z["days"].astype(np.int64)
        with np.errstate(invalid="ignore", divide="ignore"):
            ao = z["open"] * (z["adjclose"] / z["close"])
            dvol = z["close"] * z["volume"]
        i = np.searchsorted(days, d)
        ok = (i < T) & np.isfinite(ao) & (ao > 0)
        ok[ok] &= days[i[ok]] == d[ok]
        o = np.full(T, np.nan)
        dv = np.full(T, np.nan)
        o[i[ok]] = ao[ok]
        dv[i[ok]] = dvol[ok]
        # blank lone spikes: a jump of 3x or more that fully reverses on the next valid day
        idx = np.where(np.isfinite(o))[0]
        spikes = 0
        if len(idx) > 2:
            a0, a1, a2 = o[idx[:-2]], o[idx[1:-1]], o[idx[2:]]
            bad = ((a1 / a0 > 3) & (a2 / a1 < 1 / 3)) | ((a1 / a0 < 1 / 3) & (a2 / a1 > 3))
            o[idx[1:-1][bad]] = np.nan
            spikes = int(bad.sum())
        row["spikes"] = spikes
        row["n_days"] = int(np.isfinite(o).sum())
        if row["n_days"] == 0:
            row["status"] = "no_prices"
            rows.append(row)
            continue
        k = len(syms)
        syms.append(s)
        OP[:, k] = o
        DV[:, k] = dv
        rows.append(row)
    OP, DV = OP[:, :len(syms)], DV[:, :len(syms)]
    np.savez(a.out_panel, days=days, symbols=np.array(syms), open=OP, dvol=DV)
    with open(a.out_meta, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(len(syms), "symbols with prices;", len(rows) - len(syms), "without;", T, "days")


if __name__ == "__main__":
    main()
