"""memebot paper-topup (Oct 9): the home PC's paper bankroll fell to 0.254 SOL after the profit vault banked half of
a +1,220% coin, so every buy was "size too small" while the shadow book went on. The top-up refills the paper cash
and keeps everything else; `new-journal` would have thrown away two weeks of shadow trades."""

import argparse

import pytest

import yaml

from memebot.cli import cmd_paper_topup
from memebot.config import Config
from memebot.models import Position, Stage
from memebot.portfolio.store import Store
from memebot.utils.singleton import InstanceLock


def make_journal(tmp_path, mode="paper"):
    tmp_path.mkdir(parents=True, exist_ok=True)
    d = yaml.safe_load(open("config.example.yaml", encoding="utf-8"))
    db = tmp_path / "boost.db"
    d["mode"], d["storage"]["db_path"] = mode, str(db)
    d["risk"]["starting_balance_sol"] = 0.8
    cfg = tmp_path / "config.yaml"
    cfg.write_text(yaml.safe_dump(d), encoding="utf-8")
    store = Store(db)
    store.kv_set("cash_sol", 0.2541)
    store.kv_set("mode", "paper")
    store.kv_set("start_equity", 0.8)
    store.kv_set("risk_state", {"peak_equity": 1.369, "kill_switch": True, "kill_reason": "drawdown 41.1% from peak",
                                "halted_until_day": None, "blacklist": ["BAD"], "day": "2026-10-09",
                                "day_start_equity": 0.2541})
    store.kv_set("vault_state", {"pending_sol": 0.264, "stable_usd": 92.59, "swept_sol": 0.55, "sweeps": 3})
    return argparse.Namespace(config=str(cfg), to=None), store, db


def test_topup_refills_paper_cash_and_keeps_the_rest(tmp_path):
    from memebot.engine import Engine
    from memebot.utils.clock import SimClock

    from .test_engine import FakeMarket
    from .test_reconcile import FakeLive

    args, store, db = make_journal(tmp_path)
    store.close()
    assert cmd_paper_topup(args) == 0
    store = Store(db)
    assert store.kv_get("cash_sol") == 0.8 and store.kv_get("start_equity") == 0.8
    rs = store.kv_get("risk_state")
    assert rs["kill_switch"] is False and rs["peak_equity"] == 0.8 and rs["blacklist"] == ["BAD"]
    assert store.kv_get("vault_state")["stable_usd"] == 92.59          # the vault is untouched
    assert any("paper cash 0.2541 -> 0.8000" in r["message"] for r in store.query("SELECT message FROM events"))
    store.close()

    clock = SimClock()
    ex = FakeLive()
    ex.simulated = True
    eng = Engine(Config(), FakeMarket(clock), ex, Store(db), clock=clock)
    eng.restore_state()
    assert eng.portfolio.cash_sol == 0.8 and not eng.risk.state.kill_switch


def test_topup_refuses_live_and_open_positions_when_the_bot_is_stopped(tmp_path):
    args, store, db = make_journal(tmp_path, mode="live")
    store.close()
    assert cmd_paper_topup(args) == 1                                   # live config

    args, store, db = make_journal(tmp_path / "b")
    store.upsert_position(Position(mint="M", symbol="m", strategy="boost", stage=Stage.CURVE, entry_price_usd=1.0,
                                   entry_sol=0.05, tokens=1.0, opened_at=1.0, remaining_tokens=1.0))
    store.close()
    assert cmd_paper_topup(args) == 1                                   # a position is open
    assert Store(db).kv_get("cash_sol") == 0.2541


async def test_a_running_bot_applies_the_topup_within_a_minute_once_no_position_is_open(tmp_path):
    """Oct 9: the background task (install-autostart -AtStartup) is hard to stop without an Administrator
    PowerShell, so the command leaves a request the running bot picks up, like reset-kill-switch."""
    from memebot.engine import PAPER_TOPUP_KEY, Engine
    from memebot.utils.clock import SimClock

    from .test_engine import FakeMarket
    from .test_reconcile import FakeLive

    args, store, db = make_journal(tmp_path)
    store.close()
    clock = SimClock()
    ex = FakeLive()
    ex.simulated = True
    eng = Engine(Config(), FakeMarket(clock), ex, Store(db), clock=clock)
    eng.restore_state()
    assert eng.portfolio.cash_sol == 0.2541 and eng.risk.state.kill_switch
    lock = InstanceLock(db.with_suffix(".lock"))
    lock.acquire()                                                      # the bot holds the journal's lock
    try:
        assert cmd_paper_topup(args) == 0
    finally:
        lock.release()
    assert eng.store.kv_get(PAPER_TOPUP_KEY)["to"] == 0.8

    pos = Position(mint="M", symbol="m", strategy="boost", stage=Stage.CURVE, entry_price_usd=1.0, entry_sol=0.05,
                   tokens=1.0, opened_at=1.0, remaining_tokens=1.0)
    eng.portfolio.positions["M"] = pos
    eng._pick_up_paper_topup()
    assert eng.portfolio.cash_sol == 0.2541                             # waits for the open position
    del eng.portfolio.positions["M"]
    await eng.record_equity_once()
    assert eng.portfolio.cash_sol == 0.8 and not eng.risk.state.kill_switch and eng.start_equity == 0.8
    assert eng.store.kv_get(PAPER_TOPUP_KEY) is None and eng.store.kv_get("cash_sol") == 0.8
    [ev] = eng.store.query("SELECT ts FROM events WHERE kind='paper_topup'")
    [row] = eng.store.query("SELECT ts, cash_sol FROM equity ORDER BY ts DESC LIMIT 1")
    assert ev["ts"] == row["ts"] and row["cash_sol"] == 0.8      # dated to the reading that holds it (Oct 14)
    eng.restore_state()
    assert eng.portfolio.cash_sol == 0.8                                # survives a restart, applied only once


