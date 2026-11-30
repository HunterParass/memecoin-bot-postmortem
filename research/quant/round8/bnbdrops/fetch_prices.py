"""Download the klines the study needs from data.binance.vision (public, keyless) and keep a compact copy.

  daily     BNBUSDT, BTCUSDT, SOLUSDT 1-day klines, Jan 2020 - Nov 29, 2026.
  tokens    for every included drop in drops.csv: the token's 1-day klines over its months, its first spot trade
            T1 (the first 1-minute bar with volume, at or after the announced listing time minus 2 h), and the
            1-minute klines of T1's day and the next day (for the first hour, the day-1 close and random sale times).

Prints only status (files, counts, T1), never prices.
Usage: python -I fetch_prices.py --raw <scratch>/binance_vision --out <scratch>/compact --what daily|tokens
"""
import argparse
import csv
import datetime as dt
import io
import os
import sys
import time
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder; ours is trusted
from get import get  # noqa: E402

BASE = "https://data.binance.vision/data/spot"
QUOTES = ("USDT", "FDUSD", "USDC", "BUSD", "TUSD", "BNB")
LAST_DAY = dt.date(2026, 11, 29)
HERE = os.path.dirname(os.path.abspath(__file__))


def months(d0, d1):
    y, m = d0.year, d0.month
    while (y, m) <= (d1.year, d1.month):
        yield y, m
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def fetch_zip(raw, url):
    """Download one zip (cached in raw); returns its CSV rows, or None when the file does not exist."""
    fn = os.path.join(raw, url.split("/data/spot/")[1].replace("/", "_"))
    miss = fn + ".missing"
    if os.path.exists(miss):
        return None
    if not os.path.exists(fn):
        try:
            get(url, fn)
        except Exception as e:  # 404 = no such market/day
            if getattr(e, "code", None) == 404:
                open(miss, "w").close()
                return None
            raise
        time.sleep(0.9)
    with zipfile.ZipFile(fn) as z:
        name = z.namelist()[0]
        rows = list(csv.reader(io.TextIOWrapper(z.open(name), encoding="utf-8")))
    return [r for r in rows if r and r[0][:1].isdigit()]


def norm(rows):
    """open_time in seconds (newer files use microseconds), o, h, l, c, base volume, quote volume."""
    out = []
    for r in rows:
        t = int(r[0])
        t = t // 1_000_000 if t > 10**14 else t // 1000
        out.append((t, float(r[1]), float(r[2]), float(r[3]), float(r[4]), float(r[5]), float(r[7])))
    return out


def daily_klines(raw, sym, d0, d1):
    """1-day klines from monthly files (daily files for the current month); None if the market never existed."""
    rows, found = [], False
    for y, m in months(d0, d1):
        if (y, m) < (LAST_DAY.year, LAST_DAY.month):
            got = fetch_zip(raw, f"{BASE}/monthly/klines/{sym}/1d/{sym}-1d-{y}-{m:02d}.zip")
            if got is not None:
                found = True
                rows += got
        else:
            for d in range(1, LAST_DAY.day + 1):
                got = fetch_zip(raw, f"{BASE}/daily/klines/{sym}/1d/{sym}-1d-{y}-{m:02d}-{d:02d}.zip")
                if got is not None:
                    found = True
                    rows += got
    return norm(rows) if found else None


def minute_klines(raw, sym, day):
    got = fetch_zip(raw, f"{BASE}/daily/klines/{sym}/1m/{sym}-1m-{day.isoformat()}.zip")
    return norm(got) if got is not None else None


def write(fn, rows):
    with open(fn, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["t", "o", "h", "l", "c", "v", "qv"])
        w.writerows(rows)


def do_daily(raw, out):
    for sym in ("BNBUSDT", "BTCUSDT", "SOLUSDT"):
        rows = daily_klines(raw, sym, dt.date(2020, 1, 1), LAST_DAY)
        write(os.path.join(out, f"daily_{sym}.csv"), rows)
        print(sym, len(rows), "days", flush=True)


