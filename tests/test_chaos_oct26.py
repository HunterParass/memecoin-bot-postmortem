"""Chaos tests (Oct 26): faults injected into a paper bot before it goes back to running unattended. Each test here
reproduces one problem found and fails on the code it was written against (82f8545); each test's docstring says what
was injected, what broke, where, and the suggested fix. Fakes only: no real pump.fun, RPC or exchange is called."""

import sqlite3

import pytest

from memebot.config import Config
from memebot.engine import Engine
from memebot.execution.paper import PaperExecutor
from memebot.models import Stage
from memebot.portfolio.store import Store
from memebot.utils.clock import SimClock

from .conftest import make_candidate
from .test_engine import FakeMarket


def paper(store, clock=None):
    """test_engine.make_engine's paper bot (momentum on, no BOOST), on a journal of our choosing."""
    cfg = Config()
    cfg.strategies.momentum.enabled = True
    cfg.strategies.migration.enabled = True
    cfg.strategies.boost.enabled = False
    cfg.paper.fail_rate = 0.0
    cfg.paper.extra_slippage_bps = 0
    clock = clock or SimClock()
    market = FakeMarket(clock)
    ex = PaperExecutor(cfg.paper, cfg.execution, clock=clock, sleep_for_latency=False)
    return Engine(cfg, market, ex, store, clock=clock), market, clock


async def buy(eng, clock, mint="GOOD"):
    await eng.add_candidate(make_candidate(mint, Stage.ESTABLISHED))
    await eng.evaluate_once()
    clock.advance(25)
    await eng.evaluate_once()
    [p] = eng.portfolio.open_positions()
    return p


# ------------------------------------------------------------------ 1. a hard stop splits paper cash from its trade

@pytest.mark.parametrize("trade", ["buy", "sale"])
async def test_paper_cash_and_the_trade_survive_a_hard_stop_together(tmp_path, trade):
    """Injected: the process dies (power cut, Windows Update reboot, the supervisor's TerminateProcess on Windows,
    kill -9) within the minute after a paper trade. Broken: the trade and its position are committed at once
    (engine.py:1080 try_enter, engine.py:2742 _sell: store.trade(position=...)), but paper cash lives only in kv
    "cash_sol", written by persist_state once a minute (engine.py:421, called from record_equity_once). The
    restart (restore_state, engine.py:352) takes the old cash with the new positions: after a buy the stake is counted
    twice (cash and position), after a sale the proceeds vanish. Fix: in paper mode put "cash_sol" in the same commit
    as the trade (pass kv={"cash_sol": self.portfolio.cash_sol} to store.trade in try_enter/_sell/write-offs)."""
    db = tmp_path / "journal.db"
    eng, market, clock = paper(Store(db))
    eng.persist_state()
    p = await buy(eng, clock)
    if trade == "sale":
        eng.persist_state()                       # the minute's save after the buy...
        market.price *= 0.5                       # ...then the stop-loss sells it
        clock.advance(10)
        await eng.manage_positions_once()
        assert not eng.portfolio.open_positions()
    equity = eng.portfolio.equity_sol(117.0)
    eng.store.conn.close()                        # killed here: no persist_state, no clean stop

    eng2, _, _ = paper(Store(db), clock=SimClock(clock.now() + 30))
    eng2.restore_state()
    assert eng2.portfolio.equity_sol(117.0) == pytest.approx(equity, abs=1e-9), (
        f"after a {trade} the bot had {equity:.4f} SOL; the restart has {eng2.portfolio.equity_sol(117.0):.4f} SOL "
        f"(cash {eng2.portfolio.cash_sol:.4f}, {len(eng2.portfolio.positions)} open position(s), stake "
        f"{p.entry_sol:.4f})")


# ------------------------------------------------------------------ the journal refusing writes

