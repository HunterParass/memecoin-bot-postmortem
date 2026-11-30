"""The Yahoo symbols to fetch: every purchase ticker as filed, each issuer's latest ticker, aliases, and SPY.

Usage: python -I ticker_list.py --filings filings.tsv.gz [--aliases aliases.csv] [--skip DONE_DIR]
           [--screener screener.json --pass 1|2] --out symbols.txt
"""
import argparse
import csv
import gzip
import json
import os
import re


def yahoo_symbol(t):
    return t.strip().upper().replace(".", "-").replace("/", "-")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--filings", required=True)
    ap.add_argument("--aliases")
    ap.add_argument("--skip", help="a fetch_yahoo.py folder: leave out symbols already fetched")
    ap.add_argument("--screener", help="Nasdaq's screener: split into tickers listed today (pass 1) and the rest")
    ap.add_argument("--pass", dest="pass_", type=int, choices=[1, 2], default=1)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    syms = {"SPY"}
    latest = {}
    p_issuers = set()
    for r in csv.DictReader(gzip.open(a.filings, "rt"), delimiter="\t"):
        if r["side"] == "P":
            syms.add(yahoo_symbol(r["ticker"]))
            if r["issuer_cik"]:
                p_issuers.add(r["issuer_cik"])
        if r["issuer_cik"] and (r["issuer_cik"] not in latest or r["accepted"] >= latest[r["issuer_cik"]][0]):
            latest[r["issuer_cik"]] = (r["accepted"], r["ticker"])
    for cik in p_issuers:
        syms.add(yahoo_symbol(latest[cik][1]))
    if a.aliases and os.path.exists(a.aliases):
        for r in csv.DictReader(open(a.aliases)):
            if r["decision"] == "alias" and r["new"]:
                syms.add(yahoo_symbol(r["new"]))
    syms = {s for s in syms if re.fullmatch(r"[A-Z]{1,5}(-[A-Z]{1,2})?", s)}
    if a.skip and os.path.exists(os.path.join(a.skip, "meta.jsonl")):
        done = {json.loads(x)["symbol"] for x in open(os.path.join(a.skip, "meta.jsonl"))}
        syms -= done
    if a.screener:  # Yahoo rate-limits: tickers listed today first (pass 1), the rest after (pass 2)
        listed = {yahoo_symbol(r["symbol"]) for r in json.load(open(a.screener))["data"]["rows"]}
        syms = (syms & (listed | {"SPY"})) if a.pass_ == 1 else (syms - listed)
    with open(a.out, "w") as fh:
        for s in sorted(syms, key=lambda s: (s != "SPY", s)):
            fh.write(s + "\n")
    print(len(syms), "symbols")


if __name__ == "__main__":
    main()
