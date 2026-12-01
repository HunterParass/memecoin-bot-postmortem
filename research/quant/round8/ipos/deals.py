"""Build the IPO deal list from the saved calendar months and apply the plan's name/price/exchange rules.

Usage: python -I deals.py stage1   -> deals_all.csv (every priced row, deduplicated) and the stage-1 keep flags
       python -I deals.py stage2   -> deals.csv (the overview and EDGAR fields, the SIC rules, fates)

Stage 1 uses only the calendar (names, exchange, offer price); stage 2 adds the overview and EDGAR fields.
No prices are read here.
"""
import csv
import glob
import json
import os
import re
import sys
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
from common import HERE, load_json, mdy, num, raw  # noqa: E402

SPAC_NAME = re.compile(r"acquisition|merger|\bspac\b|blank check", re.I)
FUND_NAME = re.compile(r"\bfund\b|\betf\b|\btrust\b|income shares", re.I)
REIT_NAME = re.compile(r"\breit\b|realty trust", re.I)
BANK_NAME = re.compile(r"bancorp|bancshares|\bbank\b|savings|bancorporation", re.I)
LP_NAME = re.compile(r"\bL\.?P\.?$|partners,? L\.?P\.?|\bLP\b", re.I)
SEC_NAME = re.compile(r"\bunits?\b|\bwarrants?\b|\brights?\b|\bnotes?\b|preferred|depositary shares? represent", re.I)


def exchange_ok(x):
    x = (x or "").lower()
    if "arca" in x or "otc" in x:
        return False
    return "nasdaq" in x or "new york" in x or "nyse" in x or "amex" in x or "american" in x


