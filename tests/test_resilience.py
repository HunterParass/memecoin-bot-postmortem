"""Unattended operation: internet outages, crash/freeze restarts, one instance only, DB pruning."""

import subprocess
import sys
import time

import pytest

from memebot.notify.telegram import Notifier
from memebot.portfolio.store import Store
from memebot.supervisor import Supervisor
from memebot.utils.net import NetHealth
from memebot.utils.singleton import AlreadyRunning, InstanceLock

from .conftest import make_candidate
from .test_engine import make_engine


class Recorder(Notifier):
    def __init__(self):
        super().__init__()
        self.sent = []

    async def send(self, kind, text):
        self.sent.append((kind, text))


def test_net_health_needs_sustained_failures():
    t = [1000.0]
    net = NetHealth(offline_after_s=45, min_failures=3, clock=lambda: t[0])
    assert not net.is_offline()
    for _ in range(3):
        net.fail()
    assert not net.is_offline()          # failing, but not for long yet
    t[0] += 50
    assert net.is_offline()
    net.ok()
    assert not net.is_offline() and net.offline_since() is None
    net.fail()
    t[0] += 100
    assert not net.is_offline()          # a single failed call is not an outage


async def test_engine_pauses_entries_while_offline_and_resumes_after_grace():
    eng, market, clock = make_engine()
    net = NetHealth(offline_after_s=45, clock=clock.now)
    eng.net = net
    eng.notifier = Recorder()
    await eng.add_candidate(make_candidate("GOOD"))
    await eng.evaluate_once()            # first confirmation

    for _ in range(4):
        net.fail()
    clock.advance(50)
    await eng.check_network_once()
    assert eng.offline_since is not None
    assert "connection lost" in eng.notifier.sent[-1][1]
    await eng.evaluate_once()
    assert not eng.portfolio.open_positions()  # no entries while offline

    clock.advance(600)
    net.ok()
    await eng.check_network_once()
    assert eng.offline_since is None and eng.outages_today == 1
    assert "Back online after" in eng.notifier.sent[-1][1]
    assert all(not w.signal_streak for w in eng.watchlist.values())  # stale confirmations dropped

    await eng.evaluate_once()
    clock.advance(25)
    await eng.evaluate_once()
    assert not eng.portfolio.open_positions()  # still inside the resume grace period
    clock.advance(eng.cfg.resilience.resume_grace_s)
    await eng.evaluate_once()
    clock.advance(25)
    await eng.evaluate_once()
    assert eng.portfolio.open_positions()


async def test_startup_note_reports_downtime_and_restart_reason():
    eng, market, clock = make_engine()
    eng.store.equity(clock.now() - 3 * 3600, 5.0, 5.0, 0, "neutral")
    eng.restart_note = "it crashed with exit code 1 after 30 min"
    note = eng._startup_note(clock.now())
    assert "crashed" in note and "3.0 h" in note and "outside alarm" not in note   # not known: no warning


async def test_the_start_message_says_when_no_outside_alarm_is_set_up():
    """Oct 22: the PC was off for 36 h and nothing said so until it was back: HEARTBEAT_URL wasn't watching."""
    eng, market, clock = make_engine()
    eng.store.equity(clock.now() - 36 * 3600, 5.0, 5.0, 0, "neutral")
    eng.heartbeat_alarm = False
    note = eng._startup_note(clock.now())
    assert "36.0 h (1 d 12 h)" in note and "Nothing told you while it was down" in note and "HEARTBEAT_URL" in note
    eng.heartbeat_alarm = True
    assert "HEARTBEAT_URL" not in eng._startup_note(clock.now())


async def test_heartbeat_file_is_touched(tmp_path):
    eng, market, clock = make_engine()
    eng.heartbeat_file = str(tmp_path / "hb")
    await eng.record_equity_once()
    assert (tmp_path / "hb").exists()


def test_store_prune_keeps_what_matters():
    s = Store(":memory:")
    s.event("skip", "old", ts=100)
    s.event("halt", "old but important", ts=100)
    s.event("skip", "new", ts=10_000)
    s.equity(100, 1.0, 1.0, 0, "neutral")
    assert s.prune(5_000) == 1
    kinds = [(r["kind"], r["message"]) for r in s.query("SELECT kind, message FROM events")]
    assert ("halt", "old but important") in kinds and ("skip", "new") in kinds and len(kinds) == 2
    assert s.last_equity_ts() == 100


def test_instance_lock(tmp_path):
    p = tmp_path / "bot.lock"
    with InstanceLock(p):
        with pytest.raises(AlreadyRunning):
            InstanceLock(p).acquire()
    InstanceLock(p).acquire().release()


