"""List the Yahoo chart URLs for every stock ticker in trades.csv (plus SPY, NANC, KRUZ and the alias targets).

Usage: python -I ticker_urls.py --trades trades.csv --aliases aliases.csv --out urls.tsv
Output lines: url<TAB>SYMBOL.json, for fetch.py --list.
"""
import argparse
import csv
import os
import re

BASE = ("https://query1.finance.yahoo.com/v8/finance/chart/{s}?period1=1325376000&period2=1796083200"
        "&interval=1d&events=div%2Csplit&includeAdjustedClose=true")
EXTRA = ["SPY", "NANC", "KRUZ"]
STOCK_CODES = {"ST", ""}


def yahoo_symbol(t):
    return t.strip().upper().replace(".", "-").replace("/", "-")


def is_stock_row(r):
    return r["ticker"] and (r["asset_code"] in STOCK_CODES or (r["chamber"] == "Senate" and r["asset_code"] == "ST"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trades", required=True)
    ap.add_argument("--aliases")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    syms = set(EXTRA)
    for r in csv.DictReader(open(a.trades)):
        if r["chamber"] == "Senate" and r["asset_code"] != "ST":
            continue
        if is_stock_row(r):
            syms.add(yahoo_symbol(r["ticker"]))
    if a.aliases and os.path.exists(a.aliases):
        for r in csv.DictReader(open(a.aliases)):
            if r.get("decision", "alias") in ("same", "alias") and r["new"]:
                syms.add(yahoo_symbol(r["new"]))
    syms = {s for s in syms if re.fullmatch(r"[A-Z]{1,5}(-[A-Z]{1,2})?", s)}
    with open(a.out, "w") as fh:
        for s in sorted(syms):
            fh.write(BASE.format(s=s) + "\t" + s + ".json\n")
    print(len(syms), "symbols")


if __name__ == "__main__":
    main()
