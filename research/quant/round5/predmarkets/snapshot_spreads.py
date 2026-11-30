"""Snapshot of today's Polymarket order books: best bid and ask on open markets (public Gamma API, no key).

    python -I snapshot_spreads.py --out <empty scratch folder>

Lists open, active binary markets with lifetime volume >= $10,000 that end in 2-60 days (pages of 100, one request
at a time) and keeps their best bid, best ask, last trade, volume and tags. For --check of them it also reads the
last hours of the price history, to see whether its points sit at the mid or at the last trade.
"""
import argparse
import json
import os
import random
import time
from datetime import datetime, timedelta, timezone

import httpx

GAMMA = "https://gamma-api.polymarket.com/markets"
CLOB = "https://clob.polymarket.com/prices-history"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--sleep", type=float, default=1.1)
    ap.add_argument("--check", type=int, default=60)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    c = httpx.Client(timeout=60, headers={"User-Agent": "research-script"})
    now = datetime.now(timezone.utc).replace(microsecond=0)
    rows, off = [], 0
    while True:
        r = c.get(GAMMA, params={"limit": 100, "offset": off, "closed": "false", "active": "true",
                                 "volume_num_min": 10000, "include_tag": "true",
                                 "end_date_min": (now + timedelta(days=2)).isoformat().replace("+00:00", "Z"),
                                 "end_date_max": (now + timedelta(days=60)).isoformat().replace("+00:00", "Z")})
        time.sleep(a.sleep)
        if r.status_code != 200:
            print("status", r.status_code)
            time.sleep(20)
            continue
        page = r.json()
        for m in page:
            try:
                toks = json.loads(m.get("clobTokenIds") or "[]")
            except ValueError:
                toks = []
            if len(toks) != 2 or m.get("bestBid") is None or m.get("bestAsk") is None:
                continue
            rows.append({"id": m["id"], "bid": float(m["bestBid"]), "ask": float(m["bestAsk"]),
                         "last": m.get("lastTradePrice"), "volume": m.get("volumeNum"),
                         "tick": m.get("orderPriceMinTickSize"), "end": m.get("endDate"),
                         "tags": [t.get("label") for t in (m.get("tags") or []) if t.get("label")],
                         "token": toks[0]})
        off += 100
        if len(page) < 100 or off >= 20000:
            break
    print("open markets with quotes", len(rows), "taken", now.isoformat())
    rng = random.Random(20261130)
    for row in rng.sample(rows, min(a.check, len(rows))):
        t = int(time.time())
        r = c.get(CLOB, params={"market": row["token"], "startTs": t - 3 * 3600, "endTs": t, "fidelity": 1})
        time.sleep(a.sleep)
        try:
            h = r.json().get("history", [])
        except ValueError:
            h = []
        row["hist_last"] = h[-1]["p"] if h else None
        row["hist_last_age_s"] = t - h[-1]["t"] if h else None
    json.dump({"taken": now.isoformat(), "markets": rows}, open(os.path.join(a.out, "spreads.json"), "w"))


if __name__ == "__main__":
    main()
