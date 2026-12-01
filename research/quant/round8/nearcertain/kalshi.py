"""Kalshi cross-check (PLAN.md section 9): pick series, list their settled markets, read trades near the end.

    python -I kalshi.py series  --meta <scratch>/kalshi_meta --out <empty scratch folder>
    python -I kalshi.py markets --out <same folder>
    python -I kalshi.py trades  --out <same folder> [--max-seconds 3600]

Public endpoints, no key. Historical endpoints (markets and trades settled or made before the archive cutoff) are
read at one request every 5 s, live ones at one a second. Price fields are dropped from the market listing on
receipt; the result is sealed in markets_sealed.jsonl, read only by the scorer. Filters (common.py) run on series
and market titles before anything is written.
"""
import argparse
import json
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import DAY, FRAME_START, HOUR, KALSHI, SEED, Client, blinded_out, ts  # noqa: E402

FRAME_END = ts("2026-11-26T00:00:00Z")
POLITICS = {"Politics", "Elections", "World"}
KEEP = ["ticker", "event_ticker", "market_type", "title", "yes_sub_title", "no_sub_title", "open_time",
        "close_time", "expected_expiration_time", "latest_expiration_time", "settlement_ts", "status",
        "volume_fp", "volume", "mve_collection_ticker"]


def kcat(cat):
    if cat == "Sports":
        return "sports"
    if cat in POLITICS:
        return "politics"
    return "other"


def cmd_series(a):
    s = json.load(open(os.path.join(a.meta, "series_vol.json")))["series"]
    pools = {"sports": [], "politics": [], "other": []}
    for x in s:
        if float(x.get("volume_fp") or x.get("volume") or 0) < 1e6:
            continue
        if x.get("frequency") in ("hourly", "fifteen_min"):
            continue
        text = " ".join(str(v or "") for v in (x.get("title"), x.get("ticker"), " ".join(x.get("tags") or [])))
        if blinded_out(text, x.get("category") == "Crypto"):
            continue
        pools[kcat(x.get("category"))].append({"ticker": x["ticker"], "category": x.get("category"),
                                               "cat": kcat(x.get("category")), "title": x.get("title"),
                                               "fee_multiplier": x.get("fee_multiplier")})
    rng = random.Random(SEED)
    out = []
    for k in sorted(pools):
        p = sorted(pools[k], key=lambda r: r["ticker"])
        rng.shuffle(p)
        out += p[:a.per_cat]
    json.dump(out, open(os.path.join(a.out, "picked_series.json"), "w"), indent=0)
    print({k: len(v) for k, v in pools.items()}, "picked", len(out))


def pages(cl, url, params, sleep, cap=10):
    rows, cur = [], None
    for _ in range(cap):
        p = dict(params)
        if cur:
            p["cursor"] = cur
        j = cl.get(url, p, sleep=sleep)
        if not j:
            break
        rows += j.get("markets") or j.get("trades") or []
        cur = j.get("cursor")
        if not cur:
            break
    return rows


