"""Tests for the changes driven by STRATEGY_RESEARCH.md."""

import pytest

from memebot.analysis.reputation import CreatorRep
from memebot.analysis.safety import SafetyInputs, evaluate_safety
from memebot.analysis.scoring import holder_retention, score_distribution, score_social, twitter_link_kind
from memebot.backtest.candles import BaseBreakoutRule, PoolHistory, backtest_pools, load_dir
from memebot.cli import main
from memebot.config import Config, ExitConfig, SafetyConfig
from memebot.models import Stage

from .conftest import make_candidate, make_snapshot
from .test_engine import make_engine
from .test_inspector import FakeJupiter, FakeRpc
from memebot.analysis.flow import CreatorRegistry
from memebot.analysis.safety import SafetyInspector
from memebot.data.jupiter import parse_order
from memebot.portfolio.exits import trailing_distance, volatility_5m_pct


@pytest.mark.parametrize("url,kind", [
    ("https://x.com/coolcoin", "profile"),
    ("https://twitter.com/coolcoin?s=21", "profile"),
    ("https://x.com/elonmusk/status/1790000000000", "tweet"),
    ("x.com/i/communities/1234567", "community"),
    ("https://x.com/search?q=coin", "other"),
    ("@coolcoin", "profile"),
    (None, None),
])
def test_twitter_link_kind(url, kind):
    assert twitter_link_kind(url) == kind


def test_tweet_riding_scores_below_no_link():
    tg = {"telegram": "https://t.me/x"}
    assert score_social({**tg, "twitter": "https://x.com/a/status/1"}) < score_social(tg)
    assert score_social({"twitter": "https://x.com/a"}) > score_social({"twitter": "https://x.com/i/communities/9"})
    tweet = {"twitter": "https://x.com/a/status/1"}
    rep = evaluate_safety(SafetyInputs(mint="M", stage=Stage.CURVE, socials=tweet), SafetyConfig())
    assert any("tweet-riding" in w for w in rep.warnings)
    # after graduation a tweet link did no worse than a profile link in real outcomes
    rep = evaluate_safety(SafetyInputs(mint="M", stage=Stage.MIGRATED, socials=tweet), SafetyConfig())
    assert not any("tweet-riding" in w for w in rep.warnings)


def test_holder_retention_rewards_holders_over_flippers():
    flippers = make_snapshot(holder_count=200, traders_24h=5000)
    holders = make_snapshot(holder_count=3000, traders_24h=5000)
    assert holder_retention(flippers) == pytest.approx(0.04)
    assert score_distribution(holders, None) > score_distribution(flippers, None)
    assert holder_retention(make_snapshot(traders_24h=10)) is None  # too few traders to judge


def test_market_manipulation_and_fragility_checks():
    cfg = SafetyConfig()
    fragile = evaluate_safety(SafetyInputs(mint="M", stage=Stage.MIGRATED,
                                           snapshot=make_snapshot(fdv_usd=5_000_000, liquidity_usd=50_000)), cfg)
    assert any("FDV is 100x" in r for r in fragile.hard_fails)
    lpi = evaluate_safety(SafetyInputs(mint="M", stage=Stage.MIGRATED,
                                       snapshot=make_snapshot(price_change_5m=40, buys_5m=3)), cfg)
    assert any("thin-pool inflation" in w for w in lpi.warnings)
    wash = evaluate_safety(SafetyInputs(mint="M", stage=Stage.MIGRATED,
                                        snapshot=make_snapshot(volume_1h=500_000, volume_6h=300_000, organic_score=10)), cfg)
    assert any("wash" in w for w in wash.warnings)
    curve = evaluate_safety(SafetyInputs(mint="M", stage=Stage.CURVE,
                                         snapshot=make_snapshot(fdv_usd=5_000_000, liquidity_usd=50_000)), cfg)
    assert not any("FDV" in r for r in curve.hard_fails)  # curve depth is virtual; ratio doesn't apply


def test_serial_deployer_penalty_scales():
    pts = []
    for launches in (1, 4, 12):
        rep = evaluate_safety(SafetyInputs(mint="M", reputation=CreatorRep("d", launches=launches)), SafetyConfig())
        pts.append(rep.risk_points)
    assert pts[0] < pts[1] < pts[2]


