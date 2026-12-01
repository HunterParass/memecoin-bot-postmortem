"""Read each sampled market's taker BUY trades of $10 or more back to 7 days before its scheduled end (PLAN.md 2-4).

    python -I fetch_trades.py --sample <scratch>/sample_fit.jsonl --out <empty scratch folder> --max-requests 5000

Public Data API v2 (`/v2/trades?condition=&side=BUY&filter_type=CASH&filter_amount=10`, no key): a market's taker
trades, newest first, 1,000 a page, keyset cursor, no time filter. Pages are read until the oldest trade is
before S - 7 days - 1 hour, the feed ends, or 20 pages. Keeps [timestamp, outcome_index, price, size] from
S - 7 days - 1 hour on. Writes <out>/trades.jsonl (one line a market: complete flag, earliest time read, pages);
resumes; stops at --max-requests or --max-seconds (the order of the sample file is the order of work).
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import DATA, DAY, HOUR, Client  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--sleep", type=float, default=1.0)
    ap.add_argument("--max-pages", type=int, default=20)
    ap.add_argument("--max-requests", type=int, default=5000)
    ap.add_argument("--max-seconds", type=float, default=1e9)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    path = os.path.join(a.out, "trades.jsonl")
    have = {json.loads(x)["id"] for x in open(path)} if os.path.exists(path) else set()
    used = 0
    if os.path.exists(path):
        used = sum(json.loads(x)["pages"] for x in open(path))
    cl = Client(a.sleep)
    t0 = time.time()
    sample = [json.loads(x) for x in open(a.sample)]
    done = 0
    for m in sample:
        if m["id"] in have:
            continue
        if used + cl.n >= a.max_requests or time.time() - t0 > a.max_seconds:
            print("budget reached", used + cl.n, "requests", flush=True)
            break
        floor = m["S"] - 7 * DAY - HOUR
        rows, cur, pages, complete, earliest, failed = [], None, 0, False, None, False
        while pages < a.max_pages:
            p = {"condition": m["conditionId"], "side": "BUY", "filter_type": "CASH", "filter_amount": 10,
                 "limit": 1000}
            if cur:
                p["cursor"] = cur
            j = cl.get(DATA + "/v2/trades", p)
            pages += 1
            if j is None:
                failed = True
                break
            data = j.get("data") or []
            for x in data:
                t = x.get("timestamp")
                if t is None:
                    continue
                earliest = t if earliest is None else min(earliest, t)
                if t >= floor:
                    rows.append([int(t), x.get("outcome_index"), float(x.get("price")), float(x.get("size") or 0)])
            pg = j.get("pagination") or {}
            cur = pg.get("next_cursor")
            if (earliest is not None and earliest < floor) or not pg.get("has_more") or not cur:
                complete = True
                break
        rec = {"id": m["id"], "complete": complete and not failed, "failed": failed, "pages": pages,
               "earliest": earliest, "trades": sorted(rows)}
        with open(path, "a") as f:
            f.write(json.dumps(rec) + "\n")
        done += 1
        if done % 100 == 0:
            print("markets", done, "requests", used + cl.n, "elapsed", round(time.time() - t0), flush=True)
    print("done, markets", done, "requests this run", cl.n, flush=True)


if __name__ == "__main__":
    main()
