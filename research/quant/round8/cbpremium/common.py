"""Shared constants, the gentle HTTP getter, loaders and the premium arithmetic (PLAN.md sections 1-4).

Raw files live in the scratch folder ROOT (one sub-folder per source, see fetch.py), never in the repository.
"""
import datetime as dt
import glob
import io
import json
import os
import time
import urllib.error
import urllib.request
import zipfile

import numpy as np
import pandas as pd

ROOT = os.environ.get(
    "R8CBP_ROOT", "/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r8cbpremium")
HERE = os.path.dirname(os.path.abspath(__file__))
UA = "research-script"
GAP = 1.05  # seconds between requests to one host (about one a second)
COINS = ["BTC", "ETH", "SOL"]

WARM_START = pd.Timestamp("2019-09-01", tz="UTC")
FIT_START = pd.Timestamp("2020-01-03", tz="UTC")  # a Friday
SPLIT = pd.Timestamp("2023-12-01", tz="UTC")  # a Friday: fit decisions before it, scored from it
SCORE_END = pd.Timestamp("2026-11-27", tz="UTC")  # a Friday: 156 whole weeks after SPLIT
DATA_END = pd.Timestamp("2026-11-30", tz="UTC")  # exclusive: complete UTC days to Nov 29
ERAS = {"E1": ("2020-01-01", "2022-01-01"), "E2": ("2022-01-01", "2023-12-01"), "E3": ("2023-12-01", "2026-11-27")}

SPOT_COST = 0.001
PERP_COST = 0.0005

EVENTS = {
    "COVID crash": "2020-03-12", "May 2021 crash": "2021-05-19", "Terra/UST, USDT wobble": "2022-05-12",
    "FTX": "2022-11-09", "USDC wobble": "2023-03-11", "US spot-ETF launch": "2024-01-11",
    "Yen-carry crash": "2024-08-05", "US election": "2024-11-06", "Oct 10, 2025 crash": "2025-10-11",
}
# Windows of three UTC days (PLAN section 3): the day before, the day, the day after, as listed in the plan.
EVENT_DAYS = {
    "COVID crash": ("2020-03-11", "2020-03-13"), "May 2021 crash": ("2021-05-18", "2021-05-20"),
    "Terra/UST, USDT wobble": ("2022-05-11", "2022-05-13"), "FTX": ("2022-11-08", "2022-11-10"),
    "USDC wobble": ("2023-03-10", "2023-03-12"), "US spot-ETF launch": ("2024-01-10", "2024-01-12"),
    "Yen-carry crash": ("2024-08-04", "2024-08-06"), "US election": ("2024-11-05", "2024-11-07"),
    "Oct 10, 2025 crash": ("2025-10-10", "2025-10-12"),
}

_last = {}