class RefusingJournal:
    """The journal's connection with its writes refused, the way SQLite refuses them on a full disk ("database or disk
    is full") or behind another process's lock ("database is locked", after its 5 s wait). `times`: how many writes
    are refused (None: all of them). Reads go through."""

    WRITES = ("INSERT", "UPDATE", "DELETE", "REPLACE")

    def __init__(self, conn, error="database or disk is full", times=None, only=None):
        self._conn, self.error, self.left, self.only, self.refused = conn, error, times, only, []

    def _refuse(self, sql):
        if sql.lstrip().split()[0].upper() not in self.WRITES or (self.only and self.only not in sql):
            return False
        if self.left is not None:
            if self.left <= 0:
                return False
            self.left -= 1
        self.refused.append(sql.split("(")[0].strip())
        return True

    def execute(self, sql, *args):
        if self._refuse(sql):
            raise sqlite3.OperationalError(self.error)
        return self._conn.execute(sql, *args)

    def executemany(self, sql, *args):
        if self._refuse(sql):
            raise sqlite3.OperationalError(self.error)
        return self._conn.executemany(sql, *args)

    def __getattr__(self, name):
        return getattr(self._conn, name)


async def test_a_journal_that_refuses_writes_doesnt_stop_a_sale():
    """Injected: the disk fills up (or another program holds the journal's lock) while a position is open, and its
    stop-loss fires. Broken: _manage_position saves the position before the sale goes out with a bare
    store.upsert_position (engine.py:2630); the write raises, _manage_locked logs it, and the sale never happens, on
    every pass while the journal refuses writes. Everything after it was built to trade on (_journal/_settle_write keep
    a refused settlement and retry it every minute: "a journal write that must not interrupt trading"). Fix: wrap that
    pre-sale save in self._journal(...) (a best-effort save; the settlement write after the sale is the one that
    matters and is already retried)."""
    eng, market, clock = paper(Store(":memory:"))
    p = await buy(eng, clock)
    eng.store.conn = RefusingJournal(eng.store.conn)
    market.price *= 0.5                                   # through the stop-loss
    for _ in range(3):
        clock.advance(10)
        await eng.manage_positions_once()
    assert not eng.portfolio.open_positions(), (
        f"{p.symbol} is still held after 3 passes below its stop; refused writes: {eng.store.conn.refused[:3]}")
    assert eng._unsaved                                   # its settlement waits for the journal, as designed


def test_a_reader_in_another_window_doesnt_lock_the_bot_out_of_its_journal(tmp_path):
    """Injected: another program holds a read transaction on the journal (a DB browser left open, a report iterating a
    big table row by row, `sqlite3 data/memebot.db` with BEGIN). Broken: the journal runs in SQLite's default rollback
    mode (Store.__init__, store.py:191, no journal_mode), where a commit needs every reader gone: each of the bot's
    writes blocks the event loop for the 5 s busy timeout (sqlite3's default; nothing else runs meanwhile, exits
    included) and then raises "database is locked". That is what sets off the blocked sale (above) and the lost
    triggers (below), and it freezes every loop while it lasts. Fix: PRAGMA journal_mode=WAL in Store.__init__
    (readers never block the writer, and the dashboard's mode=ro reads keep working), and a short busy_timeout for the
    bot's own connection."""
    import time

    db = tmp_path / "journal.db"
    store = Store(db)
    store.kv_set("cash_sol", 1.0)
    reader = sqlite3.connect(str(db))
    reader.execute("BEGIN")
    reader.execute("SELECT * FROM kv").fetchall()        # a read transaction left open
    t0 = time.monotonic()
    try:
        store.kv_set("cash_sol", 2.0)
        error = None
    except sqlite3.OperationalError as exc:
        error = exc
    blocked = time.monotonic() - t0
    reader.rollback()
    assert error is None and blocked < 1.0, (
        f"the write {'failed: ' + str(error) if error else 'held'} after {blocked:.1f} s")


