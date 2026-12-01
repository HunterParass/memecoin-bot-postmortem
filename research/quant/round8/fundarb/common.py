"""Shared helpers: gentle HTTP (about one request a second, generic User-Agent), paths, file readers, constants."""
import io
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

UA = "research-script"
GAP = 1.05  # seconds between requests (about one a second)
SCRATCH = Path(os.environ.get(
    "R8FUNDARB_SCRATCH",
    "/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r8fundarb"))
HERE = Path(__file__).resolve().parent
HL_INFO = "https://api.hyperliquid.xyz/info"
S3 = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
VISION = "https://data.binance.vision"
SPOT_API = "https://data-api.binance.vision/api/v3/klines"
DERIBIT = "https://www.deribit.com/api/v2/public"
TREASURY = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/"
            "{y}/all?type=daily_treasury_bill_rates&field_tdr_date_value={y}&page&_format=csv")

_last = [0.0]


def _pace(gap):
    d = time.time() - _last[0]
    if d < gap:
        time.sleep(gap - d)
    _last[0] = time.time()


def get(url, tries=5, ok404=False, gap=GAP):
    """GET with a fixed pause between requests; returns bytes, or None on 404 when ok404."""
    for i in range(tries):
        _pace(gap)
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404 and ok404:
                return None
            if e.code in (418, 429):  # rate limited: back off hard (never change the User-Agent)
                time.sleep(60 * (i + 1))
                continue
            if e.code >= 500:
                time.sleep(10 * (i + 1))
                continue
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            time.sleep(10 * (i + 1))
    raise RuntimeError(f"failed after {tries} tries: {url}")


def hl_post(body, tries=5, gap=2.5):
    """POST to Hyperliquid's public info endpoint (keyless). Funding/candle calls weigh more, so pace at ~2.5 s."""
    data = json.dumps(body).encode()
    for i in range(tries):
        _pace(gap)
        req = urllib.request.Request(HL_INFO, data=data, headers={"User-Agent": UA,
                                                                   "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(60 * (i + 1))
                continue
            if e.code >= 500:
                time.sleep(10 * (i + 1))
                continue
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            time.sleep(10 * (i + 1))
    raise RuntimeError(f"failed after {tries} tries: {body}")


def s3_list(prefix, delimiter=True):
    """List keys (or sub-prefixes) under a data.binance.vision prefix; follows pagination."""
    out, marker = [], ""
    while True:
        q = {"prefix": prefix}
        if delimiter:
            q["delimiter"] = "/"
        if marker:
            q["marker"] = marker
        body = get(S3 + "?" + urllib.parse.urlencode(q)).decode()
        keys = re.findall(r"<Key>([^<]+)</Key>", body)
        prefs = re.findall(r"<Prefix>([^<]+)</Prefix>", body)[1:]  # the first is the query's own prefix
        out += keys + prefs
        if "<IsTruncated>true</IsTruncated>" not in body:
            return out
        nm = re.findall(r"<NextMarker>([^<]+)</NextMarker>", body)
        marker = nm[0] if nm else (keys or prefs)[-1]


def raw_dir(name):
    """A per-source folder in the scratch area (never the scratch root)."""
    p = SCRATCH / name
    p.mkdir(parents=True, exist_ok=True)
    return p


def panel_dir():
    return raw_dir("panel")


KCOLS = ["open_time", "open", "high", "low", "close", "volume", "close_time", "qv", "count", "tbv", "tbqv", "ignore"]


def read_zip_csv(path, names=None):
    with zipfile.ZipFile(path) as z:
        raw = z.read(z.namelist()[0])
    first = raw.split(b"\n", 1)[0]
    has_header = not first[:1].isdigit()
    return pd.read_csv(io.BytesIO(raw), header=0 if has_header else None, names=None if has_header else names)


def to_time(ms):
    ms = pd.to_numeric(ms)
    unit = np.where(ms > 1e14, 1e3, 1.0)  # some Binance files from 2025 use microseconds
    return pd.to_datetime((ms / unit).astype("int64"), unit="ms")


def settle_day(t):
    """The UTC day a settlement belongs to: (00:00 t, 00:00 t+1] -> day t."""
    return (pd.to_datetime(pd.Series(t)) - pd.Timedelta(minutes=1)).dt.normalize().values


def months(first, last):
    y, m = map(int, first.split("-"))
    ly, lm = map(int, last.split("-"))
    while (y, m) <= (ly, lm):
        yield f"{y:04d}-{m:02d}"
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
