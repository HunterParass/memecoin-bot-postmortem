"""Find each fund's SEC CIK and every Schedule 13D filed on it, from SEC full-text search (efts.sec.gov), gently.

Usage: python -I fetch_sec.py <scratch-root>
  <root>/sec/entity/<ticker>.json   the entity lookup (?keysTyped=<ticker>)
  <root>/sec/13d/<cik>_<run>.json   all hits of forms "SC 13D" and "SCHEDULE 13D" (amendments included) with that
                                    CIK, pages of 100; run 1 and run 2 (PLAN.md: each search runs twice and is merged)
Then writes filings_13d.csv here: every initial 13D (form SC 13D or SCHEDULE 13D, not /A) whose subject (the first
display name) is the fund. Only public filing metadata is saved.
"""
import csv
import json
import os
import re
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import net  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def cached(path, url):
    if not os.path.exists(path):
        body = net.get(url, pause=1.1)
        json.loads(body)
        with open(path, "wb") as f:
            f.write(body)
    return json.load(open(path))


def cik_of(root, t):
    d = os.path.join(root, "sec", "entity")
    os.makedirs(d, exist_ok=True)
    j = cached(os.path.join(d, t + ".json"),
               "https://efts.sec.gov/LATEST/search-index?" + urllib.parse.urlencode({"keysTyped": t}))
    for h in j["hits"]["hits"]:
        tick = [x.strip() for x in (h["_source"].get("tickers") or "").split(",")]
        if t in tick:
            return h["_id"].zfill(10), h["_source"]["entity"]
    return None, None


def filings(root, cik, run):
    d = os.path.join(root, "sec", "13d")
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, f"{cik}_{run}.json")
    if os.path.exists(p):
        return json.load(open(p))
    out, start = [], 0
    while True:
        q = {"forms": "SC 13D,SCHEDULE 13D", "ciks": cik, "from": start}
        j = json.loads(net.get("https://efts.sec.gov/LATEST/search-index?" + urllib.parse.urlencode(q), pause=1.1))
        hits = j["hits"]["hits"]
        out += [{"adsh": h["_source"]["adsh"], "form": h["_source"]["form"], "date": h["_source"]["file_date"],
                 "names": h["_source"]["display_names"], "ciks": h["_source"]["ciks"]} for h in hits]
        start += len(hits)
        if not hits or start >= j["hits"]["total"]["value"]:
            break
    with open(p, "w") as f:
        json.dump(out, f)
    return out


def main(root):
    rows = list(csv.DictReader(open(os.path.join(HERE, "universe.csv"))))
    res, ciks = [], []
    for i, r in enumerate(rows):
        t = r["ticker"]
        cik, ent = cik_of(root, t)
        ciks.append({"ticker": t, "cik": cik or "", "sec_name": ent or ""})
        if not cik:
            continue
        seen = {}
        for run in (1, 2):
            for h in filings(root, cik, run):
                seen[h["adsh"]] = h
        for h in seen.values():
            first = re.search(r"\(CIK (\d+)\)", h["names"][0]) if h["names"] else None
            if h["form"] in ("SC 13D", "SCHEDULE 13D") and first and first.group(1) == cik:
                filer = h["names"][1] if len(h["names"]) > 1 else ""
                res.append({"ticker": t, "cik": cik, "date": h["date"], "form": h["form"], "adsh": h["adsh"],
                            "filer": re.sub(r"\s+\(CIK \d+\)", "", filer).strip()})
        if i % 25 == 0:
            print(i, len(rows), flush=True)
    res.sort(key=lambda x: (x["date"], x["ticker"]))
    with open(os.path.join(HERE, "filings_13d.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["ticker", "cik", "date", "form", "adsh", "filer"])
        w.writeheader()
        w.writerows(res)
    with open(os.path.join(HERE, "ciks.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["ticker", "cik", "sec_name"])
        w.writeheader()
        w.writerows(ciks)
    print("funds with a CIK:", sum(1 for c in ciks if c["cik"]), "initial 13Ds:", len(res))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