def get(url, tries=6, ok404=True):
    """GET with about one request a second per host; None on 404 (when ok404); backs off on 429 and 5xx."""
    host = url.split("/")[2]
    for i in range(tries):
        d = time.time() - _last.get(host, 0.0)
        if d < GAP:
            time.sleep(GAP - d)
        _last[host] = time.time()
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json, */*"})
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404 and ok404:
                return None
            if e.code in (418, 429):
                time.sleep(60 * (i + 1))
                continue
            if e.code >= 500:
                time.sleep(10 * (i + 1))
                continue
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError):
            time.sleep(10 * (i + 1))
    raise RuntimeError(f"failed after {tries} tries: {url}")


def src(name):
    d = os.path.join(ROOT, name)
    os.makedirs(d, exist_ok=True)
    return d


def sample_days():
    """One random UTC day per month, Jan 2020 - Nov 2026 (Nov 2026: days 1-29), seed fixed in the plan."""
    rng = np.random.default_rng(20261201)
    out = []
    for y in range(2020, 2027):
        for m in range(1, 13):
            if (y, m) > (2026, 11):
                break
            first = dt.date(y, m, 1)
            nxt = dt.date(y + (m == 12), m % 12 + 1, 1)
            n = (nxt - first).days if (y, m) != (2026, 11) else 29
            out.append(first + dt.timedelta(days=int(rng.integers(0, n))))
    return out


def event_days():
    out = {}
    for name, (a, b) in EVENT_DAYS.items():
        for d in pd.date_range(a, b, freq="D"):
            out[d.date()] = name
    return out


# ---------- loaders ----------
def coinbase(prod, gran=3600, folder="coinbase_hourly"):
    """Coinbase candles [time, low, high, open, close, volume] -> DataFrame indexed by the bucket start (UTC)."""
    rows = []
    path = os.path.join(ROOT, folder, f"{prod}-{gran}.jsonl")
    with open(path) as f:
        for line in f:
            if line.strip():
                rows += json.loads(line)["rows"]
    if not rows:
        return pd.DataFrame(columns=["low", "high", "open", "close", "volume"], dtype=float)
    a = np.array(rows, dtype=float)
    df = pd.DataFrame(a[:, 1:], columns=["low", "high", "open", "close", "volume"],
                      index=pd.to_datetime(a[:, 0].astype(np.int64), unit="s", utc=True))
    df = df[~df.index.duplicated()].sort_index()
    return df[df.index < DATA_END]


def _read_zip(path):
    with zipfile.ZipFile(path) as z:
        out = []
        for name in z.namelist():
            df = pd.read_csv(io.BytesIO(z.read(name)), header=None)
            if not str(df.iloc[0, 0]).lstrip("-").isdigit():  # a header row
                df = df.iloc[1:]
            out.append(df)
        return pd.concat(out)


def _times(x):
    t = pd.to_numeric(x).to_numpy(dtype=float)
    t = np.where(t > 1e14, t / 1000, t)  # from 2025 the spot files are stamped in microseconds
    return pd.to_datetime(t, unit="ms", utc=True)


def binance_klines(folder, sym, interval="1h"):
    """Binance klines -> DataFrame(open, high, low, close, volume) indexed by the open time (UTC)."""
    frames = []
    for path in sorted(glob.glob(os.path.join(ROOT, folder, f"{sym}-{interval}-*.zip"))):
        df = _read_zip(path)
        frames.append(df.iloc[:, :6])
    df = pd.concat(frames)
    idx = _times(df.iloc[:, 0])
    out = pd.DataFrame(df.iloc[:, 1:6].astype(float).to_numpy(), columns=["open", "high", "low", "close", "volume"],
                       index=idx)
    out = out[~out.index.duplicated()].sort_index()
    return out[out.index < DATA_END]


def binance_funding(sym):
    """Real funding settlements -> Series(rate) indexed by the settlement time (rounded to the minute)."""
    frames = []
    for path in sorted(glob.glob(os.path.join(ROOT, "binance_funding", f"{sym}-fundingRate-*.zip"))):
        frames.append(_read_zip(path).iloc[:, [0, 2]])
    df = pd.concat(frames)
    t = _times(df.iloc[:, 0]).round("min")
    s = pd.Series(df.iloc[:, 1].astype(float).to_numpy(), index=t)
    return s[~s.index.duplicated()].sort_index()


def premium_index_1m(sym):
    frames = []
    for path in sorted(glob.glob(os.path.join(ROOT, "binance_premidx", f"{sym}-1m-*.zip"))):
        frames.append(_read_zip(path).iloc[:, [0, 4]])
    df = pd.concat(frames)
    s = pd.Series(df.iloc[:, 1].astype(float).to_numpy(), index=_times(df.iloc[:, 0]))
    return s[~s.index.duplicated()].sort_index()


def rebuild_funding(prem, start, end, hours=8):
    """Binance's formula: F = (P + clamp(0.01% - P, -0.05%, +0.05%)) x N/8, P = time-weighted (1..n) mean premium."""
    out = {}
    t = start
    while t <= end:
        w = prem[(prem.index >= t - pd.Timedelta(hours=hours)) & (prem.index < t)]
        if len(w) >= 0.9 * hours * 60:
            wt = np.arange(1, len(w) + 1)
            p = float((w.to_numpy() * wt).sum() / wt.sum())
            out[t] = (p + float(np.clip(0.0001 - p, -0.0005, 0.0005))) * hours / 8
        t += pd.Timedelta(hours=hours)
    return pd.Series(out, dtype=float)


# ---------- the premium ----------
def usd_per_usdt(cb_usdt, bn_usdc, hours):
    """U(h): Coinbase USDT-USD close; else 1 / Binance USDCUSDT close; else the last U within 6 hours.
    Returns (U, source) on `hours`; source 'cb', 'usdc', 'ffill' or NaN."""
    a = cb_usdt.reindex(hours)
    b = (1.0 / bn_usdc).reindex(hours)
    u = a.combine_first(b)
    srcs = pd.Series(np.where(a.notna(), "cb", np.where(b.notna(), "usdc", None)), index=hours, dtype=object)
    filled = u.ffill(limit=6)
    srcs[(u.isna()) & filled.notna()] = "ffill"
    return filled, srcs


def premium(cb_close, bn_close, u):
    """p(h) = C / (B x U) - 1 on hours where all three exist."""
    df = pd.concat([cb_close, bn_close, u], axis=1, keys=["c", "b", "u"]).dropna()
    return df["c"] / (df["b"] * df["u"]) - 1


def daily_mean(p, min_hours=12):
    g = p.groupby(p.index.floor("D"))
    m, n = g.mean(), g.count()
    return m[n >= min_hours]


def hourly_prices(open_s, start, end):
    """Opens on every hour of [start, end], a missing kline taking the last earlier open."""
    hours = pd.date_range(start, end, freq="h", tz="UTC")
    return open_s.reindex(open_s.index.union(hours)).ffill().reindex(hours)


def load_all(cut=None):
    """Every input series the rules need, each cut at `cut` (exclusive) before anything is computed."""
    def c(s):
        return s if cut is None else s[s.index < cut]

    d = {}
    d["cb_usdt"] = c(coinbase("USDT-USD")["close"])
    d["bn_usdc"] = c(binance_klines("binance_spot", "USDCUSDT")["close"])
    for coin in COINS:
        d[f"cb_{coin}"] = c(coinbase(f"{coin}-USD")["close"])
        spot = c(binance_klines("binance_spot", f"{coin}USDT"))
        d[f"bn_{coin}"] = spot["close"]
        d[f"bn_{coin}_open"] = spot["open"]
        perp = c(binance_klines("binance_perp", f"{coin}USDT"))
        d[f"pp_{coin}_open"] = perp["open"]
        d[f"pp_{coin}_close"] = perp["close"]
        f = funding(coin)
        d[f"fund_{coin}"] = f if cut is None else f[f.index <= cut]  # a settlement at the cut is known then
    return d


def funding(coin):
    """Real settlements, then (if the check in checks.json passed) the rebuilt ones after the last real one."""
    sym = f"{coin}USDT"
    real = binance_funding(sym)
    with open(os.path.join(HERE, "checks.json")) as f:
        decision = json.load(f)["november_funding"]["decision"]
    if decision != "rebuilt":
        return real
    hours = int(round((real.index[-1] - real.index[-2]).total_seconds() / 3600))
    rb = rebuild_funding(premium_index_1m(sym), real.index[-1] + pd.Timedelta(hours=hours),
                         DATA_END, hours)
    return pd.concat([real, rb[rb.index > real.index[-1]]]).sort_index()
