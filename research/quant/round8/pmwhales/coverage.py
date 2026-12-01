"""How much of all $5,000+ fill dollars do the pool's events hold? (PLAN.md amendment of Nov 30.)

    python -I coverage.py --feed <global feed folder> --events <events.jsonl>

Uses the Oct-Nov 2026 global feed (every market) and the event list: the share of fill dollars, fills and wallets
whose event is in the list. Prints only those shares.
"""
import argparse
import glob
import gzip
import json
import os
from collections import defaultdict


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--feed", required=True)
    ap.add_argument("--events", required=True)
    a = ap.parse_args()
    slugs = {json.loads(x)["slug"] for x in open(a.events)}
    tot, inn, n, nin = 0.0, 0.0, 0, 0
    w_all, w_in = defaultdict(float), defaultdict(float)
    for fn in glob.glob(os.path.join(a.feed, "*.jsonl.gz")):
        for line in gzip.open(fn, "rt"):
            r = json.loads(line)
            usd = float(r["size"]) * float(r["price"])
            if not 1790812800 <= r["timestamp"] < 1795996800:  # 2026-10-01 to 2026-11-25
                continue
            tot += usd
            n += 1
            w_all[r["proxy_wallet"]] += usd
            if r.get("event_slug") in slugs:
                inn += usd
                nin += 1
                w_in[r["proxy_wallet"]] += usd
    top = sorted(w_all, key=lambda w: -w_all[w])[:1000]
    top_in = set(sorted(w_in, key=lambda w: -w_in[w])[:1000])
    print(f"Oct 1 - Nov 25, 2026: the events hold {100 * inn / tot:.1f}% of $5,000+ fill dollars and "
          f"{100 * nin / n:.1f}% of the fills; {100 * len(top_in & set(top)) / len(top):.0f}% of the 1,000 biggest "
          f"large-fill wallets (all markets) are also in the top 1,000 counted on these events alone")


if __name__ == "__main__":
    main()
