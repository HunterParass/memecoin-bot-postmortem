"""The Oct 26 security review's open findings, closed (research/SECURITY_OCT26.md): finding 5 (a second factor
Telegram doesn't hold, and Telegram's sales at the normal slippage), 8 (a 16-character update hash), 10 (a key for
the dashboard beyond 127.0.0.1) and the hashed lock file for the libraries. Fakes only: no network, no real .env."""

import argparse
import http.client
import threading
import time
from pathlib import Path

import pytest

from memebot.models import Fill, Side
from memebot.notify import totp
from memebot.notify.telegram_bot import TOTP_KV, TelegramCommander
from memebot.supervisor import EXIT_RESTART
from memebot.utils import version

from .conftest import make_candidate
from .test_engine import make_engine
from .test_security_oct26 import _pc_update, git, push, repo  # noqa: F401 (repo is a fixture)

ROOT = Path(__file__).resolve().parents[1]
SECRET = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"   # RFC 6238's test key ("12345678901234567890"), never a real one


def code(offset_s: float = 0.0) -> str:
    return totp.code_at(SECRET, time.time() + offset_s)


def wrong() -> str:
    near = {code(d) for d in (-60, -30, 0, 30, 60)}
    return next(c for c in (f"{i:06d}" for i in range(20)) if c not in near)


# ------------------------------------------------------------------ the TOTP itself
def test_codes_match_rfc_6238():
    """RFC 6238 appendix B (SHA-1), its 8-digit codes cut to the 6 an authenticator app shows."""
    for t, want in ((59, "287082"), (1111111109, "081804"), (1111111111, "050471"), (1234567890, "005924"),
                    (2000000000, "279037"), (20000000000, "353130")):
        assert totp.code_at(SECRET, t) == want


def test_a_code_works_once_within_one_step_either_side():
    t = 1_800_000_015.0
    g = totp.Guard(SECRET)
    assert g.check(totp.code_at(SECRET, t), t) == "ok"
    assert g.check(totp.code_at(SECRET, t), t + 5) == "wrong"            # replayed
    assert g.check(totp.code_at(SECRET, t - 30), t + 5) == "wrong"       # older than the one used
    assert g.check(totp.code_at(SECRET, t + 30), t + 5) == "ok"          # the next one (a clock 30 s ahead)
    assert g.check(totp.code_at(SECRET, t + 120), t + 5) == "wrong"      # outside the window
    assert g.check("12345", t) == "wrong" and g.check(None, t) == "missing"
    assert totp.step_of(SECRET, "abcdef", t) is None


def test_five_wrong_codes_lock_it_even_for_the_right_code_then_it_opens_again():
    t = 1_800_000_015.0
    g = totp.Guard(SECRET)
    bad = next(c for c in ("000000", "000001", "000002", "000003")
               if c not in {totp.code_at(SECRET, t + d) for d in (-30, 0, 30)})
    assert [g.check(bad, t + i) for i in range(5)] == ["wrong"] * 4 + ["lockout"]
    assert g.check(totp.code_at(SECRET, t + 10), t + 10) == "locked"
    restored = totp.Guard(SECRET, g.state())                             # the journal's copy, after a restart
    assert restored.check(totp.code_at(SECRET, t + 10), t + 10) == "locked"
    later = t + totp.LOCK_S + 5
    assert restored.check(totp.code_at(SECRET, later), later) == "ok"
    old = totp.Guard(SECRET)                                             # wrong codes over more than 10 min
    assert [old.check(bad, t + i * 200) for i in range(5)] == ["wrong"] * 5


def test_the_otpauth_link_and_the_optional_qr(monkeypatch, capsys):
    import sys
    import types

    link = totp.uri(SECRET, "home pc")
    assert link == (f"otpauth://totp/memebot:home%20pc?secret={SECRET}&issuer=memebot&algorithm=SHA1&digits=6"
                    "&period=30")
    monkeypatch.setitem(sys.modules, "qrcode", None)                     # not installed: no hard dependency
    assert totp.print_qr(link) is False
    shown = []

    class QR:
        def __init__(self, **kw):
            pass

        def add_data(self, data):
            shown.append(data)

        def make(self, fit=True):
            pass

        def print_ascii(self, invert=False):
            print("##QR##")

    monkeypatch.setitem(sys.modules, "qrcode", types.SimpleNamespace(QRCode=QR))
    assert totp.print_qr(link) is True and shown == [link] and "##QR##" in capsys.readouterr().out


