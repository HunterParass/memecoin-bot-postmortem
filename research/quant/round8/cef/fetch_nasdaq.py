"""Download daily NAV histories (NAV symbols) and price histories (tickers) from Nasdaq's public API, gently.

Usage: python -I fetch_nasdaq.py <scratch-root> nav|price
  nav:   <root>/nasdaq_nav/<NAV symbol>.json    assetclass=mutualfunds, Jan 2000 - Nov 27, 2026
  price: <root>/nasdaq_price/<ticker>.json      assetclass=stocks (Nasdaq serves the last 10 years only)
Reads universe.csv here. Files already saved are skipped (resume). Raw JSON only; nothing is computed.
"""
import csv
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import net  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
END = "2026-11-27"


def main(root, kind):
    rows = list(csv.DictReader(open(os.path.join(HERE, "universe.csv"))))
    d = os.path.join(root, "nasdaq_" + kind)
    os.makedirs(d, exist_ok=True)
    syms = [r["nav_symbol"] if kind == "nav" else r["ticker"] for r in rows]
    if kind == "price":
        syms += ["SPY", "AGG", "MUB"]
    for i, s in enumerate(syms):
        out = os.path.join(d, s + ".json")
        if os.path.exists(out):
            continue
        ac = "mutualfunds" if kind == "nav" else ("etf" if s in ("SPY", "AGG", "MUB") else "stocks")
        try:
            body = net.curl(f"https://api.nasdaq.com/api/quote/{s}/historical?assetclass={ac}"
                            f"&fromdate=2000-01-01&todate={END}&limit=9999", pause=1.2, timeout=170)
            json.loads(body)["data"]
        except Exception as e:
            print("failed:", s, e, file=sys.stderr, flush=True)
            continue
        with open(out, "wb") as f:
            f.write(body)
        if i % 25 == 0:
            print(kind, i, len(syms), flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[2] not in ("nav", "price"):
        sys.exit(__doc__)
    main(*sys.argv[1:])
