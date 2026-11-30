"""Download the Binance public archive files this study needs (data.binance.vision, keyless, ~1 request a second).

Usage: python -I fetch.py small    (spot and perp daily candles, funding, 1-minute premium index: ~800 files)
       python -I fetch.py metrics  (5-minute open-interest files, one per day: ~5,900 files, ~1.7 hours)
Re-running skips files already on disk, so an interrupted run can simply be restarted.
"""
import os
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
from common import COINS, VISION, get, raw_dir, s3_list

LAST_DAY = "2026-11-29"  # the last complete UTC day before this study ran


def months(first, last):
    y, m = map(int, first.split("-"))
    ly, lm = map(int, last.split("-"))
    while (y, m) <= (ly, lm):
        yield f"{y:04d}-{m:02d}"
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def fetch(url, dest):
    if dest.exists() and dest.stat().st_size > 0:
        return "skip"
    b = get(url, ok404=True)
    if b is None:
        return "404"
    tmp = dest.with_suffix(".part")
    tmp.write_bytes(b)
    zipfile.ZipFile(tmp).testzip()  # a broken download fails loudly here
    tmp.rename(dest)
    return "ok"


def run(jobs, label):
    n = {"ok": 0, "skip": 0, "404": 0}
    for i, (url, dest) in enumerate(jobs, 1):
        n[fetch(url, dest)] += 1
        if i % 200 == 0 or i == len(jobs):
            print(f"{label}: {i}/{len(jobs)} {n}", flush=True)
    return n


def small_jobs():
    jobs = []
    spot_first = {"BTC": "2019-12", "ETH": "2019-12", "SOL": "2020-08"}
    perp_first = {"BTC": "2020-01", "ETH": "2020-01", "SOL": "2020-09"}
    nov = [f"2026-11-{d:02d}" for d in range(1, 30)]
    for c in COINS:
        s = c + "USDT"
        d = raw_dir("binance_spot")
        for m in months(spot_first[c], "2026-10"):
            jobs.append((f"{VISION}/data/spot/monthly/klines/{s}/1d/{s}-1d-{m}.zip", d / f"{s}-1d-{m}.zip"))
        for day in nov:
            jobs.append((f"{VISION}/data/spot/daily/klines/{s}/1d/{s}-1d-{day}.zip", d / f"{s}-1d-{day}.zip"))
        d = raw_dir("binance_perp")
        for m in months(perp_first[c], "2026-10"):
            jobs.append((f"{VISION}/data/futures/um/monthly/klines/{s}/1d/{s}-1d-{m}.zip", d / f"{s}-1d-{m}.zip"))
        for day in nov:
            jobs.append((f"{VISION}/data/futures/um/daily/klines/{s}/1d/{s}-1d-{day}.zip", d / f"{s}-1d-{day}.zip"))
        d = raw_dir("binance_funding")
        for m in months(perp_first[c], "2026-10"):
            jobs.append((f"{VISION}/data/futures/um/monthly/fundingRate/{s}/{s}-fundingRate-{m}.zip",
                         d / f"{s}-fundingRate-{m}.zip"))
        d = raw_dir("binance_premium1m")
        for m in ("2026-09", "2026-10"):
            jobs.append((f"{VISION}/data/futures/um/monthly/premiumIndexKlines/{s}/1m/{s}-1m-{m}.zip",
                         d / f"{s}-1m-{m}.zip"))
        for day in nov:
            jobs.append((f"{VISION}/data/futures/um/daily/premiumIndexKlines/{s}/1m/{s}-1m-{day}.zip",
                         d / f"{s}-1m-{day}.zip"))
    return jobs


def metrics_jobs():
    jobs = []
    d = raw_dir("binance_metrics")
    for c in COINS:
        s = c + "USDT"
        keys = [k for k in s3_list(f"data/futures/um/daily/metrics/{s}/") if k.endswith(".zip")]
        keys = [k for k in keys if k.rsplit("-metrics-", 1)[1][:10] <= LAST_DAY]
        print(f"{s}: {len(keys)} metrics files listed", flush=True)
        jobs += [(f"{VISION}/{k}", d / k.rsplit("/", 1)[1]) for k in keys]
    return jobs


if __name__ == "__main__":
    what = sys.argv[1]
    jobs = small_jobs() if what == "small" else metrics_jobs()
    print(run(jobs, what), flush=True)
