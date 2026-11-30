"""Download the public announcement lists (times only; no prices) into a scratch folder.

Sources (public, keyless, about one request every 1.5 s):
  toa     Tree of Alpha news history (news.treeofalpha.com/api/history), sources Upbit, Coinbase, "Binance EN".
          Each item's `time` is when that feed first received the post (ms). The items also carry the feed's own
          price moves after the post (percent1m/5m/1h, firstPrice): those are DROPPED here before anything is
          written, so no outcome is stored or read.
  bcms    Binance's CMS article list, catalog 48 "New Cryptocurrency Listing" (releaseDate in ms).

Usage: python -I fetch_announcements.py --out <scratch>/dl_toa --what toa
       python -I fetch_announcements.py --out <scratch>/dl_bcms --what bcms
"""
import argparse
import json
import os
import sys
import time
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder; ours is trusted
from get import get  # noqa: E402

TOA = "https://news.treeofalpha.com/api/history"
BCMS = "https://www.binance.com/bapi/composite/v1/public/cms/article/list/query"
KEEP = ("_id", "title", "en", "source", "url", "time", "symbols")
STOP_MS = 1577836800000  # 2020-01-01: nothing older is needed


def toa(out, source):
    before = None
    seen = set()
    rows = []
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
            rows.append({k: x.get(k) for k in KEEP})
        before = min(x["time"] for x in new)
        print(source, len(rows), time.strftime("%Y-%m-%d", time.gmtime(before / 1000)), flush=True)
        time.sleep(1.5)
        if before < STOP_MS:
            break
    fn = os.path.join(out, "toa_" + source.replace(" ", "_") + ".jsonl")
    with open(fn, "w", encoding="utf-8") as f:
        for r in sorted(rows, key=lambda r: r["time"]):
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("wrote", fn, len(rows))


def bcms(out, catalog=48):
    rows, page = [], 1
    while True:
        q = {"type": 1, "catalogId": catalog, "pageNo": page, "pageSize": 50}
        d = json.loads(get(BCMS + "?" + urllib.parse.urlencode(q)))
        cats = (d.get("data") or {}).get("catalogs") or []
        arts = cats[0]["articles"] if cats else []
        if not arts:
            print("bcms: no articles on page", page, "code", d.get("code"), d.get("message"))
            break
        rows += arts
        print("bcms page", page, len(rows), flush=True)
        page += 1
        time.sleep(1.5)
    fn = os.path.join(out, f"bcms_{catalog}.json")
    with open(fn, "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False)
    print("wrote", fn, len(rows))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--what", required=True, choices=["toa", "bcms"])
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    if a.what == "toa":
        for s in ("Upbit", "Coinbase", "Binance EN"):
            toa(a.out, s)
    else:
        bcms(a.out)