def topup_journal(tmp_path):
    """The home PC's paper history (Oct 14): started at 0.8 SOL; topped up 0.2541 -> 0.8 on Oct 9 (an event only: the
    kv record came Oct 11); 0.55 SOL banked in the vault; topped up 0.7 -> 10 SOL by the running bot, whose event
    was stamped a moment after the reading that held it (before Oct 14); now 10.3 SOL."""
    from memebot.portfolio.topups import note_paper_topup

    store = Store(tmp_path / "j.db")
    t0 = 1_760_000_000.0
    for ts, eq in ((t0, 0.8), (t0 + 60, 0.2541), (t0 + 3600, 0.8), (t0 + 7200, 0.7), (t0 + 7260, 10.0),
                   (t0 + 7320, 10.3)):
        store.equity(ts, eq, eq, 0, "normal")
    store.event("paper_topup", "paper cash 0.2541 -> 0.8000 SOL (+0.5459); trades, the shadow book and the vault "
                               "are unchanged", ts=t0 + 1800)
    store.conn.execute("INSERT INTO vault_sweeps(ts, sol_amount, usd_amount, signature, simulated) VALUES (?,?,?,?,?)",
                       (t0 + 30, 0.55, 90.0, None, 1))
    store.conn.commit()
    store.kv_set("start_equity", 0.8)
    note_paper_topup(store, 0.8, 9.3)
    store.kv_set("start_equity", 10.0)
    store.event("paper_topup", "paper cash 0.7000 -> 10.0000 SOL (+9.3000); trades, the shadow book and the vault "
                               "are unchanged", ts=t0 + 7260.4)
    return store, t0


def test_the_result_since_the_start_is_on_the_money_put_in(tmp_path):
    """Oct 14, from the owner: "the percentage numbers are off because it still assumes we started at 0.8 sol". The %
    was the result over the first 0.8 SOL alone, so a small result on a bankroll topped up to 10 SOL read as a big
    one, and the Oct 9 top-up (before the kv record) wasn't left out at all. Now: on the money put in (0.8 + 0.5459 +
    9.3), and since the last top-up on its own."""
    from memebot.dashboard.data import _since_start
    from memebot.portfolio.topups import since_start

    store, t0 = topup_journal(tmp_path)
    ss = since_start(store, 10.3, 10.0, 0.55)
    assert ss["start_sol"] == 0.8 and ss["topped_up_sol"] == pytest.approx(9.8459)
    assert ss["put_in_sol"] == pytest.approx(10.6459)
    assert ss["made_sol"] == pytest.approx(10.3 + 0.55 - 10.6459)       # +0.2041 SOL
    assert ss["made_pct"] == pytest.approx(0.2041 / 10.6459 * 100)      # +1.9%, not +25.5% on 0.8
    assert ss["last_topup_at"] == t0 + 7260 and ss["last_topup_to_sol"] == 10.0
    assert ss["since_topup_sol"] == pytest.approx(0.3) and ss["since_topup_pct"] == pytest.approx(3.0)

    cfg = Config()
    store.kv_set("vault_state", {"swept_sol": 0.55, "stable_usd": 90.0, "pending_sol": 0.0})
    d = _since_start(store, cfg, 10.3)
    assert d["made_pct"] == pytest.approx(ss["made_pct"]) and d["vault_usd"] == 90.0
    assert d["since_topup_pct"] == pytest.approx(3.0)


def test_a_topup_stamped_after_its_reading_is_neither_a_spike_nor_a_drawdown(tmp_path):
    """The running bot logged its top-up a moment after the equity reading that already held the new cash: taken at
    the event's time, the 10 SOL reading counted the 9.3 SOL twice (a spike to 19.3), then fell back (a 48% drawdown
    that never happened)."""
    from memebot.backtest.report import max_drawdown
    from memebot.cli import equity_curve, growth_index

    store, t0 = topup_journal(tmp_path)
    rows = store.query("SELECT ts, equity_sol FROM equity ORDER BY ts")
    curve = equity_curve(store, rows)
    assert curve == pytest.approx([10.6459, 10.6459 - 0.5459 + 0.55 - 0.0, 10.65, 10.55, 10.55, 10.85], abs=1e-4)
    assert max(curve) < 11
    g = growth_index(store, rows)
    assert g[4] == pytest.approx(g[3]) and g[5] == pytest.approx(g[4] * 1.03)
    assert max_drawdown(g) == pytest.approx((1 - g[3] / max(g[:4])) * 100)

