"""Kalshi cross-check data (public market data, no key): sample series, their settled markets, hourly candles.

    python -I fetch_kalshi.py --series <folder with series_all.json> --out <empty scratch folder>

series_all.json is `GET /trade-api/v2/series` saved as is. Steps (PLAN.md section 1): drop hourly, 15-minute and
daily series; group the rest (politics / sports / crypto / other); draw 150 series a group (seed 20261130); list
each one's settled markets (historical endpoint, then the live one); keep binary, non-combination markets that
settled yes/no with volume >= 10,000 contracts, open >= 2 days before close, closing 2023-01-01 to 2026-11-25; at
most 3 an event and 6 a series; fetch each kept market's hourly candles over its last 31 days. One request at a
time, >= 2 s apart; on a 429 it waits for the rate-limit reset. Resumes from what <out> already holds.
"""
import argparse
import json
import os
import random
import time
from datetime import datetime, timezone

import httpx

B = "https://api.elections.kalshi.com/trade-api/v2"
SEED = 20261130
GROUPS = {"Politics": "politics", "Elections": "politics", "World": "politics", "Sports": "sports",
          "Crypto": "crypto"}
T0 = datetime(2023, 1, 1, tzinfo=timezone.utc).timestamp()
T1 = datetime(2026, 11, 26, tzinfo=timezone.utc).timestamp()


def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


class Client:
    def __init__(self, sleep):
        self.c = httpx.Client(timeout=60, headers={"User-Agent": "research-script"})
        self.sleep = sleep
        self.n = 0

    def get(self, path, params):
        for attempt in range(10):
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
                wait = float(r.headers.get("x-ratelimit-reset") or 5) + 2 + 5 * attempt
                time.sleep(wait)
                continue
            if r.status_code in (400, 404):
                time.sleep(self.sleep)
                return None
            print("status", r.status_code, path, flush=True)
            time.sleep(10 * (attempt + 1))
        return None


def slim(m, series, group, source):
    keys = ["ticker", "event_ticker", "market_type", "mve_collection_ticker", "result", "volume_fp", "open_time",
            "close_time", "expected_expiration_time", "can_close_early", "yes_sub_title"]
    out = {k: m.get(k) for k in keys}
    out.update(series=series, group=group, source=source)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--series", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--per-group", type=int, default=150)
    ap.add_argument("--sleep", type=float, default=2.0)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    allser = json.load(open(os.path.join(a.series, "series_all.json")))["series"]
    by = {}
    for s in allser:
        if s.get("frequency") in ("hourly", "fifteen_min", "daily"):
            continue
        by.setdefault(GROUPS.get(s.get("category"), "other"), []).append(s["ticker"])
    rng = random.Random(SEED)
    picked = []
    for g in sorted(by):
        tick = sorted(set(by[g]))
        for t in rng.sample(tick, min(a.per_group, len(tick))):
            picked.append((t, g))
    cl = Client(a.sleep)
    mpath = os.path.join(a.out, "markets.jsonl")
    done = set()
    if os.path.exists(mpath):
        done = {json.loads(x)["series"] for x in open(mpath)}
    dpath = os.path.join(a.out, "series_done.txt")
    if os.path.exists(dpath):
        done |= set(open(dpath).read().split())
    for i, (ser, g) in enumerate(picked):
        if ser in done:
            continue
        rows = []
        cur = None
        for _ in range(2):
            p = {"series_ticker": ser, "limit": 1000}
            if cur:
                p["cursor"] = cur
            j = cl.get("/historical/markets", p)
            if not j:
                break
            rows += [slim(m, ser, g, "hist") for m in j.get("markets", [])]
            cur = j.get("cursor")
            if not cur or not j.get("markets"):
                break
        j = cl.get("/markets", {"series_ticker": ser, "status": "settled", "limit": 1000})
        if j:
            rows += [slim(m, ser, g, "live") for m in j.get("markets", [])]
        with open(mpath, "a") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")
        with open(dpath, "a") as f:
            f.write(ser + "\n")
        if i % 25 == 0:
            print("series", i, len(picked), "requests", cl.n, flush=True)

    # keep and cap
    ms = [json.loads(x) for x in open(mpath)]
    keep = []
    for m in ms:
        try:
            vol = float(m.get("volume_fp") or 0)
            c, o = ts(m["close_time"]), ts(m["open_time"])
        except (TypeError, ValueError, KeyError):
            continue
        if m.get("market_type") != "binary" or m.get("mve_collection_ticker") or m.get("result") not in ("yes", "no"):
            continue
        if vol < 10000 or c - o < 2 * 86400 or not (T0 <= c < T1):
            continue
        keep.append(m)
    keep.sort(key=lambda m: m["ticker"])
    rng2 = random.Random(SEED)
    rng2.shuffle(keep)
    per_ev, per_ser, chosen = {}, {}, []
    for m in keep:
        e, s = m["event_ticker"], m["series"]
        if per_ev.get(e, 0) >= 3 or per_ser.get(s, 0) >= 6:
            continue
        per_ev[e] = per_ev.get(e, 0) + 1
        per_ser[s] = per_ser.get(s, 0) + 1
        chosen.append(m)
    print("markets listed", len(ms), "kept", len(keep), "chosen", len(chosen), flush=True)
    cpath = os.path.join(a.out, "candles.jsonl")
    have = set()
    if os.path.exists(cpath):
        have = {json.loads(x)["ticker"] for x in open(cpath)}
    for i, m in enumerate(chosen):
        if m["ticker"] in have:
            continue
        c = int(ts(m["close_time"]))
        p = {"start_ts": c - 31 * 86400, "end_ts": c, "period_interval": 60}
        if m["source"] == "hist":
            j = cl.get(f"/historical/markets/{m['ticker']}/candlesticks", p)
        else:
            j = cl.get(f"/series/{m['series']}/markets/{m['ticker']}/candlesticks", p)
        rows = []
        for k in (j or {}).get("candlesticks", []):
            # the live endpoint names fields close_dollars / volume_fp, the historical one close / volume
            def f(side, name="close"):
                d = k.get(side) or {}
                return d.get(name + "_dollars", d.get(name))
            rows.append([k.get("end_period_ts"), f("yes_bid"), f("yes_ask"), f("price"),
                         k.get("volume_fp", k.get("volume"))])
        with open(cpath, "a") as f:
            f.write(json.dumps({"ticker": m["ticker"], "meta": m, "candles": rows}) + "\n")
        if i % 100 == 0:
            print("candles", i, len(chosen), "requests", cl.n, flush=True)
    print("done, requests", cl.n)


if __name__ == "__main__":
    main()
