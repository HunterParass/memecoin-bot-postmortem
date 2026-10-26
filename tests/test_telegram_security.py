"""Telegram control and self-update hardening (security audit, Oct 12)."""

import asyncio
import json
import time

import httpx
import pytest

from memebot.notify.telegram_bot import TelegramCommander
from memebot.supervisor import EXIT_RESTART
from memebot.utils import version

from .test_engine import make_engine


def msg(text, chat=42, sender=42, ctype="private", age_s=0, **extra):
    return {"chat": {"id": chat, "type": ctype}, "from": {"id": sender}, "date": int(time.time() - age_s),
            "text": text, **extra}


class FakeTelegram:
    """getUpdates as Telegram does it: an offset above an update's id confirms (deletes) it."""

    def __init__(self, messages):
        self.updates = [{"update_id": i + 1, "message": m} for i, m in enumerate(messages)]
        self.confirmed = 0
        self.sent = []

    async def handler(self, request):
        await asyncio.sleep(0.005)   # a real request lets other tasks run
        if request.url.path.endswith("/getUpdates"):
            self.confirmed = max(self.confirmed, int(request.url.params.get("offset", 0)))
            res = [u for u in self.updates if u["update_id"] >= self.confirmed]
            return httpx.Response(200, json={"ok": True, "result": res[:int(request.url.params.get("limit", 100))]})
        self.sent.append(json.loads(request.content)["text"])
        return httpx.Response(200, json={"ok": True})

    def commander(self, eng):
        client = httpx.AsyncClient(transport=httpx.MockTransport(self.handler))
        return TelegramCommander("TOKEN", "42", eng, client=client, poll_timeout=0)


@pytest.mark.parametrize("m", [
    msg("/killswitch", chat=-1001, sender=42, ctype="supergroup"),            # a group, even one with the owner in it
    msg("/killswitch", chat=42, sender=777),                                  # someone else's user id
    msg("/killswitch", sender_chat={"id": -1009}),                            # an anonymous admin / channel
    msg("/killswitch", forward_origin={"type": "user", "sender_user": {"id": 5}}),   # forwarded from someone else
    msg("/killswitch", via_bot={"id": 9}),                                    # text written by an inline bot
])
async def test_only_the_owners_private_messages_are_obeyed(m):
    eng, _, _ = make_engine()
    tg = FakeTelegram([m]).commander(eng)
    assert await tg.poll_once() == 0 and not eng.risk.state.kill_switch


async def test_a_command_sent_while_the_bot_was_down_is_not_run():
    eng, _, _ = make_engine()
    fake = FakeTelegram([msg("/killswitch", age_s=6 * 3600)])
    tg = fake.commander(eng)
    assert await tg.poll_once() == 0 and not eng.risk.state.kill_switch and "Ignored /killswitch" in fake.sent[0]


async def test_restart_yes_is_confirmed_before_the_restart_so_it_runs_once(tmp_path):
    """Before: engine.run() cancelled the commander before its next getUpdates, the update stayed unconfirmed and
    every new process restarted again (a restart loop for up to 24 h)."""
    fake = FakeTelegram([msg("/restart yes")])
    restarts = 0
    for _ in range(3):   # three bot processes in a row
        eng, _, _ = make_engine()
        eng.heartbeat_file = str(tmp_path / "heartbeat")
        tg = fake.commander(eng)
        task = asyncio.create_task(tg.run())
        eng.stop = task.cancel   # what engine.run() does to its runners once _stop is set
        try:
            await asyncio.wait_for(task, 2)
        except (asyncio.CancelledError, asyncio.TimeoutError):
            pass
        restarts += eng.exit_code == EXIT_RESTART
    assert restarts == 1 and fake.confirmed == 2


