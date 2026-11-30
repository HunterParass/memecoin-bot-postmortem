"""Download Binance spot klines from data.binance.vision (public, keyless) and convert each file to a small array.

Usage: python -I fetch.py <raw_dir> <array_dir>
  raw_dir   : a new empty folder for the downloaded zips (each zip is deleted once converted)
  array_dir : where the per-file .npz arrays go (ts in minutes since epoch, o, h, l, c)

Gentle: about one request a second, a generic User-Agent, sha256 checked against Binance's .CHECKSUM file.
"""
import datetime as dt
import hashlib
import io
import os
import sys
import time
import urllib.error
import urllib.request
import zipfile

import numpy as np

BASE = "https://data.binance.vision/data/spot"
UA = {"User-Agent": "research-script"}
_last = [0.0]


def get(url):
    wait = 1.0 - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    for attempt in range(4):
        try:
            _last[0] = time.time()
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            time.sleep(5 * (attempt + 1))
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            time.sleep(5 * (attempt + 1))
    raise RuntimeError("failed: " + url)


def months(a, b):
    y, m = a
    while (y, m) <= b:
        yield y, m
        m += 1
        if m == 13:
            y, m = y + 1, 1


def parse(raw):
    """Binance kline CSV (no header, or a header line) -> int64 minutes and float64 OHLC."""
    zf = zipfile.ZipFile(io.BytesIO(raw))
    text = zf.read(zf.namelist()[0]).decode()
    lines = [ln for ln in text.splitlines() if ln and ln[0].isdigit()]
    arr = np.loadtxt(io.StringIO("\n".join(lines)), delimiter=",", usecols=(0, 1, 2, 3, 4), dtype=np.float64, ndmin=2)
    t = arr[:, 0].astype(np.int64)
    t = np.where(t > 10**14, t // 1000, t)  # microseconds (2025 on) -> milliseconds
    return t // 60000, arr[:, 1], arr[:, 2], arr[:, 3], arr[:, 4]


def fetch_one(kind, sym, interval, tag, raw_dir, arr_dir):
    name = f"{sym}-{interval}-{tag}"
    out = os.path.join(arr_dir, name + ".npz")
    if os.path.exists(out):
        return "have"
    url = f"{BASE}/{kind}/klines/{sym}/{interval}/{name}.zip"
    ck = get(url + ".CHECKSUM")
    if ck is None:
        return "missing"
    raw = get(url)
    if raw is None:
        return "missing"
    want = ck.decode().split()[0].strip().lower()
    if hashlib.sha256(raw).hexdigest() != want:
        raise RuntimeError("checksum mismatch: " + name)
    zpath = os.path.join(raw_dir, name + ".zip")
    with open(zpath, "wb") as f:
        f.write(raw)
    ts, o, h, lo, c = parse(raw)
    np.savez(out, ts=ts, o=o, h=h, l=lo, c=c)
    os.remove(zpath)
    return f"ok {len(ts)}"


def main():
    raw_dir, arr_dir = sys.argv[1], sys.argv[2]
    os.makedirs(raw_dir, exist_ok=True)
    os.makedirs(arr_dir, exist_ok=True)
    jobs = []
    for sym in ("BTCUSDT", "ETHUSDT"):
        for y, m in months((2017, 8), (2019, 11)):
            jobs.append(("monthly", sym, "1d", f"{y}-{m:02d}"))
    for sym, first in (("BTCUSDT", (2019, 12)), ("ETHUSDT", (2019, 12)), ("SOLUSDT", (2020, 8))):
        for y, m in months(first, (2026, 10)):
            jobs.append(("monthly", sym, "1m", f"{y}-{m:02d}"))
        d = dt.date(2026, 11, 1)
        while d < dt.date.today():
            jobs.append(("daily", sym, "1m", d.isoformat()))
            d += dt.timedelta(days=1)
    for i, (kind, sym, interval, tag) in enumerate(jobs):
        status = fetch_one(kind, sym, interval, tag, raw_dir, arr_dir)
        print(f"{i + 1}/{len(jobs)} {sym} {interval} {tag} {status}", flush=True)


if __name__ == "__main__":
    main()
