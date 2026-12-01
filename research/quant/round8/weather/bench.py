"""Holding SPY, BTC and SOL over the test window (May 16 - Nov 29, 2026), from fetch_extras.py's downloads.

    python -I bench.py --bench <bench folder> --out <this folder>
"""
import argparse
import json
import os
from datetime import datetime, timezone

START, END = "2026-05-15", "2026-11-29"   # last close before the window, last day of the window


def series(pairs):
    out = []
    for t, v in pairs:
        if v is None:
            continue
        out.append((datetime.fromtimestamp(t, timezone.utc).date().isoformat(), float(v)))
    return [x for x in out if START <= x[0] <= END]


def stats(xs):
    first, last = xs[0][1], xs[-1][1]
    peak, dd = first, 0.0
    for _, v in xs:
        peak = max(peak, v)
        dd = min(dd, v / peak - 1)
    return {"from": xs[0][0], "to": xs[-1][0], "return": last / first - 1, "worst_fall": dd,
            "dollars_on_2000": 2000 * (last / first - 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    res = {}
    j = json.load(open(os.path.join(a.bench, "spy.json")))["chart"]["result"][0]
    res["SPY"] = stats(series(zip(j["timestamp"], j["indicators"]["adjclose"][0]["adjclose"])))
    b = json.load(open(os.path.join(a.bench, "bench.json")))
    res["BTC"] = stats(series(b["BTCUSDT"]))
    res["SOL"] = stats(series(b["SOLUSDT"]))
    days = 198
    res["SOL_staking_5pct_a_year"] = {"return": 1.05 ** (days / 365) - 1,
                                      "dollars_on_2000": 2000 * (1.05 ** (days / 365) - 1)}
    json.dump(res, open(os.path.join(a.out, "benchmarks.json"), "w"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
