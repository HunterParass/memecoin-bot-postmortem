"""Shared helpers: a gentle HTTP getter (generic User-Agent, a fixed pause between requests), the S3 lister of
data.binance.vision, scratch paths (read from the R9ML_SCRATCH environment variable) and the ticker filter."""
import hashlib
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

UA = "research-script"
GAP = float(os.environ.get("R9ML_GAP", "0.5"))  # seconds between request starts (about two a second at most)
HERE = Path(__file__).resolve().parent
S3 = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
VISION = "https://data.binance.vision"

_last = [0.0]


def scratch():
    """The scratch root comes from the environment, never from a committed path."""
    p = os.environ.get("R9ML_SCRATCH")
    if not p:
        raise SystemExit("set R9ML_SCRATCH to the scratch folder first")
    return Path(p)


def raw_dir(name):
    """A per-source folder in the scratch area (never the scratch root)."""
    p = scratch() / name
    p.mkdir(parents=True, exist_ok=True)
    return p


def get(url, tries=6, ok404=False):
    """GET with a fixed pause between requests; returns bytes, or None on 404 when ok404."""
    for i in range(tries):
        d = time.time() - _last[0]
        if d < GAP:
            time.sleep(GAP - d)
        _last[0] = time.time()
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404 and ok404:
                return None
            if e.code in (403, 418, 429):  # refused or rate limited: back off hard, never dodge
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
    """List keys (or sub-prefixes) under a data.binance.vision prefix; follows pagination.
    With sizes=True returns (key, size) pairs for the keys."""
    out, marker = [], ""
    while True:
        q = {"prefix": prefix}
        if delimiter:
            q["delimiter"] = "/"
        if marker:
            q["marker"] = marker
        body = get(S3 + "?" + urllib.parse.urlencode(q)).decode()
        keys = re.findall(r"<Key>([^<]+)</Key>", body)
        if sizes:
            out += list(zip(keys, map(int, re.findall(r"<Size>(\d+)</Size>", body))))
        else:
            prefs = re.findall(r"<Prefix>([^<]+)</Prefix>", body)[1:]  # the first is the query's own prefix
            out += keys + prefs
        if "<IsTruncated>true</IsTruncated>" not in body:
            return out
        nm = re.findall(r"<NextMarker>([^<]+)</NextMarker>", body)
        marker = nm[0] if nm else keys[-1] if keys else re.findall(r"<Prefix>([^<]+)</Prefix>", body)[-1]


# Ticker filter. Tickers that contain the name of an AI model or lab must not appear in any file of this study;
# the words are stored only as SHA-256 hashes of their lower-case spelling, so no name is written here.
def _load_banned():
    p = HERE / "banned_hashes.txt"
    if p.exists():
        return {ln.strip() for ln in p.read_text().split() if len(ln.strip()) == 64}
    return set()


BANNED = _load_banned()


def masked(ticker):
    """The ticker as written in files: unchanged, unless any part of it hashes to a banned word, then a code."""
    t = ticker.lower()
    for i in range(len(t)):
        for j in range(i + 2, len(t) + 1):
            if hashlib.sha256(t[i:j].encode()).hexdigest() in BANNED:
                return "X" + hashlib.sha256(ticker.encode()).hexdigest()[:6].upper()
    return ticker