def parse_t(s):
    return dt.datetime.strptime(s, "%Y-%m-%d %H:%M").replace(tzinfo=dt.timezone.utc) if s else None


def do_tokens(raw, out):
    drops = list(csv.DictReader(open(os.path.join(HERE, "drops.csv"), encoding="utf-8")))
    log = []
    for r in drops:
        if r["included"] != "True":
            continue
        tok = r["token"]
        a0 = parse_t(r["accrual_start_utc"])
        a1 = parse_t(r["accrual_end_utc"])
        ann = parse_t(r["announce_utc"])
        lst = parse_t(r["list_utc"])
        start = min(x for x in (a0, ann, lst) if x).date() - dt.timedelta(days=40)
        pad = 40 if lst else 150  # no announced listing time: look further ahead for the first trade
        end = min(max(x for x in (a1, ann, lst) if x).date() + dt.timedelta(days=pad), LAST_DAY)
        key = f"{tok}_{r['round']}_{r['announce_utc'][:10]}"
        sym = d1 = None
        for q in QUOTES:
            d1 = daily_klines(raw, tok + q, start, end)
            if d1:
                sym = tok + q
                break
        if not sym:
            log.append({"key": key, "symbol": "", "t1": "", "note": "no Binance spot market in the window"})
            print(key, "no spot market", flush=True)
            continue
        write(os.path.join(out, f"tok_{key}_1d.csv"), d1)
        # T1: the first 1-minute bar with volume, at or after the announced listing time minus 2 h
        lo = (lst - dt.timedelta(hours=2)) if lst else None
        days = sorted({dt.datetime.fromtimestamp(x[0], dt.timezone.utc).date() for x in d1 if x[5] > 0})
        if lo:
            days = [d for d in days if d >= lo.date()]
        t1 = None
        for day in days[:3]:
            m = minute_klines(raw, sym, day) or []
            hit = [x for x in m if x[5] > 0 and (lo is None or x[0] >= lo.timestamp())]
            if hit:
                t1 = hit[0][0]
                break
        if t1 is None:
            log.append({"key": key, "symbol": sym, "t1": "", "note": "no 1-minute bar found"})
            print(key, sym, "no 1m bar", flush=True)
            continue
        d_t1 = dt.datetime.fromtimestamp(t1, dt.timezone.utc).date()
        mins = []
        for day in (d_t1, d_t1 + dt.timedelta(days=1)):
            if day <= LAST_DAY:
                mins += minute_klines(raw, sym, day) or []
        write(os.path.join(out, f"tok_{key}_1m.csv"), mins)
        if sym.endswith("BNB"):  # the BNB market needs BNBUSDT at the same minutes
            bm = []
            for day in (d_t1, d_t1 + dt.timedelta(days=1)):
                bm += minute_klines(raw, "BNBUSDT", day) or []
            write(os.path.join(out, f"tok_{key}_bnb1m.csv"), bm)
        t1s = dt.datetime.fromtimestamp(t1, dt.timezone.utc).strftime("%Y-%m-%d %H:%M")
        gap = (t1 - lst.timestamp()) / 60 if lst else None
        log.append({"key": key, "symbol": sym, "t1": t1s, "note": "" if gap is None else f"T1 - announced = "
                    f"{gap:+.0f} min"})
        print(key, sym, "T1", t1s, log[-1]["note"], flush=True)
    with open(os.path.join(HERE, "fetch_log.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["key", "symbol", "t1", "note"])
        w.writeheader()
        w.writerows(log)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--what", required=True, choices=["daily", "tokens"])
    a = ap.parse_args()
    os.makedirs(a.raw, exist_ok=True)
    os.makedirs(a.out, exist_ok=True)
    (do_daily if a.what == "daily" else do_tokens)(a.raw, a.out)
