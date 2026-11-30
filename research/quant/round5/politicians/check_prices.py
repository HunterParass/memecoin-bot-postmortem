"""Check Yahoo's prices against a second keyless source (Nasdaq's public historical endpoint) on a sample.

Usage: python -I check_prices.py --yahoo DIR --nasdaq DIR --symbols SPY,AAPL,... --out price_check.json
(fetch the Nasdaq files first with fetch.py; see RESULTS.md). Both sources are split-adjusted; neither close here
includes dividends, so the raw closes and opens are compared on the same days.
"""
import argparse
import datetime as dt
import gzip
import json
import os

import numpy as np


def yahoo(path):
    d = json.load(gzip.open(path))["chart"]["result"][0]
    off = d["meta"].get("gmtoffset", 0) or 0
    q = d["indicators"]["quote"][0]
    out = {}
    for t, o, c in zip(d["timestamp"], q["open"], q["close"]):
        if o is not None and c is not None:
            out[dt.date.fromtimestamp(0) + dt.timedelta(days=(t + off) // 86400)] = (o, c)
    return out


def nasdaq(path):
    rows = json.load(open(path))["data"]["tradesTable"]["rows"]
    out = {}
    for r in rows:
        m, d_, y = (int(x) for x in r["date"].split("/"))

        def num(s):
            return float(s.replace("$", "").replace(",", ""))
        try:
            out[dt.date(y, m, d_)] = (num(r["open"]), num(r["close"]))
        except ValueError:
            continue
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--yahoo", required=True)
    ap.add_argument("--nasdaq", required=True)
    ap.add_argument("--symbols", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    res = {}
    for s in a.symbols.split(","):
        yp = os.path.join(a.yahoo, s + ".json.gz")
        npth = os.path.join(a.nasdaq, s + ".json")
        if not (os.path.exists(yp) and os.path.exists(npth)):
            res[s] = "missing"
            continue
        try:
            y, n = yahoo(yp), nasdaq(npth)
        except (KeyError, TypeError, IndexError):
            res[s] = "no prices in one source (delisted or unknown there)"
            continue
        common = sorted(set(y) & set(n))
        if not common:
            res[s] = "no common days"
            continue
        yc = np.array([y[k][1] for k in common])
        nc = np.array([n[k][1] for k in common])
        yo = np.array([y[k][0] for k in common])
        no = np.array([n[k][0] for k in common])
        dc = np.abs(yc / nc - 1)
        do = np.abs(yo / no - 1)
        res[s] = {"days": len(common), "from": str(common[0]), "to": str(common[-1]),
                  "close_within_0.5pct": float((dc < 0.005).mean()), "close_max_dev": float(dc.max()),
                  "open_within_0.5pct": float((do < 0.005).mean()), "open_max_dev": float(do.max()),
                  "open_to_open_total_yahoo": float(yo[-1] / yo[0] - 1),
                  "open_to_open_total_nasdaq": float(no[-1] / no[0] - 1),
                  "only_yahoo_days": len(set(k for k in y if common[0] <= k <= common[-1]) - set(n)),
                  "only_nasdaq_days": len(set(k for k in n if common[0] <= k <= common[-1]) - set(y))}
    json.dump(res, open(a.out, "w"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