async def test_update_needs_the_listed_hash_and_live_needs_more(monkeypatch, tmp_path):
    for k in version.KEY_ENV:   # no wallet key on this "PC" (with one, paper asks for 'live' too: Oct 26 review)
        monkeypatch.delenv(k, raising=False)
    eng, _, _ = make_engine()
    eng.cfg.notify.telegram_allow_update = True
    eng.heartbeat_file = str(tmp_path / "heartbeat")
    installs = []
    plan = version.UpdatePlan("aaaabbbbcccc1111", ["aaaabbb N Mallory: Faster exits"], 1, "1 file changed", [])
    monkeypatch.setattr(version, "update_plan", lambda limit=8: plan)
    monkeypatch.setattr(version, "install_exact",
                        lambda t: installs.append(t) or version.PullResult(True, "updated 1 -> 2", "1", "2"))
    tg = TelegramCommander("TOKEN", "42", eng)
    # the owner confirmed an earlier listing; the branch moved since: nothing is installed
    assert "not the version on offer" in await tg.handle("/update 0000bbbbcccc1111") and not installs
    monkeypatch.setattr(eng.executor, "simulated", False)    # live money
    assert "REAL money" in await tg.handle("/update aaaabbbbcccc1111") and not installs
    plan.risky = ["pyproject.toml"]
    assert "on the PC" in await tg.handle("/update aaaabbbbcccc1111 live") and not installs
    plan.risky = []
    assert "Installed" in await tg.handle("/update aaaabbbbcccc1111 live") and installs == ["aaaabbbbcccc1111"]
    await tg.close()


def test_git_and_pip_never_see_the_wallet_key(monkeypatch):
    monkeypatch.setenv("MEMEBOT_WALLET_PRIVATE_KEY", "secret")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:abc")
    env = version._env()
    assert "MEMEBOT_WALLET_PRIVATE_KEY" not in env and "TELEGRAM_BOT_TOKEN" not in env and "PATH" in env


def test_install_exact_stops_at_the_confirmed_commit(tmp_path, monkeypatch):
    import subprocess

    def git(*a, cwd):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *a],
                              cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()

    origin, clone = tmp_path / "origin", tmp_path / "clone"
    origin.mkdir()
    git("init", "-q", "-b", "main", cwd=origin)
    (origin / "a.py").write_text("1")
    git("add", ".", cwd=origin)
    git("commit", "-qm", "one", cwd=origin)
    git("clone", "-q", str(origin), str(clone), cwd=tmp_path)
    (origin / "a.py").write_text("2")
    git("commit", "-qam", "two (reviewed)", cwd=origin)
    monkeypatch.setattr(version, "REPO", clone)
    plan = version.update_plan()
    assert plan.count == 1 and "two (reviewed)" in plan.commits[0]
    (origin / "a.py").write_text("evil")
    git("commit", "-qam", "three (pushed after the review)", cwd=origin)
    git("fetch", "-q", cwd=clone)                           # e.g. the bot's own update check
    res = version.install_exact(plan.target)
    assert res.ok and (clone / "a.py").read_text() == "2"   # the reviewed commit, not the newer one


def test_dashboard_refuses_a_rebound_domain():
    from memebot.dashboard.server import host_allowed

    assert host_allowed("127.0.0.1:8787") and host_allowed("localhost:8787") and host_allowed("[::1]:8787")
    assert host_allowed("192.168.1.20:8787") and host_allowed("100.64.12.34:8787")
    assert not host_allowed("attacker.example:8787") and not host_allowed("") and not host_allowed(None)
    # names nobody else can register: a Tailscale name (the README's phone setup), mDNS, the PC's own name
    assert host_allowed("home-pc.tail1234.ts.net:8787") and host_allowed("home-pc.local:8787")
    assert host_allowed("DESKTOP-ABC123:8787")
    assert not host_allowed("ts.net.attacker.example") and not host_allowed("evil.localhost.example")


