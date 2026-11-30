"""List the candidate warning announcements (titles and times only; no prices) from the downloaded lists.

Inputs (scratch, from fetch_announcements.py):
  <lists>/bcms_161.json, bcms_49.json   Binance CMS "Delisting" and "Latest Binance News" (releaseDate in ms)
  <toa>/toa_Binance_EN.jsonl            Tree of Alpha feed (when that feed first had the post, ms)
Output: candidates.csv: one row per article whose title is a spot token delisting ("Will Delist"), a Monitoring Tag
or Seed Tag change, or an Innovation Zone move of tokens already trading; with the CMS time, the feed's time, and the
article code (from the CMS list, else from the feed's URL). Futures, margin, loans, Alpha, staking, P2P, leveraged
tokens and listings are left out here. Which candidates become events is decided by hand in events.csv.

Usage: python -I candidates.py --lists <scratch>/cms_lists --toa <scratch>/toa --out candidates.csv
"""
import argparse
import csv
import datetime as dt
import json
import os
import re

KEEP = re.compile(r"(?i)will delist|delisting|monitoring tag|seed tag|innovation zone")
DROP = re.compile(r"(?i)futures|margin|loan|alpha|leveraged|isolated|options|staking|p2p|convert|earn|savings|"
                  r"will list|lists |launches new innovation|withdrawals of delisted|dual investment")


def norm(t):
    return re.sub(r"\s+", " ", (t or "").strip())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lists", required=True)
    ap.add_argument("--toa", required=True)
    ap.add_argument("--out", default="candidates.csv")
    a = ap.parse_args()
    cms = {}
    for c in (161, 49):
        for x in json.load(open(os.path.join(a.lists, f"bcms_{c}.json"), encoding="utf-8")):
            cms.setdefault(x["code"], dict(x, catalog=c))
    toa = [json.loads(line) for line in open(os.path.join(a.toa, "toa_Binance_EN.jsonl"), encoding="utf-8")]
    rows = {}
    for x in cms.values():
        t = norm(x["title"])
        if KEEP.search(t) and not DROP.search(t):
            rows[x["code"]] = dict(code=x["code"], title=t, cms_ms=x["releaseDate"], toa_ms="", catalog=x["catalog"])
    for x in toa:
        t = norm(x.get("title"))
        if not (KEEP.search(t) and not DROP.search(t)):
            continue
        m = re.search(r"/articles/([0-9a-f]{32})", x.get("url") or "")
        code = m.group(1) if m else ""
        if code in rows:
            rows[code]["toa_ms"] = x["time"]
            continue
        # the same post under another code: same title start and within 10 minutes
        hit = [r for r in rows.values() if r["title"][:45] == t[:45] and abs(r["cms_ms"] - x["time"]) < 600_000]
        if hit:
            hit[0]["toa_ms"] = x["time"]
            continue
        rows[code or "toa_" + str(x["time"])] = dict(code=code, title=t, cms_ms="", toa_ms=x["time"], catalog="toa")
    out = sorted(rows.values(), key=lambda r: r["cms_ms"] or r["toa_ms"])
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["t_utc", "code", "cms_ms", "toa_ms", "lag_s", "catalog", "title"])
        w.writeheader()
        for r in out:
            t = r["cms_ms"] or r["toa_ms"]
            lag = "" if not (r["cms_ms"] and r["toa_ms"]) else f"{(r['toa_ms'] - r['cms_ms']) / 1000:.1f}"
            w.writerow(dict(r, lag_s=lag, t_utc=dt.datetime.fromtimestamp(t / 1000, dt.timezone.utc)
                            .strftime("%Y-%m-%d %H:%M:%S")))
    print("wrote", a.out, len(out))


if __name__ == "__main__":
    main()
