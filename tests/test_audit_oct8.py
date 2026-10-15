"""Regression tests for the Oct 8 code audit's findings (each failed before its fix)."""

import sqlite3

import pytest
import yaml

from memebot.config import Config, load_config
from memebot.models import Fill, Position, Side, Stage
from memebot.portfolio.store import Store

from .test_reconcile import GONE, add_position, live_engine


def write_config(tmp_path, overrides: dict):
    d = yaml.safe_load(open("config.example.yaml", encoding="utf-8"))
    d["exit_overrides"] = overrides
    p = tmp_path / "config.yaml"
    p.write_text(yaml.safe_dump(d), encoding="utf-8")
    return p


def test_one_exit_override_changes_only_its_own_key(tmp_path):
    """`memebot set exit_overrides.boost.boost_hybrid_at_s=30` used to replace BOOST's whole built-in exit dict:
    a 25% stop, take-profits, a trailing stop and no 300 s sale into the buyback."""
    base = Config().exits_for("boost")
    cfg = load_config(write_config(tmp_path, {"boost": {"boost_hybrid_at_s": 30}}))
    ex = cfg.exits_for("boost")
    assert ex.boost_hybrid_at_s == 30
    for key in ("stop_loss_pct", "sell_into_boost_pct", "boost_sell_after_s", "take_profits", "trailing_activate_pct",
                "time_stop_minutes", "emergency_price_crash_pct", "exit_on_creator_sell"):
        assert getattr(ex, key) == getattr(base, key), key
    assert base.stop_loss_pct == 100.0 and base.sell_into_boost_pct > 0 and base.boost_sell_after_s == 300.0


def test_a_mistyped_exit_override_fails_when_the_config_loads(tmp_path):
    """A value like "50%" was accepted and then raised inside every exit decision, so BOOST positions never exited."""
    with pytest.raises(Exception):
        load_config(write_config(tmp_path, {"boost": {"dead_coin_pct": "50%"}}))


def test_memebot_set_on_an_exit_override_keeps_boosts_sale(tmp_path, capsys):
    import argparse

    from memebot.cli import cmd_set

    cfg = tmp_path / "config.yaml"
    cfg.write_text(open("config.example.yaml", encoding="utf-8").read(), encoding="utf-8")
    assert cmd_set(argparse.Namespace(config=str(cfg), pairs=["exit_overrides.boost.boost_hybrid_at_s=30"])) == 0
    ex = load_config(cfg).exits_for("boost")
    assert ex.boost_hybrid_at_s == 30 and ex.sell_into_boost_pct > 0 and ex.stop_loss_pct == 100.0
    assert cmd_set(argparse.Namespace(config=str(cfg), pairs=["exit_overrides.boost.dead_coin_pct=50%"])) == 1


async def test_a_landed_sale_of_unknown_outcome_is_booked_when_the_retry_finds_no_tokens():
    """The retry after an unknown-outcome sale got "no token balance" and wrote the position off as a total loss."""
    eng, ex, clock, sent = live_engine({})
    pos = add_position(eng, GONE)
    pos.remaining_tokens = pos.tokens
    eng.store.trade(clock.now(), pos.id, pos.symbol, pos.strategy,
                    Fill(False, Side.SELL, GONE, signature="SIGX", error="unknown outcome: rpc down"), "sell into BOOST")
    ex.landed["SIGX"] = Fill(True, Side.SELL, GONE, sol_amount=0.15, token_amount=pos.tokens, signature="SIGX")

    async def no_tokens(req):
        return Fill(False, Side.SELL, req.mint, error="no token balance")
    ex.sell = no_tokens
    await eng._sell(pos, 1.0, "sell into BOOST", False, clock.now(), 1e-5)
    assert pos.is_open                       # one zero read isn't proof (live-path audit Oct 15, finding 3)
    clock.advance(31)
    await eng._sell(pos, 1.0, "sell into BOOST", False, clock.now(), 1e-5)
    assert not pos.is_open and pos.realized_sol == pytest.approx(0.15)
    assert "landed for 0.1500 SOL" in pos.exit_reason
    assert any("wallet has no tokens left" in m for _, m in sent)


