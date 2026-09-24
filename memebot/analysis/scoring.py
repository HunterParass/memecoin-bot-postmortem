"""Combine market data, trade flow and safety results into a 0-100 score.

Each component is scored 0..1. The total is a weighted average scaled to
100, minus the risk points from the safety report. Every component also
leaves a human-readable reason, so the journal shows why a token scored
the way it did.
"""

from __future__ import annotations

import math

from ..config import ScoringWeights
from ..models import MarketSnapshot, SafetyReport, ScoreCard, Stage
from .flow import FlowFeatures


def clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def band(x: float | None, lo_bad: float, lo_good: float, hi_good: float, hi_bad: float, overshoot: float = 0.3) -> float | None:
    """1.0 inside [lo_good, hi_good], ramps to 0 at lo_bad and to `overshoot` at hi_bad."""
    if x is None:
        return None
    if x <= lo_bad:
        return 0.0
    if x < lo_good:
        return (x - lo_bad) / (lo_good - lo_bad)
    if x <= hi_good:
        return 1.0
    if x >= hi_bad:
        return overshoot
    return 1.0 - (1.0 - overshoot) * (x - hi_good) / (hi_bad - hi_good)


def log_scale(x: float | None, lo: float, hi: float) -> float | None:
    if x is None or x <= 0:
        return None if x is None else 0.0
    return clamp((math.log10(x) - math.log10(lo)) / (math.log10(hi) - math.log10(lo)))


def _avg(parts: list[tuple[float | None, float]]) -> float | None:
    vals = [(v, w) for v, w in parts if v is not None]
    if not vals:
        return None
    return sum(v * w for v, w in vals) / sum(w for _, w in vals)


def score_momentum(s: MarketSnapshot, f: FlowFeatures | None, stage: Stage) -> float | None:
    if stage == Stage.CURVE and f is not None and f.n_trades:
        return band(f.price_change_pct, -20, 15, 150, 400)
    return _avg(
        [
            (band(s.price_change_5m, -12, 2, 25, 70), 0.6),
            (band(s.price_change_1h, -25, 8, 90, 300), 0.4),
        ]
    )


def score_volume_accel(s: MarketSnapshot, f: FlowFeatures | None) -> float | None:
    parts: list[tuple[float | None, float]] = []
    if s.volume_5m is not None and s.volume_1h:
        parts.append((clamp((s.volume_5m * 12 / s.volume_1h - 0.5) / 1.5), 0.6))
    if s.volume_1h is not None and s.volume_6h:
        parts.append((clamp((s.volume_1h * 6 / s.volume_6h - 0.6) / 1.4), 0.4))
    if f is not None and f.n_trades >= 10:
        parts.append((clamp((f.trade_accel - 0.7) / 1.3), 0.5))
    return _avg(parts)


def score_buy_pressure(s: MarketSnapshot, f: FlowFeatures | None) -> float | None:
    parts: list[tuple[float | None, float]] = []
    if s.buys_5m is not None and s.sells_5m is not None and (s.buys_5m + s.sells_5m) >= 5:
        parts.append((clamp((s.buys_5m / max(1, s.sells_5m) - 0.8) / 1.2), 0.5))
    if s.buys_1h is not None and s.sells_1h is not None and (s.buys_1h + s.sells_1h) >= 10:
        parts.append((clamp((s.buys_1h / max(1, s.sells_1h) - 0.8) / 1.0), 0.3))
    if s.net_buyers_1h is not None and s.traders_1h:
        parts.append((clamp(0.5 + s.net_buyers_1h / s.traders_1h), 0.4))
    if f is not None and f.n_trades >= 10:
        parts.append((clamp((f.buy_sell_volume_ratio - 0.8) / 1.7), 0.6))
    return _avg(parts)


def score_organic(s: MarketSnapshot) -> float | None:
    return _avg(
        [
            (None if s.organic_score is None else s.organic_score / 100.0, 0.7),
            (log_scale(s.organic_buyers_1h, 5, 500), 0.3),
        ]
    )


def score_liquidity(s: MarketSnapshot) -> float | None:
    ratio = None
    if s.liquidity_usd and s.market_cap_usd:
        ratio = s.liquidity_usd / s.market_cap_usd
    return _avg(
        [
            (log_scale(s.liquidity_usd, 8_000, 800_000), 0.6),
            (band(ratio, 0.02, 0.08, 0.6, 1.5, overshoot=0.5), 0.4),
        ]
    )


