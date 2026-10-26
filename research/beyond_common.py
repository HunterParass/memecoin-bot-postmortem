"""Shared helpers for the outside-memecoin candidate studies (Oct 26; research/BEYOND_MEMECOINS_OCT26.md).

- Binance's public archive (data.binance.vision: monthly zips of spot candles and futures funding; no key), cached
  under data/beyond/binance/ (gitignored).
- The statistics every candidate reports the same way: the mean a trade with a 95% interval from resampling whole
  calendar weeks (trades in the same week share the same market, so they aren't independent), and how much of the
  total came from the best few weeks.
"""

from __future__ import annotations

import csv
import io
import time
import urllib.request
import zipfile
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

DATA = Path("data/beyond/binance")
SPOT = "https://data.binance.vision/data/spot/monthly/klines/{s}/{iv}/{s}-{iv}-{y}-{m:02d}.zip"
FUND = "https://data.binance.vision/data/futures/um/monthly/fundingRate/{s}/{s}-fundingRate-{y}-{m:02d}.zip"
WEEK = 7 * 86400


def ts(y: int, m: int = 1, d: int = 1) -> float:
    return datetime(y, m, d, tzinfo=timezone.utc).timestamp()


def months(first: tuple[int, int], last: tuple[int, int]):
    y, m = first
    while (y, m) <= last:
        yield y, m
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def _fetch(url: str, dest: Path) -> None:
    if dest.exists():
        return
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                z = zipfile.ZipFile(io.BytesIO(r.read()))
            dest.write_bytes(z.read(z.namelist()[0]))
            return
        except Exception as exc:          # a month before listing is a 404: an empty file marks it
            if "404" in str(exc):
                dest.write_text("")
                return
            time.sleep(2 + 3 * attempt)
    print(f"failed: {url}", flush=True)


def download_spot(symbol: str, interval: str, first=(2020, 1), last=(2026, 9)) -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    for y, m in months(first, last):
        _fetch(SPOT.format(s=symbol, iv=interval, y=y, m=m), DATA / f"{symbol}-{interval}-{y}-{m:02d}.csv")


def download_funding(symbol: str, first=(2020, 1), last=(2026, 9)) -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    for y, m in months(first, last):
        _fetch(FUND.format(s=symbol, y=y, m=m), DATA / f"{symbol}-funding-{y}-{m:02d}.csv")


def _sec(t: int) -> float:
    """Binance's archive switched from milliseconds to microseconds in Jan 2025."""
    return t / 1e6 if t > 1e14 else t / 1e3


def load_spot(symbol: str, interval: str) -> np.ndarray:
    """Rows (open time s, open, high, low, close, quote volume) in time order, duplicates dropped."""
    rows = {}
    for f in sorted(DATA.glob(f"{symbol}-{interval}-*.csv")):
        for r in csv.reader(f.read_text().splitlines()):
            if not r or not r[0].isdigit():
                continue
            t = _sec(int(r[0]))
            rows[t] = (t, float(r[1]), float(r[2]), float(r[3]), float(r[4]), float(r[7]))
    return np.array([rows[t] for t in sorted(rows)])


def load_funding(symbol: str) -> np.ndarray:
    """Rows (funding time s, rate a funding interval) in time order."""
    rows = {}
    for f in sorted(DATA.glob(f"{symbol}-funding-*.csv")):
        for r in csv.reader(f.read_text().splitlines()):
            if not r or not r[0].isdigit():
                continue
            t = _sec(int(r[0]))
            t = round(t / 60) * 60            # stamps are a few ms past the hour
            rows[t] = (t, float(r[2]))
    return np.array([rows[t] for t in sorted(rows)])


def week_ci(times, values, boot: int = 4000, seed: int = 1, block_days: int = 7) -> tuple[float, float, float]:
    """(mean a trade, 2.5th, 97.5th percentile) resampling whole calendar blocks (weeks by default)."""
    times, values = np.asarray(times, float), np.asarray(values, float)
    if len(values) == 0:
        return float("nan"), float("nan"), float("nan")
    keys = (times // (block_days * 86400)).astype(np.int64)
    uk, inv = np.unique(keys, return_inverse=True)
    sums = np.bincount(inv, weights=values)
    cnts = np.bincount(inv).astype(float)
    rng = np.random.default_rng(seed)
    pick = rng.integers(0, len(uk), size=(boot, len(uk)))
    ms = sums[pick].sum(1) / cnts[pick].sum(1)
    return float(values.mean()), float(np.percentile(ms, 2.5)), float(np.percentile(ms, 97.5))


def concentration(times, values, k: int = 5) -> dict:
    """The total, the share of it from the best k weeks, and the mean a trade without them."""
    by = defaultdict(list)
    for t, v in zip(times, values):
        by[int(t // WEEK)].append(v)
    weeks = sorted(by.values(), key=lambda vs: -sum(vs))
    tot = float(sum(values))
    top = sum(sum(vs) for vs in weeks[:k])
    rest = [v for vs in weeks[k:] for v in vs]
    return {"total": tot, "weeks": len(by), "share_top": (top / tot) if tot > 0 else float("nan"),
            "mean_without_top": (sum(rest) / len(rest)) if rest else float("nan")}


def pct(x: float) -> str:
    return f"{x * 100:+.2f}%"


def ci_str(m: tuple[float, float, float], scale: float = 100, unit: str = "%") -> str:
    return f"{m[0] * scale:+.2f}{unit} [{m[1] * scale:+.2f}, {m[2] * scale:+.2f}]"
