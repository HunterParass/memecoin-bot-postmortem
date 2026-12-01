"""Shared paths, fixed choices, a gentle HTTP client and the name filter for the cross-venue short study (PLAN.md).

Nothing here is tuned on returns: every number was fixed in PLAN.md before any price was downloaded. slippage() is
round8/shortnew's, unchanged; engine.py (shortnew's, byte for byte) imports PERP_FEE, MMR and slippage from here.
"""
import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]  # the repository
if not os.environ.get("R8XV_SCRATCH"):
    raise SystemExit("set R8XV_SCRATCH to the scratch folder for raw downloads (outside the repository)")
SCRATCH = Path(os.environ["R8XV_SCRATCH"])
WORK = SCRATCH / "work"
SHORTNEW = ROOT / "research" / "quant" / "round8" / "shortnew"

UA = "research-script"
GAP = 1.0  # seconds between requests to one host (about one a second)
OKX = "https://www.okx.com"
HL = "https://api.hyperliquid.xyz/info"
S3 = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
VISION = "https://data.binance.vision"
BAPI = "https://data-api.binance.vision/api/v3"

# Periods and blinding (PLAN.md section 2)
SCORE_FROM = date(2023, 1, 1)
SCORE_TO = date(2026, 10, 16)
BLIND_FIRST_DAY = date(2026, 10, 17)  # no listing on or after this day
LAST_EXIT = date(2026, 11, 30)  # last full day of funding files
HOLD = 7

# Costs (PLAN.md section 3). PERP_FEE and MMR are the engine's defaults; per venue the study sets engine.PERP_FEE
# (and engine.MMR in test 2) before each trade.
PERP_FEE = 0.0005
MMR = 0.05
VENUE_FEE = {"okx": 0.0005, "hl": 0.00045}


def slippage(median_quote_vol: float, perp_age_days: float, forced: bool = False) -> float:
    """Slippage a side by the perp's median daily quote volume over the days before the trade (up to 30).

    Wider in the first days: within the perp's first 7 days, twice the bucket with a floor of 0.10%.
    Forced exits (stop, liquidation is total anyway, delisting) pay twice the bucket with a floor of 0.25%."""
    v = median_quote_vol if median_quote_vol == median_quote_vol else 0.0  # NaN -> 0
    if v >= 100e6:
        s = 0.0002
    elif v >= 20e6:
        s = 0.0005
    elif v >= 5e6:
        s = 0.0010
    else:
        s = 0.0025
    if perp_age_days < 7:
        s = max(2 * s, 0.0010)
    if forced:
        s = max(2 * s, 0.0025)
    return s


# ---------------------------------------------------------------- the name filter
# Tickers or names containing an AI model's or lab's name are dropped and never written: the words are kept only
# as truncated SHA-256 hashes, and every substring of a ticker is hashed and looked up.
_BLOCK = {
    "053ea4804ef1bb33", "09cf980b5ff304ac", "194cbf5c4433b278", "2bf548d8056029c7", "3ea125d0bff386e6",
    "45d780f82c9247fc", "5a5110ebe1544b31", "5d72436256ada538", "60965168ce762e94", "67f2d22514622d1b",
    "6f7ac1823da81d2e", "7d3194f79e645c42", "9058f79c893a1d7e", "920510199770f4d6", "a4c745facd3a9215",
    "add92b9cde2bdbf3", "c70eca6b0f88f44d", "c857d09db23e6822", "c9ad8f2cc1294afa", "cd3ebf2708df4d4c",
    "d931372ba7f836a0", "e12ce8285efc67c6", "e4f9c522e1c89280", "f5afa2b3773eb81b", "fc5a1047f5919892",
}


def name_blocked(s: str) -> bool:
    """True when any alphanumeric word of s contains a filtered word (words are checked one by one, so a match
    across a separator, e.g. a ticker followed by "-USDT-SWAP", does not count)."""
    for t in re.findall(r"[a-z0-9]+", (s or "").lower()):
        for i in range(len(t)):
            for j in range(i + 3, min(len(t), i + 10) + 1):
                if hashlib.sha256(t[i:j].encode()).hexdigest()[:16] in _BLOCK:
                    return True
    return False


def clean(s: str) -> str:
    """A string safe to write: withheld when it contains a filtered word."""
    return "[withheld]" if name_blocked(s) else s


# ---------------------------------------------------------------- HTTP
_last: dict = {}


def _host(url):
    return urllib.parse.urlsplit(url).netloc


def get(url, tries=5, ok404=False, data=None):
    """GET (or POST JSON when data is given) with about one request a second per host. Returns bytes, or None on
    404 when ok404. Rate limits are met by waiting, never by changing anything about the request."""
    h = _host(url)
    body = None if data is None else json.dumps(data).encode()
    for i in range(tries):
        d = time.time() - _last.get(h, 0.0)
        if d < GAP:
            time.sleep(GAP - d)
        _last[h] = time.time()
        q = urllib.parse.quote(url, safe=":/?&=%.-_~,")
        hdr = {"User-Agent": UA}
        if body is not None:
            hdr["Content-Type"] = "application/json"
        req = urllib.request.Request(q, data=body, headers=hdr)
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404 and ok404:
                return None
            if e.code in (418, 429):
                time.sleep(30 * (i + 1))
                continue
            if e.code >= 500:
                time.sleep(10 * (i + 1))
                continue
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            time.sleep(10 * (i + 1))
    raise RuntimeError(f"failed after {tries} tries: {url}")


def newdir(name: str) -> Path:
    """A folder for one source under the scratch root (created empty; reused when resuming the same download)."""
    d = SCRATCH / name
    d.mkdir(parents=True, exist_ok=True)
    return d


def norm_key(venue: str, base: str):
    """(token key, price multiplier): Hyperliquid's 'k' prefix and Binance's 1000/10000/1000000/1M prefixes."""
    b = base.strip()
    if venue == "hl" and len(b) > 1 and b[0] == "k" and b[1:2].isupper():
        return b[1:].upper(), 1000
    if venue == "binance":
        for pre, m in (("1000000", 1_000_000), ("10000", 10_000), ("1000", 1000), ("1M", 1_000_000)):
            if b.startswith(pre) and len(b) > len(pre) and not b[len(pre):].isdigit():
                return b[len(pre):].upper(), m
    return b.upper(), 1