def stage1():
    rows = {}
    for p in sorted(glob.glob(raw("calendar", "*.json"))):
        d = load_json(p).get("data") or {}
        pr = (d.get("priced") or {}).get("rows") or []
        for r in pr:
            did = r.get("dealID")
            if not did or did in rows:
                continue
            rows[did] = {
                "deal_id": did,
                "symbol": (r.get("proposedTickerSymbol") or "").strip().upper(),
                "company": (r.get("companyName") or "").strip(),
                "exchange": (r.get("proposedExchange") or "").strip(),
                "offer": num(r.get("proposedSharePrice")),
                "shares": num(r.get("sharesOffered")),
                "priced": mdy(r.get("pricedDate")),
                "amount": num(r.get("dollarValueOfSharesOffered")),
                "status": r.get("dealStatus"),
                "cal_month": os.path.basename(p)[:7],
            }
    out = []
    for r in rows.values():
        name, sym = r["company"], r["symbol"]
        why = ""
        if not exchange_ok(r["exchange"]):
            why = "exchange"
        elif r["offer"] is None or r["offer"] < 5.0:
            why = "offer<5"
        elif SPAC_NAME.search(name) or (r["offer"] == 10.0 and sym.endswith("U") and len(sym) >= 4):
            why = "spac"
        elif FUND_NAME.search(name):
            why = "fund"
        elif REIT_NAME.search(name):
            why = "reit"
        elif BANK_NAME.search(name):
            why = "bank"
        elif LP_NAME.search(name):
            why = "lp"
        elif SEC_NAME.search(name):
            why = "security"
        elif not r["priced"]:
            why = "no-date"
        r["excl1"] = why
        out.append(r)
    out.sort(key=lambda r: (r["priced"] or "", r["deal_id"]))
    # a company priced twice (re-filed deal): keep the first priced deal
    seen = {}
    for r in out:
        if r["excl1"]:
            continue
        key = re.sub(r"[^a-z0-9]", "", r["company"].lower())
        if key in seen:
            r["excl1"] = "duplicate"
        else:
            seen[key] = r["deal_id"]
    cols = list(out[0].keys())
    with open(os.path.join(HERE, "deals_all.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(out)
    from collections import Counter
    print(len(out), Counter(r["excl1"] or "kept" for r in out))


US = set("AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND "
         "OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY PR".split())
SPAC_WORDS = re.compile(r"acquisition corp|acquisition co\b|acquisition holdings|acquisition ltd|acquisition inc|"
                        r"merger corp|blank check|\bspac\b", re.I)


def employees(s):
    m = re.match(r"\s*([\d,]+)", str(s or ""))
    return int(m.group(1).replace(",", "")) if m else None


def fate(e, priced):
    """The fate of a deal without prices, from its EDGAR filings after the IPO (plan section 2, in that order)."""
    if not e or e.get("code") != 200:
        return "no-edgar"
    forms, dates, items = e.get("forms") or [], e.get("dates") or [], e.get("items") or []
    after = [(f, d, i) for f, d, i in zip(forms, dates, items) if d >= priced]
    if any(f.startswith("8-K") and "1.03" in (i or "") for f, d, i in after):
        return "bankrupt"
    acq = {"DEFM14A", "DEFM14C", "PREM14A", "SC 14D9", "SC TO-T", "SC 13E3"}
    if any(f in acq for f, d, i in after) or any(f.startswith("8-K") and "5.01" in (i or "") for f, d, i in after):
        return "acquired"
    if any(f in ("25", "25-NSE", "15-12B", "15-12G", "15-15D") for f, d, i in after):
        return "delisted-other"
    if any(f in ("10-K", "10-Q", "20-F", "40-F", "6-K") and d >= "2026-01-01" for f, d, i in after):
        return "still-filing"
    return "unknown"


def direct_listings():
    """(ticker, listing date) from Ritter's Table 13a (Direct-Listings.pdf, as text from pdftotext -layout):
    the calendar lists direct listings as priced deals with their reference price as the 'offer' (amendment 8)."""
    p = raw("ritter", "dl.txt")
    out = []
    if os.path.exists(p):
        for line in open(p):
            m = re.search(r"\(([A-Z]{1,5})\)\s+(20\d{6})\b", line)
            if m:
                d = m.group(2)
                out.append((m.group(1), date(int(d[:4]), int(d[4:6]), int(d[6:]))))
    return out


def stage2():
    """Join the deal overview and EDGAR, apply the SIC rules, flag foreign issuers -> deals.csv (no prices)."""
    ov = {}
    for x in open(raw("overview", "overview.jsonl")):
        d = json.loads(x)
        ov[d["deal_id"]] = d
    ed = {}
    for x in open(raw("edgar", "edgar.jsonl")):
        d = json.loads(x)
        ed[d["cik"]] = d
    rows = [r for r in csv.DictReader(open(os.path.join(HERE, "deals_all.csv")))
            if not r["excl1"] and r["priced"] <= "2025-11-30"]
    direct = direct_listings()
    out = []
    for r in rows:
        o = ov.get(r["deal_id"]) or {}
        c = (o.get("SECCIK") or "").strip()
        cik = int(c) if c.isdigit() else 0
        e = ed.get(cik) or {}
        sic = int(e["sic"]) if str(e.get("sic") or "").isdigit() else None
        former = [f.get("name") or "" for f in (e.get("formerNames") or [])]
        emp = employees(o.get("NumberOfEmployees"))
        offer = float(r["offer"])
        # a SPAC that later merged files an 8-K with item 5.06 (change in shell company status) and often keeps
        # its old name among EDGAR's former names; the calendar shows the merged company's name today
        shell = any(f.startswith("8-K") and "5.06" in (i or "") and d >= r["priced"]
                    for f, d, i in zip(e.get("forms") or [], e.get("dates") or [], e.get("items") or []))
        # or a merger that changed control and the auditor at once (items 2.01, 5.01, 4.01) within 18 months:
        # how the two Foresite SPACs that did not tag item 5.06 completed their mergers
        lim = (date.fromisoformat(r["priced"]) + timedelta(days=548)).isoformat()
        shell |= any(f.startswith("8-K") and r["priced"] <= d <= lim and all(k in (i or "") for k in ("2.01", "5.01",
                                                                                                         "4.01"))
                     for f, d, i in zip(e.get("forms") or [], e.get("dates") or [], e.get("items") or []))
        why = ""
        if sic == 6770:
            why = "spac-sic"
        elif offer == 10.0 and (shell or any(SPAC_WORDS.search(n) for n in former)):
            why = "spac-10"
        elif sic in (6722, 6726, 6799):
            why = "fund-sic"
        elif sic == 6798:
            why = "reit-sic"
        elif sic is not None and 6020 <= sic <= 6036:
            why = "bank-sic"
        elif any(t == r["symbol"] and abs((date.fromisoformat(r["priced"]) - dd).days) <= 10 for t, dd in direct):
            why = "direct-listing"
        inc = e.get("stateOfIncorporation") or ""
        forms = set(e.get("forms") or [])
        foreign = bool(e) and (inc not in US or bool(forms & {"20-F", "6-K", "F-1", "40-F"}))
        lock_days = num(o.get("LockupPeriodNumberofDays"))
        out.append({
            **{k: r[k] for k in ("deal_id", "symbol", "company", "exchange", "offer", "shares", "priced", "amount")},
            "cik": cik, "sic": sic if sic is not None else "", "inc": inc, "foreign": int(foreign),
            "employees": emp if emp is not None else "", "shares_out": num(o.get("SharesOutstanding")) or "",
            "lock_days": lock_days if lock_days is not None else "",
            "lock_exp": mdy(o.get("LockupPeriodExpirationDate")) or "",
            "edgar_tickers": " ".join(e.get("tickers") or []), "edgar_name": e.get("name") or "",
            "has_overview": int(bool(o) and o.get("code") == 200), "has_edgar": int(e.get("code") == 200),
            "excl2": why, "fate": fate(e, r["priced"]),
        })
    with open(os.path.join(HERE, "deals.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
        w.writeheader()
        w.writerows(out)
    from collections import Counter
    print(len(out), Counter(r["excl2"] or "kept" for r in out))


if __name__ == "__main__":
    {"stage1": stage1, "stage2": stage2}[sys.argv[1]]()
