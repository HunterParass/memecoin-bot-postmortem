"""Nov 12 (the owner: "remind me"): tests V and W on the tests calendar, and the bot's one message the first time each
registered test turns READY (memebot/engine.py tests_ready_once). Counts only: no result is ever read."""

from datetime import datetime, timezone

from memebot import today
from memebot.config import Config
from memebot.engine import TESTS_READY_KV, Engine
from memebot.execution.paper import PaperExecutor
from memebot.notify.base import Notifier
from memebot.portfolio.store import Store
from memebot.strategy.boost import ShadowBook
from memebot.utils.clock import SimClock

from .test_engine import FakeMarket
from .test_today_screen import RESEARCH, buy, const, journal

DAY = 86400.0


def utc(s: str) -> float:
    return datetime.strptime(s, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()


def test_the_v_and_w_windows_match_their_scripts():
    n_read, _, max_days = const("busy_test.py", "N_READ, MIN_N, MAX_DAYS")
    assert (today.BUSY_N, today.BUSY_MAX_DAYS) == (n_read, max_days)
    assert today.BUSY_START == utc("2026-10-17")
    assert "START = datetime(2026, 10, 17, tzinfo=timezone.utc)" in (RESEARCH / "busy_test.py").read_text()
    n_read, _, max_days = const("week_pattern_test.py", "N_READ, MIN_N, MAX_DAYS")
    learn, _ = const("week_pattern_test.py", "LEARN_DAYS, USE_DAYS")
    assert (today.PATTERN_N, today.PATTERN_MAX_DAYS, today.PATTERN_LEARN_DAYS) == (n_read, max_days, learn)
    assert today.PATTERN_START == utc("2026-10-30")
    assert "START = datetime(2026, 10, 30, tzinfo=timezone.utc)" in (RESEARCH / "week_pattern_test.py").read_text()
    assert "SETTLE_S = 2 * DAY" in (RESEARCH / "busy_test.py").read_text()
    assert "SETTLE_S = 2 * DAY" in (RESEARCH / "week_pattern_test.py").read_text()
    assert today.WINDOW_SETTLE_S == 2 * DAY


def vol(t, v=50.0):
    t.features["tape_vol_5m_sol"] = v
    return t


def test_v_waits_for_its_first_800_closed_then_reads():
    start = today.BUSY_START
    buys = [vol(buy_ns(start + i * 600, closed=i != 5)) for i in range(today.BUSY_N + 10)]
    s = today.busy_status(buys, start + 10 * DAY)
    assert s.state == "NOT YET" and s.note == "799 of 800 buys with a volume closed" and s.command == "/research busy"
    buys[5].closed, buys[5].ret_pct = True, 0.0
    assert today.busy_status(buys, start + 10 * DAY).state == "READY"
    no_vol = [buy_ns(start + i * 600, closed=True) for i in range(900)]   # no volume: not in V
    s = today.busy_status(no_vol, start + 10 * DAY)
    assert s.state == "NOT YET" and s.note.startswith("0 of 800")
    end = start + today.BUSY_MAX_DAYS * DAY
    assert today.busy_status(no_vol, end + DAY).state == "NOT YET"
    assert today.busy_status(no_vol, end + 2 * DAY).state == "READY"          # day 60, settled: reads on what closed


def test_w_counts_use_days_only():
    s0 = today.PATTERN_START
    learn = [buy_ns(s0 + i * 60, closed=True) for i in range(3000)]            # the first 3 days only learn
    s = today.pattern_status(learn, s0 + 5 * DAY)
    assert s.state == "NOT YET" and s.note.startswith("0 of 2,000") and s.command == "/research pattern"
    use = [buy_ns(s0 + 3 * DAY + i * 60, closed=True) for i in range(2000)]
    assert today.pattern_status(learn + use, s0 + 5 * DAY).state == "READY"


class Buy:
    def __init__(self, ts, closed):
        self.ts, self.entry_ts, self.features = ts, ts + 20, {}
        self.closed, self.ret_pct = closed, (0.0 if closed else None)


def buy_ns(ts, closed=False):
    return Buy(ts, closed)


def test_the_calendar_carries_v_and_w(tmp_path):
    db, store, book = journal(tmp_path)
    buy(book, "X", today.BUSY_START + DAY, closed=True)
    names = [s.name for s in today.tests_calendar(book, store, today.BUSY_START + 5 * DAY, tapes=None)]
    assert "busy" in names and "pattern" in names


class Notes(Notifier):
    def __init__(self):
        super().__init__()
        self.sent: list[tuple[str, str]] = []

    async def send(self, kind, text):
        self.sent.append((kind, text))


def engine(tmp_path, now):
    cfg = Config()
    cfg.storage.db_path = str(tmp_path / "j.db")
    clock = SimClock(now)
    eng = Engine(cfg, FakeMarket(clock), PaperExecutor(cfg.paper, cfg.execution, clock=clock, sleep_for_latency=False),
                 Store(cfg.storage.db_path), clock=clock)
    eng.shadow = ShadowBook(cfg.strategies.boost, eng.store)
    eng.notifier = Notes()
    return eng


async def test_each_ready_test_is_announced_once(tmp_path):
    after_p = today.PACE_READ_FROM + 3600                                      # P reads from Nov 14 06:00 UTC
    eng = engine(tmp_path, after_p)
    assert await eng.tests_ready_once() == 1
    [(kind, text)] = eng.notifier.sent
    assert kind == "status" and text.startswith("Test ready: paceconfirm. Send /research paceconfirm")
    assert "%" not in text
    assert await eng.tests_ready_once() == 0 and len(eng.notifier.sent) == 1   # once only
    assert eng.store.kv_get(TESTS_READY_KV) == ["paceconfirm"]


async def test_nothing_before_a_test_is_ready_or_with_the_reminders_off(tmp_path):
    eng = engine(tmp_path, today.PACE_READ_FROM - 3600)
    assert await eng.tests_ready_once() == 0 and eng.notifier.sent == []
    eng.clock = SimClock(today.PACE_READ_FROM + 3600)
    eng.cfg.notify.test_reminders = False
    assert await eng.tests_ready_once() == 0 and eng.notifier.sent == []


async def test_a_broken_journal_costs_nothing(tmp_path, monkeypatch):
    eng = engine(tmp_path, today.PACE_READ_FROM + 3600)

    def boom(*a, **k):
        raise RuntimeError("locked")

    monkeypatch.setattr(today, "ready_tests", boom)
    assert await eng.tests_ready_once() == 0 and eng.notifier.sent == []


def test_doctor_splits_the_unscored_by_age(tmp_path, monkeypatch):
    import argparse
    import time

    from memebot.cli import doctor_checks

    from .test_boost import old_levels, trig

    db = tmp_path / "j.db"
    cfgf = tmp_path / "config.yaml"
    cfgf.write_text(f"storage:\n  db_path: {db}\n")
    store = Store(str(db))
    book = ShadowBook(old_levels(Config()).strategies.boost, store)
    now = time.time()
    for i, age_h in enumerate((8, 20, 30, 50, 0.2)):
        book.record(trig(f"U{i}", ts=now - age_h * 3600), traded=True)
    store.conn.close()
    monkeypatch.setattr("memebot.utils.version.commits_behind", lambda timeout_s=15.0: 0)
    checks = doctor_checks(argparse.Namespace(config=str(cfgf), db=None, net=False))
    [text] = [x for _, _, x in checks if x.startswith("shadow trades waiting")]
    assert text.startswith("shadow trades waiting to be scored for 7+ hours: 4 (2 under a day old: still being "
                           "tried; 2 older)")
    assert today._tapes([]) is None and "unscored 7 h+: 4" in today.health_lines(checks, 30.0)[1]
