"""Shared helpers: a gentle HTTP getter (about one request a second, generic User-Agent), paths and constants."""
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

UA = "research-script"
GAP = 1.1  # seconds between requests
SCRATCH = Path(os.environ.get(
    "TOKENYIELD_SCRATCH",
    "/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r8tokenyield"))
HERE = Path(__file__).resolve().parent
LLAMA = "https://api.llama.fi"
LLAMA_DATA = "https://defillama-datasets.llama.fi"
COINS = "https://coins.llama.fi"
CG = "https://api.coingecko.com/api/v3"
S3 = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
VISION = "https://data.binance.vision"
BAPI = "https://data-api.binance.vision/api/v3"
BLIND_DAY = "2026-10-17"  # tokens first traded on/after this day are excluded entirely

_last = [0.0]


def get(url, tries=5, ok404=False, gap=GAP, data=None):
    """GET (or POST json when data is given) with a fixed pause between requests; bytes, or None on 404/400."""
    for i in range(tries):
        d = time.time() - _last[0]
        if d < gap:
            time.sleep(gap - d)
        _last[0] = time.time()
        url = urllib.parse.quote(url, safe=":/?&=%.-_~,#")
        headers = {"User-Agent": UA}
        body = None
        if data is not None:
            body = json.dumps(data).encode()
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, headers=headers, data=body)
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (404, 400) and ok404:
                return None
            if e.code in (418, 429):  # rate limited: back off hard, same User-Agent
                time.sleep(60 * (i + 1))
                continue
            if e.code >= 500:
                time.sleep(10 * (i + 1))
                continue
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            time.sleep(10 * (i + 1))
    raise RuntimeError(f"failed after {tries} tries: {url}")


def newdir(name):
    """A source's own folder under SCRATCH (created empty the first time; reused to resume)."""
    p = SCRATCH / name
    p.mkdir(parents=True, exist_ok=True)
    return p


def save(path, b):
    tmp = Path(str(path) + ".part")
    tmp.write_bytes(b)
    tmp.rename(path)
