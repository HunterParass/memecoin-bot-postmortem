"""Download Nasdaq's deal overview (shares outstanding, lock-up, CIK) for each stage-1 kept deal.

Usage: python -I fetch_overview.py [--workers 3]
Reads deals_all.csv; appends one JSON line per deal to <scratch>/overview/overview.jsonl (deals done are skipped).
Requests start at most one a second overall; a few run at once because replies take 1-10 s.
"""
import argparse
import csv
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
from common import HERE, get, pace, raw  # noqa: E402


def one(deal_id):
    pace()
    code, body = get(f"https://api.nasdaq.com/api/ipo/overview/?dealId={deal_id}")
    rec = {"deal_id": deal_id, "code": code}
    if code == 200:
        try:
            d = json.loads(body).get("data") or {}
            po = d.get("poOverview") or {}
            rec.update({k2: (v or {}).get("value") for k2, v in po.items()
                        if isinstance(v, dict) and "Description" not in k2})
        except ValueError:
            rec["code"] = "badjson"
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args()
    out = raw("overview", "overview.jsonl")
    done = set()
    if os.path.exists(out):
        done = {json.loads(x)["deal_id"] for x in open(out)}
    # deals that can be scored or sit in V2's look-back window: priced by Nov 30, 2025
    deals = [r["deal_id"] for r in csv.DictReader(open(os.path.join(HERE, "deals_all.csv")))
             if not r["excl1"] and r["priced"] <= "2025-11-30" and r["deal_id"] not in done]
    print("to fetch", len(deals), flush=True)
    with open(out, "a") as f, ThreadPoolExecutor(a.workers) as ex:
        for k, rec in enumerate(ex.map(one, deals)):
            f.write(json.dumps(rec) + "\n")
            f.flush()
            if k % 100 == 0:
                print(k, len(deals), rec["deal_id"], rec["code"], flush=True)


if __name__ == "__main__":
    main()
