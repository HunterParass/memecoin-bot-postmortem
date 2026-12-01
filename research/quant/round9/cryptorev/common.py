"""Shared paths, fixed choices and a gentle HTTP getter for the crypto short-term reversal study (see PLAN.md).

Nothing here is tuned on returns: every number below was fixed in PLAN.md before any price was downloaded.
The scratch folder for raw downloads comes from the environment variable R9CR_SCRATCH (never written here).
"""
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]  # the repository
ALTMOM = ROOT / "research" / "quant" / "round6" / "altmom"
SHORTNEW = ROOT / "research" / "quant" / "round8" / "shortnew"


def scratch() -> Path:
    p = os.environ.get("R9CR_SCRATCH")
    if not p:
        raise SystemExit("set R9CR_SCRATCH to the scratch folder for raw downloads")
    return Path(p)


UA = "research-script"
GAP = 1.0  # seconds between requests (about one a second)
VISION_GAP = 0.5  # data.binance.vision static zip files (a CDN): about two a second
S3 = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
VISION = "https://data.binance.vision"
API = "https://data-api.binance.vision/api/v3"

# Time split (PLAN.md section 7): decision closes are 00:00 UTC; a "day" d is the candle opening at d 00:00.
START = date(2020, 1, 1)  # first decision close of the study
FIT_END = date(2024, 8, 1)  # the fit period's decision closes are before this date; the scored period starts here
END = date(2026, 12, 1)  # last close used: the Nov 30, 2026 candle closes at Dec 1 00:00
BLIND_FIRST_DAY = date(2026, 10, 17)  # pairs first listed on/after this are never downloaded

# Universe (PLAN.md section 3)
TOP_N = 100
TOP_LIQUID = 30
MIN_MEDIAN_VOL = 1e6  # USDT a day, median of the last 30 days (missing days count as 0)
MIN_AGE_DAYS = 35
GAP_SPLIT_DAYS = 7

# Costs (PLAN.md section 5)
SPOT_FEE = 0.0010  # 0.10% a side, Binance spot taker, regular tier, no BNB discount
PERP_FEE = 0.0005  # 0.05% a side, Binance USD-M taker, regular tier


def slippage(median_vol: float, forced: bool = False) -> float:
    """Slippage a side by the coin's median daily USDT volume over the last 30 days."""
    v = median_vol if median_vol == median_vol else 0.0  # NaN -> 0
    if v >= 100e6:
        s = 0.0005
    elif v >= 20e6:
        s = 0.0010
    elif v >= 5e6:
        s = 0.0025
    else:
        s = 0.0050
    if forced:
        s = max(2 * s, 0.0050)
    return s


_last = [0.0]


def get(url, tries=5, ok404=False, gap=GAP, headers=None):
    """GET with a fixed pause between requests; returns bytes, or None on 404 when ok404."""
    for i in range(tries):
        d = time.time() - _last[0]
        if d < gap:
            time.sleep(gap - d)
        _last[0] = time.time()
        url = urllib.parse.quote(url, safe=":/?&=%.-_~")  # some symbols are not ASCII
        req = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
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


def newdir(name: str) -> Path:
    """A folder for one source under the scratch root (new and empty, or ours from an earlier chunk)."""
    root = scratch()
    d = root / name
    d.mkdir(parents=True, exist_ok=True)
    return d