async def test_research_runs_only_the_listed_tests_and_sends_their_output(monkeypatch, tmp_path):
    """Oct 18: /research <name> runs a pre-registered test on the home PC and sends its output to the phone. Only the
    listed names; nothing from the message reaches the command line; one at a time; long output in a few messages."""
    import memebot.notify.telegram_bot as tb

    ran = []

    def fake_run(argv, timeout_s=tb.RESEARCH_TIMEOUT_S):
        ran.append(argv)
        if "export-shadow" in argv:
            return 0, "wrote 4000 shadow trades"
        return 0, "VERDICT: INSUFFICIENT\n" + "x" * 9000           # long: split over messages
    monkeypatch.setattr(tb, "run_research", fake_run)
    eng, _, _ = make_engine()
    eng.cfg.storage.log_dir = str(tmp_path)          # where the whole output is saved (Oct 19)
    fake = FakeTelegram([msg("/research night; rm -rf /")])
    tg = fake.commander(eng)
    assert "Started night" in await tg.handle("/research night")
    assert "already running" in await tg.handle("/research paceweek")
    await asyncio.gather(*list(eng._bg_tasks))
    cfg = str((tb.Path("config.yaml")).resolve())                  # the bot's own config (third review, Oct 20)
    assert ran == [[tb.sys.executable, "research/night_test.py", "--config", cfg]]
    assert fake.sent[0].startswith("/research night\nVERDICT: INSUFFICIENT") and len(fake.sent) == 4
    assert all(len(t) <= 4000 for t in fake.sent)
    assert "Runs a pre-registered test" in await tg.handle("/research anything-else")
    ran.clear()
    fake.sent.clear()
    await tg.handle("/research entities")
    await asyncio.gather(*list(eng._bg_tasks))
    export = ran[0][-1]
    assert ran[0][1:6] == ["-m", "memebot", "--config", cfg, "export-shadow"] and export.startswith("research/shadow_")
    assert ran[1] == [tb.sys.executable, "research/nevergrad_entry_study.py", "--config", cfg, "--entities", export]


def test_research_steps_run_in_the_bot_folder_with_utf8_output():
    import sys

    from memebot.notify.telegram_bot import run_research

    code, out = run_research([sys.executable, "-c", "import os; print('→ ok', os.getcwd())"])
    assert code == 0 and "→ ok" in out
    code, out = run_research([sys.executable, "-c", "import time; time.sleep(5)"], timeout_s=0.5)
    assert code == 1 and "stopped after" in out


async def test_switch_flips_only_the_tested_switches_to_their_frozen_values(tmp_path):
    """Oct 19: /switch turns a pre-registered trading switch on or off from the phone, once its test has read. Only
    the listed switches and their frozen values; it needs the update permission, the supervisor and a 'yes'."""
    from memebot.config import load_config
    from memebot.supervisor import EXIT_RESTART

    cfg_file = tmp_path / "config.yaml"
    cfg_file.write_text("mode: paper\nstrategies:\n  boost:\n    skip_hours_utc: [0, 1, 2, 3, 4, 5]   # the night\n"
                        "    slow_market_max_grads: 0\n", encoding="utf-8")
    eng, _, _ = make_engine()
    tg = TelegramCommander("TOKEN", "42", eng)
    listing = await tg.handle("/switch")
    assert "slowmarket: off" in listing and "night: on" in listing
    assert "Changing settings from Telegram is off" in await tg.handle("/switch slowmarket on yes")
    eng.cfg.notify.telegram_allow_update = True
    assert "not running under `memebot supervise`" in await tg.handle("/switch slowmarket on yes")
    eng.heartbeat_file = str(tmp_path / "heartbeat")
    assert "which config file" in await tg.handle("/switch slowmarket on yes")
    eng.config_path = str(cfg_file)
    ask = await tg.handle("/switch slowmarket on")
    assert "slow_market_max_grads to 40" in ask and "/switch slowmarket on yes" in ask and eng.exit_code != EXIT_RESTART
    assert "already on" in await tg.handle("/switch night on")
    assert "Send /switch" in await tg.handle("/switch slowmarket 15")      # no other values reach the file
    assert "Trading switches" in await tg.handle("/switch risk.max_position_sol")
    done = await tg.handle("/switch slowmarket on yes")
    assert "0 -> 40" in done and eng.exit_code == EXIT_RESTART
    assert load_config(str(cfg_file)).strategies.boost.slow_market_max_grads == 40
    # third review (Oct 20): the state comes from the file (the next start), one change waits for the restart
    assert "slowmarket: on" in await tg.handle("/switch")
    assert "waiting for the restart" in await tg.handle("/switch night off yes")
    tg._switch_pending = None                                         # as after the restart
    await tg.handle("/switch night off yes")
    text = cfg_file.read_text(encoding="utf-8")
    assert load_config(str(cfg_file)).strategies.boost.skip_hours_utc == [] and "# the night" in text
    assert not list(tmp_path.glob("*.switch.tmp"))                   # written next to it, then renamed over it
    tg._switch_pending = None
    eng.executor.simulated = False                                    # real money: changed at the PC only
    assert "REAL money" in await tg.handle("/switch slowmarket off yes")
    assert load_config(str(cfg_file)).strategies.boost.slow_market_max_grads == 40
