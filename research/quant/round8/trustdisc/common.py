"""Shared constants and loaders for the crypto trust discount study (PLAN.md)."""
import csv
import datetime as dt
import glob
import io
import json
import math
import os
import sys
import zipfile
from collections import defaultdict
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
NY = ZoneInfo("America/New_York")
UTC = dt.timezone.utc

# trust -> (Yahoo symbol, SEC CIK, coin, 8-A12B filing date or None, first conversion S-1/S-3 month or None)
TRUSTS = {
    "GBTC": ("GBTC", 1588489, "BTC", "2024-01-04", "2023-10"),
    "ETHE": ("ETHE", 1725210, "ETH", "2024-07-19", "2024-04"),
    "ETCG": ("ETCG", 1705181, "ETC", None, None),
    "BCHG": ("BCHG", 1732409, "BCH", None, "2025-09"),
    "LTCN": ("LTCN", 1732406, "LTC", None, "2025-09"),
    "HZEN": ("HZEN", 1748945, "ZEN", None, None),
    "ZCSL": ("ZCSH", 1720265, "ZEC", "2026-08-24", "2025-11"),
    "GXLM": ("GXLM", 1761325, "XLM", None, "2025-09"),
    "OBTC": ("OBTC", 1767057, "BTC", "2025-12-17", "2025-08"),
    "GLNK": ("GLNK", 1852025, "LINK", "2025-12-01", "2025-09"),
    "GSOL": ("GSOL", 1896677, "SOL", "2025-10-28", "2025-04"),
    "GTAO": ("GTAO", 2029297, "TAO", None, "2025-12"),
}
COINS = sorted({v[2] for v in TRUSTS.values()} | {"SOL", "ETH", "BTC"})
# market-wide conversion event dates (PLAN.md section 7)
EVENTS = ["2023-06-15", "2023-08-29", "2024-01-10", "2024-05-23", "2025-09-17"]
FIT_LAST = dt.date(2023, 12, 29)   # last fit decision date
TEST_FIRST = dt.date(2024, 1, 31)  # first test decision date
LAST_DECISION = dt.date(2026, 10, 30)
DATA_END = dt.date(2026, 11, 30)
SEED = 20261201
ALPHA = 0.01
MIN_VALUE = 50_000.0
# Amendment 4 (after the score): "--fix" undoes Yahoo's spin-off scaling of GBTC and ETHE prices; outputs get "_fix"
FIX = "--fix" in sys.argv
SUFFIX = "_fix" if FIX else ""


def d(s):
    return dt.date.fromisoformat(s)


def month_add(ym, k):
    y, m = ym
    m += k
    while m > 12:
        y, m = y + 1, m - 12
    while m < 1:
        y, m = y - 1, m + 12
    return (y, m)


# ---------- Yahoo daily trust prices ----------

def load_yahoo(path):
    """{date: dict(close, high, low, volume)}, [(date, cash)], [(date, ratio)] from one chart file."""
    res = json.load(open(path))["chart"]["result"][0]
    q = res["indicators"]["quote"][0]
    out = {}
    for i, ts in enumerate(res.get("timestamp") or []):
        day = dt.datetime.fromtimestamp(ts, NY).date()
        c = q["close"][i]
        if c is None or c <= 0:
            continue
        out[day] = {"close": c, "high": q["high"][i] or c, "low": q["low"][i] or c, "volume": q["volume"][i] or 0}
    ev = res.get("events") or {}
    divs = sorted((dt.datetime.fromtimestamp(int(k), NY).date(), v["amount"])
                  for k, v in ev.get("dividends", {}).items())
    splits = []
    for k, v in ev.get("splits", {}).items():
        splits.append((dt.datetime.fromtimestamp(int(k), NY).date(), v["numerator"] / v["denominator"]))
    return out, divs, sorted(splits)


# ---------- Binance hourly candles ----------

def _ms(x):
    x = int(x)
    return x // 1000 if x > 10**14 else x  # spot files use microseconds from 2025


def load_hourly(folder, sym):
    """{open_time_ms: (open, high, low, close)} from every monthly and daily 1h zip of sym in folder."""
    out = {}
    for p in sorted(glob.glob(os.path.join(folder, f"{sym}-1h-*.zip"))):
        with zipfile.ZipFile(p) as z:
            for name in z.namelist():
                for row in csv.reader(io.TextIOWrapper(z.open(name))):
                    if not row or not row[0][:1].isdigit():
                        continue
                    out[_ms(row[0])] = (float(row[1]), float(row[2]), float(row[3]), float(row[4]))
    return out


def ny_close_hour_ms(day):
    """open time (ms) of the 1h candle that ends at 16:00 New York time on day."""
    t = dt.datetime(day.year, day.month, day.day, 15, 0, tzinfo=NY)
    return int(t.timestamp() * 1000)


def price_at(hourly, day, back=3):
    """Close of the candle ending 16:00 NY on day (or the nearest earlier one within `back` hours); None if none."""
    t = ny_close_hour_ms(day)
    for k in range(back + 1):
        c = hourly.get(t - k * 3_600_000)
        if c is not None:
            return c[3]
    return None


