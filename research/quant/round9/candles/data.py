"""Load the raw downloads into bar arrays (no returns computed here): Binance 4-hour and daily candles, SPY/QQQ daily
OHLC (Nasdaq), dividends (Yahoo), T-bill rates (Treasury), and the slots of PLAN.md 1.1.
"""
import csv
import glob
import io
import json
import os
import sys
import zipfile
from datetime import datetime, timezone

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

DAY_MS = 86_400_000
GAP_CUT_MS = 3 * DAY_MS  # a gap of more than 3 days cuts a series (PLAN.md 1.1)


def _num(s):
    if s is None:
        return np.nan
    s = str(s).replace("$", "").replace(",", "").strip()
    try:
        return float(s)
    except ValueError:
        return np.nan


def binance_4h(base):
    """dict of arrays t (open time, ms UTC), o, h, l, c, v for <base>USDT 4-hour candles (sorted, de-duplicated)."""
    rows = []
    for p in sorted(glob.glob(C.raw("binance4h", f"{base}USDT-4h-*.zip"))):
        with zipfile.ZipFile(p) as z:
            for name in z.namelist():
                for r in csv.reader(io.TextIOWrapper(z.open(name), "utf-8")):
                    if not r or not r[0].strip().isdigit():
                        continue  # a header row
                    t = int(r[0])
                    if t > 10**14:  # microseconds (the archive switched in 2025)
                        t //= 1000
                    rows.append((t, float(r[1]), float(r[2]), float(r[3]), float(r[4]), float(r[5])))
    if not rows:
        return None
    a = np.array(sorted(set(rows)), dtype=float)
    _, keep = np.unique(a[:, 0], return_index=True)
    a = a[keep]
    return {"t": a[:, 0].astype(np.int64), "o": a[:, 1], "h": a[:, 2], "l": a[:, 3], "c": a[:, 4], "v": a[:, 5]}


def to_daily(b):
    """UTC-day candles from 4-hour ones; n = how many 4-hour candles made each day."""
    day = b["t"] // DAY_MS
    u, start, n = np.unique(day, return_index=True, return_counts=True)
    end = start + n - 1
    return {"t": u * DAY_MS, "o": b["o"][start], "h": np.maximum.reduceat(b["h"], start),
            "l": np.minimum.reduceat(b["l"], start), "c": b["c"][end], "v": np.add.reduceat(b["v"], start), "n": n}


def binance_1d_sample(base):
    out = {}
    for p in sorted(glob.glob(C.raw("binance1d", f"{base}USDT-1d-*.zip"))):
        with zipfile.ZipFile(p) as z:
            for name in z.namelist():
                for r in csv.reader(io.TextIOWrapper(z.open(name), "utf-8")):
                    if r and r[0].strip().isdigit():
                        t = int(r[0])
                        t = t // 1000 if t > 10**14 else t
                        out[t] = tuple(float(x) for x in r[1:5])
    return out


def ymd_to_ms(s):
    return int(datetime.strptime(s, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp() * 1000)


def ms_to_ymd(t):
    return datetime.fromtimestamp(int(t) / 1000, tz=timezone.utc).strftime("%Y-%m-%d")


def nasdaq(t):
    """SPY/QQQ daily: dict of t (ms at 00:00 UTC of the trading date), o, h, l, c."""
    d = json.load(open(C.raw("nasdaq", f"{t}.json")))["data"]["chart"]
    rows = {}
    for p in d:
        z = p.get("z") or {}
        try:
            dt = datetime.strptime(z.get("dateTime", ""), "%m/%d/%Y")
        except ValueError:
            continue
        rows[dt.strftime("%Y-%m-%d")] = (_num(z.get("open")), _num(z.get("high")), _num(z.get("low")),
                                         _num(z.get("close")))
    ds = sorted(rows)
    a = np.array([rows[x] for x in ds])
    return {"t": np.array([ymd_to_ms(x) for x in ds], np.int64), "o": a[:, 0], "h": a[:, 1], "l": a[:, 2],
            "c": a[:, 3], "date": ds}


def yahoo(t):
    """Yahoo daily closes (date -> close) and dividends (ex-date -> amount); None if Yahoo did not serve the file."""
    p = C.raw("yahoo", f"{t}.json")
    if not os.path.exists(p):
        return None
    r = json.load(open(p))["chart"]["result"][0]
    ts = r.get("timestamp") or []
    q = r["indicators"]["quote"][0]
    dates = [datetime.fromtimestamp(x, tz=timezone.utc).strftime("%Y-%m-%d") for x in ts]
    close = dict(zip(dates, q["close"]))
    opens = dict(zip(dates, q["open"]))
    div = {}
    for v in (r.get("events") or {}).get("dividends", {}).values():
        div[datetime.fromtimestamp(v["date"], tz=timezone.utc).strftime("%Y-%m-%d")] = float(v["amount"])
    return {"close": close, "open": opens, "div": div}


def tbill():
    """date -> annual rate in % (13-week coupon equivalent from 2002; the 3-month yield before)."""
    out = {}
    for p in sorted(glob.glob(C.raw("treasury", "*.csv"))):
        bill = "bill_rates" in p
        with open(p) as f:
            for r in csv.DictReader(f):
                col = "13 WEEKS COUPON EQUIVALENT" if bill else "3 Mo"
                v = _num(r.get(col))
                if np.isfinite(v):
                    out[datetime.strptime(r["Date"], "%m/%d/%Y").strftime("%Y-%m-%d")] = v
    return out


def universe():
    return json.load(open(os.path.join(C.HERE, "universe.json")))
