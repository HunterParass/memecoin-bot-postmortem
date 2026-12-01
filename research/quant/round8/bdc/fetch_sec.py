"""Find the business development companies (BDCs) and download their SEC data, gently (keyless, generic UA).

Usage: python -I fetch_sec.py <scratch-root> candidates|subs|facts|all
  candidates: <root>/sec_frames/<frame>.json   XBRL frames of us-gaap NetAssetValuePerShare, every quarter-end
                                               instant 2018 Q1 - 2026 Q3 (everyone who tagged a NAV per share)
              <root>/sec_efts/<form>_<n>.json  full-text search listings of forms N-54A (election to be a BDC) and
                                               N-54C (withdrawal of the election), all years
  subs:       <root>/sec_subs/CIK<cik>.json     the submissions history of each candidate (and its older pages, for
                                               BDCs only: <cik>-<n>.json)
  facts:      <root>/sec_facts/CIK<cik>.json    company facts (XBRL) of each BDC with a sign of an exchange listing
Then writes bdc_list.csv here (one row per BDC: filings, listing signs, tickers). Only public metadata and XBRL
facts are saved; no price is read.
"""
import csv
import glob
import json
import os
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import net  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
FRAMES = [f"CY{y}Q{q}I" for y in range(2018, 2027) for q in range(1, 5) if (y, q) <= (2026, 3)]
LISTING_FORMS = ("8-A12B", "8-A12B/A", "25-NSE", "25")


def cached(path, url):
    if not os.path.exists(path):
        body = net.get(url, pause=1.1)
        json.loads(body)
        with open(path, "wb") as f:
            f.write(body)
    return json.load(open(path))


def candidates(root):
    d = os.path.join(root, "sec_frames")
    os.makedirs(d, exist_ok=True)
    ciks = {}
    for fr in FRAMES:
        p = os.path.join(d, fr + ".json")
        try:
            j = cached(p, f"https://data.sec.gov/api/xbrl/frames/us-gaap/NetAssetValuePerShare/USD-per-shares/{fr}.json")
        except RuntimeError:  # no such frame yet
            continue
        for r in j["data"]:
            ciks.setdefault(str(r["cik"]).zfill(10), r["entityName"])
    e = os.path.join(root, "sec_efts")
    os.makedirs(e, exist_ok=True)
    for form in ("N-54A", "N-54C"):
        start, n = 0, 0
        while True:
            p = os.path.join(e, f"{form}_{n}.json")
            j = cached(p, "https://efts.sec.gov/LATEST/search-index?" + urllib.parse.urlencode({"forms": form,
                                                                                              "from": start}))
            hits = j["hits"]["hits"]
            for h in hits:
                for c, nm in zip(h["_source"]["ciks"], h["_source"]["display_names"]):
                    ciks.setdefault(c.zfill(10), nm)
            start += len(hits)
            n += 1
            if not hits or start >= j["hits"]["total"]["value"]:
                break
    with open(os.path.join(root, "sec_efts", "candidates.json"), "w") as f:
        json.dump(ciks, f)
    print("candidates:", len(ciks), flush=True)
    return ciks


def is_bdc(sub):
    r = sub["filings"]["recent"]
    return any(f in ("10-K", "10-Q", "10-K/A", "10-Q/A") and (n or "").startswith("814-")
               for f, n in zip(r["form"], r["fileNumber"]))


def subs(root):
    ciks = json.load(open(os.path.join(root, "sec_efts", "candidates.json")))
    d = os.path.join(root, "sec_subs")
    os.makedirs(d, exist_ok=True)
    for i, c in enumerate(sorted(ciks)):
        s = cached(os.path.join(d, f"CIK{c}.json"), f"https://data.sec.gov/submissions/CIK{c}.json")
        if is_bdc(s):
            for k, fl in enumerate(s["filings"].get("files", [])):
                cached(os.path.join(d, f"{c}-{k}.json"), "https://data.sec.gov/submissions/" + fl["name"])
        if i % 50 == 0:
            print("subs", i, len(ciks), flush=True)


