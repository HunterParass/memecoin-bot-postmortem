"""Review of Oct 9-10 commits (money manager, weekly pause, paper-topup, hybrid exit, off_high_pct).

Each test here failed on the reviewed code (HEAD c3af994) and describes the behaviour a fix should give."""

import argparse
import time

import pytest
import yaml

from memebot.config import Config
from memebot.engine import Engine
from memebot.execution.paper import PaperExecutor
from memebot.models import Position, PositionStatus, Stage
from memebot.portfolio.store import Store
from memebot.risk.manager import utc_day
from memebot.utils.clock import SimClock

from .test_engine import FakeMarket
from .test_reconcile import FakeLive

SOL_USD = 117.0


def paper_engine(cfg: Config) -> Engine:
    cfg.paper.fail_rate = 0.0
    clock = SimClock()
    ex = PaperExecutor(cfg.paper, cfg.execution, clock=clock, sleep_for_latency=False)
    eng = Engine(cfg, FakeMarket(clock), ex, Store(":memory:"), clock=clock)
    eng.sol_price = SOL_USD
    return eng


def journal(tmp_path) -> tuple[argparse.Namespace, object]:
    d = yaml.safe_load(open("config.example.yaml", encoding="utf-8"))
    db = tmp_path / "j.db"
    d["storage"]["db_path"] = str(db)
    cfg = tmp_path / "config.yaml"
    cfg.write_text(yaml.safe_dump(d), encoding="utf-8")
    return argparse.Namespace(config=str(cfg), to=None), db


# ---- money manager (6d9105c) -------------------------------------------------------------------------------------

async def test_money_manager_does_not_bank_cash_against_unsold_gains_of_an_open_position():
    """The sweep compares mark-to-market equity with the target but can only take cash: an open 10x coin that was
    never sold makes it bank real cash, and when the coin slides back the bankroll is left under its target."""
    cfg = Config()
    cfg.money_manager.enabled = True
    cfg.money_manager.target_sol = 2.0
    eng = paper_engine(cfg)
    eng.start_equity = 1.0
    eng.portfolio.cash_sol = 1.9
    pos = Position(mint="HOT", symbol="hot", strategy="boost", stage=Stage.MIGRATED, entry_price_usd=0.0117,
                   entry_sol=0.1, tokens=1000.0, opened_at=eng.clock.now(), remaining_tokens=1000.0,
                   last_price_usd=0.117)                     # bought for 0.1 SOL, marked at 1.0 SOL, unsold
    eng.portfolio.positions[pos.mint] = pos
    assert eng.portfolio.equity_sol(SOL_USD) == pytest.approx(2.9)
    assert eng.portfolio.risk_equity_sol(SOL_USD) == pytest.approx(2.0)   # at cost: exactly the target
    await eng._maybe_sweep(eng.clock.now())                  # (another position just closed)
    assert eng.vault.state.swept_sol == 0.0                  # HEAD banks 0.9 SOL of cash
    assert eng.portfolio.cash_sol == pytest.approx(1.9)


async def test_money_manager_does_not_queue_profit_as_pending_while_it_keeps_it_in_the_bankroll():
    """With the money manager on, vault.on_close still queues stable_pct of every win: status and the daily report
    show "X SOL pending" while the money manager says profits stay in the bankroll, and turning it off later banks
    the whole backlog in one sweep."""
    cfg = Config()
    cfg.money_manager.enabled = True
    eng = paper_engine(cfg)
    now = eng.clock.now()
    pos = Position(mint="WIN", symbol="win", strategy="boost", stage=Stage.MIGRATED, entry_price_usd=1.0,
                   entry_sol=0.5, tokens=1.0, opened_at=now - 600, remaining_tokens=0.0, realized_sol=1.5)
    pos.status, pos.closed_at = PositionStatus.CLOSED, now
    await eng._on_closed(pos, "sell into BOOST buyback", now, False)
    assert eng.vault.state.pending_sol == 0.0                # HEAD: 0.5 SOL "pending"


# ---- reset-kill-switch / weekly pause (9ec6b8a) --------------------------------------------------------------------

