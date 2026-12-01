"""Shared definitions for the CPI-nowcast study (PLAN.md): a polite HTTP client, Kalshi's fee, time helpers."""
import math
import re
import time
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import httpx

SEED = 20261201
UA = {"User-Agent": "research-script"}
KALSHI = "https://api.elections.kalshi.com/trade-api/v2"
ET = ZoneInfo("America/New_York")
UTC = timezone.utc

# Fields that carry a price or quote: dropped on receipt by the listing script (PLAN.md: no price before the plan).
PRICE_FIELDS = re.compile(r"bid|ask|price|last_|previous_|liquidity|notional|settlement_value|open_interest|"
                          r"volume_24h", re.I)
# Outcome fields: written to a separate sealed file.
OUTCOME_FIELDS = ("result", "expiration_value", "settlement_ts", "settlement_value_dollars")
# Blinding: nothing about pump.fun or memecoins (none expected in these economic series; checked by script anyway).
BLOCK = re.compile(r"pump|meme|coin|crypto|bitcoin|token|solana", re.I)
# No AI-model names or identifiers in any saved file: drop AI-themed markets by a generic pattern.
MODEL_WORDS = re.compile(r"\bAI\b|\bLLM|chatbot|artificial intelligence|language model", re.I)


def ts(s):
    """Unix seconds from an ISO string (or a number); None when missing."""
    if s is None or s == "":
        return None
    if isinstance(s, (int, float)):
        return float(s)
    s = str(s).strip().replace(" ", "T")
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        d = datetime.fromisoformat(s)
    except ValueError:
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=UTC)
    return d.timestamp()


def et_ts(day, hh, mm=0):
    """Unix seconds of hh:mm New York time on the calendar date `day` (a date)."""
    return datetime(day.year, day.month, day.day, hh, mm, tzinfo=ET).timestamp()


def prev_day(day):
    return day - timedelta(days=1)


def kalshi_fee(p, mult=1.0, order=100):
    """Kalshi taker fee per contract: round up to the cent of 0.07 x m x C x P x (1 - P) on an order of `order`
    contracts (PLAN.md section 6)."""
    raw = 0.07 * mult * order * p * (1.0 - p)
    return math.ceil(round(raw * 100, 6)) / 100.0 / order


class Client:
    """GET with retries and a fixed pause after each call. Kalshi's historical endpoints cost 50 of a 600-a-minute
    budget, so they need about 5 s each; this study uses 6 s for them (other studies share the network)."""

    def __init__(self, sleep=2.0):
        self.c = httpx.Client(timeout=60, headers=UA)
        self.sleep = sleep
        self.n = 0

    def get(self, url, params=None, sleep=None):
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
                wait = float(r.headers.get("x-ratelimit-reset") or 5) + 5 + 10 * attempt
                print("429, waiting", round(wait), flush=True)
                time.sleep(wait)
                continue
            if r.status_code in (400, 404, 422):
                print("status", r.status_code, url.split("?")[0][-70:], flush=True)
                time.sleep(pause)
                return None
            print("status", r.status_code, url.split("?")[0][-70:], flush=True)
            time.sleep(10 * (attempt + 1))
        return None
