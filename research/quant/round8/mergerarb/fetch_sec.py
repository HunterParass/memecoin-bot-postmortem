"""Download the SEC inputs (full-text search hits, filing lists, XBRL trust facts) into the scratch folder, gently.

Stages (each writes into its own folder under the scratch root; files are appended and resumed, never in the repo):
  efts  <root>                 the SPAC and cash-takeover universes from efts full-text search (PLAN.md section 2)
  subs  <root> <name> <ciks>   each CIK's filing list from data.sec.gov (form, date, 8-K items; tickers, names, SIC),
                               reduced; <ciks> is a CSV of cik,needed_from (older pages are fetched only when the
                               recent list does not reach back to needed_from)
  xbrl  <root> <ciks>          each SPAC's trust-related XBRL facts from data.sec.gov companyfacts, reduced
Usage: python -I fetch_sec.py <stage> <root> [...]
Only public filing metadata and numbers are saved; no account, key or personal data is involved.
"""
import csv
import datetime as dt
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import net  # noqa: E402

SPAC_YEARS = range(2016, 2027)
DEAL_YEARS = range(2009, 2027)
DEAL_QUERIES = [
    ("DEFM14A", '"in cash, without interest" -"exchange ratio"'),
    ("DEFM14C", '"in cash, without interest" -"exchange ratio"'),
    ("SC 14D9", '"net to the seller in cash" "Agreement and Plan of Merger" -"exchange ratio"'),
]
TRUST_WORDS = ("HeldInTrust", "TrustAccount")


def folder(root, name):
    d = os.path.join(root, name)
    os.makedirs(d, exist_ok=True)
    return d


def efts_all(params):
    """Every hit of one query (pages of 100), as reduced dicts."""
    out, start = [], 0
    while True:
        j = net.efts({**params, "from": start})
        hits = j["hits"]["hits"]
        for h in hits:
            s = h["_source"]
            out.append({"id": h["_id"], "adsh": s["adsh"], "form": s["form"], "root": s.get("root_forms"),
                        "date": s["file_date"], "ciks": s["ciks"], "names": s["display_names"],
                        "sics": s.get("sics"), "type": s.get("file_type")})
        start += len(hits)
        total = j["hits"]["total"]["value"]
        if not hits or start >= total:
            return out, total


def stage_efts(root):
    d = folder(root, "efts")
    with open(os.path.join(d, "spac_424b4.jsonl"), "w") as f:
        for y in SPAC_YEARS:
            end = "2026-06-30" if y == 2026 else f"{y}-12-31"
            hits, total = efts_all({"q": '"trust account"', "forms": "424B4", "dateRange": "custom",
                                    "startdt": f"{y}-01-01", "enddt": end})
            print("spac", y, total, len(hits), flush=True)
            for h in hits:
                f.write(json.dumps(h) + "\n")
    with open(os.path.join(d, "deals.jsonl"), "w") as f:
        for form, q in DEAL_QUERIES:
            for y in DEAL_YEARS:
                end = "2026-11-27" if y == 2026 else f"{y}-12-31"
                hits, total = efts_all({"q": q, "forms": form, "dateRange": "custom",
                                        "startdt": f"{y}-01-01", "enddt": end})
                print("deal", form, y, total, len(hits), flush=True)
                for h in hits:
                    h["query_form"] = form
                    f.write(json.dumps(h) + "\n")


def stage_efts_spac2(root):
    """Amendment 1: the SPAC universe by the prospectus's own words, whatever the company's SIC is now."""
    d = folder(root, "efts")
    with open(os.path.join(d, "spac_424b4_v2.jsonl"), "w") as f:
        for y in SPAC_YEARS:
            end = "2026-06-30" if y == 2026 else f"{y}-12-31"
            hits, total = efts_all({"q": '"blank check company" "trust account" "initial business combination"',
                                    "forms": "424B4", "dateRange": "custom", "startdt": f"{y}-01-01", "enddt": end})
            print("spac2", y, total, len(hits), flush=True)
            for h in hits:
                f.write(json.dumps(h) + "\n")


def reduce_filings(block):
    return [[f, d, it] for f, d, it in zip(block["form"], block["filingDate"], block["items"])]


