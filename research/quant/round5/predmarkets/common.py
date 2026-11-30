"""Shared definitions for the prediction-market study (PLAN.md): dates, categories, fee rates, the split."""
import json
from datetime import datetime, timezone

SEED = 20261130
FIT_END = datetime(2025, 12, 1, tzinfo=timezone.utc).timestamp()  # fit: E before this; test: E on or after
STUDY_START = datetime(2023, 1, 1, tzinfo=timezone.utc).timestamp()
STUDY_END = datetime(2026, 11, 26, tzinfo=timezone.utc).timestamp()
DAY = 86400.0
HOUR = 3600.0

POLITICS_TAGS = {"Politics", "Elections", "Geopolitics", "World"}
OLD_CATEGORY = {"Sports": "sports", "Crypto": "crypto", "NFTs": "crypto", "US-current-affairs": "politics",
                "Politics": "politics", "Global Politics": "politics", "Ukraine & Russia": "politics"}


def ts(s):
    """Unix seconds from Gamma's several timestamp spellings ('2025-06-01T12:00:00Z', '2025-03-14 13:53:31+00')."""
    if not s:
        return None
    s = str(s).strip().replace(" ", "T")
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    elif s.endswith("+00"):
        s = s + ":00"
    try:
        d = datetime.fromisoformat(s)
    except ValueError:
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d.timestamp()


def category(tags, old):
    tags = set(tags or [])
    if "Sports" in tags or OLD_CATEGORY.get((old or "").strip()) == "sports":
        return "sports"
    if tags & POLITICS_TAGS or OLD_CATEGORY.get((old or "").strip()) == "politics":
        return "politics"
    if "Crypto" in tags or OLD_CATEGORY.get((old or "").strip()) == "crypto":
        return "crypto"
    return "other"


def fee_rate(tags):
    """Polymarket's taker fee rate today by tags, first match (PLAN.md section 6)."""
    tags = set(tags or [])
    for names, rate in ((("Sports",), 0.05), (("Elections",), 0.05), (("Geopolitics",), 0.0),
                        (("Politics",), 0.01), (("Crypto",), 0.01), (("Finance", "Tech"), 0.05),
                        (("Economy", "Economics", "Culture", "Pop Culture", "Weather", "Mentions"), 0.01)):
        if tags & set(names):
            return rate
    return 0.05


def winner(outcome_prices):
    """0 if the first outcome won, 1 if the second, None if not a clean 0/1 resolution."""
    try:
        p = [float(x) for x in json.loads(outcome_prices)]
    except (TypeError, ValueError):
        return None
    if len(p) != 2:
        return None
    if p[0] >= 0.99 and p[1] <= 0.01:
        return 0
    if p[1] >= 0.99 and p[0] <= 0.01:
        return 1
    return None
