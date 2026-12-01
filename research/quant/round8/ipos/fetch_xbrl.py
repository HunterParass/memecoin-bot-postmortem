"""Share counts over time from SEC XBRL (cover-page shares outstanding), for the IPOs whose day-1 close looks
split-shifted and that Yahoo did not answer for (amendment 6).

Usage: python -I fetch_xbrl.py   -> <scratch>/xbrl/shares.jsonl (one line per CIK: [end date, shares] pairs)
Reads <scratch>/lists/split_check.txt and matched.csv; one request a second to data.sec.gov.
"""
import csv
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
from common import HERE, get, raw  # noqa: E402

URL = "https://data.sec.gov/api/xbrl/companyconcept/CIK{c:010d}/{tax}/{tag}.json"


def main():
    flagged = {x.split()[0] for x in open(raw("lists", "split_check.txt")) if x.strip()}
    ciks = []
    for r in csv.DictReader(open(os.path.join(HERE, "matched.csv"))):
        if r["match"] == "matched" and r["msym"] in flagged and int(r["cik"]) > 0:
            ciks.append((int(r["cik"]), r["msym"]))
    out = raw("xbrl", "shares.jsonl")
    done = set()
    if os.path.exists(out):
        done = {json.loads(x)["cik"] for x in open(out)}
    with open(out, "a") as f:
        for c, sym in ciks:
            if c in done:
                continue
            rec = {"cik": c, "symbol": sym, "points": []}
            for tax, tag in (("dei", "EntityCommonStockSharesOutstanding"),
                             ("us-gaap", "CommonStockSharesOutstanding")):
                t0 = time.time()
                code, body = get(URL.format(c=c, tax=tax, tag=tag), tries=2)
                rec[tag] = code
                if code == 200:
                    try:
                        units = json.loads(body).get("units") or {}
                        for u in units.get("shares", []):
                            rec["points"].append([tag[:3], u.get("end"), u.get("val"), u.get("filed"), u.get("form")])
                    except ValueError:
                        pass
                time.sleep(max(0.0, 1.0 - (time.time() - t0)))
            f.write(json.dumps(rec) + "\n")
            f.flush()
    print("done", len(ciks))


if __name__ == "__main__":
    main()
