"""Match kept deals to Nasdaq price series (plan section 2) and list the symbols to download.

Usage: python -I match.py lists   -> <scratch>/lists/chart_symbols.txt (deal symbols, EDGAR's current tickers, pool)
       python -I match.py match   -> matched.csv: per kept deal the matched symbol and day 1, or why none

A series belongs to the IPO only if its first day is between the priced date and 7 calendar days after it.
Only first and last dates are read here, no prices.
"""
import csv
import json
import os
import sys
from datetime import date, timedelta

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
from common import HERE, raw  # noqa: E402

ETFS = ["SPY", "IPO", "QQQ", "IWM"]


def kept():
    return [r for r in csv.DictReader(open(os.path.join(HERE, "deals.csv"))) if not r["excl2"]]


def lists():
    syms = list(ETFS)
    for r in kept():
        if r["priced"] < "2010-01-01":
            continue
        for s in [r["symbol"]] + r["edgar_tickers"].split():
            s = s.strip().upper()
            if s and s not in syms:
                syms.append(s)
    n_deal = len(syms)
    for s in open(raw("lists", "pool_symbols.txt")).read().split():
        if s not in syms:
            syms.append(s)
    with open(raw("lists", "chart_symbols.txt"), "w") as f:
        f.write("\n".join(syms) + "\n")
    print("deal+etf symbols", n_deal, "all", len(syms))


def ymd(i):
    i = int(i)
    return date(i // 10000, (i // 100) % 100, i % 100)


def first_traded(sym):
    """The first day with shares traded (amendment 7: leading zero-volume placeholder days are not a listing)."""
    z = np.load(raw("charts", f"{sym}.npz"))
    v = np.where(z["volume"] > 0)[0]
    return int(z["date"][v[0]]) if len(v) else int(z["date"][0])


def match():
    meta = {}
    for x in open(raw("charts", "meta.jsonl")):
        d = json.loads(x)
        meta[d["symbol"]] = d
    out = []
    used = {}
    for r in kept():
        pd = date.fromisoformat(r["priced"])
        cands = []
        for s in [r["symbol"]] + r["edgar_tickers"].split():
            s = s.strip().upper()
            # amendment 10: EDGAR also lists warrants, units and rights (5 letters ending W, U or R): not the stock
            if s != r["symbol"].upper() and len(s) == 5 and s[-1] in "WUR":
                continue
            if s and s not in cands:
                cands.append(s)
        status, msym, day1 = "no-data", "", ""
        tried = []
        for s in cands:
            m = meta.get(s)
            if not m or not m.get("n"):
                tried.append("none")
                continue
            f = ymd(first_traded(s))
            if pd <= f <= pd + timedelta(days=7):
                status, msym, day1 = "matched", s, first_traded(s)
                break
            tried.append("before" if f < pd else "later")
        if status != "matched":
            if "before" in tried:
                status = "starts-before"
            elif "later" in tried:
                status = "starts-later"
        if status == "matched" and msym in used:
            status, msym, day1 = "duplicate-series", "", ""
        if msym:
            used[msym] = r["deal_id"]
        out.append({**r, "match": status, "msym": msym, "day1": day1})
    with open(os.path.join(HERE, "matched.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
        w.writeheader()
        w.writerows(out)
    from collections import Counter
    print(Counter((r["priced"][:4], r["match"]) for r in out if r["priced"] >= "2010"))


if __name__ == "__main__":
    {"lists": lists, "match": match}[sys.argv[1]]()
