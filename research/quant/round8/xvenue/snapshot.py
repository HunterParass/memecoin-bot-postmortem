"""The live snapshot (PLAN.md section 9): today's books, read once after the live pairs were frozen.

    python -I snapshot.py spreads --out <empty scratch folder>
        Gamma's open markets (volume >= $10,000, ending in 2-60 days): best bid, best ask, volume, tags, for the
        Polymarket half-spread table.
    python -I snapshot.py books --pairs pairs_live.csv --out <empty scratch folder> [--only gap_keys.txt]
        Both venues' full order books for each live pair: Kalshi's book (YES and NO bids) and Polymarket's books for
        the two tokens. Writes <out>/books.jsonl (one line a pair, with the UTC time it was read).
"""
import argparse
import csv
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import CLOB, GAMMA, KALSHI, Client  # noqa: E402


def spreads(cl, out):
    now = datetime.now(timezone.utc).replace(microsecond=0, second=0, minute=0)
    rows, seen = [], set()
    for k in range(2, 60):
        d0, d1 = now + timedelta(days=k), now + timedelta(days=k + 1) - timedelta(seconds=1)
        off = 0
        while off <= 2000:
            page = cl.get(GAMMA + "/markets", {"limit": 100, "offset": off, "closed": "false", "active": "true",
                                               "volume_num_min": 10000, "include_tag": "true",
                                               "end_date_min": d0.isoformat().replace("+00:00", "Z"),
                                               "end_date_max": d1.isoformat().replace("+00:00", "Z")}) or []
            for m in page:
                try:
                    toks = json.loads(m.get("clobTokenIds") or "[]")
                except ValueError:
                    toks = []
                if m["id"] in seen or len(toks) != 2 or m.get("bestBid") is None or m.get("bestAsk") is None:
                    continue
                seen.add(m["id"])
                rows.append({"id": m["id"], "bid": float(m["bestBid"]), "ask": float(m["bestAsk"]),
                             "volume": float(m.get("volumeNum") or 0),
                             "tags": [t.get("label") for t in (m.get("tags") or []) if t.get("label")]})
            if len(page) < 100:
                break
            off += 100
        print("day", k, "markets", len(rows), flush=True)
    json.dump({"read_at": now.isoformat(), "markets": rows}, open(os.path.join(out, "spreads.json"), "w"))


def poly_book(cl, token):
    j = cl.get(CLOB + "/book", {"token_id": token})
    if not j:
        return None
    asks = sorted([[float(x["price"]), float(x["size"])] for x in j.get("asks", [])])
    bids = sorted([[float(x["price"]), float(x["size"])] for x in j.get("bids", [])], reverse=True)
    return {"asks": asks, "bids": bids}


def kalshi_book(cl, ticker):
    j = cl.get(f"{KALSHI}/markets/{ticker}/orderbook", {"depth": 0}, sleep=1.1)
    if not j:
        return None
    ob = j.get("orderbook_fp") or j.get("orderbook") or {}

    def side(name):
        if ob.get(name + "_dollars") is not None:
            lv, scale = ob.get(name + "_dollars") or [], 1.0
        else:
            lv, scale = ob.get(name) or [], 100.0   # the older field is in cents
        return sorted([[float(p) / scale, float(q)] for p, q in lv], reverse=True)
    return {"yes_bids": side("yes"), "no_bids": side("no")}


def books(cl, pairs_path, out, only):
    rows = list(csv.DictReader(open(pairs_path)))
    keep = set(open(only).read().split()) if only else None
    path = os.path.join(out, "books.jsonl")
    for i, r in enumerate(rows):
        if keep is not None and r["pair"] not in keep:
            continue
        t0 = time.time()
        kb = kalshi_book(cl, r["k_ticker"])
        pa = poly_book(cl, r["p_token"])
        po = poly_book(cl, r["p_other_token"])
        rec = {"pair": r["pair"], "read_at": t0, "read_end": time.time(), "kalshi": kb, "poly_aligned": pa,
               "poly_other": po}
        with open(path, "a") as f:
            f.write(json.dumps(rec) + "\n")
        if i % 50 == 0:
            print("books", i, len(rows), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["spreads", "books"])
    ap.add_argument("--out", required=True)
    ap.add_argument("--pairs")
    ap.add_argument("--only")
    ap.add_argument("--sleep", type=float, default=0.6)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    cl = Client(a.sleep)
    if a.mode == "spreads":
        spreads(cl, a.out)
    else:
        books(cl, a.pairs, a.out, a.only)
    print("done, requests", cl.n, flush=True)


if __name__ == "__main__":
    main()
