"""Download Binance USD-M perpetual 1-minute klines and funding history from data.binance.vision (public, keyless).

  python -I fetch_binance.py --out DIR --symbols BTCUSDT,SOLUSDT --start 2019-09 --end 2026-10 --daily-to 2026-11-28
"""
import argparse
import datetime as dt
import time
from pathlib import Path

import httpx

UA = {"User-Agent": "research-script/1.0"}
B = "https://data.binance.vision/data/futures/um"
GAP = 1.2
_last = [0.0]


def get(c, url):
    for i in range(5):
        d = time.time() - _last[0]
        if d < GAP:
            time.sleep(GAP - d)
        _last[0] = time.time()
        try:
            r = c.get(url, timeout=60)
        except httpx.TransportError:
            time.sleep(5 * (i + 1))
            continue
        if r.status_code in (429, 500, 502, 503):
            time.sleep(10 * (i + 1))
            continue
        return r
    return None


def months(a, b):
    y, m = map(int, a.split("-"))
    y2, m2 = map(int, b.split("-"))
    while (y, m) <= (y2, m2):
        yield f"{y:04d}-{m:02d}"
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--symbols", default="BTCUSDT,SOLUSDT")
    ap.add_argument("--start", default="2019-09")
    ap.add_argument("--end", default="2026-10")
    ap.add_argument("--daily-to", default="2026-11-28")
    a = ap.parse_args()
    out = Path(a.out)
    c = httpx.Client(headers=UA, follow_redirects=True)
    for s in a.symbols.split(","):
        for kind, tmpl in (("klines", f"{B}/monthly/klines/{s}/1m/{s}-1m-{{}}.zip"),
                           ("funding", f"{B}/monthly/fundingRate/{s}/{s}-fundingRate-{{}}.zip")):
            d = out / s / kind
            d.mkdir(parents=True, exist_ok=True)
            for ym in months(a.start, a.end):
                p = d / f"{ym}.zip"
                if p.exists():
                    continue
                r = get(c, tmpl.format(ym))
                if r is None or r.status_code != 200:
                    print(s, kind, ym, "missing", None if r is None else r.status_code, flush=True)
                    continue
                p.write_bytes(r.content)
                print(s, kind, ym, len(r.content), flush=True)
        # daily klines for the month after the last monthly file
        y, m = map(int, a.end.split("-"))
        day = dt.date(y + (m == 12), 1 if m == 12 else m + 1, 1)
        stop = dt.date.fromisoformat(a.daily_to)
        d = out / s / "klines_daily"
        d.mkdir(parents=True, exist_ok=True)
        while day <= stop:
            p = d / f"{day}.zip"
            if not p.exists():
                r = get(c, f"{B}/daily/klines/{s}/1m/{s}-1m-{day}.zip")
                if r is not None and r.status_code == 200:
                    p.write_bytes(r.content)
                    print(s, "daily", day, len(r.content), flush=True)
                else:
                    print(s, "daily", day, "missing", None if r is None else r.status_code, flush=True)
            day += dt.timedelta(days=1)


if __name__ == "__main__":
    main()