async def test_a_reset_made_just_before_the_bot_stops_is_not_lost(tmp_path):
    """reset-kill-switch writes the cleared state and a timestamp the running bot applies within a minute. If the bot
    stops (memebot restart, a clean stop) before that minute, its stop writes its in-memory risk state (kill switch,
    weekly pause, limit days) back over the cleared one, and the restart marks the reset as already seen: the reset
    is lost and real money stays stopped."""
    from memebot.cli import cmd_reset_kill_switch

    args, db = journal(tmp_path)
    clock = SimClock(start=time.time())
    eng = Engine(Config(), FakeMarket(clock), FakeLive(), Store(db), clock=clock)   # real money: obeys pauses
    eng.restore_state()
    eng.portfolio.cash_sol = 1.0
    s = eng.risk.state
    s.peak_equity, s.kill_switch, s.kill_reason = 1.0, True, "drawdown 30.0% from peak 1.430 SOL"
    s.halted_until_day = utc_day(clock.now() + 3 * 86_400)
    s.halt_reason, s.limit_days = "daily loss limit hit 3 times in 7 days", []
    s.day, s.day_start_equity = utc_day(clock.now()), 1.0
    eng.persist_state()                                      # the bot's last per-minute save

    assert cmd_reset_kill_switch(args) == 0                  # the owner clears it while the bot runs
    eng.persist_state()                                      # ...and the bot stops before its next minute

    eng2 = Engine(Config(), FakeMarket(clock), FakeLive(), Store(db), clock=clock)
    eng2.restore_state()
    eng2.portfolio.cash_sol = 1.0
    await eng2.record_equity_once()
    assert not eng2.risk.state.kill_switch
    assert eng2.risk.state.halted_until_day is None
    assert eng2.risk.can_trade(clock.now())[0]


async def test_reset_kill_switch_with_the_bot_stopped_measures_todays_loss_from_the_restart(tmp_path):
    """The command says "Drawdown and today's loss are measured from now", but with the bot stopped it keeps the
    day's start equity and marks the reset as seen: on a restart the same day the daily loss limit fires again at
    once (and starts a new weekly count)."""
    from memebot.cli import cmd_reset_kill_switch

    args, db = journal(tmp_path)
    now = time.time()
    today, tomorrow = utc_day(now), utc_day(now + 86_400)
    store = Store(db)
    store.kv_set("risk_state", {"peak_equity": 1.0, "kill_switch": False, "kill_reason": None,
                                "halted_until_day": tomorrow, "halt_reason": "daily loss limit",
                                "limit_days": [today], "blacklist": [], "day": today, "day_start_equity": 1.0})
    store.close()
    assert cmd_reset_kill_switch(args) == 0                  # the bot is stopped

    clock = SimClock(start=now)
    eng = Engine(Config(), FakeMarket(clock), FakeLive(), Store(db), clock=clock)   # real money
    eng.restore_state()
    eng.portfolio.cash_sol = 0.9                             # still 10% under the day's start
    await eng.record_equity_once()
    assert eng.risk.state.halted_until_day is None           # HEAD: paused again until tomorrow
    assert eng.risk.can_trade(clock.now())[0]


# ---- paper-topup (3c987ec / 114d54e) + weekly pause ----------------------------------------------------------------

def test_topup_with_the_bot_stopped_clears_the_weekly_count_like_a_running_bot(tmp_path):
    """A running bot applies the top-up with risk.resume(), which clears limit_days; the stopped-bot path only
    clears the kill switch and the day's halt, so two old limit days plus one after the top-up report a weekly
    pause that a running bot's top-up would not."""
    from memebot.cli import cmd_paper_topup

    args, db = journal(tmp_path)
    store = Store(db)
    store.kv_set("cash_sol", 0.25)
    store.kv_set("mode", "paper")
    store.kv_set("risk_state", {"peak_equity": 1.4, "kill_switch": True, "kill_reason": "drawdown",
                                "halted_until_day": None, "halt_reason": "daily loss limit",
                                "limit_days": ["2026-10-08", "2026-10-09"], "blacklist": [], "day": "2026-10-09",
                                "day_start_equity": 0.25})
    store.close()
    assert cmd_paper_topup(args) == 0
    rs = Store(db).kv_get("risk_state")
    assert not rs.get("limit_days")                          # HEAD keeps ["2026-10-08", "2026-10-09"]
