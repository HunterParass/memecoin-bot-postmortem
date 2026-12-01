"""Shared helpers: a gentle HTTP getter (about one request a second, generic User-Agent), paths, file readers,
the 30-minute grid and the study's fixed constants (see PLAN.md)."""
import io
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
    "R8SESSIONS_SCRATCH",
    "/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r8sessions"))
HERE = Path(__file__).resolve().parent
S3 = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
VISION = "https://data.binance.vision"

COINS = ["BTC", "ETH", "SOL"]
T0 = pd.Timestamp("2017-08-01")          # the 30-minute grid starts here (UTC, naive)
T_END = pd.Timestamp("2026-11-30")       # exclusive: the last full UTC day is Nov 29, 2026
FIT_START = pd.Timestamp("2018-01-01")
FIT_END = pd.Timestamp("2022-12-01")     # fit: before this; scored: from it to T_END (read once)
N_BAR = int((T_END - T0) / pd.Timedelta(minutes=30))

# Costs a side (fee + slippage), fixed in PLAN.md section 5
COST = {
    "gross": {"spot": 0.0, "perp": 0.0},
    "low": {"spot": 0.00085, "perp": 0.0003},
    "base": {"spot": 0.0012, "perp": 0.0007},
    "stress": {"spot": 0.0015, "perp": 0.0010},
}

_last = [0.0]


def get(url, tries=5, ok404=False):
    """GET with a fixed pause between requests; returns bytes, or None on 404 when ok404."""
    for i in range(tries):
        d = time.time() - _last[0]
        if d < GAP:
            time.sleep(GAP - d)
        _last[0] = time.time()
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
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


def s3_list(prefix, delimiter=True, sizes=False):
    """List keys under a data.binance.vision prefix (follows pagination); with sizes, (key, bytes) pairs."""
    out, marker = [], ""
    while True:
        q = {"prefix": prefix}
        if delimiter:
            q["delimiter"] = "/"
        if marker:
            q["marker"] = marker
        body = get(S3 + "?" + urllib.parse.urlencode(q)).decode()
        keys = re.findall(r"<Key>([^<]+)</Key>", body)
        sz = [int(s) for s in re.findall(r"<Size>(\d+)</Size>", body)]
        prefs = re.findall(r"<Prefix>([^<]+)</Prefix>", body)[1:]  # the first is the query's own prefix
        out += list(zip(keys, sz)) if sizes else keys + prefs
        if "<IsTruncated>true</IsTruncated>" not in body:
            return out
        nm = re.findall(r"<NextMarker>([^<]+)</NextMarker>", body)
        marker = nm[0] if nm else (keys or prefs)[-1]


def raw_dir(name):
    """A per-source folder in the scratch area (never the scratch root)."""
    p = SCRATCH / name
    p.mkdir(parents=True, exist_ok=True)
    return p


KCOLS = ["open_time", "open", "high", "low", "close", "volume", "close_time", "qv", "count", "tbv", "tbqv", "ignore"]


def read_zip_csv(path, names=None):
    with zipfile.ZipFile(path) as z:
        raw = z.read(z.namelist()[0])
    first = raw.split(b"\n", 1)[0]
    has_header = not first[:1].isdigit()
    return pd.read_csv(io.BytesIO(raw), header=0 if has_header else None, names=None if has_header else names)


def to_ms(x):
    """Binance times in ms; some files from 2025 use microseconds."""
    x = pd.to_numeric(x).to_numpy(dtype="int64")
    return np.where(x > 10**14, x // 1000, x)


def bar_index(ms):
    """Index on the 30-minute grid that starts at T0."""
    return (ms - int(T0.value // 10**6)) // 1_800_000


def bar_times():
    return T0 + pd.to_timedelta(np.arange(N_BAR) * 30, unit="min")