async def test_one_refused_journal_write_at_a_trigger_doesnt_lose_the_scans_other_triggers():
    """Injected: one journal write refused ("database is locked": a report or a DB browser in another window) while a
    BOOST scan records its triggers. Broken: boost_once records each trigger with bare writes (store.event
    "boost_trigger", engine.py:1336; ShadowBook.record -> shadow_upsert); the first refusal raises out of the loop
    over the scan's triggers, and every later trigger of that scan is lost: BoostScanner.scan already marked them seen
    (boost.py:352), so no later scan judges them again. They never reach the shadow book, the opportunity ledger or the
    certification, and nothing says so but one "boost loop error" line. Fix: make the per-trigger journal writes
    best-effort (wrap the event in try/except like _opp does), or catch per trigger inside the loop so one coin's
    failure can't drop the others."""
    from .test_boost import NOW, FakeScanApi, boost_engine, coin

    eng = boost_engine([10.0] * 20)
    eng.boost_api = FakeScanApi([coin(m, frac=0.62, now=NOW) for m in ("A", "B", "C")])
    eng.store.conn = RefusingJournal(eng.store.conn, "database is locked", times=1, only="INSERT INTO events")
    try:
        await eng.boost_once()
    except sqlite3.OperationalError:
        pass                                              # what _loop logs as "boost loop error"
    eng.clock.advance(5)
    await eng.boost_once()                                # the next scan, the same three coins on the board
    recorded = sorted(t.mint for t in eng.shadow.trades if t.mint in ("A", "B", "C"))
    assert recorded == ["A", "B", "C"], f"triggers in the shadow book: {recorded}"


# ------------------------------------------------------------------ time

async def test_a_long_sleep_doesnt_write_a_day_into_the_certification_before_its_replays_catch_up(tmp_path):
    """Injected: the laptop sleeps from 23:30 UTC to 08:00 UTC the next day (README "On a laptop"). Broken: the first
    boost_record pass after the wake calls _certify_once (engine.py:2298) with the day 8 h over, past LEDGER_AT_S (7 h),
    so settle() writes it at once, before the shadow resolver (20 lookups a minute) has replayed the trades the
    sleep left open. They count as unresolved, -1.05 stakes each, in a ledger day that is never rewritten. A restart
    waits START_GRACE_S for exactly this (restore_state sets _certify_after, engine.py:350, "the replays of the gap
    catch up first"); a sleep, an outage or a frozen loop gets no grace. Fix: in check_wake_once (and when
    check_network_once comes back online after sleep_gap_s) set self._certify_after = max(self._certify_after,
    now + START_GRACE_S)."""
    from memebot.strategy.certify import KV_KEY, LEDGER_KEY

    from .test_boost import boost_engine
    from .test_report_audit_oct11 import shadow

    eng = boost_engine([10.0] * 20)
    eng.cfg.strategies.boost.skip_hours_utc = []
    eng.store = Store(str(tmp_path / "journal.db"))
    eng.shadow.store = eng.store
    eng.restore_state()                                    # the test starts at the next UTC midnight
    day = eng.store.kv_get(KV_KEY)["start"]
    trades = [shadow(900 + i, day + 10 * 3600 + i * 600, 20.0) for i in range(3)]
    late = shadow(999, day + 23 * 3600, 20.0)              # bought at 23:00, still open when the lid closed
    late.exit_ts = late.ret_pct = late.graduated_at = None
    eng.shadow.trades += trades + [late]
    eng.shadow._persist(trades + [late])

    eng.clock._t = day + 23.5 * 3600
    await eng.check_wake_once()
    eng.clock._t = day + 86400 + 8 * 3600                  # the lid opens at 08:00
    await eng.check_wake_once()                            # the bot notices the sleep...
    eng._certify_once(eng.clock.now())                     # ...and the first boost_record pass runs
    late.exit_ts, late.ret_pct = day + 23 * 3600 + 400, 20.0   # the resolver replays the late trade a minute later
    eng.shadow._persist([late])
    eng.clock.advance(2 * 3600)
    eng._certify_once(eng.clock.now())
    [first] = eng.store.kv_get(LEDGER_KEY)["days"][:1]
    assert first["unresolved"] == 0 and first["n"] == 4, f"day written as {first}"