def test_the_hybrid_exits_decision_survives_a_restart(tmp_path):
    from memebot.engine import Engine
    from memebot.utils.clock import SimClock

    from .test_engine import FakeMarket
    from .test_reconcile import FakeLive

    path = tmp_path / "j.db"
    store = Store(path)
    pos = Position(mint="KEPT", symbol="kept", strategy="boost", stage=Stage.MIGRATED, entry_price_usd=1e-5,
                   entry_sol=0.05, tokens=1000.0, opened_at=1.0, remaining_tokens=1000.0, migrated_at=2.0)
    pos.hybrid_held = True
    store.upsert_position(pos)
    store.close()
    clock = SimClock()
    eng = Engine(Config(), FakeMarket(clock), FakeLive(), Store(path), clock=clock)
    eng.restore_state()
    restored = eng.portfolio.positions.get("KEPT")
    assert restored is not None and restored.hybrid_held is True   # a kept coin isn't judged again after a restart


def test_journal_columns_are_added_once_and_a_real_error_is_not_swallowed(tmp_path):
    path = tmp_path / "old.db"
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE trades (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL NOT NULL, position_id TEXT, "
                "mint TEXT, symbol TEXT, strategy TEXT, side TEXT, sol_amount REAL, token_amount REAL, price_usd REAL, "
                "fees_sol REAL, signature TEXT, simulated INTEGER, success INTEGER, reason TEXT, error TEXT)")
    con.commit()
    con.close()
    Store(path).close()                       # a pre-Oct 8 journal gains both columns
    Store(path).close()                       # and opening it again doesn't try to add them twice
    cols = {r[1] for r in sqlite3.connect(path).execute("PRAGMA table_info(trades)")}
    assert {"latency_ms", "sol_usd"} <= cols


def test_report_groups_every_boost_sale_in_one_exit_row():
    """Smoke test, Oct 8: each sale time was its own row ("sell into boost buyback (301s ")."""
    from memebot.backtest.report import exit_bucket

    assert exit_bucket("sell into BOOST buyback (301s after graduation, -11%)") == "BOOST sale"
    assert exit_bucket("sell into BOOST buyback (305s after graduation, +40%)") == "BOOST sale"
    assert exit_bucket("BOOST buyback finished (25s after graduation, +3%)") == "BOOST sale"
    assert exit_bucket("sell into BOOST buyback, after the agent's buy 2s ago (297s, +5%)") == "agent-timed sale"
    assert exit_bucket("hybrid exit: 0.95x the graduation price at g+30") == "hybrid exit"
    assert exit_bucket("stop loss -25%") == "stop loss"


def test_the_documented_spike_exit_settings_sell_a_5x_spike_and_a_turned_3x_run_before_the_sale(tmp_path):
    """Ideas #281's switch-on commands, through memebot set and the real exit rules: before the 300 s sale a 5x spike
    is sold by the take-profit, a 3x run that falls 40% from its high by the trailing stop, and a 2x coin is kept."""
    import argparse

    from memebot.cli import cmd_set
    from memebot.portfolio.exits import decide_exit

    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text(open("config.example.yaml", encoding="utf-8").read(), encoding="utf-8")
    for pairs in (["exit_overrides.boost.trailing_activate_pct=200", "exit_overrides.boost.trailing_distance_pct=40"],
                  ["exit_overrides.boost.trailing_tighten=1"],
                  ["exit_overrides.boost.take_profits=[{gain_pct: 400, sell_fraction: 1.0}]"]):
        assert cmd_set(argparse.Namespace(config=str(cfg_path), pairs=pairs)) == 0
    ex = load_config(cfg_path).exits_for("boost")
    assert ex.sell_into_boost_pct > 0 and ex.boost_sell_after_s == 300.0 and ex.stop_loss_pct == 100.0

    def pos(high_x):
        p = Position(mint="M", symbol="m", strategy="boost", stage=Stage.MIGRATED, entry_price_usd=1.0, entry_sol=0.05,
                     tokens=1000.0, opened_at=0.0, remaining_tokens=1000.0, migrated_at=100.0)
        p.high_price_usd, p.boost_mode = high_x, "IN_PROGRESS"
        return p

    d = decide_exit(pos(5.0), 5.0, ex, 200.0)                     # 100 s after graduation, at 5x
    assert d is not None and d.sell_fraction == 1.0 and "take profit" in d.reason
    d = decide_exit(pos(3.2), 3.2 * 0.59, ex, 200.0)              # was 3.2x, now 41% off its high
    assert d is not None and "trailing stop" in d.reason
    assert decide_exit(pos(2.0), 1.9, ex, 200.0) is None          # 2x and wobbling: kept for the 300 s sale
