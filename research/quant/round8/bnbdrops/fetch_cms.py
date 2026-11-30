"""Download Binance's public announcement lists and the text of the drop announcements (no prices).

Sources (public, keyless, one request every ~1.5 s, generic User-Agent):
  list     Binance CMS article lists: catalogs 48 "New Cryptocurrency Listing", 49 "Latest Binance News",
           93 "Latest Activities", 128 "Crypto Airdrop": code, title, releaseDate (ms).
  detail   the article body for every title that names Launchpool, HODLer Airdrops or Megadrop.
  lpool    Binance's Launchpool project list (listV3): per pool, the reward and the total staked (no prices).

Usage: python -I fetch_cms.py --out <scratch>/cms --what list|detail|lpool
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder; ours is trusted
from get import get  # noqa: E402

LIST = "https://www.binance.com/bapi/composite/v1/public/cms/article/list/query"
DETAIL = "https://www.binance.com/bapi/composite/v1/public/cms/article/detail/query"
LPOOL = "https://www.binance.com/bapi/earn/v1/friendly/launchpool/project/listV3"
CATALOGS = (48, 49, 93, 128)
DROP_RE = re.compile(r"launchpool|hodler|megadrop", re.I)


def fetch_list(out, cats=CATALOGS):
    for cat in cats:
        rows, page = [], 1
        while True:
            q = {"type": 1, "catalogId": cat, "pageNo": page, "pageSize": 50}
            d = json.loads(get(LIST + "?" + urllib.parse.urlencode(q)))
            got = (d.get("data") or {}).get("catalogs") or []
            arts = got[0]["articles"] if got else []
            if not arts:
                break
            rows += [{k: a.get(k) for k in ("code", "title", "releaseDate")} for a in arts]
            print("catalog", cat, "page", page, len(rows), flush=True)
            page += 1
            time.sleep(1.5)
        with open(os.path.join(out, f"list_{cat}.json"), "w", encoding="utf-8") as f:
            json.dump(rows, f, ensure_ascii=False)


def fetch_detail(out):
    seen, todo = set(), []
    for cat in CATALOGS:
        fn = os.path.join(out, f"list_{cat}.json")
        if not os.path.exists(fn):
            continue
        for a in json.load(open(fn, encoding="utf-8")):
            if DROP_RE.search(a["title"] or "") and a["code"] not in seen:
                seen.add(a["code"])
                todo.append(a)
    ddir = os.path.join(out, "detail")
    os.makedirs(ddir, exist_ok=True)
    for i, a in enumerate(todo):
        fn = os.path.join(ddir, a["code"] + ".json")
        if os.path.exists(fn):
            continue
        try:
            get(DETAIL + "?" + urllib.parse.urlencode({"articleCode": a["code"]}), fn)
        except Exception as e:  # a missing article is logged, not fatal
            print("fail", a["code"], e)
        print(i + 1, "/", len(todo), a["title"][:90], flush=True)
        time.sleep(1.2)


def fetch_lpool(out):
    rows, page = [], 1
    while True:
        q = {"pageIndex": page, "pageSize": 20}
        d = json.loads(get(LPOOL + "?" + urllib.parse.urlencode(q)))["data"]["completed"]
        if not d["list"]:
            break
        rows += d["list"]
        print("lpool page", page, len(rows), "of", d["total"], flush=True)
        if len(rows) >= int(d["total"]):
            break
        page += 1
        time.sleep(1.5)
    with open(os.path.join(out, "lpool.json"), "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--what", required=True, choices=["list", "detail", "lpool"])
    ap.add_argument("--catalogs", default=",".join(map(str, CATALOGS)))
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    if a.what == "list":
        fetch_list(a.out, [int(c) for c in a.catalogs.split(",")])
    else:
        {"detail": fetch_detail, "lpool": fetch_lpool}[a.what](a.out)
