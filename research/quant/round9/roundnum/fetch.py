"""Download the raw inputs (public, keyless, gently) into $R9_SCRATCH/<source>/, one new empty folder per source.
Nothing here reads a price; it only saves files and checks Binance's SHA-256 sums.

  python -I fetch.py binance|nasdaq|treasury
"""
import datetime as dt
import hashlib
import os
import subprocess
import sys
import time

import httpx

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

UA = "research-script/1.0"
BIN = "https://data.binance.vision/data/spot"
NASDAQ = ("https://api.nasdaq.com/api/quote/{t}/historical?assetclass=etf&fromdate=2000-01-01&limit=9999"
          "&todate=2026-12-01")
TREAS = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/"
         "{y}/all?type=daily_treasury_bill_rates&field_tdr_date_value={y}&page&_format=csv")
LAST_MONTH = "2026-11"
_last = [0.0]


def newdir(name, resume=False):
    d = os.path.join(common.scratch(), name)
    if os.path.isdir(d) and os.listdir(d) and not resume:
        raise SystemExit(f"{d} exists and is not empty; remove it first (or pass --resume for binance)")
    os.makedirs(d, exist_ok=True)
    return d


def get(c, url, gap=1.0):
    for i in range(5):
        wait = gap - (time.time() - _last[0])
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        try:
            r = c.get(url, timeout=120)
        except httpx.TransportError as e:
            print(f"transport error {e!r}; retry", flush=True)
            time.sleep(10 * (i + 1))
            continue
        if r.status_code in (429, 418) or r.status_code >= 500:
            print(f"status {r.status_code}; waiting", flush=True)
            time.sleep(60 * (i + 1))
            continue
        return r
    return None


def months(a, b):
    y, m = map(int, a.split("-"))
    y2, m2 = map(int, b.split("-"))
    while (y, m) <= (y2, m2):
        yield f"{y:04d}-{m:02d}"
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def save_checked(c, url, path):
    r = get(c, url)
    if r is None or r.status_code != 200:
        return False
    s = get(c, url + ".CHECKSUM")
    if s is None or s.status_code != 200:
        raise SystemExit(f"no checksum for {url}")
    want = s.text.split()[0].strip().lower()
    got = hashlib.sha256(r.content).hexdigest()
    if want != got:
        raise SystemExit(f"checksum mismatch: {url}")
    with open(path, "wb") as f:
        f.write(r.content)
    return True


def fetch_binance(resume):
    d = newdir("binance", resume)
    c = httpx.Client(headers={"User-Agent": UA}, follow_redirects=True)
    for a in common.CRYPTO:
        s = common.SYMBOL[a]
        os.makedirs(os.path.join(d, s), exist_ok=True)
        for ym in months(common.FIRST_MONTH[a], LAST_MONTH):
            p = os.path.join(d, s, f"{s}-5m-{ym}.zip")
            if os.path.exists(p) or os.path.exists(os.path.join(d, s, f"{ym}.daily")):
                continue
            if save_checked(c, f"{BIN}/monthly/klines/{s}/5m/{s}-5m-{ym}.zip", p):
                print(a, ym, "monthly", flush=True)
                continue
            # No monthly file yet: fall back to the month's daily files.
            y, m = map(int, ym.split("-"))
            day, n = dt.date(y, m, 1), 0
            while day.month == m and day <= dt.date(2026, 11, 30):
                q = os.path.join(d, s, f"{s}-5m-{day}.zip")
                if not os.path.exists(q):
                    if save_checked(c, f"{BIN}/daily/klines/{s}/5m/{s}-5m-{day}.zip", q):
                        n += 1
                    else:
                        print(a, day, "daily missing", flush=True)
                day += dt.timedelta(days=1)
            open(os.path.join(d, s, f"{ym}.daily"), "w").close()
            print(a, ym, f"daily files: {n}", flush=True)
    print("binance done", flush=True)


def curl(url, path, accept="application/json, text/csv, */*"):
    # curl, not Python's client: Nasdaq refuses Python's client (403) with the same User-Agent.
    for i in range(5):
        r = subprocess.run(["curl", "-sS", "-f", "-L", "-m", "300", "-A", UA, "-H", f"Accept: {accept}",
                            "-o", path, url])
        time.sleep(2.5)
        if r.returncode == 0 and os.path.getsize(path) > 0:
            return
        print(f"retry {i + 1} (curl exit {r.returncode}): {url}", file=sys.stderr)
        time.sleep(20 * (i + 1))
    raise SystemExit(f"failed: {url}")


def fetch_nasdaq():
    d = newdir("nasdaq")
    for t in common.ETFS:
        curl(NASDAQ.format(t=t), os.path.join(d, f"{t}_hist.json"))
    print(d, sorted(os.listdir(d)))


def fetch_treasury():
    d = newdir("treasury")
    for y in range(2016, 2027):
        curl(TREAS.format(y=y), os.path.join(d, f"bills_{y}.csv"), accept="text/csv, */*")
    print(d, sorted(os.listdir(d)))


if __name__ == "__main__":
    what = sys.argv[1]
    if what == "binance":
        fetch_binance("--resume" in sys.argv)
    elif what == "nasdaq":
        fetch_nasdaq()
    elif what == "treasury":
        fetch_treasury()
    else:
        raise SystemExit(__doc__)
