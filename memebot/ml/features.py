"""Turn everything the bot knows about a token into one fixed-order numeric vector.

The same function runs when collecting training rows (outcome tracker) and
when scoring live tokens (MLScorer), so training and serving use identical
features. Missing values become NaN; the gradient-boosting model handles
those natively.
"""

from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any

from ..analysis.flow import FlowFeatures
from ..analysis.scoring import holder_retention, twitter_link_kind
from ..models import Candidate, MarketSnapshot, SafetyReport, ScoreCard, Stage
from ..strategy.strategies import mcap_vs_graduation

NAN = float("nan")

FEATURE_NAMES: list[str] = [
    # lifecycle
    "stage_curve", "stage_migrated", "stage_established", "log_age_h", "hour_sin", "hour_cos",
    "src_migration", "src_new", "src_profile", "src_boost", "src_trending", "src_copytrade",
    # market
    "log_liq", "log_mcap", "liq_mcap_ratio", "log_vol5m", "log_vol1h", "vol_accel_5m_1h", "vol_accel_1h_6h",
    "pc5m", "pc1h", "pc6h", "buy_sell_5m", "buy_sell_1h", "net_buyers_ratio", "log_holders",
    "organic_score", "log_organic_buyers", "curve_progress",
    # socials
    "has_telegram", "has_twitter", "has_website", "n_socials",
    # safety
    "top1_pct", "top10_pct", "creator_pct", "risk_points", "rugcheck_norm", "n_warnings", "dev_initial_buy_pct",
    # creator reputation
    "creator_launches_24h", "creator_launches_total", "creator_graduated", "creator_rugged",
    # trade flow (curve tokens with a trade tape)
    "flow_unique_buyers", "flow_net_sol", "flow_bs_vol_ratio", "flow_top_buyer_share", "flow_wash_share",
    "flow_tiny_share", "flow_early_burst", "flow_sniper_share", "flow_trades_per_min", "flow_drawdown",
    # rule-based score components
    "sc_total", "sc_momentum", "sc_volume_accel", "sc_buy_pressure", "sc_organic", "sc_liquidity",
    "sc_distribution", "sc_social", "sc_flow_quality",
    # added after the Sept 2026 strategy research
    "tw_profile", "tw_tweet", "tw_community", "holder_retention", "fdv_liq_ratio",
    # narrative radar
    "narrative_heat_now", "narrative_heat_launch", "narrative_launches", "narrative_rank",
    # crowd footprints (CROWD_RESEARCH.md)
    "flow_early_exited", "flow_follow_wave", "flow_fast_flip", "flow_repeat_size", "mins_since_migration",
    "filter_edge_count", "top10_edge",
    # real-data round (research/REAL_DATA_RESULTS.md)
    "min_vs_first_price", "mcap_vs_graduation",
]

# Popular default filters in GMGN / Axiom (top-10, dev holding). Launch teams that want the crowd's
# money arrange their numbers to land just under these.
POPULAR_THRESHOLDS = {"top10_pct": (20.0, 30.0), "creator_pct": (5.0, 10.0, 30.0), "dev_initial_buy_pct": (5.0, 10.0)}
EDGE_WIDTH = 3.0


def filter_edges(values: dict[str, float]) -> tuple[float, float]:
    """(how many metrics sit within 3 points under a popular threshold, whether top-10 does)."""
    count, top10 = 0, 0.0
    for key, thresholds in POPULAR_THRESHOLDS.items():
        v = values.get(key)
        if v is None or v != v:
            continue
        if any(t - EDGE_WIDTH <= v < t for t in thresholds):
            count += 1
            if key == "top10_pct":
                top10 = 1.0
    return float(count), top10


def _log(x: float | None) -> float:
    if x is None or x != x:
        return NAN
    return math.log10(max(float(x), 0.0) + 1.0)


def _num(x: Any) -> float:
    try:
        return NAN if x is None else float(x)
    except (TypeError, ValueError):
        return NAN


def _ratio(a: float | None, b: float | None) -> float:
    if a is None or b is None or b == 0:
        return NAN
    return float(a) / float(b)


