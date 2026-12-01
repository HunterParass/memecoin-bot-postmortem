"""Context numbers (no bar): holding SPY, BTC and SOL (and SOL staked at ~5% a year) over the quarterly test window.

Usage: python -I context.py <scratch-root>     writes context.json here
"""
import datetime as dt
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def series(root, sym):
    r = json.load(open(os.path.join(root, "yahoo", sym + ".json")))["chart"]["result"][0]
    off = r["meta"].get("gmtoffset", 0)
    out = {}
    for ts, a in zip(r["timestamp"], r["indicators"]["adjclose"][0]["adjclose"]):
        if a:
            out[dt.datetime.fromtimestamp(ts + off, dt.timezone.utc).strftime("%Y-%m-%d")] = a
    return out


def perf(s, start, end, extra=0.0):
    ds = sorted(d for d in s if start <= d <= end)
    v = np.array([s[d] for d in ds])
    t = np.array([(dt.date.fromisoformat(d) - dt.date.fromisoformat(ds[0])).days / 365.25 for d in ds])
    v = v * np.exp(np.log1p(extra) * t)
    yrs = t[-1]
    return {"from": ds[0], "to": ds[-1], "end_2000": round(float(2000 * v[-1] / v[0])),
            "a_year": round(float((v[-1] / v[0]) ** (1 / yrs) - 1), 4),
            "worst_fall": round(float(np.min(v / np.maximum.accumulate(v) - 1)), 3)}


def main(root):
    res = json.load(open(os.path.join(HERE, "results.json")))
    a, b = res["rules"]["2_widest10"]["first_decision"], res["data_end"]
    out = {"window": [a, b]}
    for sym in ("SPY", "BTC-USD", "SOL-USD"):
        out[sym] = perf(series(root, sym), a, b)
    out["SOL staked (+5% a year, assumed)"] = perf(series(root, "SOL-USD"), a, b, 0.05)
    json.dump(out, open(os.path.join(HERE, "context.json"), "w"), indent=1)
    print(out)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