async def test_a_clock_stepping_back_doesnt_give_a_watch_a_second_end():
    """Injected: Windows corrects the clock 10 min back (an NTP step after a resume, or the RTC read as local time on a
    dual-boot PC) while a BOOST coin is being watched; the bot restarts later (an update, the supervisor). Broken: the
    watch's end is stamped with the corrected clock, before its own "watch" record (_end_watch, engine.py:1621). At the
    restart _reconcile_ends (engine.py:1639) reads the ledger in time order, sees the end before the watch, takes the
    watch as open, and _ledger_end (which looks from the watch's time on) can't find the end either: a second "end" is
    written. The ledger's one-end-per-watch rule breaks, and every counter built on it (watched, ended, lost) is off
    by one. The same step stretches every wall-clock deadline (the +15 s look, the scan back-off, the 10 s BOOST sale
    retry) by its size. Fix: make utils/clock.Clock.now() non-decreasing (return max(time.time(), the last value)), so
    no record is stamped before an earlier one; or have the ledger readers order a mint's records by id, not ts."""
    from .test_boost import NOW, FakeScanApi, coin
    from .test_opportunity_ledger_oct20 import engine, ledger

    eng, clock = engine()
    eng.boost_api = FakeScanApi([coin("WAIT", frac=0.70, now=NOW)])   # under 85%: watched
    await eng.boost_once()
    assert "WAIT" in eng._boost_pending
    clock.advance(-600)                                    # the clock steps back 10 minutes
    eng.boost_api = FakeScanApi([coin("WAIT", frac=0.99, complete=True, now=NOW)])   # it graduates
    clock.advance(5)
    await eng.boost_once()
    assert "WAIT" not in eng._boost_pending

    # the restart: a new engine on the same journal and shadow book
    eng2, clock2 = engine()
    eng2.store, eng2.shadow = eng.store, eng.shadow
    clock2._t = clock.now() + 3600
    eng2.boost_api = FakeScanApi([])
    await eng2.boost_once()
    ends = [d for m, msg, d in ledger(eng2) if m == "WAIT" and msg == "end"]
    assert len(ends) == 1, f"{len(ends)} ends for one watch: {[e.get('why') for e in ends]}"


# ------------------------------------------------------------------ the process and its supervisor

class FakeTime:
    """The supervisor's wall clock (time.time and time.sleep), moved by hand."""

    def __init__(self, t=1_800_000_000.0):
        self.t = t

    def time(self):
        return self.t

    def sleep(self, s):
        self.t += s


class FakeBot:
    """`memebot run` as the supervisor sees it, on the fake clock: it touches its heartbeat every 60 s of awake time
    (asyncio's clock stops while the PC sleeps), the PC sleeps for `sleep_s` during the supervisor's `sleep_at`-th
    wait, and the bot exits 0 (the owner stops it) after `exit_after` s awake."""

    def __init__(self, ft, sleep_at=None, sleep_s=0.0, exit_after=900.0, code_at_start=None):
        self.ft, self.sleep_at, self.sleep_s, self.exit_after = ft, sleep_at, sleep_s, exit_after
        self.awake, self.waits, self.hb, self.signalled = 0.0, 0, ft.t, False
        self.code = code_at_start

    def wait(self, timeout=None):
        import subprocess

        if self.code is not None:
            return self.code
        self.waits += 1
        if self.waits == self.sleep_at:
            self.ft.t += self.sleep_s                     # the lid closes during this wait
        step = min(timeout or 1e9, 15.0)
        for _ in range(int(step)):
            self.awake += 1.0
            self.ft.t += 1.0
            if self.awake % 60 == 0:
                self.hb = self.ft.t                       # record_equity_once -> _touch_heartbeat
            if self.awake >= self.exit_after:
                self.code = 0
                return 0
        raise subprocess.TimeoutExpired("memebot run", timeout)

    def poll(self):
        return self.code

    def send_signal(self, sig):
        self.signalled, self.code = True, 1

    terminate = kill = lambda self: self.send_signal(None)