async def test_round_trip_pretrade_at_position_size():
    class RoundTripJup(FakeJupiter):
        def __init__(self, sell_back_lamports):
            super().__init__()
            self.sell_back = sell_back_lamports

        async def order(self, in_mint, out_mint, amount, taker=None, slippage_bps=None):
            if in_mint.startswith("So111"):
                return parse_order({"requestId": "b", "outAmount": "1000000", "inAmount": str(amount)})
            return parse_order({"requestId": "s", "outAmount": str(self.sell_back), "inAmount": str(amount)})

    cand = make_candidate("M", Stage.MIGRATED)
    ok_insp = SafetyInspector(SafetyConfig(), FakeRpc(), RoundTripJup(470_000_000), None, CreatorRegistry())
    assert (await ok_insp.pretrade_check(cand, make_snapshot("M"), 0.5))[0]  # 6% round trip
    bad_insp = SafetyInspector(SafetyConfig(), FakeRpc(), RoundTripJup(400_000_000), None, CreatorRegistry())
    ok, why = await bad_insp.pretrade_check(cand, make_snapshot("M"), 0.5)
    assert not ok and "loses 20.0%" in why
    trap = SafetyInspector(SafetyConfig(), FakeRpc(), RoundTripJup(0), None, CreatorRegistry())
    ok, why = await trap.pretrade_check(cand, make_snapshot("M"), 0.5)
    assert not ok and "honeypot" in why


async def test_engine_passes_position_size_to_pretrade():
    eng, market, clock = make_engine()
    await eng.add_candidate(make_candidate("GOOD"))
    await eng.evaluate_once()
    clock.advance(25)
    await eng.evaluate_once()
    [p] = eng.portfolio.open_positions()
    assert market.last_pretrade_size == pytest.approx(p.entry_sol - eng.costs.fixed_cost_sol(), rel=0.01)


def test_volatility_adaptive_trailing():
    calm = [(i * 5.0, 1.0 + 0.001 * (-1) ** i) for i in range(40)]
    wild = [(i * 5.0, 1.0 + 0.05 * (-1) ** i) for i in range(40)]
    v_calm, v_wild = volatility_5m_pct(calm), volatility_5m_pct(wild)
    assert v_calm < v_wild
    cfg = ExitConfig(trailing_vol_mult=3.0, min_trailing_distance_pct=10, trailing_vol_max_pct=35)
    assert trailing_distance(cfg, 20, v_calm) == 10          # floor
    assert trailing_distance(cfg, 20, v_wild) == 35          # cap
    assert trailing_distance(ExitConfig(), 20, v_wild) == ExitConfig().trailing_distance_pct  # off by default


def _candles(closes, vol=2_000.0, start=1_790_000_000):
    out, prev = [], closes[0]
    for i, c in enumerate(closes):
        out.append([start + 60 * i, prev, max(prev, c) * 1.002, min(prev, c) * 0.998, c, vol])
        prev = c
    return out


def test_base_breakout_rule(tmp_path):
    rule = BaseBreakoutRule()
    # run up, then a tight base: qualifies
    base = [1.0 + 0.02 * i for i in range(30)] + [1.6 + 0.005 * (i % 3) for i in range(20)]
    c = _candles(base)
    assert rule.signal(c, len(c) - 1)
    # spiking right now: 15m trend > 1.25x -> no
    spike = [1.0] * 40 + [1.0 * 1.03 ** i for i in range(15)]
    assert not rule.signal(_candles(spike), 54)
    # collapsed from the peak: < 60% of credible peak -> no
    dumped = [1.0 + 0.1 * i for i in range(20)] + [1.2] * 30
    assert not rule.signal(_candles(dumped), 49)
    PoolHistory("P", "P", None, None, 500_000, c + _candles([1.62 * 1.01 ** i for i in range(60)],
                start=c[-1][0] + 60)).save(tmp_path / "p.json")
    res = backtest_pools(load_dir(tmp_path), Config(), rule)
    assert res.rule.trades >= 1
    assert main(["backtest", "--dir", str(tmp_path), "--rule", "base"]) == 0
