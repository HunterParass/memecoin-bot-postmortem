"""The seasoned-stock pool: today's Nasdaq screener stocks with a sector, minus SPACs, funds and non-common securities.

Usage: python -I pool.py   -> pool.csv (symbol, name, sector, industry, market cap, country) and pool_symbols.txt
(in the scratch folder, as input to fetch_charts.py). Seasoning (3 years of prices) is applied later, per day.
"""
import csv
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
from common import HERE, num, raw  # noqa: E402

BAD = re.compile(r"acquisition|\bfund\b|\bfd\b|\betf\b|warrant|\brights?\b|\bunits?\b|\bnotes?\b|debenture|preferred|"
                 r"\bpfd\b|depositary shares? (each )?represent(ing)? (a )?1/|\bseries [a-z]\b|municipal|"
                 r"closed[- ]end|royalty trust|% ", re.I)


def main():
    rows = json.load(open(raw("screener", "screener.json")))["data"]["rows"]
    keep, why = [], {}
    for r in rows:
        sym = (r.get("symbol") or "").strip().upper()
        name = r.get("name") or ""
        cap = num(r.get("marketCap"))
        w = ""
        if not (r.get("sector") or "").strip():
            w = "no-sector"
        elif (r.get("industry") or "").strip().lower() == "blank checks":
            w = "spac"
        elif BAD.search(name):
            w = "name"
        elif not re.fullmatch(r"[A-Z]{1,5}", sym):
            w = "symbol"
        elif not cap or cap <= 0:
            w = "no-cap"
        why[w or "kept"] = why.get(w or "kept", 0) + 1
        if not w:
            keep.append({"symbol": sym, "name": name, "sector": r["sector"].strip(), "industry": r.get("industry"),
                         "mcap": cap, "last": num(r.get("lastsale")), "country": r.get("country"),
                         "ipoyear": r.get("ipoyear")})
    with open(os.path.join(HERE, "pool.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(keep[0].keys()))
        w.writeheader()
        w.writerows(keep)
    with open(raw("lists", "pool_symbols.txt"), "w") as f:
        f.write("\n".join(r["symbol"] for r in keep) + "\n")
    print(len(rows), why)


if __name__ == "__main__":
    main()
