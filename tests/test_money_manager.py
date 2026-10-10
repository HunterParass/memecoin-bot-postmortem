"""The money manager (Ideas #292): grow the trading bankroll with its own profits up to a target ("auto": the
bankroll where one BOOST trade reaches its best size), then bank everything above it."""

import argparse

import pytest

from memebot.config import Config, load_config
from memebot.portfolio import capacity
from memebot.portfolio.store import Store
from memebot.portfolio.vault import ProfitVault


def test_price_impact_and_the_best_size_follow_the_curve_and_pool_depth():
    k = capacity.impact_per_sol()
    assert k == pytest.approx(1 / 108.5 + 1 / 90, rel=0.01)          # ~2% of a trade per SOL of size
    best = capacity.optimal_size_sol(4.0)
    assert best == pytest.approx(0.04 / (2 * k))                      # ~1 SOL at a 4% edge
    assert capacity.profit_per_trade_sol(best, 4.0) > capacity.profit_per_trade_sol(best * 1.5, 4.0)
    assert capacity.profit_per_trade_sol(2 * best, 4.0) == pytest.approx(0.0, abs=1e-12)   # twice it pays nothing
    assert capacity.optimal_size_sol(-1.0) == 0.0


def test_the_auto_target_is_the_bankroll_where_a_trade_reaches_its_best_size():
    cfg = Config()
    assert capacity.compound_target_sol(cfg, 0.8) is None              # off by default
    cfg.money_manager.enabled = True
    frac = capacity.position_fraction(cfg)
    assert frac == pytest.approx(0.05)                                 # 1.5% risk at a 30% sizing stop
    assert capacity.compound_target_sol(cfg, 0.8) == pytest.approx(capacity.optimal_size_sol(4.0) / 0.05)
    cfg.money_manager.target_sol = 3.0
    assert capacity.compound_target_sol(cfg, 0.8) == 3.0               # your own number
    assert capacity.compound_target_sol(cfg, 5.0) == 5.0               # never below the start
    cfg.risk.max_position_sol = 0.5
    cfg.money_manager.target_sol = "auto"
    assert capacity.compound_target_sol(cfg, 0.8) == pytest.approx(0.5 / 0.05)   # the hard size cap binds first
    assert capacity.size_cap_sol(cfg) == pytest.approx(capacity.optimal_size_sol(4.0))
    assert "growing" in capacity.summary_line(cfg, 2.0, 0.8) and "reached" in capacity.summary_line(cfg, 11.0, 0.8)


def test_the_vault_banks_nothing_below_the_target_and_everything_above_it():
    v = ProfitVault(Config().profit_sweep, Store(":memory:"))
    v.on_close(0.5)                                                    # the usual 50% of a profit queued
    assert v.sweep_amount(1.3, 0.8, 1.3, 0.05) == pytest.approx(0.25)  # money manager off: half the profit
    assert v.sweep_amount(1.3, 0.8, 1.3, 0.05, compound_target_sol=19.7) == 0.0   # growing: keep it all
    assert v.sweep_amount(20.5, 0.8, 20.5, 0.05, compound_target_sol=19.7) == pytest.approx(0.8)
    assert v.sweep_amount(20.5, 0.8, 0.5, 0.05, compound_target_sol=19.7) == pytest.approx(0.43)  # cash in trades
    assert v.sweep_amount(19.75, 0.8, 19.75, 0.05, compound_target_sol=19.7) == 0.0  # under min_sweep_sol


def test_a_boost_trade_is_capped_at_the_best_size():
    from memebot.models import MarketSnapshot, Signal, Stage
    from memebot.risk.manager import RiskManager

    cfg = Config()
    rm = RiskManager(cfg.risk)
    snap = MarketSnapshot(mint="M", ts=0.0, price_sol=1e-7, price_usd=1e-5, liquidity_usd=1e9)
    sig = Signal(mint="M", symbol="m", strategy="boost", score=100.0, expected_move_pct=60.0, reason="t",
                 stage=Stage.CURVE, snapshot=snap, ts=0.0)
    size, _ = rm.size_position(sig, 100.0, 100.0, 30.0, 1.0, 100.0)
    assert size == pytest.approx(cfg.risk.max_position_sol)            # 5% of 100 SOL, capped at 2 SOL
    size, why = rm.size_position(sig, 100.0, 100.0, 30.0, 1.0, 100.0, cap_sol=0.98)
    assert size == pytest.approx(0.98) and why == "best size"


def test_memebot_set_switches_the_money_manager_on(tmp_path):
    from memebot.cli import cmd_set

    cfg = tmp_path / "config.yaml"
    cfg.write_text(open("config.example.yaml", encoding="utf-8").read(), encoding="utf-8")
    assert cmd_set(argparse.Namespace(config=str(cfg), pairs=["money_manager.enabled=true"])) == 0
    assert load_config(cfg).money_manager.enabled and load_config(cfg).money_manager.target_sol == "auto"
    assert cmd_set(argparse.Namespace(config=str(cfg), pairs=["money_manager.target_sol=25"])) == 0
    assert load_config(cfg).money_manager.target_sol == 25.0