def test_the_supervisor_doesnt_kill_the_bot_when_the_pc_wakes_from_sleep(tmp_path, monkeypatch):
    """Injected: the laptop sleeps for 2 hours under `memebot supervise`. Broken: the first poll after the wake runs the
    stall check (watch_once, supervisor.py:114-129: heartbeat 2 h old, so "frozen") before run() looks at the gap
    (supervisor.py:154-156, "the PC was asleep: don't mistake the gap for a frozen bot"), which only resets `started`
    after watch_once has already killed the bot. The supervisor polls 15 s after the wake while the bot's next
    heartbeat comes up to 60 s after it, so ~7 wakes in 8 restart a healthy bot (SIGINT on Linux; TerminateProcess,
    a hard kill, on Windows: finding 1's cash split if a trade was under a minute old). On Linux the clean stop also
    saves last_alive after the wake, so a restart that beats check_wake_once (5 s) leaves the positions held through
    the sleep unmarked: counted as watched. Fix: do the gap check inside watch_once before the stall check (track the
    last poll's time there and treat a gap > 120 s as a fresh start)."""
    import memebot.supervisor as sup_mod

    ft = FakeTime()
    monkeypatch.setattr(sup_mod, "time", ft)
    bots = []

    class Sup(sup_mod.Supervisor):
        def spawn(self, reason):
            bot = FakeBot(ft, sleep_at=30, sleep_s=2 * 3600) if not bots else FakeBot(ft, code_at_start=0)
            bot.reason = reason
            bots.append(bot)
            return bot

        def _heartbeat_age(self, now):
            return now - bots[-1].hb

    sup = Sup([], log_dir=str(tmp_path / "logs"))
    assert sup.run() == 0
    assert sup.restarts == 0 and not bots[0].signalled, (
        f"restarted {sup.restarts} time(s), reason {bots[-1].reason!r}, {bots[0].awake:.0f} s after it started")


def test_a_second_supervisor_doesnt_kill_the_running_bot(tmp_path):
    """Injected: `memebot supervise` started a second time while one runs (start-memebot.bat double-clicked, or the
    at-login and at-startup tasks both installed). The lock works: the second bot exits 3 and the second supervisor
    stops. Broken: before spawning, the second supervisor deletes the shared heartbeat file (supervisor.py:144,
    self.heartbeat.unlink()), and the first supervisor's next poll reads "no heartbeat ever" (age None) and kills its
    own healthy bot (supervisor.py:124-127). Fix: don't delete the heartbeat in run(); judge a fresh child by its
    start time instead (a heartbeat older than `started` doesn't count), or take the instance lock in the supervisor
    before touching anything."""
    import subprocess
    import sys
    import threading
    import time

    from memebot.supervisor import Supervisor

    logs = tmp_path / "logs"
    hb = logs / "heartbeat"
    bot = f"import pathlib, time; pathlib.Path({str(hb)!r}).write_text('alive'); time.sleep(4)"

    class Sup(Supervisor):
        def __init__(self, scripts):
            super().__init__([], log_dir=str(logs), stall_timeout_s=600.0, startup_grace_s=0.5,
                             min_backoff_s=0.05, max_backoff_s=0.1, poll_s=0.1)
            self.scripts, self.reasons = list(scripts), []

        def spawn(self, reason):
            self.reasons.append(reason)
            return subprocess.Popen([sys.executable, "-c", self.scripts.pop(0)])

    first = Sup([bot, "import sys; sys.exit(0)"])
    out = {}
    t = threading.Thread(target=lambda: out.update(code=first.run()))
    t.start()
    deadline = time.time() + 10
    while not hb.exists() and time.time() < deadline:
        time.sleep(0.05)
    time.sleep(1.0)                                         # the first bot is up and past its start grace
    second = Sup(["import sys; sys.exit(3)"])               # the second copy: refused by the instance lock
    assert second.run() == 3
    t.join(20)
    assert first.restarts == 0, f"the running bot was restarted: {first.reasons}"


# ------------------------------------------------------------------ RPC and HTTP

