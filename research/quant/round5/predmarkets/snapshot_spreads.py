"""Snapshot of today's Polymarket order books: best bid and ask on open markets (public Gamma API, no key).

    python -I snapshot_spreads.py --out <empty scratch folder>                 # the snapshot
    python -I snapshot_spreads.py --out <same folder> --check 40               # then: what the history's points are

The snapshot lists open, active binary markets with lifetime volume >= $10,000 that end in 2-60 days, one end-day
at a time (the API refuses offsets past 2,000), and keeps their best bid, best ask, last trade, volume and tags.
--check N re-reads N random ones (fresh bid, ask and last trade) and the last hours of their price history, to see
whether the history's points sit at the mid or at the last trade. One request at a time, --sleep seconds apart.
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


def get(c, url, params, sleep):
    for attempt in range(6):
        try:
            r = c.get(url, params=params)
            if r.status_code == 200:
                time.sleep(sleep)
                return r.json()
            print("status", r.status_code, flush=True)
            if r.status_code in (400, 404, 422):
                time.sleep(sleep)
                return []
        except (httpx.HTTPError, ValueError) as e:
            print("error", type(e).__name__, flush=True)
        time.sleep(15 * (attempt + 1))
    return []


def snapshot(c, a):
    now = datetime.now(timezone.utc).replace(microsecond=0, second=0, minute=0)
    rows, seen = [], set()
    for k in range(2, 60):
        d0, d1 = now + timedelta(days=k), now + timedelta(days=k + 1) - timedelta(seconds=1)
        off = 0
        while off <= 2000:
            page = get(c, GAMMA, {"limit": 100, "offset": off, "closed": "false", "active": "true",
                                  "volume_num_min": 10000, "include_tag": "true",
                                  "end_date_min": d0.isoformat().replace("+00:00", "Z"),
                                  "end_date_max": d1.isoformat().replace("+00:00", "Z")}, a.sleep)
            for m in page:
                try:
                    toks = json.loads(m.get("clobTokenIds") or "[]")
                except ValueError:
                    toks = []
                if m["id"] in seen or len(toks) != 2 or m.get("bestBid") is None or m.get("bestAsk") is None:
                    continue
                seen.add(m["id"])
                rows.append({"id": m["id"], "bid": float(m["bestBid"]), "ask": float(m["bestAsk"]),
                             "last": m.get("lastTradePrice"), "volume": m.get("volumeNum"),
                             "tick": m.get("orderPriceMinTickSize"), "end": m.get("endDate"),
                             "tags": [t.get("label") for t in (m.get("tags") or []) if t.get("label")],
                             "token": toks[0]})
            off += 100
            if len(page) < 100:
                break
    print("open markets with quotes", len(rows), "taken", now.isoformat(), flush=True)
    json.dump({"taken": now.isoformat(), "markets": rows}, open(os.path.join(a.out, "spreads.json"), "w"))


def check(c, a):
    snap = json.load(open(os.path.join(a.out, "spreads.json")))
    pick = random.Random(20261130).sample(snap["markets"], min(a.check, len(snap["markets"])))
    out = []
    for row in pick:
        ms = get(c, GAMMA, {"id": row["id"]}, a.sleep)
        if not ms:
            continue
        m = ms[0]
        t = int(time.time())
        h = get(c, CLOB, {"market": row["token"], "startTs": t - 3 * 3600, "endTs": t, "fidelity": 1}, a.sleep)
        h = (h or {}).get("history", []) if isinstance(h, dict) else []
        if not h or m.get("bestBid") is None or m.get("bestAsk") is None:
            continue
        out.append({"bid": float(m["bestBid"]), "ask": float(m["bestAsk"]),
                    "last": float(m["lastTradePrice"]) if m.get("lastTradePrice") is not None else None,
                    "hist": float(h[-1]["p"]), "hist_age_s": t - int(h[-1]["t"])})
    json.dump(out, open(os.path.join(a.out, "price_check.json"), "w"))
    print("checked", len(out))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--sleep", type=float, default=1.1)
    ap.add_argument("--check", type=int, default=0)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    c = httpx.Client(timeout=60, headers={"User-Agent": "research-script"})
    if a.check:
        check(c, a)
    else:
        snapshot(c, a)


if __name__ == "__main__":
    main()
