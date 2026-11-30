"""Yahoo chart JSON files -> one price panel (adjusted opens, dollar volume) and a metadata table.

Usage: python -I build_prices.py --yahoo DIR --out-panel panel.npz --out-meta meta.csv

The panel is on SPY's trading days. For each symbol: the adjusted open (open x adjclose / close: total return,
dividends reinvested) and the dollar volume (close x volume). A lone one-day spike that reverses the next day
(x3 then /3, or the reverse) is treated as a bad print and blanked (counted in meta.csv).
"""
import argparse
import csv
import glob
import gzip
import json
import os

import numpy as np


def load(path):
    try:
        d = json.load(gzip.open(path) if path.endswith(".gz") else open(path))
    except (ValueError, OSError):
        return None, None
    res = (d.get("chart") or {}).get("result")
    if not res:
        return None, None
    r = res[0]
    m = r.get("meta", {})
    ts = r.get("timestamp") or []
    q = (r.get("indicators", {}).get("quote") or [{}])[0]
    adj = (r.get("indicators", {}).get("adjclose") or [{}])[0].get("adjclose")
    if not ts or not adj:
        return m, None
    off = m.get("gmtoffset", 0) or 0
    days = np.array([(t + off) // 86400 for t in ts], dtype=np.int64)
    arr = {k: np.array([np.nan if v is None else v for v in q.get(k, [])], dtype=float) for k in ("open", "close",
                                                                                             "volume")}
    arr["adj"] = np.array([np.nan if v is None else v for v in adj], dtype=float)
    return m, (days, arr)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--yahoo", required=True)
    ap.add_argument("--out-panel", required=True)
    ap.add_argument("--out-meta", required=True)
    a = ap.parse_args()
    m_spy, spy = load(os.path.join(a.yahoo, "SPY.json.gz"))
    days = spy[0]
    keep = days >= (np.datetime64("2012-01-01").astype("datetime64[D]").astype(np.int64))
    days = np.unique(days[keep])
    pos = {d: i for i, d in enumerate(days)}
    files = sorted(glob.glob(os.path.join(a.yahoo, "*.json.gz")))
    syms, opens, dvols, metas = [], [], [], []
    for f in files:
        s = os.path.basename(f)[:-8]
        m, data = load(f)
        row = {"symbol": s, "status": "ok", "type": "", "long_name": "", "short_name": "", "first_trade": "",
               "n_days": 0, "spikes": 0}
        if m is None:
            row["status"] = "no_data"
            metas.append(row)
            continue
        row.update({"type": m.get("instrumentType", ""), "long_name": m.get("longName", "") or "",
                    "short_name": m.get("shortName", "") or ""})
        ft = m.get("firstTradeDate")
        if ft is not None:
            row["first_trade"] = str(np.datetime64(int(ft) // 86400, "D"))
        if data is None:
            row["status"] = "no_prices"
            metas.append(row)
            continue
        d, arr = data
        o = np.full(len(days), np.nan)
        dv = np.full(len(days), np.nan)
        with np.errstate(invalid="ignore", divide="ignore"):
            ratio = arr["adj"] / arr["close"]
            ao = arr["open"] * ratio
            dvol = arr["close"] * arr["volume"]
        for k in range(len(d)):
            i = pos.get(d[k])
            if i is not None and np.isfinite(ao[k]) and ao[k] > 0:
                o[i] = ao[k]
                dv[i] = dvol[k]
        # blank lone spikes: a jump of 3x or more that fully reverses on the next valid day
        idx = np.where(np.isfinite(o))[0]
        spikes = 0
        for j in range(1, len(idx) - 1):
            a0, a1, a2 = o[idx[j - 1]], o[idx[j]], o[idx[j + 1]]
            if (a1 / a0 > 3 and a2 / a1 < 1 / 3) or (a1 / a0 < 1 / 3 and a2 / a1 > 3):
                o[idx[j]] = np.nan
                spikes += 1
        row["spikes"] = spikes
        row["n_days"] = int(np.isfinite(o).sum())
        if row["n_days"] == 0:
            row["status"] = "no_prices"
            metas.append(row)
            continue
        syms.append(s)
        opens.append(o.astype(np.float64))
        dvols.append(dv.astype(np.float32))
        metas.append(row)
    np.savez_compressed(a.out_panel, days=days, symbols=np.array(syms), open=np.vstack(opens).T,
                        dvol=np.vstack(dvols).T)
    with open(a.out_meta, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(metas[0].keys()))
        w.writeheader()
        w.writerows(metas)
    print(len(syms), "symbols with prices;", len(metas) - len(syms), "without;", len(days), "days")


if __name__ == "__main__":
    main()
