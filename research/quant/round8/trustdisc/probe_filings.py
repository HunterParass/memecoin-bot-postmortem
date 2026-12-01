"""Probe (before the plan): each candidate trust's SEC filing list and XBRL tag names (no values, no prices).

Usage: python -I probe_filings.py <out-dir>
"""
import json
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from net import get  # noqa: E402

OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
CIKS = [1588489, 1725210, 1705181, 1732409, 1732406, 1729997, 1748945, 1720265, 1761325, 1852023, 1852040,
        1852025, 1852024, 1852039, 1896677, 2025000, 2024996, 2029297, 2040120, 2035053, 2034012, 2037427,
        1732410, 2049443, 2034778, 2049526, 1874907, 1919244, 2031515, 1723788, 1767057, 1868282, 2084948,
        2083106, 2083137]
for cik in CIKS:
    st, body = get(f"https://data.sec.gov/submissions/CIK{cik:010d}.json", min_gap=0.5)
    if st != 200:
        print(cik, "submissions", st)
        continue
    open(os.path.join(OUT, f"sub_{cik}.json"), "wb").write(body)
    d = json.loads(body)
    rec = d["filings"]["recent"]
    forms = list(zip(rec["form"], rec["filingDate"]))
    for extra in d["filings"].get("files", []):
        st2, b2 = get("https://data.sec.gov/submissions/" + extra["name"], min_gap=0.5)
        if st2 == 200:
            e = json.loads(b2)
            forms += list(zip(e["form"], e["filingDate"]))
    c = Counter(f for f, _ in forms)
    periodic = sorted(dt for f, dt in forms if f in ("10-K", "10-Q"))
    a12 = sorted(dt for f, dt in forms if f.startswith("8-A12"))
    g10 = sorted(dt for f, dt in forms if f.startswith("10-12"))
    print(cik, d["name"], d.get("tickers"), d.get("exchanges"),
          "| formerly:", [x["name"] for x in d.get("formerNames", [])][:3])
    print("   10-K/Q:", len(periodic), periodic[:1], periodic[-1:], "| 8-A12:", a12, "| 10-12G:", g10[:2],
          "| top forms:", c.most_common(6))
    st, body = get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json", min_gap=0.5)
    if st != 200:
        print("   xbrl", st)
        continue
    open(os.path.join(OUT, f"facts_{cik}.json"), "wb").write(body)
    f = json.loads(body)
    tags = []
    for ns, tg in f.get("facts", {}).items():
        for name, v in tg.items():
            n = sum(len(x) for x in v["units"].values())
            tags.append((ns + ":" + name, n, list(v["units"].keys())))
    keep = [t for t in tags if any(w in t[0].lower() for w in ("share", "unit", "investment", "asset", "fee"))]
    print("   xbrl tags:", len(tags), "| e.g.", [(t[0], t[1], t[2]) for t in keep][:14])
