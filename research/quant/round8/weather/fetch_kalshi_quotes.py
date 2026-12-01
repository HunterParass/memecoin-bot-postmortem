"""Hourly quotes (best YES bid/ask) for the fit sample and every test city-day (PLAN.md sections 2 and 5).

    python -I fetch_kalshi_quotes.py --list <klist folder> --out <empty scratch folder> --deadline 2026-12-01T07:32:00Z

Order: the 1,000 sampled fit city-days first, then every test city-day in a seeded random order. Window: from each
market's open to 10:00 local on D. Archived markets (closed before Oct 1, 2026): one request a market; later ones:
one request an event. Resumes from what <out> holds. One request about a second; on 429 it waits.
Writes candles.jsonl: {"event", "series", "period", "ticker", "candles": [[end_ts, bid, ask, last, volume], ...]}.
"""
import argparse
import json
import os
import random
import sys
import time

import httpx

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import KALSHI, SEED, SPLIT, TEST_END, decision_ts, event_date, load_jsonl, ts  # noqa: E402

B = "https://api.elections.kalshi.com/trade-api/v2"
CUTOFF = ts("2026-10-01T00:00:00Z")


class Client:
    def __init__(self, sleep=1.0):
        self.c = httpx.Client(timeout=60, headers={"User-Agent": "research-script"})
        self.sleep, self.n, self.n429 = sleep, 0, 0

    def get(self, path, params=None):
        for attempt in range(10):
            t0 = time.time()
            try:
                r = self.c.get(B + path, params=params)
            except httpx.HTTPError as e:
                print("error", type(e).__name__, flush=True)
                time.sleep(10 * (attempt + 1))
                continue
            self.n += 1
            if r.status_code == 200:
                time.sleep(max(0.0, self.sleep - (time.time() - t0)))   # about one request a second
                return r.json()
            if r.status_code == 429:
                self.n429 += 1
                time.sleep(float(r.headers.get("x-ratelimit-reset") or 5) + 3 + 5 * attempt)
                continue
            if r.status_code in (400, 404):
                time.sleep(self.sleep)
                return None
            print("status", r.status_code, path, flush=True)
            time.sleep(10 * (attempt + 1))
        return None


def side(k, name):
    d = k.get(name) or {}
    return d.get("close_dollars", d.get("close"))


def rows_of(cands):
    return [[k.get("end_period_ts"), side(k, "yes_bid"), side(k, "yes_ask"), side(k, "price"),
             k.get("volume_fp", k.get("volume"))] for k in cands or []]


def plan_events(listing):
    ms = {}
    for m in load_jsonl(os.path.join(listing, "markets.jsonl")):
        if m["series"] in KALSHI and m["result"] in ("yes", "no"):
            ms.setdefault(m["ticker"], m)
    ev = {}
    for m in ms.values():
        ev.setdefault(m["event_ticker"], []).append(m)
    fit, test = [], []
    for e, L in ev.items():
        d = event_date(e)
        (fit if d <= SPLIT else test if d <= TEST_END else []).append(e)
    rng = random.Random(SEED)
    fit_s = rng.sample(sorted(fit), 1000)
    test_s = sorted(test)
    random.Random(SEED + 1).shuffle(test_s)
    return ev, [("fit", e) for e in fit_s] + [("test", e) for e in test_s]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--deadline", required=True, help="UTC time the download stops (9 h after the first start)")
    ap.add_argument("--minutes", type=float, default=100.0, help="this chunk ends after so many minutes")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ev, order = plan_events(a.list)
    with open(os.path.join(a.out, "order.json"), "w") as f:
        json.dump(order, f)
    path = os.path.join(a.out, "candles.jsonl")
    done = set()
    if os.path.exists(path):
        done = {json.loads(x)["ticker"] for x in open(path)}
    deadline = ts(a.deadline)
    chunk_end = time.time() + 60 * a.minutes
    cl = Client()
    for i, (period, e) in enumerate(order):
        if time.time() > deadline:
            print("stopped at the time cap", i, flush=True)
            break
        if time.time() > chunk_end:
            print("chunk done; rerun to resume", i, flush=True)
            break
        L = ev[e]
        series = L[0]["series"]
        tz = KALSHI[series][1]
        end = decision_ts(event_date(e), tz, "day")
        start = int(min(ts(m["open_time"]) for m in L)) - 3600
        out = []
        if all(ts(m["close_time"]) >= CUTOFF for m in L):
            if all(m["ticker"] in done for m in L):
                continue
            j = cl.get(f"/series/{series}/events/{e}/candlesticks",
                       {"start_ts": start, "end_ts": end, "period_interval": 60})
            if j:
                for t, c in zip(j.get("market_tickers") or [], j.get("market_candlesticks") or []):
                    out.append({"event": e, "series": series, "period": period, "ticker": t, "candles": rows_of(c)})
            got = {r["ticker"] for r in out}
            for m in L:
                if m["ticker"] not in got:
                    out.append({"event": e, "series": series, "period": period, "ticker": m["ticker"],
                                "candles": None})
        else:
            for m in L:
                if m["ticker"] in done:
                    continue
                j = cl.get(f"/historical/markets/{m['ticker']}/candlesticks",
                           {"start_ts": start, "end_ts": end, "period_interval": 60})
                out.append({"event": e, "series": series, "period": period, "ticker": m["ticker"],
                            "candles": rows_of((j or {}).get("candlesticks")) if j else None})
        with open(path, "a") as f:
            for r in out:
                f.write(json.dumps(r) + "\n")
        if i % 50 == 0:
            print(time.strftime("%H:%M:%S"), "event", i, len(order), period, "requests", cl.n, "429s", cl.n429,
                  flush=True)
    print("done, requests", cl.n, "429s", cl.n429, flush=True)


if __name__ == "__main__":
    main()
