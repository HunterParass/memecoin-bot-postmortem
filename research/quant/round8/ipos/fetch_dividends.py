"""Download Nasdaq cash-dividend histories (ex-date, amount as paid) for a list of symbols.

Usage: python -I fetch_dividends.py SYMBOLS_FILE [--etf SYM,SYM]
Appends one JSON line per symbol to <scratch>/dividends/dividends.jsonl (symbols done are skipped).
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
from common import get, mdy, num, raw  # noqa: E402

URL = "https://api.nasdaq.com/api/quote/{s}/dividends?assetclass={cls}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("symbols")
    ap.add_argument("--etf", default="")
    a = ap.parse_args()
    etf = set(x for x in a.etf.split(",") if x)
    out = raw("dividends", "dividends.jsonl")
    done = set()
    if os.path.exists(out):
        done = {json.loads(x)["symbol"] for x in open(out)}
    syms = []
    for s in open(a.symbols):
        s = s.strip().upper()
        if s and s not in done and s not in syms:
            syms.append(s)
    print("to fetch", len(syms), flush=True)
    with open(out, "a") as f:
        for k, s in enumerate(syms):
            t0 = time.time()
            code, body = get(URL.format(s=s.replace("/", "%2F"), cls="etf" if s in etf else "stocks"))
            rec = {"symbol": s, "code": code, "divs": []}
            if code == 200:
                try:
                    d = json.loads(body).get("data") or {}
                    rows = ((d.get("dividends") or {}).get("rows")) or []
                    for r in rows:
                        ex = mdy(r.get("exOrEffDate"))
                        am = num(r.get("amount"))
                        if ex and am is not None:
                            rec["divs"].append([ex, am, r.get("type"), r.get("currency")])
                except ValueError:
                    rec["code"] = "badjson"
            f.write(json.dumps(rec) + "\n")
            f.flush()
            if k % 200 == 0:
                print(k, len(syms), s, code, len(rec["divs"]), flush=True)
            time.sleep(max(0.0, 1.0 - (time.time() - t0)))


if __name__ == "__main__":
    main()
