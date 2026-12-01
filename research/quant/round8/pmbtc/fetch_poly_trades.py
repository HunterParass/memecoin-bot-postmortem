"""Download every public trade of the frame's Polymarket markets (data-api v2/trades, no key) into scratch.

    python -I fetch_poly_trades.py --frame <scratch>/frame.csv --out <scratch>/poly_trades [--max-seconds N]

Keeps only [timestamp, is_yes_token, is_taker_buy, price, size] per trade (no user, wallet or profile fields).
Pages newest first by cursor (1,000 a page) to the market's first trade. Appends one line per market to
<out>/trades.jsonl and resumes from it. Prints counts only, never prices.
"""
import argparse
import csv
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import DATA, Client  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frame", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--sleep", type=float, default=1.0)
    ap.add_argument("--max-pages", type=int, default=60)
    ap.add_argument("--max-seconds", type=float, default=1e9)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    path = os.path.join(a.out, "trades.jsonl")
    have = {json.loads(x)["id"] for x in open(path)} if os.path.exists(path) else set()
    frame = list(csv.DictReader(open(a.frame)))
    cl = Client(a.sleep)
    t_start = time.time()
    done = 0
    for i, m in enumerate(frame):
        if m["id"] in have:
            continue
        if time.time() - t_start > a.max_seconds:
            print("time limit reached", flush=True)
            break
        rows, cur, pages, complete = [], None, 0, False
        while pages < a.max_pages:
            p = {"condition": m["condition"], "limit": 1000}
            if cur:
                p["cursor"] = cur
            j = cl.get(DATA + "/v2/trades", p)
            pages += 1
            if j is None:
                break
            for x in j.get("data", []) or []:
                tok = str(x.get("token_id") or x.get("asset") or "")
                if tok == m["tok_yes"]:
                    yes = 1
                elif tok == m["tok_no"]:
                    yes = 0
                else:
                    continue
                try:
                    rows.append([int(x["timestamp"]), yes, 1 if str(x.get("side")).upper() == "BUY" else 0,
                                 float(x["price"]), float(x.get("size") or 0)])
                except (KeyError, TypeError, ValueError):
                    continue
            pg = j.get("pagination") or {}
            cur = pg.get("next_cursor")
            if not pg.get("has_more") or not cur:
                complete = True
                break
        rows.sort()
        with open(path, "a") as f:
            f.write(json.dumps({"id": m["id"], "complete": complete, "pages": pages, "trades": rows}) + "\n")
        done += 1
        if done % 100 == 0:
            print("markets", i + 1, "of", len(frame), "requests", cl.n, flush=True)
    print("done, requests", cl.n, flush=True)


if __name__ == "__main__":
    main()
