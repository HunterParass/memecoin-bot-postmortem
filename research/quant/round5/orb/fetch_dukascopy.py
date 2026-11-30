"""Download Dukascopy's free 1-minute candles (bid and ask) for the SPY and QQQ CFDs, one day per file.

Public, keyless; one request every --gap seconds, backing off on 503/429 (Dukascopy rate-limits hard).
Month in the URL is 0-based. Weekends are skipped; holidays come back as flat bars with no volume.

  python -I fetch_dukascopy.py --out DIR --start 2026-02-15 --end 2026-11-27 [--sample 40 --sample-from 2017-03-01]
"""
import argparse
import datetime as dt
import random
import time
from pathlib import Path

import httpx

UA = {"User-Agent": "research-script/1.0"}
SYMS = ("SPYUSUSD", "QQQUSUSD")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--start", default="2026-02-15")
    ap.add_argument("--end", default="2026-11-27")
    ap.add_argument("--sample", type=int, default=0)
    ap.add_argument("--sample-from", default="2017-03-01")
    ap.add_argument("--sample-to", default="2026-02-13")
    ap.add_argument("--gap", type=float, default=4.0)
    ap.add_argument("--sides", default="BID,ASK")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    days = []
    d = dt.date.fromisoformat(a.start)
    while d <= dt.date.fromisoformat(a.end):
        if d.weekday() < 5:
            days.append(d)
        d += dt.timedelta(days=1)
    if a.sample:
        rng = random.Random(20261129)
        lo, hi = dt.date.fromisoformat(a.sample_from), dt.date.fromisoformat(a.sample_to)
        pool = [lo + dt.timedelta(days=i) for i in range((hi - lo).days + 1)]
        pool = [x for x in pool if x.weekday() < 5]
        days = sorted(rng.sample(pool, a.sample)) + days
    c = httpx.Client(headers=UA, timeout=40)
    last = 0.0
    for day in days:
        for s in SYMS:
            for side in a.sides.split(","):
                p = out / s / f"{day}_{side}.bi5"
                if p.exists():
                    continue
                url = (f"https://datafeed.dukascopy.com/datafeed/{s}/{day.year}/{day.month - 1:02d}/{day.day:02d}/"
                       f"{side}_candles_min_1.bi5")
                ok = False
                for i in range(8):
                    w = a.gap - (time.time() - last)
                    if w > 0:
                        time.sleep(w)
                    last = time.time()
                    try:
                        r = c.get(url)
                    except httpx.TransportError:
                        time.sleep(10 * (i + 1))
                        continue
                    if r.status_code in (429, 503):
                        time.sleep(8 * (i + 1))
                        continue
                    if r.status_code == 404:
                        print(day, s, side, "404", flush=True)
                        ok = True
                        break
                    if r.status_code == 200:
                        p.parent.mkdir(parents=True, exist_ok=True)
                        p.write_bytes(r.content)
                        print(day, s, side, len(r.content), flush=True)
                        ok = True
                        break
                if not ok:
                    print(day, s, side, "FAILED", flush=True)


if __name__ == "__main__":
    main()