def score_distribution(s: MarketSnapshot, safety: SafetyReport | None) -> float | None:
    top10 = (safety.checks.get("top10_pct") if safety else None)
    return _avg(
        [
            (None if top10 is None else clamp(1.0 - float(top10) / 55.0), 0.5),
            (log_scale(s.holder_count, 50, 20_000), 0.3),
            (band(holder_retention(s), 0.05, 0.4, 2.0, 3.0), 0.4),
        ]
    )


def twitter_link_kind(url: str | None) -> str | None:
    """Classify an X/Twitter link. A profile link is a real presence. A link to someone
    else's tweet is "tweet riding": in Sept 2026 data those graduated 1.1% of the time vs
    9.5% for a profile link and 2.5% for no link at all."""
    if not url:
        return None
    u = url.strip().lower()
    for prefix in ("https://", "http://", "www.", "mobile."):
        u = u.removeprefix(prefix)
    if not (u.startswith("x.com/") or u.startswith("twitter.com/")):
        return "profile" if u.startswith("@") or ("/" not in u and u) else "other"
    parts = [p for p in u.split("/", 1)[1].split("?")[0].split("/") if p]
    if not parts:
        return "other"
    if parts[0] == "i" and len(parts) > 1 and parts[1] == "communities":
        return "community"
    if "status" in parts:
        return "tweet"
    if parts[0] in ("search", "hashtag", "home", "intent", "share"):
        return "other"
    return "profile"


def score_social(socials: dict[str, str]) -> float:
    # Telegram presence had the largest graduation hazard ratio (5.4x) in the 2026 survival study.
    sc = 0.0
    if socials.get("telegram"):
        sc += 0.45
    kind = twitter_link_kind(socials.get("twitter"))
    sc += {"profile": 0.35, "community": 0.25, "other": 0.1, "tweet": -0.15, None: 0.0}[kind]
    if socials.get("website"):
        sc += 0.2
    return clamp(sc)


def holder_retention(s: MarketSnapshot) -> float | None:
    """Holders / 24h traders. 5,000 traders but 200 holders = 96% flippers; 3,000 holders = real conviction."""
    if s.holder_count is None or not s.traders_24h or s.traders_24h < 50:
        return None
    return min(2.0, s.holder_count / s.traders_24h)


def score_flow_quality(f: FlowFeatures | None) -> float | None:
    if f is None or f.n_trades < 5:
        return None
    return _avg(
        [
            (log_scale(f.unique_buyers, 5, 300), 0.35),
            (clamp(1.0 - f.wash_wallet_share * 2.5), 0.2),
            (clamp(1.0 - f.tiny_trade_share * 1.5), 0.15),
            (clamp(1.0 - max(0.0, f.top_buyer_share - 0.1) * 2.5), 0.2),
            (clamp(1.0 - f.drawdown_from_peak_pct / 60.0), 0.1),
        ]
    )


def score_token(
    snap: MarketSnapshot,
    stage: Stage,
    weights: ScoringWeights,
    safety: SafetyReport | None = None,
    flow: FlowFeatures | None = None,
    socials: dict[str, str] | None = None,
    extra: dict[str, float] | None = None,
) -> ScoreCard:
    comps: dict[str, float | None] = {
        "momentum": score_momentum(snap, flow, stage),
        "volume_accel": score_volume_accel(snap, flow),
        "buy_pressure": score_buy_pressure(snap, flow),
        "organic": score_organic(snap),
        "liquidity": None if stage == Stage.CURVE else score_liquidity(snap),
        "distribution": score_distribution(snap, safety),
        "social": score_social({**snap.socials, **(socials or {})}),
        "flow_quality": score_flow_quality(flow),
    }
    if extra:
        comps.update(extra)
    w = weights.model_dump()
    if stage != Stage.CURVE:
        w["social"] = weights.social_graduated
        if w["social"] <= 0:
            comps["social"] = None
    used = {k: v for k, v in comps.items() if v is not None}
    total_w = sum(w[k] for k in used)
    base = 100.0 * sum(v * w[k] for k, v in used.items()) / total_w if total_w else 0.0
    # Tokens with little data can't reach a high score on only one or two components.
    coverage = total_w / sum(v for k, v in w.items() if k in comps)
    if coverage < 0.5:
        base *= 0.5 + coverage
    penalty = safety.risk_points if safety else 0.0
    total = clamp(base - penalty, 0.0, 100.0)

    reasons: list[str] = []
    for k, v in sorted(used.items(), key=lambda kv: kv[1], reverse=True):
        if v >= 0.75:
            reasons.append(f"+{k}")
        elif v <= 0.25:
            reasons.append(f"-{k}")
    if penalty:
        reasons.append(f"-risk({penalty:.0f})")
    return ScoreCard(total=round(total, 1), components={k: round(v, 3) for k, v in used.items()}, reasons=reasons)
