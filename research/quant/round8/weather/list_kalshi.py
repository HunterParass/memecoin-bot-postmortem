"""List Kalshi's daily high-temperature markets (public market data, no key). Prices are dropped on purpose.

    python -I list_kalshi.py --series KXHIGHNY,KXHIGHCHI --out <empty scratch folder>

For each series: every market from the historical endpoint (settled before Kalshi's archive cutoff) and the live
endpoint (status settled). Saves only structure: ticker, event, strikes, times, result, volume. No bid, ask or last
price is kept (the plan is committed before any price is read). One request a second, generic User-Agent.
"""
import argparse
import json
import os
import time

import httpx

B = "https://api.elections.kalshi.com/trade-api/v2"
KEEP = ["ticker", "event_ticker", "market_type", "strike_type", "floor_strike", "cap_strike", "yes_sub_title",
        "open_time", "close_time", "expected_expiration_time", "status", "result", "volume_fp", "open_interest_fp",
        "can_close_early", "rules_primary"]


class Client:
    def __init__(self, sleep=1.0):
        self.c = httpx.Client(timeout=60, headers={"User-Agent": "research-script"})
        self.sleep = sleep
        self.n = 0

    def get(self, path, params=None):
        for attempt in range(8):
            try:
                r = self.c.get(B + path, params=params)
            except httpx.HTTPError as e:
                print("error", type(e).__name__, flush=True)
                time.sleep(10 * (attempt + 1))
                continue
            self.n += 1
            if r.status_code == 200:
                time.sleep(self.sleep)
                return r.json()
            if r.status_code == 429:
                time.sleep(float(r.headers.get("x-ratelimit-reset") or 5) + 2 + 5 * attempt)
                continue
            if r.status_code in (400, 404):
                time.sleep(self.sleep)
                return None
            print("status", r.status_code, path, flush=True)
            time.sleep(10 * (attempt + 1))
        return None


def slim(m, series, source):
    out = {k: m.get(k) for k in KEEP}
    out["rules_primary"] = (out["rules_primary"] or "")[:300]
    out.update(series=series, source=source)
    return out


def page_all(cl, path, params):
    cur, rows = None, []
    while True:
        p = dict(params)
        if cur:
            p["cursor"] = cur
        j = cl.get(path, p)
        if not j:
            break
        rows += j.get("markets", [])
        cur = j.get("cursor")
        if not cur or not j.get("markets"):
            break
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--series", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    cl = Client()
    path = os.path.join(a.out, "markets.jsonl")
    done = set()
    if os.path.exists(path):
        done = {json.loads(x)["series"] for x in open(path)}
    for ser in a.series.split(","):
        if ser in done:
            continue
        hist = page_all(cl, "/historical/markets", {"series_ticker": ser, "limit": 1000})
        rows = [slim(m, ser, "hist") for m in hist]
        rows += [slim(m, ser, "live") for m in page_all(cl, "/markets", {"series_ticker": ser, "status": "settled",
                                                                          "limit": 1000})]
        with open(path, "a") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")
        print(ser, len(rows), "requests", cl.n, flush=True)


if __name__ == "__main__":
    main()
