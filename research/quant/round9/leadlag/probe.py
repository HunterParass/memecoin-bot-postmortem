"""Archive listings only (no prices): which USDT spot pairs exist in the archive, in which months, and how big
their 1-minute files are. Writes listing.json (symbol -> {month: bytes}) to the scratch folder and a summary.

Usage: R9LEADLAG_SCRATCH=... python -I probe.py
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
from common import base_of, eligible, raw_dir, s3_list


def main():
    d = raw_dir("listing")
    out_f = d / "listing.json"
    done = json.loads(out_f.read_text()) if out_f.exists() else {}
    prefs = s3_list("data/spot/monthly/klines/")
    syms = sorted({p.rstrip("/").split("/")[-1] for p in prefs})
    usdt = [s for s in syms if s.endswith("USDT")]
    keep = [s for s in usdt if s == "BTCUSDT" or eligible(s)]
    print(len(syms), "symbols;", len(usdt), "USDT;", len(keep), "kept", flush=True)
    for j, s in enumerate(keep, 1):
        if s in done:
            continue
        ks = s3_list(f"data/spot/monthly/klines/{s}/1m/", delimiter=False, sizes=True)
        months = {}
        for k, b in ks:
            m = re.search(r"-1m-(\d{4}-\d{2})\.zip$", k)
            if m:
                months[m.group(1)] = b
        done[s] = months
        if j % 50 == 0:
            out_f.write_text(json.dumps(done))
            print(j, "/", len(keep), flush=True)
    out_f.write_text(json.dumps(done))
    # summary: symbols with data per year, total MB per year
    by_year = {}
    for s, ms in done.items():
        for m, b in ms.items():
            y = m[:4]
            e = by_year.setdefault(y, [set(), 0])
            e[0].add(s)
            e[1] += b
    for y in sorted(by_year):
        print(y, len(by_year[y][0]), "symbols", round(by_year[y][1] / 1e9, 2), "GB all symbols")
    print("bases sample:", [base_of(s) for s in keep[:10]])


if __name__ == "__main__":
    main()
