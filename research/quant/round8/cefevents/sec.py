"""SEC full-text search (efts.sec.gov) and filing lists (data.sec.gov), gently and keyless.

Generic User-Agent with no name or contact (round8/cef's net.py, reused read-only). www.sec.gov is never used (it
refuses a generic client), so no filing text is read: only which documents match a query, with forms and dates.
"""
import json
import os
import sys
import urllib.parse

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
CEF = os.path.join(os.path.dirname(HERE), "cef")
sys.path.insert(0, CEF)
import net  # noqa: E402

EFTS = "https://efts.sec.gov/LATEST/search-index?"

# queries fixed in PLAN.md section 3 and 7
Q_PREF = ('"auction rate" OR "auction preferred" OR "auction market preferred" OR "AMPS" OR "ARPS" OR "VRDP" OR '
          '"VMTP" OR "MuniFund Preferred" OR "variable rate demand preferred" OR "remarketed preferred" OR '
          '"money market cumulative preferred"')
Q_STAND = '"standstill"'
Q_RIGHTS = '"rights offering" OR "subscription rights" OR "over-subscription privilege"'
Q_CONV = " OR ".join(f'"{p}"' for p in (
    "convert to an open-end", "conversion to an open-end", "converted to an open-end", "convert into an open-end",
    "conversion into an open-end", "convert the fund to an open-end", "conversion of the fund to an open-end",
    "convert into an exchange-traded fund", "conversion into an exchange-traded fund",
    "convert to an exchange-traded fund", "conversion to an exchange-traded fund",
    "converted into an exchange-traded fund", "convert to an interval fund", "conversion to an interval fund",
    "open-ending"))
Q_MERGE = '"plan of reorganization" OR "agreement and plan of merger" OR "reorganization agreement"'
Q_LIQ = '"plan of liquidation" OR "liquidation and dissolution" OR "liquidating distribution"'

F_TENDER = "SC TO-I,SC TO-C"
F_STAND = "SC 13D,SC 13D/A,SCHEDULE 13D,SCHEDULE 13D/A,DEFA14A,DFAN14A,8-K,SC TO-C,425"
F_RIGHTS = "497,N-2,N-2/A,N-2ASR,N-2MEF,POS 8C,424B1,424B2,424B3,424B4,424B5,8-K,DEFA14A"


def hit_row(h):
    s = h["_source"]
    return {"id": h["_id"], "adsh": s.get("adsh"), "form": s.get("file_type") or s.get("form"),
            "root": (s.get("root_forms") or [""])[0], "date": s.get("file_date"), "ciks": s.get("ciks") or [],
            "names": s.get("display_names") or [], "sics": s.get("sics") or []}


def search(params, cap=10_000):
    """All hits (as small dicts) of one efts query, pages of 100, up to `cap`. Returns (rows, total)."""
    out, start, total = [], 0, None
    while True:
        q = dict(params)
        if start:
            q["from"] = start
        j = json.loads(net.get(EFTS + urllib.parse.urlencode(q), pause=1.1))
        hits = j["hits"]["hits"]
        total = j["hits"]["total"]["value"]
        out += [hit_row(h) for h in hits]
        start += len(hits)
        if not hits or start >= min(total, cap):
            break
    return out, total


def cached_search(path, params, cap=10_000):
    if os.path.exists(path):
        return json.load(open(path))
    rows, total = search(params, cap)
    obj = {"params": params, "total": total, "rows": rows}
    with open(path, "w") as f:
        json.dump(obj, f)
    return obj


def submissions(path, cik):
    """data.sec.gov's filing list for a CIK (the most recent 1,000 filings and the company's current listing)."""
    if os.path.exists(path):
        return json.load(open(path))
    body = net.get(f"https://data.sec.gov/submissions/CIK{cik}.json", pause=1.1, ok404=True)
    j = json.loads(body) if body else {"missing": True}
    if not j.get("missing"):
        r = j["filings"]["recent"]
        j = {"cik": cik, "name": j.get("name"), "tickers": j.get("tickers"), "exchanges": j.get("exchanges"),
             "entityType": j.get("entityType"), "sic": j.get("sic"), "formerNames": j.get("formerNames"),
             "files": j["filings"].get("files"),
             "filings": [{"form": f, "date": d, "adsh": a} for f, d, a in
                         zip(r["form"], r["filingDate"], r["accessionNumber"])]}
    with open(path, "w") as f:
        json.dump(j, f)
    return j
