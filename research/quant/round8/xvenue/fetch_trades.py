"""Polymarket taker BUY trades around the hours that showed a gap (PLAN.md amendment of Dec 1 ~00:10).

    python -I fetch_trades.py --need <scratch>/need_fit.json --poly <poly_list> --out <empty scratch folder>

need_*.json (score.py --need-trades) maps a pair to [t_min, t_max]: the hours with a modelled gap of 1 cent or
more, padded by an hour. The public Data API (`/v2/trades?condition=&side=BUY`, no key) serves a market's taker
trades newest first, 1,000 a page, with no time filter for a market, so pages are read back until t_min. Keeps
[timestamp, outcome, price, size] within [t_min, t_max]. Writes <out>/trades.jsonl; resumes.
"""
import argparse
import csv
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import Client  # noqa: E402
from match import load_poly  # noqa: E402

API = "https://data-api.polymarket.com/v2/trades"
HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--need", required=True)
    ap.add_argument("--poly", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--sleep", type=float, default=1.0)
    ap.add_argument("--max-pages", type=int, default=40)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    need = json.load(open(a.need))
    pairs = {r["pair"]: r for r in csv.DictReader(open(os.path.join(HERE, "pairs.csv")))}
    P = {p["id"]: p for p in load_poly(a.poly, desc=False, ids={pairs[k]["p_id"] for k in need})}
    path = os.path.join(a.out, "trades.jsonl")
    have = {json.loads(x)["pair"] for x in open(path)} if os.path.exists(path) else set()
    cl = Client(a.sleep)
    for i, (pair, (t0, t1)) in enumerate(sorted(need.items())):
        if pair in have:
            continue
        pr = pairs[pair]
        pm = P[pr["p_id"]]
        side = int(pr["p_side"])
        rows, cur, pages, reached = [], None, 0, False
        while pages < a.max_pages:
            p = {"condition": pm["conditionId"], "side": "BUY", "limit": 1000}
            if cur:
                p["cursor"] = cur
            j = cl.get(API, p)
            pages += 1
            if not j:
                break
            for x in j.get("data", []):
                t = x.get("timestamp")
                if t is None:
                    continue
                if t < t0:
                    reached = True
                elif t <= t1:
                    rows.append([t, x.get("outcome"), float(x.get("price")), float(x.get("size") or 0)])
            cur = (j.get("pagination") or {}).get("next_cursor")
            if reached or not cur:
                reached = True
                break
        rec = {"pair": pair, "aligned": pm["_outcomes"][side], "other": pm["_outcomes"][1 - side],
               "complete": reached, "pages": pages, "trades": sorted(rows)}
        with open(path, "a") as f:
            f.write(json.dumps(rec) + "\n")
        if i % 50 == 0:
            print("trades", i, len(need), "requests", cl.n, flush=True)
    print("done, requests", cl.n, flush=True)


if __name__ == "__main__":
    main()