def test_the_secret_is_redacted_and_kept_from_git_and_pip(monkeypatch):
    from memebot.config import Secrets

    monkeypatch.setenv(totp.ENV, SECRET)
    assert SECRET in Secrets.from_env().secret_values() and totp.ENV not in version._env()


# ------------------------------------------------------------------ Telegram: the code on the commands that act
async def test_sellall_needs_the_code_once_set_up_and_a_code_works_once(monkeypatch):
    monkeypatch.setenv(totp.ENV, SECRET)
    eng, _, _ = make_engine()
    sold = []

    async def sell_all(reason="manual sell-all", urgent=True):
        sold.append(urgent)
        return "No open positions."

    monkeypatch.setattr(eng, "sell_all", sell_all)
    tg = TelegramCommander("TOKEN", "42", eng)
    assert "'/sellall yes <code>'" in await tg.handle("/sellall")
    reply = await tg.handle("/sellall yes")
    assert "6-digit code your authenticator app shows" in reply and not sold
    c = code()
    assert await tg.handle(f"/sellall yes {c}") == "No open positions." and sold == [False]
    assert "already used" in await tg.handle(f"/sellall yes {c}") and sold == [False]
    # a restart (the journal keeps the last code used): a code read off the chat can't be sent again
    assert "already used" in await TelegramCommander("TOKEN", "42", eng).handle(f"/sellall yes {c}")
    assert eng.store.kv_get(TOTP_KV)["last_step"] >= int(time.time() // 30) - 1
    await tg.close()


async def test_restart_update_and_switch_need_the_code(monkeypatch, tmp_path):
    monkeypatch.setenv(totp.ENV, SECRET)
    for k in version.KEY_ENV:
        monkeypatch.delenv(k, raising=False)

    def engine():
        eng, _, _ = make_engine()
        eng.cfg.notify.telegram_allow_update = True
        eng.heartbeat_file = str(tmp_path / "heartbeat")
        return eng, TelegramCommander("TOKEN", "42", eng)

    eng, tg = engine()
    assert "'/restart yes <code>'" in await tg.handle("/restart")
    assert "authenticator" in await tg.handle("/restart yes") and eng.exit_code != EXIT_RESTART
    assert "Restarting" in await tg.handle(f"/restart yes {code()}") and eng.exit_code == EXIT_RESTART

    eng, tg = engine()
    installs = []
    plan = version.UpdatePlan("aaaabbbbcccc1111dddd", ["aaaabbb N Claude: Faster exits"], 1, "1 file changed", [])
    monkeypatch.setattr(version, "update_plan", lambda limit=8: plan)
    monkeypatch.setattr(version, "install_exact",
                        lambda t: installs.append(t) or version.PullResult(True, "updated 1 -> 2", "1", "2"))
    assert "'/update aaaabbbbcccc1111 <code>'" in await tg.handle("/update")
    assert "authenticator" in await tg.handle("/update aaaabbbbcccc1111") and not installs
    assert "Wrong code" in await tg.handle(f"/update aaaabbbbcccc1111 {wrong()}") and not installs
    assert "Installed" in await tg.handle(f"/update aaaabbbbcccc1111 {code()}") and installs == [plan.target]

    eng, tg = engine()
    cfg_file = tmp_path / "config.yaml"
    cfg_file.write_text("mode: paper\nstrategies:\n  boost:\n    slow_market_max_grads: 0\n", encoding="utf-8")
    eng.config_path = str(cfg_file)
    assert "'/switch slowmarket on yes <code>'" in await tg.handle("/switch slowmarket on")
    assert "authenticator" in await tg.handle("/switch slowmarket on yes") and "grads: 0" in cfg_file.read_text()
    assert "0 -> 40" in await tg.handle(f"/switch slowmarket on yes {code()}")


async def test_five_wrong_codes_lock_the_commands_and_say_so_by_email_too(monkeypatch, tmp_path):
    monkeypatch.setenv(totp.ENV, SECRET)
    eng, _, _ = make_engine()
    eng.heartbeat_file = str(tmp_path / "heartbeat")
    sent = []

    async def send(kind, text):
        sent.append((kind, text))

    monkeypatch.setattr(eng.notifier, "send", send)
    tg = TelegramCommander("TOKEN", "42", eng)
    for i in range(4):
        assert f"({i + 1} of 5 tries in 10 min)" in await tg.handle(f"/restart yes {wrong()}")
    assert "locked until" in await tg.handle(f"/restart yes {wrong()}")
    assert sent and sent[0][0] == "error" and "Too many wrong codes" in sent[0][1]
    assert "locked until" in await tg.handle(f"/restart yes {code()}") and eng.exit_code != EXIT_RESTART
    assert "locked until" in await TelegramCommander("TOKEN", "42", eng).handle(f"/sellall yes {code()}")
    assert len(sent) == 1                                                  # announced once


async def test_without_a_code_set_up_nothing_changes(monkeypatch, tmp_path):
    monkeypatch.delenv(totp.ENV, raising=False)
    eng, _, _ = make_engine()
    eng.heartbeat_file = str(tmp_path / "heartbeat")
    tg = TelegramCommander("TOKEN", "42", eng)
    assert "'/restart yes'" in await tg.handle("/restart")
    assert "Restarting" in await tg.handle("/restart yes") and eng.exit_code == EXIT_RESTART


# ------------------------------------------------------------------ Telegram's sales: normal slippage first
async def _held(eng, clock):
    await eng.add_candidate(make_candidate("GOOD"))
    await eng.evaluate_once()
    clock.advance(25)
    await eng.evaluate_once()
    [p] = eng.portfolio.open_positions()
    return p


def _record_sells(eng, monkeypatch, fail_first=0):
    reqs, real = [], eng.executor.sell

    async def sell(req):
        reqs.append(req)
        if len(reqs) <= fail_first:
            return Fill(False, Side.SELL, req.mint, error="slippage tolerance exceeded", simulated=True)
        return await real(req)

    monkeypatch.setattr(eng.executor, "sell", sell)
    return reqs


async def test_telegram_sales_start_at_the_normal_slippage_and_widen_only_after_a_failure(monkeypatch):
    """Finding 5: /sellall sold at the emergency slippage (25%): someone in the owner's Telegram account who also
    runs a sandwich bot could take up to that much of every open position."""
    monkeypatch.delenv(totp.ENV, raising=False)
    eng, _, clock = make_engine()
    exe = eng.cfg.execution
    p = await _held(eng, clock)
    reqs = _record_sells(eng, monkeypatch, fail_first=1)
    tg = TelegramCommander("TOKEN", "42", eng)
    reply = await tg.handle("/sell GOOD")
    assert "FAILED" in reply and "Send it again" in reply
    assert reqs[0].slippage_bps == exe.default_slippage_bps and not reqs[0].urgent        # was 2500
    assert "Sold" in await tg.handle("/sellall yes") and not p.is_open
    assert exe.default_slippage_bps < reqs[1].slippage_bps <= exe.max_normal_slippage_bps  # wider after the failure
    # the bot's own urgent sales (the insider alarm) keep the emergency slippage
    eng2, _, clock2 = make_engine()
    await _held(eng2, clock2)
    reqs2 = _record_sells(eng2, monkeypatch)
    await eng2.sell_position("GOOD", "insiders sold 80% of their bag")
    assert reqs2[0].urgent and reqs2[0].slippage_bps == exe.emergency_slippage_bps


# ------------------------------------------------------------------ finding 8: 16 hex characters
async def test_update_needs_16_hex_characters(monkeypatch, tmp_path):
    monkeypatch.delenv(totp.ENV, raising=False)
    for k in version.KEY_ENV:
        monkeypatch.delenv(k, raising=False)
    eng, _, _ = make_engine()
    eng.cfg.notify.telegram_allow_update = True
    eng.heartbeat_file = str(tmp_path / "heartbeat")
    installs = []
    plan = version.UpdatePlan("aaaabbbbcccc1111dddd", ["aaaabbb N Claude: x"], 1, "1 file changed", [])
    monkeypatch.setattr(version, "update_plan", lambda limit=8: plan)
    monkeypatch.setattr(version, "install_exact",
                        lambda t: installs.append(t) or version.PullResult(True, "updated 1 -> 2", "1", "2"))
    tg = TelegramCommander("TOKEN", "42", eng)
    listing = await tg.handle("/update")
    assert "up to aaaabbbbcccc1111:" in listing and "'/update aaaabbbbcccc1111'" in listing
    assert "not the version on offer" in await tg.handle("/update aaaabbbbcccc") and not installs   # 12: refused
    assert "Installed" in await tg.handle("/update aaaabbbbcccc1111") and installs == [plan.target]


# ------------------------------------------------------------------ finding 10: the dashboard's key
def test_the_dashboard_needs_a_key_only_beyond_this_computer():
    from memebot.dashboard.server import needs_key

    assert not any(needs_key(h) for h in ("127.0.0.1", "::1", "[::1]", "localhost", "127.0.0.2"))
    assert all(needs_key(h) for h in ("0.0.0.0", "192.168.1.20", "100.64.12.34", "::", "home-pc"))


def _raw(port, path, cookie=None):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    conn.request("GET", path, headers={"Cookie": cookie} if cookie else {})
    r = conn.getresponse()
    out = (r.status, {k.lower(): v for k, v in r.getheaders()}, r.read())
    conn.close()
    return out


def test_a_lan_dashboard_lets_in_only_the_link_with_its_key_then_its_cookie(tmp_path):
    from memebot.config import Config
    from memebot.dashboard.server import COOKIE, Dashboard, new_key, serve
    from memebot.portfolio.store import Store

    Store(tmp_path / "j.db").close()   # an empty journal
    key = new_key()
    assert len(key) >= 20 and key != new_key()
    dash = Dashboard(Config(), tmp_path / "j.db", clock=lambda: 1_791_700_000.0, token=key)
    server = serve(dash, "127.0.0.1", 0)   # bound here for the test; --lan binds 0.0.0.0 with the same check
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        for path in ("/", "/api/live", "/api/config", "/app.js", f"/?key={key[:-1]}", "/?key="):
            assert _raw(port, path)[0] == 401
        assert _raw(port, "/api/live", cookie=f"{COOKIE}=wrong")[0] == 401
        status, headers, _ = _raw(port, f"/?key={key}")
        assert status == 303 and headers["location"] == "/"                # the key leaves the address bar
        assert headers["set-cookie"].startswith(f"{COOKIE}={key};") and "HttpOnly" in headers["set-cookie"]
        assert _raw(port, f"//attacker.example/?key={key}")[1]["location"] == "/"   # never sent elsewhere
        jar = f"{COOKIE}={key}"
        assert _raw(port, "/", cookie=jar)[0] == 200 and _raw(port, "/api/live", cookie=jar)[0] == 200
    finally:
        server.shutdown()
        server.server_close()
        dash.close()


# ------------------------------------------------------------------ the libraries: a hashed lock file
def test_the_lock_pins_every_library_with_hashes():
    """Every runtime library of pyproject.toml (and its [all] extra) is pinned to one version that satisfies it,
    each with its files' hashes, plus the tools pip needs to install the bot itself."""
    import tomllib

    Requirement = pytest.importorskip("packaging.requirements").Requirement
    lock =version.parse_lock((ROOT / version.LOCK).read_text(encoding="utf-8"))
    proj = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    for spec in proj["dependencies"] + proj["optional-dependencies"]["all"]:
        req = Requirement(spec)
        pins = [v for k, v in lock.items() if k.split(";")[0] == req.name.lower().replace("_", "-")]
        assert pins, f"{req.name} isn't in {version.LOCK}: rebuild it (the command at its top)"
        assert all(req.specifier.contains(ver) for ver, _ in pins), (req.name, pins)
    assert {"setuptools", "wheel"} <= {k.split(";")[0] for k in lock}
    assert all(hashes and all(h.startswith("sha256:") for h in hashes) for _, hashes in lock.values())


def test_pip_installs_from_the_lock_with_hashes_then_the_bot_without_fetching(monkeypatch, tmp_path):
    monkeypatch.setattr(version, "REPO", tmp_path)
    assert version.install_steps() == [["install", "--quiet", "-e", ".[all]"]]      # no lock: as before
    (tmp_path / version.LOCK).write_text("x==1 \\\n    --hash=sha256:aa\n")
    first, second = version.install_steps()
    assert first[:5] == ["install", "--quiet", "--require-hashes", "--only-binary", ":all:"] and version.LOCK in first
    assert second == ["install", "--quiet", "--no-deps", "--no-build-isolation", "-e", "."]


def test_lock_changes_name_versions_and_flag_new_files_for_an_old_version():
    old = ("httpx==0.28.1 \\\n    --hash=sha256:aa \\\n    --hash=sha256:bb\n    # via memebot\n"
           "base58==2.1.1 \\\n    --hash=sha256:cc\nnumpy==2.4.6 ; python_full_version < '3.12' \\\n"
           "    --hash=sha256:dd\nrich==15.0.0 --hash=sha256:ee\n")
    new = ("httpx==0.28.2 \\\n    --hash=sha256:ff\nbase58==2.1.1 \\\n    --hash=sha256:cc \\\n    --hash=sha256:zz\n"
           "numpy==2.4.6 ; python_full_version < '3.12' \\\n    --hash=sha256:dd\nsolana-helper==1.0 \\\n"
           "    --hash=sha256:gg\n")
    assert version.parse_lock(old)["rich"] == ("15.0.0", frozenset({"sha256:ee"}))
    assert version.lock_changes(old, new) == [
        "! base58 2.1.1: the same version with other files (hashes): ask Claude why before installing",
        "  httpx: 0.28.1 -> 0.28.2", "- rich 15.0.0 (removed)", "+ solana-helper 1.0 (new)"]


def test_pc_update_shows_the_locks_changes_before_pip_runs(repo, tmp_path, monkeypatch, capsys):  # noqa: F811
    origin, clone = repo
    push(origin, version.LOCK, "httpx==0.28.1 \\\n    --hash=sha256:aa\n", "Lock the libraries")
    git("fetch", "-q", cwd=clone)
    git("merge", "-q", "--ff-only", "origin/main", cwd=clone)
    push(origin, version.LOCK, "httpx==0.28.2 \\\n    --hash=sha256:bb\n", "Newer httpx")
    pips = []
    monkeypatch.setattr(version, "install_deps", lambda timeout_s=600.0: pips.append(1))
    code_, _ = _pc_update(clone, tmp_path, ["yes", "no"], monkeypatch)
    assert code_ == 1 and not pips and "httpx: 0.28.1 -> 0.28.2" in capsys.readouterr().out
    code_, restart = _pc_update(clone, tmp_path, ["yes", "install"], monkeypatch)
    assert code_ == 0 and pips == [1] and restart.exists()


# ------------------------------------------------------------------ memebot totp-setup
def _setup(monkeypatch, env, answers, disable=False):
    import sys

    from memebot.cli import cmd_totp_setup

    monkeypatch.setitem(sys.modules, "qrcode", None)   # as without the optional library, wherever the tests run
    it = iter(answers)
    monkeypatch.setattr("builtins.input", lambda prompt="": next(it, ""))
    monkeypatch.setattr(totp, "new_secret", lambda: SECRET)
    return cmd_totp_setup(argparse.Namespace(env=str(env), disable=disable))


def test_totp_setup_saves_the_secret_only_once_the_app_agrees(monkeypatch, tmp_path, capsys):
    from memebot.config import load_dotenv

    monkeypatch.delenv(totp.ENV, raising=False)
    env = tmp_path / ".env"
    env.write_text("TELEGRAM_CHAT_ID=42\n")
    assert _setup(monkeypatch, env, [wrong(), "", "abc"]) == 1 and totp.ENV not in env.read_text()
    out = capsys.readouterr().out
    assert "otpauth://totp/memebot:" in out and f"secret={SECRET}" in out and "qrcode" in out
    assert _setup(monkeypatch, env, [code()]) == 0
    assert f"{totp.ENV}={SECRET}" in env.read_text() and "TELEGRAM_CHAT_ID=42" in env.read_text()
    if __import__("os").name != "nt":
        assert env.stat().st_mode & 0o777 == 0o600
    monkeypatch.setenv(totp.ENV, SECRET)                                   # set up: a new one asks first
    assert _setup(monkeypatch, env, ["no"]) == 1 and f"{totp.ENV}={SECRET}" in env.read_text()
    assert _setup(monkeypatch, env, [], disable=True) == 0
    monkeypatch.delenv(totp.ENV)
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "42")                           # restored after the test
    load_dotenv(env)
    assert not __import__("os").getenv(totp.ENV)                          # disabled after a restart


def test_totp_setup_is_a_command(monkeypatch, tmp_path):
    from memebot import cli

    monkeypatch.setattr(cli, "load_dotenv", lambda *a, **k: None)          # no real .env is read
    env = tmp_path / ".env"
    assert cli.main(["totp-setup", "--disable", "--env", str(env)]) == 0
    assert env.read_text() == f"{totp.ENV}=\n"
