"""Shared helpers: a gentle HTTP getter (one request a second, generic User-Agent) and paths."""
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

UA = "research-script"
GAP = 1.05  # seconds between requests (about one a second)
SCRATCH = Path(os.environ.get(
    "ALTMOM_SCRATCH",
    "/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r6altmom"))
HERE = Path(__file__).resolve().parent
S3 = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
VISION = "https://data.binance.vision"
API = "https://data-api.binance.vision/api/v3"
BLIND_FIRST_DAY = "2026-10-17"  # pairs whose first Binance day is on/after this are excluded entirely

_last = [0.0]


def get(url, tries=5, ok404=False):
    """GET with a fixed pause between requests; returns bytes, or None on 404 when ok404."""
    for i in range(tries):
        d = time.time() - _last[0]
        if d < GAP:
            time.sleep(GAP - d)
        _last[0] = time.time()
        url = urllib.parse.quote(url, safe=":/?&=%.-_~")  # some symbols are not ASCII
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
            if e.code in (400,) and ok404:
                return None
            if e.code >= 500:
                time.sleep(10 * (i + 1))
                continue
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            time.sleep(10 * (i + 1))
    raise RuntimeError(f"failed after {tries} tries: {url}")
