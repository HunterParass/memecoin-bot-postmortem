"""Part H/S trades: taker rows of each market, newest first, back to the window start.

Usage:
  python -I fetch_trades.py --set <repo>/set.csv --out <empty scratch folder> [--start 2026-11-01]
  python -I fetch_trades.py --set <scratch>/closed_set.csv --out <folder> --start 2026-10-01   (part S)
  python -I fetch_trades.py --set <repo>/set.csv --out <folder> --makers   (part W: one page with maker rows)
"""

import argparse
import csv
import datetime as dt
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import DATA, http  # noqa: E402

MAX_PAGES = 80
KEEP = ("timestamp", "asset", "side", "price", "size", "transaction_hash", "outcome_index")


def fetch(cid, start_ts, path):
    if os.path.exists(path):
        return
    rows, cur, pages, capped = [], None, 0, False
    while True:
        p = {"condition": cid, "limit": 1000}
        if cur:
            p["cursor"] = cur
        r = http(DATA + "/v2/trades", p)
        if r is None:
            break
        data = r.get("data") or []
        pages += 1
        for x in data:
            rows.append({k: x.get(k) for k in KEEP})
        cur = (r.get("pagination") or {}).get("next_cursor")
        if not data or not cur or data[-1]["timestamp"] < start_ts:
            break
        if pages >= MAX_PAGES:
            capped = True
            break
    rows = [x for x in rows if x["timestamp"] >= start_ts]
    with open(path, "w") as f:
        json.dump({"condition_id": cid, "pages": pages, "capped": capped,
                   "oldest": rows[-1]["timestamp"] if rows else None, "trades": rows}, f)
    print(cid[:10], "pages", pages, "rows", len(rows), "capped", capped, flush=True)


def makers(cid, path):
    if os.path.exists(path):
        return
    a = http(DATA + "/v2/trades", {"condition": cid, "limit": 1000, "taker_only": "false"}) or {}
    b = http(DATA + "/v2/trades", {"condition": cid, "limit": 1000}) or {}
    ra, rb = a.get("data") or [], b.get("data") or []
    lo = max(min((x["timestamp"] for x in ra), default=0), min((x["timestamp"] for x in rb), default=0))
    takers = {x["proxy_wallet"] for x in rb if x["timestamp"] >= lo}
    mk = sorted({x["proxy_wallet"] for x in ra if x["timestamp"] >= lo} - takers)
    with open(path, "w") as f:
        json.dump({"condition_id": cid, "makers": mk}, f)
    print(cid[:10], "makers", len(mk), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--start", default="2026-11-01")
    ap.add_argument("--makers", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    start_ts = int(dt.datetime.fromisoformat(a.start).replace(tzinfo=dt.timezone.utc).timestamp())
    with open(a.set) as f:
        rows = list(csv.DictReader(f))
    for i, m in enumerate(rows):
        cid = m["condition_id"]
        if a.makers:
            makers(cid, os.path.join(a.out, cid + ".json"))
        else:
            fetch(cid, start_ts, os.path.join(a.out, cid + ".json"))


if __name__ == "__main__":
    main()
