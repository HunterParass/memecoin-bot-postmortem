"""Download SEC EDGAR's submissions file for each deal's CIK (SIC, incorporation, current tickers, filing forms).

Usage: python -I fetch_edgar.py
Reads the CIKs from <scratch>/overview/overview.jsonl; appends a compact JSON line per CIK to
<scratch>/edgar/edgar.jsonl (CIKs done are skipped). data.sec.gov accepts the generic User-Agent.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
from common import get, raw  # noqa: E402

KEEP = ("name", "sic", "sicDescription", "stateOfIncorporation", "stateOfIncorporationDescription", "tickers",
        "exchanges", "formerNames", "entityType", "category", "fiscalYearEnd")


def main():
    ciks = []
    for x in open(raw("overview", "overview.jsonl")):
        c = (json.loads(x).get("SECCIK") or "").strip()
        if c.isdigit() and int(c) > 0 and int(c) not in ciks:
            ciks.append(int(c))
    out = raw("edgar", "edgar.jsonl")
    done = set()
    if os.path.exists(out):
        done = {json.loads(x)["cik"] for x in open(out)}
    with open(out, "a") as f:
        for k, c in enumerate(ciks):
            if c in done:
                continue
            t0 = time.time()
            code, body = get(f"https://data.sec.gov/submissions/CIK{c:010d}.json")
            rec = {"cik": c, "code": code}
            if code == 200:
                try:
                    d = json.loads(body)
                    rec.update({k2: d.get(k2) for k2 in KEEP})
                    b = (d.get("addresses") or {}).get("business") or {}
                    rec["biz_state"] = b.get("stateOrCountry")
                    rec["biz_state_desc"] = b.get("stateOrCountryDescription")
                    rc = (d.get("filings") or {}).get("recent") or {}
                    rec["forms"] = rc.get("form") or []
                    rec["dates"] = rc.get("filingDate") or []
                    rec["items"] = rc.get("items") or []
                    rec["n_files"] = len((d.get("filings") or {}).get("files") or [])
                except ValueError:
                    rec["code"] = "badjson"
            f.write(json.dumps(rec) + "\n")
            f.flush()
            if k % 200 == 0:
                print(k, len(ciks), c, code, flush=True)
            time.sleep(max(0.0, 1.0 - (time.time() - t0)))


if __name__ == "__main__":
    main()
