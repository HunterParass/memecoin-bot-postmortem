"""Ideas #293 (the user's idea): the daily loss limit hit 3 times within 7 days pauses new entries for 3 more days."""

from datetime import datetime, timezone

from memebot.config import RiskConfig
from memebot.risk.manager import RiskManager


def ts(day: str, hour: int = 12) -> float:
    return datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp() + hour * 3600


def bad_day(rm: RiskManager, day: str, equity: float) -> list[str]:
    """Start the day at `equity`, then lose 10% (over the 8% daily limit)."""
    rm.update_equity(equity, ts(day, 0))
    return rm.update_equity(equity * 0.9, ts(day, 12))


def test_three_limit_days_in_a_week_pause_for_three_more_days():
    rm = RiskManager(RiskConfig())
    eq = 1.0
    assert any("Daily loss limit" in m for m in bad_day(rm, "2026-10-12", eq))
    assert rm.state.halted_until_day == "2026-10-13" and rm.state.halt_reason == "daily loss limit"
    bad_day(rm, "2026-10-14", eq)
    msgs = bad_day(rm, "2026-10-17", eq)                  # the third within 7 days
    assert any("hit 3 times in 7 days" in m for m in msgs)
    assert rm.state.halted_until_day == "2026-10-21"      # Oct 18, 19, 20 paused; trading again on the 21st
    assert "3 times" in rm.state.halt_reason and rm.state.limit_days == []
    rm.update_equity(eq, ts("2026-10-19"))
    assert rm.state.halted_until_day == "2026-10-21"      # still paused mid-way
    rm.update_equity(eq, ts("2026-10-21", 0))
    assert rm.state.halted_until_day is None and rm.state.halt_reason is None


def test_limit_days_more_than_a_week_apart_dont_add_up_and_a_reset_clears_them():
    rm = RiskManager(RiskConfig())
    bad_day(rm, "2026-10-01", 1.0)
    bad_day(rm, "2026-10-05", 1.0)
    msgs = bad_day(rm, "2026-10-09", 1.0)                 # the first is 8 days back
    assert not any("times in" in m for m in msgs) and rm.state.halted_until_day == "2026-10-10"
    assert rm.state.limit_days == ["2026-10-05", "2026-10-09"]
    rm.resume(1.0)
    assert rm.state.limit_days == [] and rm.state.halted_until_day is None
    off = RiskManager(RiskConfig(weekly_limit_hits=0))
    for d in ("2026-10-01", "2026-10-02", "2026-10-03"):
        msgs = bad_day(off, d, 1.0)
    assert not any("times in" in m for m in msgs) and off.state.halted_until_day == "2026-10-04"


def test_paper_only_reports_the_weekly_pause_and_the_engine_keeps_the_count_across_a_restart(tmp_path):
    from memebot.config import Config
    from memebot.engine import Engine
    from memebot.portfolio.store import Store
    from memebot.utils.clock import SimClock

    from .test_engine import FakeMarket
    from .test_reconcile import FakeLive

    rm = RiskManager(RiskConfig())
    rm.ignore_pauses = True
    bad_day(rm, "2026-10-12", 1.0)
    bad_day(rm, "2026-10-13", 1.0)
    msgs = bad_day(rm, "2026-10-14", 1.0)
    assert any("Real money would pause new entries until 2026-10-18" in m for m in msgs)

    path = tmp_path / "j.db"
    clock = SimClock(start=ts("2026-10-12"))
    eng = Engine(Config(), FakeMarket(clock), FakeLive(), Store(path), clock=clock)
    eng.risk.state.limit_days = ["2026-10-11", "2026-10-12"]
    eng.risk.state.halt_reason = "daily loss limit"
    eng.persist_state()
    eng2 = Engine(Config(), FakeMarket(clock), FakeLive(), Store(path), clock=clock)
    eng2.restore_state()
    assert eng2.risk.state.limit_days == ["2026-10-11", "2026-10-12"]
    assert eng2.risk.state.halt_reason == "daily loss limit"