def extract_features(
    cand: Candidate,
    snap: MarketSnapshot | None,
    now: float,
    safety: SafetyReport | None = None,
    score: ScoreCard | None = None,
    flow: FlowFeatures | None = None,
    reputation: dict | None = None,
) -> dict[str, float]:
    f: dict[str, float] = {n: NAN for n in FEATURE_NAMES}
    st = cand.stage
    f["stage_curve"] = float(st == Stage.CURVE)
    f["stage_migrated"] = float(st == Stage.MIGRATED)
    f["stage_established"] = float(st == Stage.ESTABLISHED)
    hour = datetime.fromtimestamp(now, tz=timezone.utc).hour + datetime.fromtimestamp(now, tz=timezone.utc).minute / 60
    f["hour_sin"], f["hour_cos"] = math.sin(2 * math.pi * hour / 24), math.cos(2 * math.pi * hour / 24)
    src = cand.source or ""
    f["src_migration"] = float("migration" in src)
    f["src_new"] = float(src.endswith(":new"))
    f["src_profile"] = float("profile" in src)
    f["src_boost"] = float("boost" in src)
    f["src_trending"] = float("trending" in src or "organic" in src)
    f["src_copytrade"] = float("copytrade" in src)

    socials = dict(cand.socials)
    if snap is not None:
        socials = {**snap.socials, **socials}
        age = snap.age_hours(now)
        f["log_age_h"] = _log(age)
        f["log_liq"] = _log(snap.liquidity_usd)
        f["log_mcap"] = _log(snap.market_cap_usd)
        f["liq_mcap_ratio"] = _ratio(snap.liquidity_usd, snap.market_cap_usd)
        f["log_vol5m"] = _log(snap.volume_5m)
        f["log_vol1h"] = _log(snap.volume_1h)
        f["vol_accel_5m_1h"] = _ratio(None if snap.volume_5m is None else snap.volume_5m * 12, snap.volume_1h)
        f["vol_accel_1h_6h"] = _ratio(None if snap.volume_1h is None else snap.volume_1h * 6, snap.volume_6h)
        f["pc5m"], f["pc1h"], f["pc6h"] = _num(snap.price_change_5m), _num(snap.price_change_1h), _num(snap.price_change_6h)
        f["buy_sell_5m"] = _ratio(snap.buys_5m, max(1, snap.sells_5m or 0) if snap.buys_5m is not None else None)
        f["buy_sell_1h"] = _ratio(snap.buys_1h, max(1, snap.sells_1h or 0) if snap.buys_1h is not None else None)
        f["net_buyers_ratio"] = _ratio(snap.net_buyers_1h, snap.traders_1h)
        f["log_holders"] = _log(snap.holder_count)
        f["organic_score"] = _num(snap.organic_score)
        f["log_organic_buyers"] = _log(snap.organic_buyers_1h)
        f["curve_progress"] = _num(snap.curve_progress)
    f["has_telegram"] = float(bool(socials.get("telegram")))
    f["has_twitter"] = float(bool(socials.get("twitter")))
    f["has_website"] = float(bool(socials.get("website")))
    f["n_socials"] = f["has_telegram"] + f["has_twitter"] + f["has_website"]
    kind = twitter_link_kind(socials.get("twitter"))
    f["tw_profile"], f["tw_tweet"], f["tw_community"] = float(kind == "profile"), float(kind == "tweet"), float(kind == "community")
    if snap is not None:
        hr = holder_retention(snap)
        f["holder_retention"] = NAN if hr is None else hr
        f["fdv_liq_ratio"] = _ratio(snap.fdv_usd or snap.market_cap_usd, snap.liquidity_usd)
    for k, v in (cand.extra.get("narrative") or {}).items():
        if k in f:
            f[k] = _num(v)

    if safety is not None:
        c = safety.checks
        f["top1_pct"] = _num(c.get("top1_pct"))
        f["top10_pct"] = _num(c.get("top10_pct", c.get("jup_top_holders_pct")))
        f["creator_pct"] = _num(c.get("creator_pct"))
        f["risk_points"] = float(safety.risk_points)
        f["rugcheck_norm"] = _num(c.get("rugcheck_score_normalised"))
        f["n_warnings"] = float(len(safety.warnings))
        f["creator_launches_24h"] = _num(c.get("creator_launches_24h"))
    f["dev_initial_buy_pct"] = _num(cand.dev_initial_buy_pct)
    if reputation:
        f["creator_launches_total"] = _num(reputation.get("launches"))
        f["creator_graduated"] = _num(reputation.get("graduated"))
        f["creator_rugged"] = _num(reputation.get("rugged"))
    elif safety is not None:
        f["creator_launches_total"] = _num(safety.checks.get("creator_launches_total"))
        f["creator_graduated"] = _num(safety.checks.get("creator_graduated"))
        f["creator_rugged"] = _num(safety.checks.get("creator_rugged"))

    if flow is not None and flow.n_trades:
        f["flow_unique_buyers"] = _log(flow.unique_buyers)
        f["flow_net_sol"] = float(flow.net_sol)
        f["flow_bs_vol_ratio"] = min(20.0, float(flow.buy_sell_volume_ratio))
        f["flow_top_buyer_share"] = float(flow.top_buyer_share)
        f["flow_wash_share"] = float(flow.wash_wallet_share)
        f["flow_tiny_share"] = float(flow.tiny_trade_share)
        f["flow_early_burst"] = float(flow.early_burst_buyers)
        f["flow_sniper_share"] = float(flow.sniper_ring_share)
        f["flow_trades_per_min"] = float(flow.trades_per_min)
        f["flow_drawdown"] = float(flow.drawdown_from_peak_pct)
        f["flow_early_exited"] = _num(flow.early_exited_share)
        f["flow_follow_wave"] = float(flow.follow_wave)
        f["flow_fast_flip"] = float(flow.fast_flip_share)
        f["flow_repeat_size"] = float(flow.repeat_size_share)
    migrated = cand.migrated_at or (snap.pair_created_at if snap is not None and st == Stage.MIGRATED else None)
    if migrated:
        f["mins_since_migration"] = max(0.0, (now - migrated) / 60.0)
    f["filter_edge_count"], f["top10_edge"] = filter_edges(f)
    f["min_vs_first_price"] = _num(cand.extra.get("min_vs_first_price"))
    if snap is not None and st != Stage.CURVE:
        f["mcap_vs_graduation"] = _num(mcap_vs_graduation(snap))

    if score is not None:
        f["sc_total"] = float(score.total)
        for k, v in score.components.items():
            key = f"sc_{k}"
            if key in f:
                f[key] = float(v)
    return f


def to_vector(features: dict[str, float]) -> list[float]:
    return [features.get(n, NAN) for n in FEATURE_NAMES]