def filings_of(root, c, s):
    """All filings of a CIK (recent list plus the older pages) as a list of dicts."""
    out = []
    pages = [s["filings"]["recent"]] + [json.load(open(p)) for p in sorted(glob.glob(os.path.join(root, "sec_subs",
                                                                                            f"{c}-*.json")))]
    for r in pages:
        for i in range(len(r["form"])):
            out.append({"form": r["form"][i], "filed": r["filingDate"][i], "report": r["reportDate"][i],
                        "file_num": r["fileNumber"][i], "accn": r["accessionNumber"][i]})
    return out


def bdc_rows(root):
    rows = []
    for p in sorted(glob.glob(os.path.join(root, "sec_subs", "CIK*.json"))):
        s = json.load(open(p))
        if not is_bdc(s):
            continue
        c = s["cik"].zfill(10)
        fl = filings_of(root, c, s)
        periodic = sorted(f["filed"] for f in fl if f["form"] in ("10-K", "10-Q"))   # any file number
        listing = sorted({f["form"] for f in fl if f["form"] in LISTING_FORMS})
        n54c = sorted(f["filed"] for f in fl if f["form"] == "N-54C")
        delist = sorted(f["filed"] for f in fl if f["form"] in ("25", "25-NSE"))
        # a BDC since: its election (N-54A) or its first filing under an 814- number, whichever is earlier
        since = sorted([f["filed"] for f in fl if f["form"] == "N-54A"]
                       + [f["filed"] for f in fl if (f["file_num"] or "").startswith("814-")])
        rows.append({"cik": c, "name": s["name"], "tickers": " ".join(s.get("tickers") or []),
                     "exchanges": " ".join(x or "" for x in (s.get("exchanges") or [])),
                     "former_names": " | ".join(x["name"] for x in s.get("formerNames") or []),
                     "first_periodic": periodic[0] if periodic else "",
                     "last_periodic": periodic[-1] if periodic else "",
                     "listing_forms": " ".join(listing), "n54c": n54c[-1] if n54c else "",
                     "last_delisting": delist[-1] if delist else "", "bdc_from": since[0] if since else "",
                     "fy_end": s.get("fiscalYearEnd") or "", "category": s.get("category") or ""})
    return rows


def listed_sign(r):
    """Common stock on NYSE or Nasdaq now, or (no ticker left) an exchange registration or delisting on file."""
    ex = r["exchanges"].split()
    if ex:
        return any(x in ("Nasdaq", "NYSE") for x in ex) or ("8-A12B" in r["listing_forms"].split())
    return bool(r["listing_forms"])


def facts(root):
    rows = bdc_rows(root)
    d = os.path.join(root, "sec_facts")
    os.makedirs(d, exist_ok=True)
    keep = [r for r in rows if listed_sign(r) and r["last_periodic"] >= "2021-07-01"
            and not ("" < r["n54c"] < "2021-07-01")]   # still a BDC in the window
    for i, r in enumerate(keep):
        try:
            cached(os.path.join(d, f"CIK{r['cik']}.json"),
                   f"https://data.sec.gov/api/xbrl/companyfacts/CIK{r['cik']}.json")
        except RuntimeError:
            print("no company facts:", r["cik"], r["name"], flush=True)
        if i % 20 == 0:
            print("facts", i, len(keep), flush=True)
    with open(os.path.join(HERE, "bdc_list.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(sorted(rows, key=lambda x: x["name"]))
    print("BDCs:", len(rows), "with a listing sign and a 10-Q/10-K since Jul 2021:", len(keep), flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[2] not in ("candidates", "subs", "facts", "all"):
        sys.exit(__doc__)
    root, stage = sys.argv[1], sys.argv[2]
    if stage in ("candidates", "all"):
        candidates(root)
    if stage in ("subs", "all"):
        subs(root)
    if stage in ("facts", "all"):
        facts(root)
