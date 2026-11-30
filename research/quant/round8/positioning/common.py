"""Shared helpers: a gentle HTTP getter (about one request a second, generic User-Agent) and paths."""
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

UA = "research-script"
GAP = 1.05  # seconds between requests (about one a second)
SCRATCH = Path(os.environ.get(
    "R8POS_SCRATCH",
    "/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r8positioning"))
HERE = Path(__file__).resolve().parent
S3 = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
VISION = "https://data.binance.vision"
COINS = ("BTC", "ETH", "SOL")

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
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404 and ok404:
                return None
            if e.code in (418, 429):  # rate limited: back off hard
                time.sleep(60 * (i + 1))
                continue
            if e.code >= 500:
                time.sleep(10 * (i + 1))
                continue
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            time.sleep(10 * (i + 1))
    raise RuntimeError(f"failed after {tries} tries: {url}")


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