def load_funding(folder, sym):
    """sorted [(time_ms, rate)] from monthly funding-rate zips."""
    out = []
    for p in sorted(glob.glob(os.path.join(folder, f"{sym}-fundingRate-*.zip"))):
        with zipfile.ZipFile(p) as z:
            for name in z.namelist():
                for row in csv.reader(io.TextIOWrapper(z.open(name))):
                    if not row or not row[0][:1].isdigit():
                        continue
                    out.append((_ms(row[0]), float(row[2])))
    return sorted(out)


# ---------- SEC holdings anchors ----------

SHARE_TAGS = ("SharesOutstanding", "CommonStockSharesOutstanding", "CommonStockOtherSharesOutstanding")


def holdings_anchors(facts_path, splits):
    """[(end_date, coin_per_share_on_todays_basis, filed, raw)] from XBRL: coins held / shares outstanding from the
    same filing (the latest filing that reports both for that period end); a value from a filing made before a
    split is divided by that split's ratio."""
    g = json.load(open(facts_path))["facts"]["us-gaap"]
    shares = {}
    for tag in SHARE_TAGS:
        for x in g.get(tag, {}).get("units", {}).get("shares", []):
            shares.setdefault((x["end"], x["accn"]), x["val"])
    best = {}
    for unit in g["InvestmentOwnedBalanceContracts"]["units"].values():
        for x in unit:
            s = shares.get((x["end"], x["accn"]))
            if not s or x["val"] <= 0:
                continue
            key = x["end"]
            if key not in best or x["filed"] > best[key][1]:
                best[key] = (x["val"] / s, x["filed"])
    out = []
    for end, (h, filed) in sorted(best.items()):
        f = 1.0
        for sd, ratio in splits:
            if sd > d(filed):
                f *= ratio
        out.append((d(end), h / f, filed, h))
    return out


def expense_ratios(facts_path):
    g = json.load(open(facts_path))["facts"]["us-gaap"]
    er = g.get("InvestmentCompanyExpenseRatioIncludingIncentiveFee", {}).get("units", {}).get("pure", [])
    return sorted({(x["end"], round(x["val"], 4)) for x in er})


def interp_h(anchors, first_fee, listed=None):
    """Function day -> coin per share: log-linear between anchors, back at first_fee before the first one (the first
    interval's rate when no fee is stated), forward at the last interval's rate after the last one. Anchors dated on
    or after `listed` (the 8-A12B date) are not used (PLAN.md Amendment 1)."""
    if listed is not None:
        anchors = [a for a in anchors if a[0] < listed]
    ts = [a[0] for a in anchors]
    lh = [math.log(a[1]) for a in anchors]
    if first_fee:
        back_rate = math.log(1 - first_fee / 365)  # per calendar day
    else:
        back_rate = (lh[1] - lh[0]) / (ts[1] - ts[0]).days
    if len(ts) >= 2:
        fwd_rate = (lh[-1] - lh[-2]) / (ts[-1] - ts[-2]).days
    else:
        fwd_rate = back_rate

    def h(day):
        if day <= ts[0]:
            return math.exp(lh[0] - back_rate * (ts[0] - day).days)
        if day >= ts[-1]:
            return math.exp(lh[-1] + fwd_rate * (day - ts[-1]).days)
        lo, hi = 0, len(ts) - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if ts[mid] <= day:
                lo = mid
            else:
                hi = mid
        w = (day - ts[lo]).days / (ts[hi] - ts[lo]).days
        return math.exp(lh[lo] + w * (lh[hi] - lh[lo]))
    return h


# ---------- T-bills ----------

def load_tbills(folder):
    """{date: 13-week coupon-equivalent rate (fraction)}."""
    out = {}
    for p in sorted(glob.glob(os.path.join(folder, "*.csv"))):
        rows = list(csv.reader(open(p)))
        if not rows:
            continue
        hdr = rows[0]
        col = next(i for i, h in enumerate(hdr) if "13 WEEKS COUPON" in h.upper())
        for r in rows[1:]:
            try:
                out[dt.datetime.strptime(r[0], "%m/%d/%Y").date()] = float(r[col]) / 100
            except (ValueError, IndexError):
                pass
    return out


def tbill_return(tb, start, end):
    """T-bill return from start to end at the latest rate known on start."""
    keys = [k for k in tb if k <= start]
    r = tb[max(keys)] if keys else 0.0
    return (1 + r) ** ((end - start).days / 365) - 1


def load_yahoo_adj(path):
    """{date: adjusted close} (dividends reinvested) from one chart file."""
    res = json.load(open(path))["chart"]["result"][0]
    adj = res["indicators"]["adjclose"][0]["adjclose"]
    return {dt.datetime.fromtimestamp(ts, NY).date(): a for ts, a in zip(res["timestamp"], adj) if a}


def load_json_here(name):
    return json.load(open(os.path.join(HERE, name)))


def out_name(name):
    """name.json -> name_fix.json under --fix."""
    return name.replace(".json", SUFFIX + ".json")


def save_json(obj, name, suffix=True):
    with open(os.path.join(HERE, out_name(name) if suffix else name), "w") as f:
        json.dump(obj, f, indent=1, default=str)
        f.write("\n")


def nested():
    return defaultdict(dict)
