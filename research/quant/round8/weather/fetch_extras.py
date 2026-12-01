"""Two small reads for the report (PLAN.md section 8), public and keyless.

    python -I fetch_extras.py --what books --out <empty scratch folder>
    python -I fetch_extras.py --what bench --out <empty scratch folder>

books: today's Kalshi order books for every open market of the 24 series (size resting at the best YES ask), once.
bench: daily closes of SPY (Yahoo chart API, one request) and BTC, SOL (Binance public klines) over the test window.
"""
import argparse
import json
import os
import time

import httpx

K = "https://api.elections.kalshi.com/trade-api/v2"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--what", required=True, choices=["books", "bench"])
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    c = httpx.Client(timeout=60, headers={"User-Agent": "research-script"})
    if a.what == "books":
        import sys
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from common import KALSHI
        rows = []
        for ser in sorted(set(KALSHI) - {"KXHIGHHOU"}):
            r = c.get(K + "/markets", params={"series_ticker": ser, "status": "open", "limit": 100})
            time.sleep(1.2)
            if r.status_code != 200:
                continue
            for m in r.json().get("markets", []):
                b = c.get(K + f"/markets/{m['ticker']}/orderbook", params={"depth": 5})
                time.sleep(1.2)
                if b.status_code != 200:
                    continue
                ob = b.json().get("orderbook_fp") or b.json().get("orderbook") or {}
                rows.append({"series": ser, "ticker": m["ticker"], "event": m["event_ticker"],
                             "close": m.get("close_time"), "book": ob,
                             "time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
        json.dump(rows, open(os.path.join(a.out, "books.json"), "w"))
        print("books", len(rows))
        return
    out = {}
    p1, p2 = 1778716800, 1780272000 + 200 * 86400   # 2026-05-14 .. well past 2026-11-30
    r = c.get("https://query1.finance.yahoo.com/v8/finance/chart/SPY",
              params={"period1": p1, "period2": p2, "interval": "1d", "events": "div"})
    time.sleep(2)
    if r.status_code == 200:
        j = r.json()["chart"]["result"][0]
        out["SPY"] = list(zip(j["timestamp"], j["indicators"]["adjclose"][0]["adjclose"]))
    for sym in ("BTCUSDT", "SOLUSDT"):
        r = c.get("https://data-api.binance.vision/api/v3/klines",
                  params={"symbol": sym, "interval": "1d", "startTime": p1 * 1000, "limit": 1000})
        time.sleep(2)
        if r.status_code == 200:
            out[sym] = [(k[0] // 1000, float(k[4])) for k in r.json()]
    json.dump(out, open(os.path.join(a.out, "bench.json"), "w"))
    print({k: len(v) for k, v in out.items()})


if __name__ == "__main__":
    main()
