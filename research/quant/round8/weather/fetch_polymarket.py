"""Polymarket prices for variant T5 (PLAN.md sections 2, 4 and 5), public keyless APIs.

    python -I fetch_polymarket.py --what prices --list <pmlist folder> --out <empty scratch folder>
    python -I fetch_polymarket.py --what snapshot --out <empty scratch folder>

prices: a seeded random 150 fit and 250 test city-days of the 10 US cities; for each market's YES token, the CLOB
price history (fidelity 60 minutes) over the 12 hours before 10:00 local on D. snapshot: today's best bid and ask of
every open US-city temperature market (Gamma), for the half-spread. One request about every 1.5 s.
"""
import argparse
import json
import os
import random
import sys
import time
from datetime import date

import httpx

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import POLY, SEED, SPLIT, TEST_END, decision_ts, load_jsonl  # noqa: E402

CLOB = "https://clob.polymarket.com/prices-history"
G = "https://gamma-api.polymarket.com"
SERIES = {"nyc": "10005", "chicago": "10726", "miami": "10728", "dallas": "10727", "atlanta": "10739",
          "seattle": "10734", "los-angeles": "11370", "austin": "11367", "houston": "11369",
          "san-francisco": "11371"}


def get(c, url, params):
    for attempt in range(6):
        try:
            r = c.get(url, params=params)
        except httpx.HTTPError:
            time.sleep(10 * (attempt + 1))
            continue
        time.sleep(1.5)
        if r.status_code == 200:
            return r.json()
        if r.status_code == 429:
            time.sleep(20 * (attempt + 1))
            continue
        return None
    return None


def event_day(e):
    return date.fromisoformat(e["end"][:10])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--what", required=True, choices=["prices", "snapshot"])
    ap.add_argument("--list")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    c = httpx.Client(timeout=60, headers={"User-Agent": "research-script"})
    if a.what == "snapshot":
        rows = []
        for city, sid in SERIES.items():
            j = get(c, G + "/events", {"series_id": sid, "closed": "false", "limit": 50})
            for e in j or []:
                for m in e.get("markets") or []:
                    rows.append({"city": city, "event": e.get("slug"), "label": m.get("groupItemTitle"),
                                 "bid": m.get("bestBid"), "ask": m.get("bestAsk"), "last": m.get("lastTradePrice"),
                                 "volume24": m.get("volume24hr"), "liquidity": m.get("liquidityNum"),
                                 "time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
        with open(os.path.join(a.out, "snapshot.json"), "w") as f:
            json.dump(rows, f)
        print("snapshot rows", len(rows))
        return
    ev = [e for e in load_jsonl(os.path.join(a.list, "events.jsonl")) if e["city"] in POLY and e.get("end")]
    fit = sorted((e for e in ev if event_day(e) <= SPLIT), key=lambda e: e["slug"])
    test = sorted((e for e in ev if SPLIT < event_day(e) <= TEST_END), key=lambda e: e["slug"])
    rng = random.Random(SEED)
    pick = [("fit", e) for e in rng.sample(fit, 150)] + [("test", e) for e in rng.sample(test, 250)]
    path = os.path.join(a.out, "prices.jsonl")
    done = set()
    if os.path.exists(path):
        done = {json.loads(x)["slug"] for x in open(path)}
    for i, (period, e) in enumerate(pick):
        if e["slug"] in done:
            continue
        t1 = decision_ts(event_day(e), POLY[e["city"]][1], "day")
        out = []
        for m in e["markets"]:
            if not m.get("yes_token"):
                continue
            j = get(c, CLOB, {"market": m["yes_token"], "startTs": t1 - 12 * 3600, "endTs": t1, "fidelity": 60})
            out.append({"label": m["label"], "resolved_yes": m["resolved_yes"],
                        "history": (j or {}).get("history") if j is not None else None})
        with open(path, "a") as f:
            f.write(json.dumps({"slug": e["slug"], "city": e["city"], "day": event_day(e).isoformat(),
                                "period": period, "decision_ts": t1, "markets": out}) + "\n")
        if i % 25 == 0:
            print(time.strftime("%H:%M:%S"), i, len(pick), flush=True)
    print("done", flush=True)


if __name__ == "__main__":
    main()
