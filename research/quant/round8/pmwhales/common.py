"""Shared definitions for the Polymarket whale-copy study (PLAN.md): dates, blinding filter, fees, spreads."""
import re
from datetime import datetime, timezone

SEED = 20261130
DAY = 86400


def utc(y, m, d=1):
    return int(datetime(y, m, d, tzinfo=timezone.utc).timestamp())


FEED_STOP = utc(2023, 12, 1)  # walk the feed back to here
FLOOR = 5000.0  # dollars: the feed's size floor
LARGE = 25000.0  # T4's large-bet line
CAP = 10  # signals a wallet a month a rule
POOL = 1000
TOP = 20
MIN_MARKETS = 50  # rule B
MIN_VOLUME = 250000.0  # rule B
CUTOFF = utc(2026, 11, 25)  # last copy window ends here


def month_starts(y0, m0, y1, m1):
    out, y, m = [], y0, m0
    while (y, m) <= (y1, m1):
        out.append(utc(y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


SELECTION_DATES = month_starts(2024, 4, 2026, 11)
TEST_START = utc(2025, 12, 1)


def window_end(d):
    """End of D's copy window: the next 1st of the month, or the cutoff for the last one."""
    i = SELECTION_DATES.index(d)
    return SELECTION_DATES[i + 1] if i + 1 < len(SELECTION_DATES) else CUTOFF


def period(d):
    return "test" if d >= TEST_START else "fit"


# Blinding: markets about pump.fun or memecoins are dropped on download (PLAN.md section 1).
_WORDS = ["pump.fun", "pumpfun", "pump-fun", "pump fun", "memecoins?", "meme coins?", "meme-coins?", "fartcoin",
          "pnut", "goatseus", "moodeng", "chillguy", "chill guy", "zerebro", "griffain", "fwog", "michi", "retardio",
          "useless coin", "pump token", r"\$pump", "bonk", "dogwifhat", "wif", "popcat", "pengu", "trumpcoin",
          "trump coin", r"\$trump", r"\$melania", "ai16z", "spx6900", "gigachad"]
_BLIND = re.compile(r"(?<![a-z0-9])(" + "|".join(w if w.startswith("\\") else w.replace(".", r"\.") for w in _WORDS)
                    + r")(?![a-z0-9])", re.I)


def blinded(*texts):
    """True if any text mentions pump.fun or a memecoin (whole words, any case)."""
    return any(t and _BLIND.search(t) for t in texts)


def fee_rate(tags, title=""):
    """Polymarket's taker fee rate today by tags, first match (PLAN.md section 5)."""
    tags = set(tags or [])
    if "Sports" in tags:
        return 0.05
    if "Elections" in tags:
        return 0.05
    if "Geopolitics" in tags:
        return 0.0
    if "Politics" in tags:
        return 0.01
    if "Crypto" in tags:
        t = (title or "").lower()
        if ("bitcoin" in t or "btc" in t) and "up or down" in t and re.search(r"\d{1,2}:\d{2}", t):
            return 0.05  # BTC 5- and 15-minute up/down
        return 0.01
    if tags & {"Finance", "Tech"}:
        return 0.05
    if tags & {"Economy", "Economics", "Culture", "Pop Culture", "Weather", "Mentions"}:
        return 0.01
    return 0.05


def category(tags):
    return "sports" if "Sports" in set(tags or []) else "nonsports"


_DIST = [0.02, 0.05, 0.10, 0.20, 0.35, 0.50001]
_HALF = [  # cents, columns: $10k-100k, $100k-1M, over $1M (round 5's snapshot, Nov 30, 2026)
    (0.30, 0.15, 0.05), (0.95, 0.55, 0.20), (1.50, 0.95, 1.00), (1.45, 0.55, 1.00), (1.50, 0.50, 1.00),
    (1.50, 0.50, 1.50)]


def half_spread(p, volume):
    """Half-spread in price units for a mid p and lifetime volume (PLAN.md section 5)."""
    dist = min(p, 1 - p)
    row = next(i for i, x in enumerate(_DIST) if dist < x)
    col = 0 if (volume or 0) < 100_000 else (1 if volume < 1_000_000 else 2)
    return _HALF[row][col] / 100.0


def net_return(payout, mid, rate, volume, spread_mult=1.0, fees=True):
    """Net return of $1 put into a copy bought at mid + half-spread and held to the payout."""
    q = mid + spread_mult * half_spread(mid, volume)
    q = min(q, 0.999)
    f = rate * (1 - q) if fees else 0.0
    return payout / (q * (1 + f)) - 1


def short(w):
    return w[:6] + ".." + w[-4:]
