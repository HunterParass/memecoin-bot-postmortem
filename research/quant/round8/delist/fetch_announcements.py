"""Download Binance's public CMS article lists (titles and release times only; no prices) into a scratch folder.

Source: Binance's CMS article list API (public, keyless), about one request every 1.5 s, generic User-Agent.
  catalog 161 "Delisting"            (delisting notices, removal of trading pairs, futures delistings)
  catalog 49  "Latest Binance News"  (Monitoring Tag / Seed Tag notices are posted here and/or in 161)
Each article: id, code, title, releaseDate (ms).

  --details: also download each listed article's body (article detail API) for the codes in a file (one per line),
             to read the delisting date and the coin list; bodies are saved as JSON, one file per article.

Usage: python -I fetch_announcements.py --out <scratch>/r8delist/cms_lists
       python -I fetch_announcements.py --out <scratch>/r8delist/cms_bodies --details codes.txt
"""
import argparse
import json
import os
import sys
import time
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder; ours is trusted
from get import get  # noqa: E402

BCMS = "https://www.binance.com/bapi/composite/v1/public/cms/article/list/query"
DETAIL = "https://www.binance.com/bapi/composite/v1/public/cms/article/detail/query"
TOA = "https://news.treeofalpha.com/api/history"


def bcms(out, catalog):
    rows, page = [], 1
    while True:
        q = {"type": 1, "catalogId": catalog, "pageNo": page, "pageSize": 50}
        d = json.loads(get(BCMS + "?" + urllib.parse.urlencode(q)))
        cats = (d.get("data") or {}).get("catalogs") or []
        arts = cats[0]["articles"] if cats else []
        if not arts:
            print("catalog", catalog, "no articles on page", page, "code", d.get("code"), flush=True)
            break
        rows += [{k: a.get(k) for k in ("id", "code", "title", "releaseDate")} for a in arts]
        print("catalog", catalog, "page", page, len(rows), flush=True)
        page += 1
        time.sleep(1.5)
    fn = os.path.join(out, f"bcms_{catalog}.json")
    with open(fn, "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False)
    print("wrote", fn, len(rows))


def toa(out, source="Binance EN"):
    """Tree of Alpha news history: when that public feed first had each post (ms). Used only to check releaseDate
    and to find delisting posts the CMS list lacks. The feed's own after-post price fields are DROPPED here."""
    keep = ("_id", "title", "en", "source", "url", "time", "symbols")
    before, seen, rows = None, set(), []
    while True:
        q = {"source": source, "limit": 1000}
        if before:
            q["before"] = before
        d = json.loads(get(TOA + "?" + urllib.parse.urlencode(q)))
        new = [x for x in d if x.get("_id") not in seen]
        if not new:
            break
        for x in new:
            seen.add(x.get("_id"))
            rows.append({k: x.get(k) for k in keep})
        before = min(x["time"] for x in new)
        print(source, len(rows), time.strftime("%Y-%m-%d", time.gmtime(before / 1000)), flush=True)
        time.sleep(1.5)
    fn = os.path.join(out, "toa_" + source.replace(" ", "_") + ".jsonl")
    with open(fn, "w", encoding="utf-8") as f:
        for r in sorted(rows, key=lambda r: r["time"]):
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("wrote", fn, len(rows))


def details(out, codes_file):
    codes = [c.strip() for c in open(codes_file, encoding="utf-8") if c.strip()]
    for i, code in enumerate(codes):
        fn = os.path.join(out, f"{code}.json")
        if os.path.exists(fn):
            continue
        d = json.loads(get(DETAIL + "?" + urllib.parse.urlencode({"articleCode": code})))
        data = d.get("data") or {}
        keep = {k: data.get(k) for k in ("id", "code", "title", "body", "releaseDate", "publishDate")}
        with open(fn, "w", encoding="utf-8") as f:
            json.dump(keep, f, ensure_ascii=False)
        if i % 20 == 0:
            print("details", i, len(codes), flush=True)
        time.sleep(1.2)
    print("details done", len(codes))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--catalogs", default="161,49")
    ap.add_argument("--details", default="")
    ap.add_argument("--toa", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    if a.toa:
        toa(a.out)
    elif a.details:
        details(a.out, a.details)
    else:
        for c in a.catalogs.split(","):
            bcms(a.out, int(c))
