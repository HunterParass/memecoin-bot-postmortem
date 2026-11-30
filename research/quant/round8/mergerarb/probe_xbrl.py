"""Metadata probe (no prices): which XBRL tags and filing fields a SPAC's data.sec.gov records carry.
Usage: python -I probe_xbrl.py <cik> [<cik> ...]
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import net  # noqa: E402

for cik in sys.argv[1:]:
    c = int(cik)
    sub = json.loads(net.get(f"https://data.sec.gov/submissions/CIK{c:010d}.json"))
    r = sub["filings"]["recent"]
    print(cik, sub.get("name"), sub.get("tickers"), sub.get("exchanges"), sub.get("sic"),
          "formerNames:", [f["name"] for f in sub.get("formerNames", [])][:3], "n recent:", len(r["form"]),
          "older files:", len(sub["filings"].get("files", [])))
    forms = {}
    for f, d, it in zip(r["form"], r["filingDate"], r["items"]):
        forms.setdefault(f, []).append(d + (f" [{it}]" if it else ""))
    for f in sorted(forms):
        print("   ", f, len(forms[f]), forms[f][-1], "..", forms[f][0])
    fb = net.get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{c:010d}.json", ok404=True)
    if not fb:
        print("   no companyfacts")
        continue
    facts = json.loads(fb)["facts"]
    for ns, tags in facts.items():
        for t, v in tags.items():
            if any(k in t for k in ("Trust", "Redemption", "TemporaryEquity", "SharesOutstanding")):
                units = v["units"]
                n = sum(len(x) for x in units.values())
                print("   ", ns, t, list(units), n)
