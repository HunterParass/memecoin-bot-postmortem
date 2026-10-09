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


def test_topup_refuses_live_a_running_bot_and_open_positions(tmp_path):
    args, store, db = make_journal(tmp_path, mode="live")
    store.close()
    assert cmd_paper_topup(args) == 1                                   # live config

    args, store, db = make_journal(tmp_path / "b")
    lock = InstanceLock(db.with_suffix(".lock"))
    lock.acquire()
    try:
        assert cmd_paper_topup(args) == 1                               # the bot is running
    finally:
        lock.release()
    store.upsert_position(Position(mint="M", symbol="m", strategy="boost", stage=Stage.CURVE, entry_price_usd=1.0,
                                   entry_sol=0.05, tokens=1.0, opened_at=1.0, remaining_tokens=1.0))
    store.close()
    assert cmd_paper_topup(args) == 1                                   # a position is open
    assert Store(db).kv_get("cash_sol") == 0.2541
