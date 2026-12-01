"""Shared paths, fixed choices and a gentle HTTP getter for the short-after-Upbit/Coinbase-listings study.

Copied from round8/shortnew/common.py: the costs, the maintenance margin and the getter are unchanged (PLAN.md
section 3); only the paths and the event windows differ. Nothing here is tuned on returns.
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
SCRATCH = Path(os.environ.get(
    "R8SP_SCRATCH",
    "/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r8shortpop"))
SHORTNEW = ROOT / "research" / "quant" / "round8" / "shortnew"
LISTINGS7 = ROOT / "research" / "quant" / "round7" / "listings"

UA = "research-script"
GAP = 1.0  # seconds between requests (about one a second)
S3 = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
VISION = "https://data.binance.vision"
API = "https://data-api.binance.vision/api/v3"

# Time split and blinding (PLAN.md sections 2 and 7)
CTX_FROM = date(2020, 1, 1)
CTX_TO = date(2023, 11, 30)
SCORE_FROM = date(2023, 12, 1)
SCORE_TO = date(2026, 10, 16)
BLIND_FIRST_DAY = date(2026, 10, 17)  # any announcement on/after this day is excluded
FUNDING_LAST_DAY = date(2026, 10, 31)  # funding is published as monthly files; Nov 2026's does not exist yet

# Costs (unchanged from shortnew)
PERP_FEE = 0.0005  # 0.05% a side (taker)
MMR = 0.05  # maintenance margin rate used for the liquidation price (conservative for new, small perps)
POP = 0.20  # test 4: the perp rose at least this much from the close before the announcement to the entry close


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
            if e.code >= 500:
                time.sleep(10 * (i + 1))
                continue
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            time.sleep(10 * (i + 1))
    raise RuntimeError(f"failed after {tries} tries: {url}")


def newdir(name: str) -> Path:
    """A folder for one source under the scratch root (new and empty, or ours from an earlier chunk)."""
    d = SCRATCH / name
    d.mkdir(parents=True, exist_ok=True)
    return d
