"""Shared definitions for the cross-venue study (PLAN.md): dates, the blinding filter, fees, a polite HTTP client."""
import math
import re
import time
from datetime import datetime, timezone

import httpx

SEED = 20261130
DAY = 86400.0
HOUR = 3600.0
UA = {"User-Agent": "research-script"}
KALSHI = "https://api.elections.kalshi.com/trade-api/v2"
GAMMA = "https://gamma-api.polymarket.com"
CLOB = "https://clob.polymarket.com"
FIT_END = datetime(2025, 12, 1, tzinfo=timezone.utc).timestamp()
TEST_END = datetime(2026, 12, 1, tzinfo=timezone.utc).timestamp()
FRAME_START = datetime(2024, 1, 1, tzinfo=timezone.utc).timestamp()
FRAME_END = datetime(2026, 11, 26, tzinfo=timezone.utc).timestamp()


def ts(s):
    """Unix seconds from ISO strings in the spellings the two APIs use; None when missing or unreadable."""
    if s is None or s == "":
        return None
    if isinstance(s, (int, float)):
        return float(s)
    s = str(s).strip().replace(" ", "T")
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    elif re.search(r"[+-]\d\d$", s):
        s = s + ":00"
    try:
        d = datetime.fromisoformat(s)
    except ValueError:
        try:
            d = datetime.fromisoformat(s[:10])
        except ValueError:
            return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d.timestamp()


# ---- blinding (PLAN.md section 2): applied before any title is shown -------------------------------------------
BLOCK = re.compile(r"pump|meme|\$trump|trump coin|trumpcoin|official trump|\$melania|melania coin|fartcoin|"
                   r"\bpnut\b|\bgoat\b|moodeng|chillguy|zerebro|\bbonk\b|\bpepe\b|\bwif\b|dogwifhat|popcat|\bmog\b|"
                   r"\bbrett\b|\bspx6900\b|ai16z|\bfloki\b|\bshib|dogecoin|\bdoge\b", re.I)
MAJORS = re.compile(r"bitcoin|\bbtc\b|ethereum|\beth\b|\bether\b|solana|\bsol\b|\bxrp\b|ripple", re.I)


def blinded_out(text, is_crypto):
    """True when a market must be dropped unread: anything about pump.fun or memecoins, and crypto markets that
    don't name Bitcoin, Ethereum, Solana or XRP."""
    if BLOCK.search(text or ""):
        return True
    if is_crypto and not MAJORS.search(text or ""):
        return True
    return False


# ---- fees (PLAN.md section 6) ----------------------------------------------------------------------------------
def kalshi_fee(p, mult=1.0, order=100):
    """Kalshi taker fee per contract: round up to the cent of 0.07 x m x C x P x (1 - P) on an order of `order`."""
    raw = 0.07 * mult * order * p * (1.0 - p)
    return math.ceil(round(raw * 100, 6)) / 100.0 / order


POLY_ROLLOUT = {"crypto15": datetime(2026, 1, 5, tzinfo=timezone.utc).timestamp(),
                "crypto": datetime(2026, 3, 6, tzinfo=timezone.utc).timestamp(),
                "sports": datetime(2026, 2, 18, tzinfo=timezone.utc).timestamp(),
                "other": datetime(2026, 3, 30, tzinfo=timezone.utc).timestamp()}
POLY_TABLE = [(("Geopolitics",), 0.0), (("Sports",), 0.05), (("Elections",), 0.05), (("Finance",), 0.05),
              (("Tech",), 0.05), (("Politics",), 0.01), (("Crypto",), 0.01),
              (("Economy", "Economics", "Culture", "Pop Culture", "Weather", "Mentions"), 0.01)]


def poly_group(tags, fee_type):
    tags = set(tags or [])
    ft = (fee_type or "").lower()
    if "Geopolitics" in tags or "geopolit" in ft:
        return "geo"
    if "Sports" in tags or "sport" in ft:
        return "sports"
    if "Crypto" in tags or "crypto" in ft:
        return "crypto"
    return "other"


def poly_fee(p, t, fees_enabled, schedule, tags, fee_type):
    """Polymarket taker fee per share bought at price p at time t (unix s)."""
    if not fees_enabled:
        return 0.0
    g = poly_group(tags, fee_type)
    if g == "geo" or t < POLY_ROLLOUT.get(g, POLY_ROLLOUT["other"]):
        return 0.0
    rate, expo = None, 1.0
    if isinstance(schedule, dict) and schedule.get("rate") is not None:
        rate = float(schedule["rate"])
        expo = float(schedule.get("exponent") or 1.0)
    if rate is None:
        tg = set(tags or [])
        rate = 0.05
        for names, r in POLY_TABLE:
            if tg & set(names):
                rate = r
                break
    return rate * (p * (1.0 - p)) ** expo


# ---- polite client ---------------------------------------------------------------------------------------------
class Client:
    def __init__(self, sleep=1.0):
        self.c = httpx.Client(timeout=60, headers=UA)
        self.sleep = sleep
        self.n = 0

    def get(self, url, params=None, sleep=None):
        """GET with retries; `sleep` overrides the pause after this call (Kalshi's historical and event endpoints
        cost 50 of a 600-a-minute budget, so they need about 5 s each)."""
        pause = self.sleep if sleep is None else sleep
        for attempt in range(8):
            try:
                r = self.c.get(url, params=params)
            except httpx.HTTPError as e:
                print("error", type(e).__name__, flush=True)
                time.sleep(10 * (attempt + 1))
                continue
            self.n += 1
            if r.status_code == 200:
                time.sleep(pause)
                try:
                    return r.json()
                except ValueError:
                    return None
            if r.status_code == 429:
                wait = float(r.headers.get("x-ratelimit-reset") or 5) + 2 + 10 * attempt
                print("429, waiting", round(wait), flush=True)
                time.sleep(wait)
                continue
            if r.status_code in (400, 404, 422):
                time.sleep(pause)
                return None
            print("status", r.status_code, url.split("?")[0][-60:], flush=True)
            time.sleep(10 * (attempt + 1))
        return None
