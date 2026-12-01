"""Source probe (before the plan): which period ends carry a NAV per share in SEC company facts. No price is read.

Usage: python -I probe_facts.py <folder with facts_<cik>.json files>
Prints, per company, the period ends since 2019 that have a NAV per share (us-gaap tag) and those that have only
the "price range" table of the cef taxonomy (a high price and its premium to NAV, from which NAV = high / (1 + p)).
"""
import glob
import json
import os
import sys


def main(d):
    for fn in sorted(glob.glob(os.path.join(d, "facts_*.json"))):
        f = json.load(open(fn))
        ug = f["facts"].get("us-gaap", {})
        cef = f["facts"].get("cef", {})
        navends = sorted({r["end"] for r in ug.get("NetAssetValuePerShare", {}).get("units", {}).get("USD/shares", [])
                          if r["end"] >= "2019"})
        hi = cef.get("HighestPriceOrBid", {}).get("units", {})
        hiends = sorted({r["end"] for u in hi for r in hi[u] if r["end"] >= "2019"})
        print(f["entityName"])
        print("  NAVps", len(navends), navends)
        print("  cef only", sorted(set(hiends) - set(navends)))


if __name__ == "__main__":
    main(sys.argv[1])