# --------------------------------------------------------------- supervisor
class ScriptSupervisor(Supervisor):
    """Runs tiny scripts instead of the real bot. Each run pops the next script."""

    def __init__(self, scripts, tmp_path, **kw):
        super().__init__([], log_dir=str(tmp_path / "logs"), min_backoff_s=0.05, max_backoff_s=0.1,
                         poll_s=0.1, **kw)
        self.scripts = list(scripts)
        self.reasons = []

    def spawn(self, reason):
        self.reasons.append(reason)
        return subprocess.Popen([sys.executable, "-c", self.scripts.pop(0)])


def test_supervisor_restarts_after_crash_then_stops_on_clean_exit(tmp_path):
    sup = ScriptSupervisor(["import sys; sys.exit(1)", "import sys; sys.exit(0)"], tmp_path)
    assert sup.run() == 0
    assert sup.restarts == 1
    assert sup.reasons[0] is None and "exit code 1" in sup.reasons[1]


def test_supervisor_does_not_loop_on_refusal(tmp_path):
    sup = ScriptSupervisor(["import sys; sys.exit(2)", "raise SystemExit('should not run')"], tmp_path)
    assert sup.run() == 2
    assert sup.restarts == 0 and len(sup.scripts) == 1


def test_supervisor_restarts_a_frozen_bot(tmp_path):
    sup = ScriptSupervisor(["import time; time.sleep(60)", "import sys; sys.exit(0)"], tmp_path,
                           stall_timeout_s=0.3, startup_grace_s=0.3)
    t0 = time.time()
    assert sup.run() == 0
    assert sup.restarts == 1 and sup.reasons[1] == "it stopped responding"
    assert time.time() - t0 < 30


def test_supervisor_restarts_straight_away_when_asked(tmp_path):
    sup = ScriptSupervisor(["import sys; sys.exit(4)", "import sys; sys.exit(0)"], tmp_path)
    assert sup.run() == 0
    assert sup.reasons == [None, "a restart was asked for"] and sup.restarts == 0   # not counted as a crash


def test_restart_request_file_stops_a_supervised_bot_with_the_restart_code(tmp_path):
    from memebot.supervisor import EXIT_RESTART, RESTART_REQUEST

    eng, _, _ = make_engine()
    eng._check_restart_request()                                   # not supervised, no file: nothing
    assert eng.exit_code == 0
    eng.heartbeat_file = str(tmp_path / "heartbeat")
    eng._check_restart_request()
    assert eng.exit_code == 0 and not eng._stop.is_set()
    (tmp_path / RESTART_REQUEST).write_text("pulled a new version")
    eng._check_restart_request()
    assert eng.exit_code == EXIT_RESTART and eng._stop.is_set() and not (tmp_path / RESTART_REQUEST).exists()


async def test_telegram_update_lists_then_installs_only_when_allowed(monkeypatch, tmp_path):
    from memebot.notify.telegram_bot import TelegramCommander
    from memebot.supervisor import EXIT_RESTART
    from memebot.utils import version

    for k in version.KEY_ENV:   # no wallet key on this "PC" (with one, paper asks for 'live' too: Oct 26 review)
        monkeypatch.delenv(k, raising=False)
    eng, _, _ = make_engine()
    tg = TelegramCommander("TOKEN", "42", eng)
    installs = []
    plan = version.UpdatePlan("abcdef1234567890", ["abcdef1 G Claude: Faster exits", "0123456 G Claude: New report"],
                              2, "3 files changed", [])
    monkeypatch.setattr(version, "update_plan", lambda limit=8: plan)
    monkeypatch.setattr(version, "install_exact",
                        lambda t: installs.append(t) or version.PullResult(True, "updated 111 -> 222", "111", "222"))
    listing = await tg.handle("/update")
    assert "2 new commit(s)" in listing and "Faster exits" in listing and "/update abcdef1234567890" in listing
    assert "is off" in await tg.handle("/update abcdef1234567890") and not installs          # off by default
    eng.cfg.notify.telegram_allow_update = True
    assert "not running under" in await tg.handle("/update abcdef1234567890") and not installs
    eng.heartbeat_file = str(tmp_path / "heartbeat")
    assert "not the version on offer" in await tg.handle("/update yes") and not installs   # "yes" no longer installs
    assert "not the version on offer" in await tg.handle("/update 99999999999999") and not installs
    reply = await tg.handle("/update abcdef1234567890")
    assert "updated 111 -> 222" in reply and installs == ["abcdef1234567890"] and eng.exit_code == EXIT_RESTART
    monkeypatch.setattr(version, "update_plan", lambda limit=8: None)
    assert "up to date" in await tg.handle("/update")
    assert "/restart yes" in await tg.handle("/restart")
    await tg.close()