def stage_subs(root, name, cikfile):
    d = folder(root, name)
    path = os.path.join(d, "subs.jsonl")
    done = set()
    if os.path.exists(path):
        with open(path) as f:
            done = {json.loads(line)["cik"] for line in f}
    rows = list(csv.reader(open(cikfile)))
    with open(path, "a") as f:
        for i, (cik, needed_from) in enumerate(rows):
            c = int(cik)
            if c in done:
                continue
            body = net.get(f"https://data.sec.gov/submissions/CIK{c:010d}.json", ok404=True)
            if body is None:
                f.write(json.dumps({"cik": c, "missing": True}) + "\n")
                continue
            j = json.loads(body)
            filings = reduce_filings(j["filings"]["recent"])
            earliest = min((x[1] for x in filings), default="9999")
            for page in j["filings"].get("files", []):
                if earliest > needed_from and page["filingTo"] >= needed_from:
                    more = json.loads(net.get("https://data.sec.gov/submissions/" + page["name"]))
                    filings += reduce_filings(more)
            rec = {"cik": c, "name": j.get("name"), "tickers": j.get("tickers"), "exchanges": j.get("exchanges"),
                   "sic": j.get("sic"), "former": [x["name"] for x in j.get("formerNames", [])], "filings": filings}
            f.write(json.dumps(rec) + "\n")
            f.flush()
            if i % 100 == 0:
                print(name, i, len(rows), dt.datetime.utcnow().strftime("%H:%M:%S"), flush=True)


SHARE_WORDS = ("Redempt", "Redeem", "Conversion", "SubjectTo")


def stage_xbrl2(root, cikfile):
    """Amendment 3: for SPACs whose trust value per share could not be formed, the company's own share-count and
    per-share tags about redeemable shares (any namespace, units shares or USD/shares)."""
    d = folder(root, "xbrl2")
    path = os.path.join(d, "facts.jsonl")
    done = set()
    if os.path.exists(path):
        with open(path) as f:
            done = {json.loads(line)["cik"] for line in f}
    rows = list(csv.reader(open(cikfile)))
    with open(path, "a") as f:
        for i, row in enumerate(rows):
            c = int(row[0])
            if c in done:
                continue
            body = net.get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{c:010d}.json", ok404=True)
            keep = {}
            if body:
                for ns, tags in json.loads(body).get("facts", {}).items():
                    for t, v in tags.items():
                        units = {u: xs for u, xs in v["units"].items() if u in ("shares", "USD/shares")}
                        if units and any(w in t for w in SHARE_WORDS):
                            keep[f"{ns}:{t}"] = {u: [[x.get("start"), x.get("end"), x.get("val"), x.get("form"),
                                                      x.get("filed")] for x in xs] for u, xs in units.items()}
            f.write(json.dumps({"cik": c, "missing": body is None, "facts": keep}) + "\n")
            f.flush()
            if i % 100 == 0:
                print("xbrl2", i, len(rows), dt.datetime.utcnow().strftime("%H:%M:%S"), flush=True)


def stage_xbrl(root, cikfile):
    d = folder(root, "xbrl")
    path = os.path.join(d, "facts.jsonl")
    done = set()
    if os.path.exists(path):
        with open(path) as f:
            done = {json.loads(line)["cik"] for line in f}
    rows = list(csv.reader(open(cikfile)))
    with open(path, "a") as f:
        for i, row in enumerate(rows):
            c = int(row[0])
            if c in done:
                continue
            body = net.get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{c:010d}.json", ok404=True)
            keep = {}
            if body:
                for ns, tags in json.loads(body).get("facts", {}).items():
                    for t, v in tags.items():
                        if t.startswith("TemporaryEquity") or any(w in t for w in TRUST_WORDS):
                            keep[f"{ns}:{t}"] = {u: [[x.get("start"), x.get("end"), x.get("val"), x.get("form"),
                                                      x.get("filed")] for x in xs] for u, xs in v["units"].items()}
            f.write(json.dumps({"cik": c, "missing": body is None, "facts": keep}) + "\n")
            f.flush()
            if i % 100 == 0:
                print("xbrl", i, len(rows), dt.datetime.utcnow().strftime("%H:%M:%S"), flush=True)


if __name__ == "__main__":
    stage, root = sys.argv[1], sys.argv[2]
    if stage == "efts":
        stage_efts(root)
    elif stage == "efts_spac2":
        stage_efts_spac2(root)
    elif stage == "subs":
        stage_subs(root, sys.argv[3], sys.argv[4])
    elif stage == "xbrl":
        stage_xbrl(root, sys.argv[3])
    elif stage == "xbrl2":
        stage_xbrl2(root, sys.argv[3])
    else:
        sys.exit(__doc__)
