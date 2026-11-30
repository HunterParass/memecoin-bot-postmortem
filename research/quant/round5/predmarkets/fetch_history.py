"""Hourly YES price history for the sampled Polymarket markets (public CLOB API, no key).

    python -I fetch_history.py --sample <scratch>/sample.csv --out <empty scratch folder>

Per market: window A = [E - 15 d, E] when the market traded in its last 15 days, window B = [E - 31 d, E - 29 d]
when it opened more than 30 days before E and was still trading then (the API takes at most 15 days a request).
Writes <out>/history.jsonl ({"id", "A": [[t, p], ...], "B": [...]}). In sample order (the fit period first),
one request at a time, --sleep seconds apart; resumes from what the file already holds.
"""
import argparse
import csv
import json
import os
import sys
import time

import httpx

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import DAY, HOUR  # noqa: E402

API = "https://clob.polymarket.com/prices-history"


def fetch(client, token, start, end, sleep):
    for attempt in range(8):
        try:
            r = client.get(API, params={"market": token, "startTs": int(start), "endTs": int(end), "fidelity": 60})
            if r.status_code == 200:
                time.sleep(sleep)
                return [[int(x["t"]), float(x["p"])] for x in r.json().get("history", [])]
            print("status", r.status_code, r.text[:100], flush=True)
        except (httpx.HTTPError, ValueError, KeyError) as e:
            print("error", type(e).__name__, flush=True)
        time.sleep(15 * (attempt + 1))
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--sleep", type=float, default=1.0)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    path = os.path.join(a.out, "history.jsonl")
    have = set()
    if os.path.exists(path):
        have = {json.loads(x)["id"] for x in open(path)}
    rows = list(csv.DictReader(open(a.sample)))
    client = httpx.Client(timeout=60, headers={"User-Agent": "research-script"})
    n = 0
    for i, r in enumerate(rows):
        if r["id"] in have:
            continue
        E, closed = float(r["E"]), float(r["closed"])
        start = float(r["start"]) if r["start"] else None
        out = {"id": r["id"], "A": None, "B": None}
        if closed - HOUR > E - 15 * DAY:
            out["A"] = fetch(client, r["yes_token"], E - 15 * DAY, E, a.sleep)
            n += 1
        if start is not None and start <= E - 30 * DAY and closed - HOUR > E - 30 * DAY:
            out["B"] = fetch(client, r["yes_token"], E - 31 * DAY, E - 29 * DAY, a.sleep)
            n += 1
        with open(path, "a") as f:
            f.write(json.dumps(out) + "\n")
        if i % 200 == 0:
            print(i, len(rows), "requests", n, r["period"], r["month"], flush=True)
    print("done, requests", n)


if __name__ == "__main__":
    main()
