"""Shared definitions for the weather-markets study (PLAN.md): stations, time zones, decision times, bracket parsing,
the forecast's bracket probabilities, and Kalshi's fee."""
import json
import math
import re
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

SEED = 20261130
SPLIT = date(2026, 5, 15)          # last fit date (target date D); test = May 16 - Nov 29, 2026
TEST_END = date(2026, 11, 29)
ERR_START, ERR_END = date(2023, 5, 16), date(2026, 5, 15)   # error-fit window (before the split only)
PRICE_MIN, PRICE_MAX = 0.05, 0.95
ORDER = 20.0                       # dollars an order (1% of $2,000)
XGRID = [0.0, 0.02, 0.05, 0.10, 0.15, 0.20]

# Kalshi series -> (IEM station id, time zone)
KALSHI = {
    "KXHIGHNY": ("KNYC", "America/New_York"), "KXHIGHCHI": ("KMDW", "America/Chicago"),
    "KXHIGHMIA": ("KMIA", "America/New_York"), "KXHIGHAUS": ("KAUS", "America/Chicago"),
    "KXHIGHLAX": ("KLAX", "America/Los_Angeles"), "KXHIGHDEN": ("KDEN", "America/Denver"),
    "KXHIGHPHIL": ("KPHL", "America/New_York"), "KXHIGHHOU": ("KHOU", "America/Chicago"),
    "KXHIGHTHOU": ("KHOU", "America/Chicago"), "KXHIGHTDAL": ("KDFW", "America/Chicago"),
    "KXHIGHTBOS": ("KBOS", "America/New_York"), "KXHIGHTEWR": ("KEWR", "America/New_York"),
    "KXHIGHTTTN": ("KTTN", "America/New_York"), "KXHIGHTMIN": ("KMSP", "America/Chicago"),
    "KXHIGHTSAN": ("KSAN", "America/Los_Angeles"), "KXHIGHTNOLA": ("KMSY", "America/Chicago"),
    "KXHIGHTLV": ("KLAS", "America/Los_Angeles"), "KXHIGHTOKC": ("KOKC", "America/Chicago"),
    "KXHIGHTSDF": ("KSDF", "America/New_York"), "KXHIGHTSFO": ("KSFO", "America/Los_Angeles"),
    "KXHIGHTSATX": ("KSAT", "America/Chicago"), "KXHIGHTSEA": ("KSEA", "America/Los_Angeles"),
    "KXHIGHTPHX": ("KPHX", "America/Phoenix"), "KXHIGHTDC": ("KDCA", "America/New_York"),
    "KXHIGHTATL": ("KATL", "America/New_York"),
}
TOP3 = {"KXHIGHNY", "KXHIGHLAX", "KXHIGHCHI"}
# Polymarket city -> (station, time zone)
POLY = {
    "nyc": ("KLGA", "America/New_York"), "chicago": ("KORD", "America/Chicago"),
    "miami": ("KMIA", "America/New_York"), "dallas": ("KDAL", "America/Chicago"),
    "atlanta": ("KATL", "America/New_York"), "seattle": ("KSEA", "America/Los_Angeles"),
    "los-angeles": ("KLAX", "America/Los_Angeles"), "austin": ("KAUS", "America/Chicago"),
    "houston": ("KHOU", "America/Chicago"), "san-francisco": ("KSFO", "America/Los_Angeles"),
}
MONTHS = {m: i + 1 for i, m in enumerate(["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT",
                                          "NOV", "DEC"])}


def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def event_date(event_ticker):
    """KXHIGHNY-26NOV20 / HIGHNY-22DEC30 -> date(2026, 11, 20)."""
    m = re.search(r"-(\d\d)([A-Z]{3})(\d\d)$", event_ticker)
    return date(2000 + int(m.group(1)), MONTHS[m.group(2)], int(m.group(3)))


def decision_ts(d, tzname, which):
    """10:00 local on D ('day') or 18:00 local on D-1 ('eve'), as a UTC timestamp."""
    tz = ZoneInfo(tzname)
    if which == "day":
        loc = datetime(d.year, d.month, d.day, 10, tzinfo=tz)
    else:
        p = d - timedelta(days=1)
        loc = datetime(p.year, p.month, p.day, 18, tzinfo=tz)
    return int(loc.astimezone(timezone.utc).timestamp())


