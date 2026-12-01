"""Probe (before the plan): does Nasdaq's public API serve these trusts' daily history? Prints only row counts and
the first and last dates (no price is printed or kept in the repo).

Usage: python -I probe_prices.py <out-dir> SYMBOL [SYMBOL ...]
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from net import curl  # noqa: E402

OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
for arg in sys.argv[2:]:
    sym, ac = arg.split(":") if ":" in arg else (arg, "stocks")
    url = (f"https://api.nasdaq.com/api/quote/{sym}/historical?assetclass={ac}&fromdate=2014-01-01"
           f"&todate=2026-11-30&limit=9999")
    st, body = curl(url)
    if st != 200:
        print(sym, "status", st)
        continue
    open(os.path.join(OUT, f"{sym}_{ac}.json"), "wb").write(body)
    d = json.loads(body)
    data = d.get("data") or {}
    rows = (data.get("tradesTable") or {}).get("rows") or []
    if not rows:
        print(sym, ac, "no rows", d.get("status", {}).get("bCodeMessage"))
        continue
    dates = [r["date"] for r in rows]
    vol = sum(1 for r in rows if r.get("volume") not in (None, "", "N/A", "0"))
    print(sym, ac, "rows", len(rows), "span", dates[-1], "->", dates[0], "| rows with volume", vol,
          "| columns", sorted(rows[0].keys()))
