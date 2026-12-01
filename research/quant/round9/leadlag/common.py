"""Shared helpers: a gentle HTTP getter (about one request a second, generic User-Agent), archive listing, the
scratch folder (read from the R9LEADLAG_SCRATCH environment variable), zip readers and the ticker filters
(stablecoins, leveraged tokens, pump.fun-origin coins and a hashed name filter; see PLAN.md section 2)."""
import hashlib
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
HERE = Path(__file__).resolve().parent
S3 = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
VISION = "https://data.binance.vision"


def scratch():
    """The scratch root for this study (each source gets its own subfolder)."""
    p = os.environ.get("R9LEADLAG_SCRATCH")
    if not p:
        raise SystemExit("set R9LEADLAG_SCRATCH to the study's scratch folder")
    return Path(p)


def raw_dir(name):
    """A per-source folder in the scratch area (never the scratch root)."""
    p = scratch() / name
    p.mkdir(parents=True, exist_ok=True)
    return p


_last = [0.0]


def get(url, tries=6, ok404=False):
    """GET with a fixed pause between requests; returns bytes, or None on 404 when ok404."""
    url = urllib.parse.quote(url, safe=":/?&=%+")  # a few tickers are not ASCII
    for i in range(tries):
        d = time.time() - _last[0]
        if d < GAP:
            time.sleep(GAP - d)
        _last[0] = time.time()
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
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
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError):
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


KCOLS = ["open_time", "open", "high", "low", "close", "volume", "close_time", "qv", "count", "tbv", "tbqv", "ignore"]


def read_zip_csv(path_or_bytes, names=KCOLS):
    if isinstance(path_or_bytes, (bytes, bytearray)):
        z = zipfile.ZipFile(io.BytesIO(path_or_bytes))
    else:
        z = zipfile.ZipFile(path_or_bytes)
    with z:
        raw = z.read(z.namelist()[0])
    first = raw.split(b"\n", 1)[0]
    has_header = not first[:1].isdigit()
    return pd.read_csv(io.BytesIO(raw), header=0 if has_header else None, names=None if has_header else names)


def to_ms(x):
    """Binance times in ms; spot files from 2025 use microseconds."""
    x = pd.to_numeric(x).to_numpy(dtype="int64")
    return np.where(x > 10**14, x // 1000, x)


# ---- ticker filters (PLAN.md section 2) ----
STABLE = {"USDC", "BUSD", "TUSD", "USDP", "PAX", "DAI", "FDUSD", "USDE", "USD1", "PYUSD", "AEUR", "EURI", "XUSD",
          "BFUSD", "RLUSD", "USDS", "SUSD", "UST", "USTC", "USDSB", "EUR", "GBP", "AUD", "TRY", "BRL", "RUB", "UAH",
          "NGN", "ZAR", "BIDR", "IDRT", "BVND", "VAI", "PAXG", "XAUT", "WBTC", "BTCB", "BETH", "WBETH", "BNSOL",
          "USDT", "BTC"}
# Coins that launched on pump.fun (blinding: never included), plus the pump.fun platform token itself.
PUMPFUN = {"PUMP", "PNUT", "ACT", "GOAT", "MOODENG", "CHILLGUY", "FARTCOIN", "ZEREBRO", "GRIFFAIN", "PIPPIN",
           "JELLYJELLY", "VINE", "SWARMS", "FWOG", "MICHI", "RETARDIO", "SIGMA", "BILLY", "DADDY", "LOCKIN", "RIF",
           "URO", "MOTHER", "GIGA", "TROLL", "ALCH", "ARC", "BUBB", "USELESS", "LAUNCHCOIN"}
# blocklist.sha256 holds the SHA-256 of lower-case words that must never appear in this study's files (names of AI
# models and labs); a ticker containing any of them is dropped before it is written anywhere. Stored as hashes so the
# words themselves are not written.
def _load_block():
    p = HERE / "blocklist.sha256"
    return {ln.strip() for ln in p.read_text().splitlines() if ln.strip()} if p.exists() else set()


BLOCK = _load_block()


def name_blocked(base):
    """True if any substring (length 2-12) of the lower-case base asset hashes into the block list."""
    s = base.lower()
    for i in range(len(s)):
        for j in range(i + 2, min(len(s), i + 12) + 1):
            if hashlib.sha256(s[i:j].encode()).hexdigest() in BLOCK:
                return True
    return False


LEVERAGED = re.compile(r"(UP|DOWN|BULL|BEAR)$")


def base_of(sym):
    return sym[:-4] if sym.endswith("USDT") else None


def eligible(sym):
    """A USDT spot pair whose base is a crypto altcoin we may study (not BTC, not stable, not leveraged, not
    pump.fun-origin, not name-blocked)."""
    b = base_of(sym)
    if not b or b in STABLE or b in PUMPFUN:
        return False
    if LEVERAGED.search(b) and len(b) > 4:
        return False
    if name_blocked(b):
        return False
    return True
