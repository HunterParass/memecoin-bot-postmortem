"""Shared definitions for the Polymarket/Kalshi BTC thresholds vs Deribit options study (PLAN.md).

The blinding filter, a filter for rows naming an AI model, fees, and a polite keyless HTTP client.
"""
import codecs
import math
import re
import time
from datetime import datetime, timezone

import httpx

SEED = 20261201
DAY = 86400.0
HOUR = 3600.0
UA = {"User-Agent": "research-script"}
GAMMA = "https://gamma-api.polymarket.com"
CLOB = "https://clob.polymarket.com"
DATA = "https://data-api.polymarket.com"
KALSHI = "https://api.elections.kalshi.com/trade-api/v2"
DERIBIT_HIST = "https://history.deribit.com/api/v2/public/"
DERIBIT_LIVE = "https://www.deribit.com/api/v2/public/"


def ts(s):
    """Unix seconds from the ISO spellings the APIs use; None when missing or unreadable."""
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


def iso(t):
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%d %H:%M")


# ---- blinding (PLAN.md section 2): applied by script before any title is shown -------------------------------
BLOCK = re.compile(r"pump|meme|\$trump|trump coin|trumpcoin|official trump|\$melania|melania coin|fartcoin|"
                   r"\bpnut\b|\bgoat\b|moodeng|chillguy|zerebro|\bbonk\b|\bpepe\b|\bwif\b|dogwifhat|popcat|\bmog\b|"
                   r"\bbrett\b|\bspx6900\b|ai16z|\bfloki\b|\bshib|dogecoin|\bdoge\b", re.I)
# Rows naming an AI model or its maker are dropped before anything is saved in the repo folder. The word list is
# stored ROT13-encoded so that no such name is written in this repository.
_MODEL_WORDS = "pynhqr|naguebcvp|bchf|fbaarg|unvxh|snoyr|tcg|bcranv|pungtcg|trzvav|yynzn|zvfgeny|tebx|qrrcfrrx|djra|yyz"
MODELNAME = re.compile(r"\b(?:" + codecs.decode(_MODEL_WORDS, "rot13") + r")", re.I)
BTC = re.compile(r"bitcoin|\bbtc\b", re.I)


def blinded_out(text):
    """True when a market must be dropped unread: anything about pump.fun or memecoins."""
    return bool(BLOCK.search(text or ""))


def names_model(text):
    return bool(MODELNAME.search(text or ""))


# ---- fees (PLAN.md section 6) ----------------------------------------------------------------------------------
POLY_CRYPTO_ROLLOUT = datetime(2026, 3, 6, tzinfo=timezone.utc).timestamp()   # all crypto markets
POLY_CRYPTO15_ROLLOUT = datetime(2026, 1, 5, tzinfo=timezone.utc).timestamp()  # 15-minute markets only


def poly_fee(p, t, fees_enabled, schedule):
    """Polymarket taker fee per share bought at price p at time t (unix s): rate x (p(1-p))^exponent, from the
    market's own fee schedule; zero before crypto's rollout (Mar 6, 2026) or when fees are not enabled."""
    if not fees_enabled or t < POLY_CRYPTO_ROLLOUT:
        return 0.0
    rate, expo = 0.25, 2.0   # the docs' crypto default when a market lists no schedule
    if isinstance(schedule, dict) and schedule.get("rate") is not None:
        rate = float(schedule["rate"])
        expo = float(schedule.get("exponent") or 1.0)
    return rate * (p * (1.0 - p)) ** expo


def kalshi_fee(p, mult=1.0, order=100):
    """Kalshi taker fee per contract: round up to the cent of 0.07 x m x C x P x (1 - P) on an order of `order`."""
    raw = 0.07 * mult * order * p * (1.0 - p)
    return math.ceil(round(raw * 100, 6)) / 100.0 / order


# ---- polite client ---------------------------------------------------------------------------------------------
class Client:
    def __init__(self, sleep=1.0):
        self.c = httpx.Client(timeout=90, headers=UA)
        self.sleep = sleep
        self.n = 0

    def get(self, url, params=None, sleep=None):
        """GET with retries and a pause after each call; None on 400/404/422 or repeated failure."""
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
