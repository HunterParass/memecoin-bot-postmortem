"""List every market of the study's Kalshi series (PLAN.md section 2), keeping no price or quote.

    python -I list_kalshi.py --out <empty scratch folder> [--series KXCPI CPI ...]

Pages /historical/markets (settled before Kalshi's archive cutoff; ~6 s a call) and /markets (the rest). Price and
quote fields are dropped on receipt; outcome fields go to a separate sealed file. Writes <out>/meta_<series>.jsonl
and <out>/sealed_<series>.jsonl.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import BLOCK, KALSHI, MODEL_WORDS, OUTCOME_FIELDS, PRICE_FIELDS, Client  # noqa: E402

KEEP_VOLUME = ("volume_fp", "volume")


def clean(m):
    meta, sealed = {}, {"ticker": m.get("ticker")}
    for k, v in m.items():
        if k in OUTCOME_FIELDS:
            sealed[k] = v
        elif k in KEEP_VOLUME or not PRICE_FIELDS.search(k):
            meta[k] = v
    return meta, sealed


def page(cl, url, params, sleep):
    cur, out = None, []
    while True:
        p = dict(params, limit=1000)
        if cur:
            p["cursor"] = cur
        j = cl.get(url, p, sleep=sleep)
        if j is None:
            print("failed", url, params, flush=True)
            break
        out += j.get("markets", [])
        cur = j.get("cursor")
        if not cur:
            break
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--series", nargs="+", default=["KXCPI", "CPI", "KXCPICORE", "CPICORE", "KXU3", "U3"])
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    cl = Client(2.0)
    for s in a.series:
        ms = page(cl, f"{KALSHI}/historical/markets", {"series_ticker": s}, 6.0)
        ms += page(cl, f"{KALSHI}/markets", {"series_ticker": s}, 2.0)
        seen, nb = set(), 0
        with open(os.path.join(a.out, f"meta_{s}.jsonl"), "w") as fm, \
                open(os.path.join(a.out, f"sealed_{s}.jsonl"), "w") as fs:
            for m in ms:
                if m.get("ticker") in seen:
                    continue
                seen.add(m.get("ticker"))
                text = " ".join(str(m.get(k) or "") for k in ("title", "subtitle", "yes_sub_title", "ticker"))
                if BLOCK.search(text) or MODEL_WORDS.search(text):
                    nb += 1
                    continue
                meta, sealed = clean(m)
                fm.write(json.dumps(meta) + "\n")
                fs.write(json.dumps(sealed) + "\n")
        print(s, "markets", len(seen), "dropped by filter", nb, "requests", cl.n, flush=True)


if __name__ == "__main__":
    main()