def nbm_run_for(d, which):
    """The NBM run used (PLAN section 2, amendment 1): 07 UTC on D for 10:00 local, 19 UTC on D-1 for 18:00 local
    (06 and 18 UTC once the bulletin's cycles moved in early May 2026). All are published (run + 3 h) before the
    decision in every US time zone; the 13 UTC run of D carries no TXN for D."""
    h = (7 if which == "day" else 19) - (1 if d >= date(2026, 5, 5) else 0)
    p = d if which == "day" else d - timedelta(days=1)
    return datetime(p.year, p.month, p.day, h, tzinfo=timezone.utc)


def check_run_published(d, tzname, which):
    run = nbm_run_for(d, which)
    return run.timestamp() + 3 * 3600 <= decision_ts(d, tzname, which)


def parse_bracket(m):
    """(lo, hi) inclusive integer range of the observed high that makes YES win; None for open ends."""
    st, fl, cp = m.get("strike_type"), m.get("floor_strike"), m.get("cap_strike")
    if st == "between" and fl is not None and cp is not None:
        return (int(round(fl)), int(round(cp)))
    if st == "greater" and fl is not None:
        return (int(math.floor(fl)) + 1, None)
    if st == "less" and cp is not None:
        return (None, int(math.ceil(cp)) - 1)
    t = (m.get("yes_sub_title") or "").replace("°", "").replace("F", "")
    g = re.match(r"\s*(-?\d+)(?:\.0)?\s*to\s*(-?\d+)", t)
    if g:
        return (int(g.group(1)), int(g.group(2)))
    g = re.match(r"\s*(-?\d+)(?:\.0)?\s*or (?:higher|above|more)", t)
    if g:
        return (int(g.group(1)), None)
    g = re.match(r"\s*(-?\d+)(?:\.0)?\s*or (?:lower|below|less)", t)
    if g:
        return (None, int(g.group(1)))
    return None


def parse_poly_label(label):
    t = (label or "").replace("°", "").replace("F", "").strip()
    g = re.match(r"(-?\d+)\s*-\s*(-?\d+)$", t)
    if g:
        return (int(g.group(1)), int(g.group(2)))
    g = re.match(r"(-?\d+)\s*or (?:higher|above)", t)
    if g:
        return (int(g.group(1)), None)
    g = re.match(r"(-?\d+)\s*or (?:lower|below)", t)
    if g:
        return (None, int(g.group(1)))
    return None


def in_bracket(x, br):
    lo, hi = br
    return (lo is None or x >= lo) and (hi is None or x <= hi)


def season(d):
    return {12: 0, 1: 0, 2: 0, 3: 1, 4: 1, 5: 1, 6: 2, 7: 2, 8: 2, 9: 3, 10: 3, 11: 3}[d.month]


class ErrModel:
    """Empirical residual distribution, kernel (0.25, 0.5, 0.25), mixed 98/2 with a wide normal (PLAN section 3)."""

    def __init__(self, residuals):
        self.r = list(residuals)
        n = len(self.r)
        self.mu = sum(self.r) / n
        self.sd = max(1.0, (sum((x - self.mu) ** 2 for x in self.r) / max(1, n - 1)) ** 0.5)
        pm = {}
        for x in self.r:
            for k, w in ((-1, 0.25), (0, 0.5), (1, 0.25)):
                pm[x + k] = pm.get(x + k, 0) + w / n
        self.pm = pm

    def pmf(self, f):
        """{integer high: probability} for a forecast f (integer)."""
        out = {}
        s = 3 * self.sd
        c = f + self.mu
        lo, hi = int(c - 8 * s) - 2, int(c + 8 * s) + 2
        for k in range(lo, hi + 1):
            nrm = _phi((k + 0.5 - c) / s) - _phi((k - 0.5 - c) / s)
            out[k] = 0.02 * nrm + 0.98 * self.pm.get(k - f, 0.0)
        return out


def _phi(z):
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def bracket_prob(pmf, br):
    return sum(p for k, p in pmf.items() if in_bracket(k, br))


def kalshi_fee(n, price):
    return math.ceil(round(100 * 0.07 * n * price * (1 - price), 9)) / 100


def kalshi_bet(ask):
    n = int(ORDER // ask)
    if n < 1:
        return None
    fee = kalshi_fee(n, ask)
    return n, fee, n * ask + fee


def load_jsonl(path):
    with open(path) as f:
        return [json.loads(x) for x in f]
