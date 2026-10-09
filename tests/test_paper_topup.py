"""memebot paper-topup (Oct 9): the home PC's paper bankroll fell to 0.254 SOL after the profit vault banked half of
a +1,220% coin, so every buy was "size too small" while the shadow book went on. The top-up refills the paper cash
and keeps everything else; `new-journal` would have thrown away two weeks of shadow trades."""

import argparse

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
    eng.restore_state()
    assert eng.portfolio.cash_sol == 0.8                                # survives a restart, applied only once