@pytest.mark.parametrize("header", ["retry-after", "x-ratelimit-reset"])
async def test_a_rate_limit_answer_asking_for_hours_doesnt_stall_the_caller(header):
    """Injected: a 429 whose Retry-After asks for an hour (Cloudflare in front of an API), or Jupiter's
    x-ratelimit-reset read against a PC clock 2 h behind (a dead CMOS battery, a dual-boot PC before NTP fixes it).
    Broken: HttpApi.request sleeps whatever the server asks (utils/http.py:91-104; _retry_after, http.py:130-143, has no
    upper bound) and penalize() drains the limiter by the same amount, so every later call through that client waits
    too. Only pump.fun's and the RPC's clients set max_retry_wait_s; Jupiter, DexScreener, GeckoTerminal and RugCheck
    don't. Jupiter's SOL price is awaited inside boost_once (engine.py:1300), manage_positions_once (engine.py:1185)
    and the BOOST look (engine.py:1868): those loops stop for hours while the equity loop keeps the heartbeat fresh, so
    the supervisor sees nothing wrong. Fix: cap the wait in HttpApi (e.g. a class default max_retry_wait_s of 30 s,
    raising ApiError beyond it as pump.fun's client does) and cap what penalize() takes."""
    import asyncio
    import time

    import httpx

    from memebot.constants import SOL_MINT
    from memebot.data.jupiter import Jupiter

    calls = []

    def answer(request):
        calls.append(request.url.path)
        if len(calls) == 1:
            wait = "3600" if header == "retry-after" else str(int(time.time() + 7200))
            return httpx.Response(429, headers={header: wait}, json={"error": "rate limited"})
        return httpx.Response(200, json={SOL_MINT: {"usdPrice": 150.0}})

    jup = Jupiter("https://jupiter.invalid", 10.0, client=httpx.AsyncClient(transport=httpx.MockTransport(answer)))
    t0 = time.monotonic()
    try:
        price = await asyncio.wait_for(jup.sol_price(), 3.0)
    except TimeoutError:
        price = "still waiting"
    except Exception as exc:                                # giving up fast is fine: the callers keep the last price
        price = f"gave up: {exc}"
    assert time.monotonic() - t0 < 3.0, f"the SOL price call was {price} after 3 s (asked to wait by {header})"


# ------------------------------------------------------------------ data

@pytest.mark.parametrize("bad", [None, {"mint": "BAD", "symbol": "BAD", "market_cap": "n/a"}],
                         ids=["null row", "market cap not a number"])
async def test_one_malformed_board_row_doesnt_blind_the_boost_scanner(bad):
    """Injected: pump.fun's board answers with one row the bot can't read (a null in the list, a market cap that isn't
    a number) next to good coins. Broken: boost_once reads every row with bare c.get(...) and float(...): the pending
    look (engine.py:1774 by_mint), the curve pre-read (engine.py:1443-1446) and BoostScanner.scan (boost.py:344-348)
    all raise on it, before the row is marked seen, so the whole scan fails, and so does every scan while the row
    stays on the board (the board is the ~150 coins nearest graduation: minutes to hours). No trigger is recorded, no
    watched coin is bought; the only trace is "boost loop error" each scan and, after 2 h, the quiet-scanner alert.
    Fix: drop rows that aren't dicts in scan_coins/board, and read the numbers through a tolerant helper (a float()
    that returns None on junk, as pumpportal._f does), skipping the row rather than the scan."""
    from .test_boost import NOW, FakeScanApi, boost_engine, coin

    eng = boost_engine([10.0] * 20)
    eng.boost_api = FakeScanApi([bad, coin("GOOD", frac=0.62, now=NOW)])
    for _ in range(3):
        try:
            await eng.boost_once()
        except Exception:
            pass                                          # _loop logs it and tries again at the next scan
        eng.clock.advance(5)
    assert any(t.mint == "GOOD" for t in eng.shadow.trades), "three scans and the good coin was never judged"


async def test_memebot_simulate_doesnt_save_its_synthetic_journal_as_the_real_journals_backup(tmp_path):
    """Injected: `memebot simulate` (24 h by default, from 14:13 UTC on the sim clock) run in the bot's folder.
    Broken: at the sim's UTC midnight record_equity_once backs up self.store (the simulator's in-memory journal) to
    cfg.storage.db_path's backups folder (engine.py:3661-3663 -> backup_journal): data/backups/memebot-2026-09-22.db
    is a synthetic market dressed as a backup of the real journal, and backup_journal's pruning (store.py:652) counts
    it, so with older real backups it deletes one of them. Fix: back up only when the store is the file at
    cfg.storage.db_path (compare self.store.path with it), or set storage.backup_keep = 0 in run_simulation's config
    copy."""
    from memebot.backtest.runner import run_simulation

    cfg = Config()
    cfg.storage.db_path = str(tmp_path / "data" / "memebot.db")
    await run_simulation(cfg, hours=10.5, seed=7, step_s=60.0)
    made = sorted(p.name for p in (tmp_path / "data").glob("backups/*.db"))
    assert made == [], f"backups of the real journal made by the simulator: {made}"
