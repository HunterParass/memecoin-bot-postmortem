"""Download Binance public data (data.binance.vision): spot and USD-M perp 1-hour candles, perp funding rates.

Usage: python -I -B fetch_binance.py <scratch-root> spot|perp|funding
Monthly files to Oct 2026, daily files for Nov 2026. Saves zips under <root>/binance_<kind>/; skips files already
saved (resume); a missing file (404) is listed, not an error. Raw files only; nothing is computed.
"""
import io
import os
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from net import get  # noqa: E402

VISION = "https://data.binance.vision/data"
# first month needed per coin (a month or more before the first trust use; earlier months simply 404)
SPOT = {"BTCUSDT": (2017, 8), "ETHUSDT": (2017, 8), "ETCUSDT": (2018, 6), "BCHUSDT": (2020, 4),
        "LTCUSDT": (2020, 4), "ZENUSDT": (2021, 6), "ZECUSDT": (2021, 6), "XLMUSDT": (2021, 6),
        "LINKUSDT": (2024, 3), "SOLUSDT": (2020, 8), "TAOUSDT": (2025, 9), "USDCUSDT": (2018, 12)}
PERP = {"BTCUSDT": (2019, 9), "ETHUSDT": (2019, 11), "ETCUSDT": (2020, 1), "BCHUSDT": (2020, 4),
        "LTCUSDT": (2020, 4), "ZENUSDT": (2021, 6), "ZECUSDT": (2021, 6), "XLMUSDT": (2021, 6),
        "LINKUSDT": (2024, 3), "SOLUSDT": (2024, 1), "TAOUSDT": (2025, 9)}
LAST = (2026, 10)
NOV = [f"2026-11-{x:02d}" for x in range(1, 31)]


def months(first, last=LAST):
    y, m = first
    while (y, m) <= last:
        yield y, m
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def fetch(url, dest):
    if os.path.exists(dest) and os.path.getsize(dest) > 0:
        return "skip"
    st, body = get(url, min_gap=0.25)
    if st == 404:
        return "404"
    if st != 200:
        return "fail"
    zipfile.ZipFile(io.BytesIO(body)).testzip()  # a broken download fails loudly here
    with open(dest + ".part", "wb") as f:
        f.write(body)
    os.rename(dest + ".part", dest)
    return "ok"


def jobs(kind):
    if kind == "spot":
        for s, f in SPOT.items():
            for y, m in months(f):
                yield (f"{VISION}/spot/monthly/klines/{s}/1h/{s}-1h-{y}-{m:02d}.zip", f"{s}-1h-{y}-{m:02d}.zip")
            for day in NOV:
                yield (f"{VISION}/spot/daily/klines/{s}/1h/{s}-1h-{day}.zip", f"{s}-1h-{day}.zip")
    elif kind == "perp":
        for s, f in PERP.items():
            for y, m in months(f):
                yield (f"{VISION}/futures/um/monthly/klines/{s}/1h/{s}-1h-{y}-{m:02d}.zip",
                       f"{s}-1h-{y}-{m:02d}.zip")
            for day in NOV:
                yield (f"{VISION}/futures/um/daily/klines/{s}/1h/{s}-1h-{day}.zip", f"{s}-1h-{day}.zip")
    else:
        for s, f in PERP.items():
            for y, m in months(f, (2026, 11)):
                yield (f"{VISION}/futures/um/monthly/fundingRate/{s}/{s}-fundingRate-{y}-{m:02d}.zip",
                       f"{s}-fundingRate-{y}-{m:02d}.zip")


def main(root, kind):
    d = os.path.join(root, "binance_" + kind)
    os.makedirs(d, exist_ok=True)
    n = {"ok": 0, "skip": 0, "404": 0, "fail": 0}
    missing = []
    for i, (url, name) in enumerate(jobs(kind)):
        r = fetch(url, os.path.join(d, name))
        n[r] += 1
        if r in ("404", "fail"):
            missing.append((r, name))
        if i % 200 == 0:
            print(kind, i, n, flush=True)
    print(kind, "done", n, flush=True)
    with open(os.path.join(d, "_missing.txt"), "w") as f:
        f.write("\n".join(f"{r} {x}" for r, x in missing))


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[2] not in ("spot", "perp", "funding"):
        sys.exit(__doc__)
    main(*sys.argv[1:])