def cmd_markets(a):
    series = json.load(open(os.path.join(a.out, "picked_series.json")))
    path = os.path.join(a.out, "markets.jsonl")
    done = {json.loads(x)["series"] for x in open(path)} if os.path.exists(path) else set()
    cl = Client(1.0)
    for i, s in enumerate(series):
        if s["ticker"] in done:
            continue
        rows = pages(cl, KALSHI + "/historical/markets", {"series_ticker": s["ticker"], "limit": 1000}, 5.0)
        rows += pages(cl, KALSHI + "/markets", {"series_ticker": s["ticker"], "status": "settled", "limit": 1000}, 1.0)
        kept, seen = [], set()
        with open(os.path.join(a.out, "markets_sealed.jsonl"), "a") as g:
            for m in rows:
                if m.get("ticker") in seen:
                    continue
                seen.add(m.get("ticker"))
                text = " ".join(str(m.get(k) or "") for k in ("title", "yes_sub_title", "ticker", "event_ticker"))
                if blinded_out(text, s["category"] == "Crypto"):
                    continue
                if m.get("market_type") not in (None, "binary") or m.get("mve_collection_ticker"):
                    continue
                vol = float(m.get("volume_fp") or m.get("volume") or 0)
                c = ts(m.get("close_time"))
                if vol < 10000 or c is None or not (FRAME_START <= c < FRAME_END):
                    continue
                row = {k: m.get(k) for k in KEEP}
                kept.append(row)
                g.write(json.dumps({"ticker": m.get("ticker"), "result": m.get("result"),
                                    "settlement_value": m.get("settlement_value_dollars", m.get("settlement_value"))})
                        + "\n")
        with open(path, "a") as f:
            f.write(json.dumps({"series": s["ticker"], "cat": s["cat"], "fee_multiplier": s.get("fee_multiplier"),
                                "markets": kept}) + "\n")
        print(i, s["ticker"], "listed", len(rows), "kept", len(kept), "requests", cl.n, flush=True)
    # the sample: at most 4 markets a series, random
    rng = random.Random(SEED)
    out = []
    for line in open(path):
        r = json.loads(line)
        ms = sorted(r["markets"], key=lambda m: m["ticker"])
        rng.shuffle(ms)
        for m in ms[:4]:
            m["series"], m["cat"], m["fee_multiplier"] = r["series"], r["cat"], r.get("fee_multiplier")
            out.append(m)
    with open(os.path.join(a.out, "sample.jsonl"), "w") as f:
        for m in out:
            f.write(json.dumps(m) + "\n")
    print("sample", len(out))


def cmd_trades(a):
    cut = ts(json.load(open(os.path.join(a.meta, "cutoff.json")))["trades_created_ts"])
    sample = [json.loads(x) for x in open(os.path.join(a.out, "sample.jsonl"))]
    path = os.path.join(a.out, "trades.jsonl")
    have = {json.loads(x)["ticker"] for x in open(path)} if os.path.exists(path) else set()
    cl = Client(1.0)
    t0 = time.time()
    for i, m in enumerate(sample):
        if m["ticker"] in have:
            continue
        if time.time() - t0 > a.max_seconds:
            print("time budget reached", flush=True)
            break
        S = ts(m.get("expected_expiration_time")) or ts(m.get("close_time"))
        end = max(ts(m.get("close_time")) or S, ts(m.get("settlement_ts")) or 0) + HOUR
        lo = int(S - 7 * DAY - HOUR)
        rows = []
        if lo < cut:
            rows += pages(cl, KALSHI + "/historical/trades", {"ticker": m["ticker"], "min_ts": lo,
                                                               "max_ts": int(min(end, cut)), "limit": 1000}, 5.0, 30)
        if end > cut:
            rows += pages(cl, KALSHI + "/markets/trades", {"ticker": m["ticker"], "min_ts": int(max(lo, cut - HOUR)),
                                                            "limit": 1000}, 1.0, 30)
        seen, keep = set(), []
        for x in rows:
            if x.get("trade_id") in seen:
                continue
            seen.add(x.get("trade_id"))
            side = x.get("taker_outcome_side") or x.get("taker_side")
            yp = x.get("yes_price_dollars")
            yp = float(yp) if yp is not None else float(x.get("yes_price") or 0) / 100.0
            keep.append([ts(x.get("created_time")), side, yp, float(x.get("count_fp") or x.get("count") or 0)])
        keep.sort(key=lambda r: r[0] or 0)
        with open(path, "a") as f:
            f.write(json.dumps({"ticker": m["ticker"], "S": S, "trades": keep}) + "\n")
        if i % 25 == 0:
            print("trades", i, len(sample), "requests", cl.n, flush=True)
    print("done, requests", cl.n, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["series", "markets", "trades"])
    ap.add_argument("--meta", default=None)
    ap.add_argument("--out", required=True)
    ap.add_argument("--per-cat", type=int, default=50)
    ap.add_argument("--max-seconds", type=float, default=1e9)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    {"series": cmd_series, "markets": cmd_markets, "trades": cmd_trades}[a.cmd](a)


if __name__ == "__main__":
    main()
