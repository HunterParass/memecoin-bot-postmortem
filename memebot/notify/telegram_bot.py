"""Control the bot from your phone via Telegram.

Security: only messages from the chat id in TELEGRAM_CHAT_ID are obeyed.
Anything else is ignored and logged. Destructive commands need an explicit
confirmation word (`/sellall yes`).

Commands:
  /today               one screen (Nov 8): what to do today with its command, doctor's FIX lines, the next
                       registered test and when it reads, the bot's health; never a result (memebot/today.py)
  /status              equity, open positions, halts, vault
  /positions           open positions with live gain
  /report              performance summary
  /pause, /resume      stop or allow NEW entries (open positions keep being managed)
  /sell <symbol|mint>  sell one position now
  /sellall yes         sell everything now
  /killswitch          engage the kill switch (reset later with `memebot reset-kill-switch`)
  /vault               profit vault balance
  /review              run the Claude trade review now
  /update [<hash>]     list new versions of the bot; with the listed hash, install exactly that and restart
                       (needs notify.telegram_allow_update and `memebot supervise`)
  /restart yes         restart the bot (needs `memebot supervise`)
  /research <name>     run one of the pre-registered tests on this PC and send its output (Oct 18: from the phone
                       while away): night, paceconfirm, slots, levels, entities (exports the shadow
                       book first)
  /switch [<name> on|off]  the pre-registered trading switches (Oct 19): slowmarket (#157), night (#285); changes
                       config.yaml and restarts (needs notify.telegram_allow_update and `memebot supervise`)
  /help

With `memebot totp-setup` done, /update, /sellall, /switch and /restart end with the 6-digit code of the owner's
authenticator app (the Oct 26 security review, finding 5): `/sellall yes 123456`.
"""

from __future__ import annotations

import asyncio
import functools
import logging
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import TYPE_CHECKING

import httpx

from ..backtest.report import build_report, trades_from_positions
from ..risk.manager import MANUAL_KILL_PREFIX
from . import totp

if TYPE_CHECKING:  # pragma: no cover
    from ..engine import Engine

log = logging.getLogger(__name__)

MAX_COMMAND_AGE_S = 300   # a command sent while the bot was down is not run hours later when it comes back
ROOT = Path(__file__).resolve().parents[2]
# /research: a fixed list (nothing from the message reaches the command line); each runs with the bot's own Python
# {config}: the config file the bot runs with, so a test reads this bot's journal (third review, Oct 20)
RESEARCH = {
    "night": [["research/night_test.py", "--config", "{config}"]],
    "paceconfirm": [["research/pace_week_study.py", "--config", "{config}", "--confirm"]],
    "slots": [["research/slot_test.py", "--config", "{config}"]],
    "levels": [["research/entry_level_test.py", "--config", "{config}"]],
    "crowd": [["research/crowd_test.py", "--config", "{config}"]],
    "pattern": [["research/week_pattern_test.py", "--config", "{config}"]],
    "busy": [["research/busy_test.py", "--config", "{config}"]],
    "l99": [["research/paper_test_read.py", "l99", "--config", "{config}"]],
    "sd300": [["research/sd300_read.py", "--config", "{config}"]],
    "entities": [["-m", "memebot", "--config", "{config}", "export-shadow", "{export}"],
                 ["research/nevergrad_entry_study.py", "--config", "{config}", "--entities", "{export}"]],
}
# Nov 21 (the owner: one place, the phone): /doctor runs `memebot doctor` here, as the PC would, and sends its output.
# Mechanism only, like the PC's: the keys by name, never their values (and masked again before sending).
DOCTOR = [["-m", "memebot", "--config", "{config}", "doctor"]]
# /switch: the trading switches a pre-registered test decides, each with the one value its test froze (nothing from
# the message reaches config.yaml but the name and on/off). Changing one starts a new certification test.
SWITCHES = {
    "slowmarket": ("strategies.boost.slow_market_max_grads", 40, 0,
                   "no buys when 40 or fewer coins graduated in the hour before (#157; /research paceconfirm decides)"),
    "night": ("strategies.boost.skip_hours_utc", [0, 1, 2, 3, 4, 5], [],
              "no buys 00-06 UTC (#285; /research night decides)"),
}
RESEARCH_TIMEOUT_S = 1800.0
MESSAGE_CHARS, MAX_MESSAGES = 3900, 6
# a line that says what a test decided, or why it didn't (any case: "not enough rows with the feature")
VERDICT_LINE = re.compile(r"verdict|->|not read|not enough|not yet|holds|adopt|passes|insufficient|refused|"
                          r"no forward check|written to|stopped", re.IGNORECASE)

HELP = (
    "memebot commands:\n"
    "/today - one screen: what to do today, what's broken, the next test, health (no results)\n"
    "/doctor - the health check (memebot doctor), run on the PC and sent here\n"
    "/status - equity & state\n/positions - open positions\n/report - performance\n"
    "/scorecard - the BOOST numbers that matter, next to the history\n"
    "/pause - stop new entries\n/resume - allow new entries\n/sell <symbol|mint> - sell one\n"
    "/sellall yes - sell everything\n/killswitch - stop all trading\n/vault - profit vault\n"
    "/review - run the Claude review now\n/update - new versions of the bot (/update <hash> installs one)\n"
    "/restart yes - restart the bot\n"
    "/research night|paceconfirm|slots|levels|entities|crowd|pattern|busy|l99|sd300 - run a test here and send "
    "its output\n"
    "/switch - the tested trading switches (/switch slowmarket on)\n"
    "With memebot totp-setup done, /update, /sellall, /switch and /restart end with your authenticator app's code"
)
# the commands that change something need the authenticator's code, once set up (the Oct 26 security review)
NEEDS_CODE = ("/update", "/sellall", "/switch", "/restart")
TOTP_KV = "telegram_totp"   # the journal keeps the last code used and a lock, so a restart forgets neither


ALARM_AFTER_S = 900.0   # a Telegram problem this old is announced once, by email too
WEBHOOK_TRIES = 3       # a webhook that blocks reading is removed with at most this many requests a process


def mask_id(value) -> str:
    """A chat or user id for the logs: its last 3 digits only (fifth outside review, Part A, finding 9)."""
    v = str(value or "")
    return ("..." + v[-3:]) if len(v) > 3 else (v or "?")


def _no_credentials(text: str) -> str:
    """URLs with their user:password@ taken out: git's error text can carry the remote's address, and a remote
    cloned with a token in it would send the token to Telegram (the Oct 26 security review, finding 11)."""
    return re.sub(r"(\w+://)[^/\s@]+@", r"\1", text)


def _explain(code: int, desc: str) -> str:
    """What a failed getUpdates means, in words the owner can act on."""
    d = desc.lower()
    if code == 401:
        return "the bot token was rejected (revoked or changed in BotFather): run memebot telegram-setup"
    if code == 404:
        return "the bot token is malformed: run memebot telegram-setup"
    if code == 409 and "webhook" in d:
        return ("a webhook is set on this bot (another tool?) and removing it failed: remove it where it was set, "
                "then restart the bot")
    if code == 409:
        return ("another program is reading this bot's messages: a second copy of the bot running with the same "
                "token (another PC, a second window)?")
    if code == 429:
        return "Telegram is rate-limiting this bot"
    return f"Telegram answered HTTP {code}" + (f" ({desc[:120]})" if desc else "")


def setting_in_file(path: str, key: str):
    """The value `key` will have when the bot next starts from this config file."""
    from ..config import load_config

    return functools.reduce(getattr, key.split("."), load_config(path))


def write_setting(path: str, key: str, value) -> str | None:
    """Set one dotted setting in the config file, keeping its comments (as `memebot set`). The edited file must load
    AND give `key` exactly `value`, or nothing is written (raises). Written next to the file, then renamed over it, so
    a crash midway leaves the old file (third review, Oct 20). Returns the old value as written (None: not there)."""
    from ..utils.yaml_edit import set_value

    p = Path(path)
    text, old = set_value(p.read_text(encoding="utf-8-sig"), key, value)
    tmp = p.with_name(p.name + ".switch.tmp")
    tmp.write_text(text, encoding="utf-8")
    try:
        got = setting_in_file(str(tmp), key)
        if got != value:
            raise ValueError(f"the edited file would give {key} = {got!r}, not {value!r} (an unusual layout?)")
        os.replace(tmp, p)
    finally:
        tmp.unlink(missing_ok=True)
    return old


def run_research(argv: list[str], timeout_s: float = RESEARCH_TIMEOUT_S) -> tuple[int, str]:
    """(exit code, output) of one /research step, run in the bot's folder; UTF-8 so Windows can print any coin
    name. A step past the time limit is stopped."""
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    try:
        r = subprocess.run(argv, cwd=ROOT, capture_output=True, timeout=timeout_s, env=env)
    except subprocess.TimeoutExpired:
        return 1, f"stopped after {timeout_s / 60:.0f} min"
    return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace")


class TelegramCommander:
    def __init__(self, token: str, chat_id: str, engine: "Engine", client: httpx.AsyncClient | None = None,
                 poll_timeout: int = 25) -> None:
        self.base = f"https://api.telegram.org/bot{token}"
        self.chat_id = str(chat_id)
        self.engine = engine
        self._client = client or httpx.AsyncClient(timeout=poll_timeout + 10)
        self._owns = client is None
        self.poll_timeout = poll_timeout
        self.offset = 0
        self._stop = asyncio.Event()
        # health (Oct 20: the owner's commands went unanswered and nothing said why): the last good read, what is
        # wrong now and since when, a command from a chat that isn't the owner's, whether the alarm went out
        self.last_ok_at: float | None = None
        self.problem, self.problem_since, self.alerted = "", None, False
        self.ignored: tuple[float, str] | None = None
        self._webhook_cleared, self._webhook_tries = False, 0
        # fifth review, Part A (finding 6): replies that don't go out are a problem of their own, with its own clock
        self.send_problem, self.send_since, self.send_alerted = "", None, False
        self._token = token
        self._guard: totp.Guard | None = None

    async def close(self) -> None:
        self._stop.set()
        if self._owns:
            await self._client.aclose()

    def _safe(self, text: str) -> str:
        """Text for the health state, /status and the alarm: the token, the .env secrets and the chat id taken out
        (fifth review, Part A, finding 9: raw API and exception text went into them)."""
        from ..config import Secrets
        from ..utils.logging import redact

        out = redact(text, [self._token, *Secrets.from_env().secret_values()])
        return out.replace(self.chat_id, mask_id(self.chat_id)) if len(self.chat_id) > 3 else out

    async def reply(self, text: str) -> bool:
        """Send `text` to the owner. Returns whether Telegram took it; a failure is kept as the send problem (finding
        6: a reply that didn't go out used to leave the health saying "working"). Only the message is retried, never
        the command."""
        try:
            r = await self._client.post(f"{self.base}/sendMessage",
                                        json={"chat_id": self.chat_id, "text": text[:4000],
                                              "disable_web_page_preview": True})
            try:
                body = r.json() or {}
            except ValueError:
                body = {}
            if r.status_code == 200 and body.get("ok") is True:
                self.send_problem, self.send_since, self.send_alerted = "", None, False
                return True
            desc = str(body.get("description") or "")
            why = (f"Telegram refused the reply (HTTP {r.status_code}" + (f", {desc[:120]}" if desc else "") + ")"
                   + (": TELEGRAM_CHAT_ID is wrong, or you haven't sent the bot /start"
                      if "chat not found" in desc.lower() else ""))
        except Exception as exc:
            log.debug("telegram reply failed: %s", type(exc).__name__)
            why = f"replies can't reach api.telegram.org ({type(exc).__name__})"
        self.send_problem = self._safe(why)
        if self.send_since is None:
            self.send_since = time.time()
        log.warning("Telegram reply not sent: %s", self.send_problem)
        return False

    def _totp(self) -> totp.Guard | None:
        """The authenticator check, or None when the owner hasn't set one up (memebot totp-setup)."""
        secret = (os.getenv(totp.ENV) or "").strip()
        if not secret:
            return None
        if self._guard is None or self._guard.secret != secret:
            try:
                state = self.engine.store.kv_get(TOTP_KV)
            except Exception:
                state = None
            self._guard = totp.Guard(secret, state)
        return self._guard

    def _code(self) -> str:
        """The end of a confirmation: the authenticator's code, once set up."""
        return " <code>" if self._totp() else ""

    @staticmethod
    def _retry_hint(reply: str) -> str:
        """A Telegram sale starts at the normal slippage, so it can fail where the emergency one wouldn't have."""
        return reply + ("\nSend it again to retry: a sale that failed on price tries again with more slippage."
                        if "FAILED" in reply else "")

    async def _second_factor(self, code: str | None, confirm: str) -> str | None:
        """None when the command may go ahead (no code set up, or the right one, unused); else the reply. The Oct 26
        security review, finding 5: someone inside the owner's Telegram account sees every confirmation word the bot
        asks for, never the authenticator app on the phone."""
        guard = self._totp()
        if guard is None:
            return None
        verdict = guard.check(code, time.time())   # wall-clock time, as the phone's app uses
        try:
            self.engine.store.kv_set(TOTP_KV, guard.state())
        except Exception as exc:
            log.warning("couldn't save the authenticator state: %s", type(exc).__name__)
        if verdict == "ok":
            return None
        if verdict == "missing":
            return (f"This also needs the 6-digit code your authenticator app shows for memebot: send "
                    f"'{confirm} <code>', e.g. '{confirm} 123456' with the code it shows now.")
        if verdict == "wrong":
            return (f"Wrong code, or one already used ({len(guard.fails)} of {totp.MAX_FAILS} tries in 10 min). Send "
                    f"'{confirm} <code>' with the app's next code. If every code fails, check the PC's clock.")
        until = time.strftime("%H:%M UTC", time.gmtime(guard.locked_until))
        msg = (f"Too many wrong codes: /update, /sellall, /switch and /restart are locked until {until}. If that "
               "wasn't you, someone is in your Telegram account: end its other sessions (Settings > Devices) and turn "
               "on two-step verification.")
        if verdict == "lockout":   # once, by email too
            try:
                await self.engine.notifier.send("error", "Telegram: " + msg)
            except Exception as exc:
                log.debug("lockout alert failed: %s", type(exc).__name__)
        return msg

    def _authorized(self, msg: dict) -> bool:
        """Only the owner's private chat with the bot (there the chat id IS the owner's user id). Group members,
        anonymous admins and channels (sender_chat), forwarded and inline-bot messages are refused."""
        chat = msg.get("chat") or {}
        return (str(chat.get("id", "")) == self.chat_id and chat.get("type") == "private"
                and str((msg.get("from") or {}).get("id", "")) == self.chat_id
                and not any(msg.get(k) for k in ("sender_chat", "forward_origin", "forward_date", "via_bot")))

    async def poll_once(self) -> int:
        """Fetch and handle pending updates. Returns the number handled."""
        r = await self._client.get(f"{self.base}/getUpdates",
                                   params={"offset": self.offset, "timeout": self.poll_timeout,
                                           "allowed_updates": '["message"]'})
        if r.status_code != 200:   # 401 revoked token, 409 another poller or a webhook, 429: don't spin
            try:
                desc = str((r.json() or {}).get("description") or "")
            except ValueError:
                desc = ""
            log.warning("Telegram getUpdates answered HTTP %s %s", r.status_code, self._safe(desc))
            if r.status_code == 409 and "webhook" in desc.lower() and not self._webhook_cleared \
                    and self._webhook_tries < WEBHOOK_TRIES:
                # a webhook on this bot (set by another tool) blocks reading messages: this bot is the only reader
                # of its token, by design (README). Done only once Telegram confirms it (finding 10)
                self._webhook_tries += 1
                if await self._delete_webhook():
                    self._webhook_cleared = True
                    self._trouble("a webhook was set on this bot (another tool?), which blocks reading commands; "
                                  "removed it")
                else:
                    self._trouble(f"a webhook is set on this bot (another tool?), which blocks reading commands, and "
                                  f"removing it failed ({self._webhook_tries} of {WEBHOOK_TRIES} tries)")
            else:
                self._trouble(_explain(r.status_code, desc))
            await asyncio.sleep(10)
            return 0
        # healthy only once the answer reads as Telegram's list of updates (finding 6: a broken 200 used to reset it)
        try:
            body = r.json()
        except ValueError:
            body = None
        if not isinstance(body, dict) or body.get("ok") is not True or not isinstance(body.get("result"), list):
            self._trouble("Telegram answered with something that isn't a list of messages (a proxy or filter in the "
                          "way?)")
            await asyncio.sleep(10)
            return 0
        self.last_ok_at, self.problem, self.problem_since, self.alerted = time.time(), "", None, False
        updates = body["result"]
        if not updates:
            return 0
        nxt = max(int(u.get("update_id", 0)) for u in updates) + 1
        # Confirm BEFORE acting (at most once): /restart yes and /update stop this process before its next poll,
        # and Telegram re-delivers an unconfirmed command to the next process (a restart loop).
        await self._client.get(f"{self.base}/getUpdates", params={"offset": nxt, "timeout": 0, "limit": 1})
        self.offset = nxt
        handled = 0
        for upd in updates:
            msg = upd.get("message") or {}
            text = (msg.get("text") or "").strip()
            if not text.startswith("/"):
                continue
            if not self._authorized(msg):
                log.warning("ignored Telegram command from chat %s, user %s",
                            mask_id((msg.get("chat") or {}).get("id")), mask_id((msg.get("from") or {}).get("id")))
                chat = msg.get("chat") or {}
                self.ignored = (time.time(), "a group chat" if chat.get("type") != "private" else
                                "a forwarded message" if msg.get("forward_origin") or msg.get("forward_date") else
                                "a chat that isn't TELEGRAM_CHAT_ID (another account, or the wrong chat id in .env)")
                continue
            age = time.time() - float(msg.get("date") or 0)
            if age > MAX_COMMAND_AGE_S:
                await self.reply(f"Ignored {text.split()[0]}: sent {age / 60:.0f} min ago, while I was offline. "
                                 f"Send it again if you still want it.")
                continue
            try:
                answer = await self.handle(text)
            except Exception as exc:   # one broken command mustn't go unanswered, or stop the reader (Oct 20)
                log.exception("Telegram command %s failed", text.split()[0])
                answer = self._safe(f"{text.split()[0]} failed: {type(exc).__name__}: {exc}")
            await self.reply(answer)
            handled += 1
        return handled

    async def run(self) -> None:
        backoff = 1.0
        while not self._stop.is_set():
            try:
                await self.poll_once()
                backoff = 1.0
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                log.debug("telegram poll error: %s", exc)
                self._trouble(f"can't reach api.telegram.org ({type(exc).__name__}): the PC's internet, a VPN or a "
                              f"firewall" if isinstance(exc, httpx.HTTPError) else
                              f"the command reader failed ({type(exc).__name__}: {str(exc)[:80]})")
                await asyncio.sleep(backoff)
                backoff = min(60.0, backoff * 2)
            await self._alarm()

    async def _delete_webhook(self) -> bool:
        """Whether Telegram confirmed the webhook's removal (HTTP 200 and ok). Pending updates are kept."""
        try:
            r = await self._client.get(f"{self.base}/deleteWebhook")
            return r.status_code == 200 and (r.json() or {}).get("ok") is True
        except Exception as exc:
            log.debug("deleteWebhook failed: %s", type(exc).__name__)
            return False

    def _trouble(self, what: str) -> None:
        what = self._safe(what)
        if what != self.problem:
            self.problem = what
        if self.problem_since is None:
            self.problem_since = time.time()

    async def _alarm(self) -> None:
        """Once a problem has lasted ALARM_AFTER_S, say so once by every channel (the email gets through when
        Telegram doesn't): reading commands, replying to them, or the bot's own messages (finding 6: the last two
        never started the clock)."""
        now = time.time()
        out = getattr(self.engine, "telegram_out", None)
        checks = [("problem", "Telegram commands aren't working: "), ("send", "Replies to your Telegram commands "
                                                                              "aren't going out: ")]
        if out is not None and getattr(out, "problem_since", None) is not None:
            checks.append(("out", "The bot's Telegram messages to you aren't going out: "))
        for which, head in checks:
            what, since, done = {"problem": (self.problem, self.problem_since, self.alerted),
                                 "send": (self.send_problem, self.send_since, self.send_alerted),
                                 "out": (getattr(out, "problem", ""), getattr(out, "problem_since", None),
                                         getattr(out, "alerted", False))}[which]
            if not what or done or since is None or now - since < ALARM_AFTER_S:
                continue
            if which == "problem":
                self.alerted = True
            elif which == "send":
                self.send_alerted = True
            else:
                out.alerted = True
            try:
                await self.engine.notifier.send("error", head + self._safe(what) + ". The bot itself keeps running.")
            except Exception as exc:
                log.debug("telegram alarm failed: %s", type(exc).__name__)

    def health_line(self, now: float | None = None) -> str:
        """One line for /status, the daily email and the report: are commands getting through, and if not, why."""
        now = time.time() if now is None else now
        if self.problem:
            since = time.strftime("%H:%M UTC", time.gmtime(self.problem_since or now))
            line = f"Telegram commands: NOT WORKING since {since}: {self.problem}"
        elif self.last_ok_at is None:
            line = "Telegram commands: no read from Telegram yet"
        else:
            line = f"Telegram commands: working (last read {max(0.0, now - self.last_ok_at):.0f} s ago)"
        if self.send_problem:
            line += f"; replies fail since {time.strftime('%H:%M UTC', time.gmtime(self.send_since or now))}: " \
                    f"{self.send_problem}"
        if self.ignored and now - self.ignored[0] < 86400:
            line += (f"; a command was ignored {(now - self.ignored[0]) / 60:.0f} min ago: it came from "
                     f"{self.ignored[1]}")
        return line

    async def handle(self, text: str) -> str:
        parts = text.split()
        cmd = parts[0].split("@")[0].lower()
        args = parts[1:]
        code = None
        if cmd in NEEDS_CODE and args and totp.CODE_RE.match(args[-1]):
            code = args.pop()   # the authenticator's code comes last: '/sellall yes 123456'
        e = self.engine
        if cmd in ("/help", "/start"):
            return HELP
        if cmd == "/today":   # Nov 8: the owner's one screen (memebot/today.py), mechanism only; its git fetch and
            from ..today import today_text  # Telegram check run off the loop

            db = getattr(e.store, "path", None)
            config = str(Path(e.config_path or "config.yaml").resolve())
            return self._safe(await asyncio.to_thread(today_text, config, None if db in (None, ":memory:") else db))
        if cmd == "/status":
            lines = [e.summary_line(), e.telegram_line()]
            ok, why = e.risk.can_trade(e.clock.now())
            if not ok:
                lines.append(f"New entries blocked: {why}")
            elif pause := e.risk.pause(e.clock.now()):
                lines.append(f"Real money would be stopped ({pause}); paper keeps trading")
            for name in e.paused_strategies:
                lines.append(f"Strategy paused: {name}")
            return "\n".join(lines)
        if cmd == "/positions":
            pos = e.portfolio.open_positions()
            if not pos:
                return "No open positions."
            now = e.clock.now()
            return "\n".join(
                f"{p.symbol} [{p.strategy}] {p.gain_pct(p.last_price_usd or p.entry_price_usd):+.1f}% "
                f"| {p.entry_sol:.3f} SOL in | {(now - p.opened_at) / 60:.0f}m" for p in pos
            )
        if cmd == "/report":
            from ..portfolio.store import why_unwatched

            rep = build_report(trades_from_positions([p for p in e.portfolio.closed
                                                      if not why_unwatched(p.asleep_s, p.exit_reason)]))
            return "\n".join(rep.lines()[:3]) if rep.trades else "No closed trades yet."
        if cmd == "/scorecard":
            if e.shadow is None:
                return "BOOST is off: no scorecard."
            return "\n".join(e.shadow.scorecard(e.clock.now()))
        if cmd == "/pause":
            e.set_manual_pause(True)
            return "Paused: no new entries. Open positions are still managed. /resume to continue."
        if cmd == "/resume":
            e.set_manual_pause(False)
            return "Resumed: new entries allowed."
        if cmd == "/sell":
            if not args:
                return "Usage: /sell <symbol or mint>"
            # the Oct 26 security review: Telegram's sales start at the normal sale slippage and widen only after a
            # failure, never at the emergency 25% (a hijacked account plus a sandwich bot could take that much)
            return self._retry_hint(await e.sell_position(args[0], "manual sell (Telegram)", urgent=False))
        if cmd == "/sellall":
            if not args or args[0].lower() != "yes":
                return f"This sells EVERY open position now. Send '/sellall yes{self._code()}' to confirm."
            if why := await self._second_factor(code, "/sellall yes"):
                return why
            return self._retry_hint(await e.sell_all("manual sell-all (Telegram)", urgent=False))
        if cmd == "/killswitch":
            e.risk.state.kill_switch = True
            e.risk.state.kill_reason = f"{MANUAL_KILL_PREFIX} via Telegram"
            e.persist_state()
            return "Kill switch ON. No new trades until you run `memebot reset-kill-switch`."
        if cmd == "/vault":
            return e.vault.line()
        if cmd == "/review":
            if e.review_hook is None:
                return "Claude review isn't configured (set ANTHROPIC_API_KEY and review.enabled)."
            e._spawn(e.review_hook())
            return "Review started; the report will arrive here when it's done."
        if cmd == "/restart":
            if not e.heartbeat_file:
                return "I'm not running under `memebot supervise`, so nothing would start me again. Not restarting."
            if not args or args[0].lower() != "yes":
                return ("This restarts the bot (open positions are kept and picked up again). Send "
                        f"'/restart yes{self._code()}'.")
            if why := await self._second_factor(code, "/restart yes"):
                return why
            e.request_restart("asked for on Telegram")
            return "Restarting. The 'started' message follows in a minute or so."
        if cmd == "/update":
            return await self._update(args, code)
        if cmd == "/switch":
            return await self._switch(args, code)
        if cmd == "/doctor":
            if getattr(self, "_research_running", False):
                return "A test or a doctor run is already running; its output follows when it's done."
            self._research_running = True
            e._spawn(self._research("doctor", DOCTOR))
            return "Running memebot doctor; its output follows (a minute or so)."
        if cmd == "/research":
            name = args[0].lower() if args else ""
            if name not in RESEARCH:
                return ("Runs a pre-registered test on this PC and sends you its output: /research "
                        + " | ".join(RESEARCH))
            if getattr(self, "_research_running", False):
                return "A test is already running; its output follows when it's done."
            self._research_running = True
            e._spawn(self._research(name))
            return (f"Started {name}; its output follows when it's done (a few minutes"
                    + ("; the export comes first)." if name == "entities" else ")."))
        return f"Unknown command {cmd}. /help lists commands."

    async def _research(self, name: str, steps: list[list[str]] | None = None) -> None:
        """Run a /research test (RESEARCH) and send its output, a few messages long at most. The whole output is
        saved on the PC first (logs/research/), secrets masked as in the logs, and a cut message says where; a cut
        output sends its verdict lines first (second review, Oct 19: it said the rest was "in the bot's window",
        where nothing printed it)."""
        from ..config import Secrets
        from ..utils.logging import redact

        secrets = Secrets.from_env().secret_values()
        try:
            export = f"research/shadow_{time.strftime('%Y%m%d', time.gmtime())}.csv"
            out = []
            config = str(Path(self.engine.config_path or "config.yaml").resolve())
            for step in steps or RESEARCH[name]:
                argv = [sys.executable, *(a.replace("{export}", export).replace("{config}", config) for a in step)]
                code, text = await asyncio.to_thread(run_research, argv)
                out.append(text.strip())
                if code != 0:
                    out.append(f"(stopped: exit code {code})")
                    break
            text = redact(f"/{name if steps else 'research ' + name}\n" + "\n\n".join(out), secrets)
            saved = None
            try:
                folder = Path(self.engine.cfg.storage.log_dir) / "research"
                folder.mkdir(parents=True, exist_ok=True)
                target = folder / f"{name}_{time.strftime('%Y%m%d_%H%M%S', time.gmtime())}.txt"
                target.write_text(text, encoding="utf-8")
                saved = target   # only once it is really written (third review, Oct 20)
            except Exception as exc:
                log.warning("couldn't save the /research output: %s", exc)
            await self.reply_long(text, saved)
        except Exception as exc:
            await self.reply(redact(f"/{name if steps else 'research ' + name} failed: {exc}", secrets))
        finally:
            self._research_running = False

    async def reply_long(self, text: str, saved: Path | None = None) -> None:
        """Text over several messages, split at line ends. Past MAX_MESSAGES: the verdict lines first, then the start
        of the output, and where the whole of it is saved."""
        chunks, cur = [], ""
        for line in text.splitlines():
            for i in range(0, max(len(line), 1), MESSAGE_CHARS):   # a line longer than a message goes in pieces
                piece = line[i:i + MESSAGE_CHARS]
                if cur and len(cur) + len(piece) + 1 > MESSAGE_CHARS:
                    chunks.append(cur)
                    cur = ""
                cur += piece + "\n"
        if cur.strip():
            chunks.append(cur)
        if len(chunks) <= MAX_MESSAGES:
            for c in chunks:
                await self.reply(c)
            return
        where = f"the whole output is saved on the PC: {saved}" if saved else "the whole output couldn't be saved"
        verdicts = [x.strip() for x in text.splitlines() if VERDICT_LINE.search(x)]
        # the verdict lines first, over as many messages as they need (never cut); then the start of the output
        head, cur = [], f"Long output ({len(chunks)} messages); {where}. Its verdict lines:\n"
        for line in verdicts or ["(none found)"]:
            if len(cur) + len(line) + 1 > MESSAGE_CHARS:
                head.append(cur)
                cur = ""
            cur += line[:MESSAGE_CHARS - 1] + "\n"
        head.append(cur)
        for h in head:
            await self.reply(h)
        for c in chunks[:max(1, MAX_MESSAGES - len(head) - 1)]:
            await self.reply(c)
        await self.reply(f"(cut here: {where})")

    async def _switch(self, args: list[str], code: str | None = None) -> str:
        """/switch: list the SWITCHES; /switch <name> on|off asks for a 'yes'; with it, writes config.yaml and
        restarts the bot."""
        from ..config import Secrets
        from ..utils.logging import redact

        e = self.engine
        state = {}
        for name, (key, on, off, _) in SWITCHES.items():
            # what the file says (the next start), not the settings this process started with (third review, Oct 20:
            # "on" then "off" before the restart answered "already off" while the file said on)
            try:
                cur = (setting_in_file(e.config_path, key) if e.config_path
                       else functools.reduce(getattr, key.split("."), e.cfg))
            except Exception:
                cur = functools.reduce(getattr, key.split("."), e.cfg)
            state[name] = "on" if cur == on else "off" if cur == off else f"set to {cur} by hand"
        if not args or args[0].lower() not in SWITCHES:
            return "\n".join(["Trading switches (changing one starts a new certification test):"]
                             + [f"{n}: {state[n]} - {SWITCHES[n][3]}" for n in SWITCHES]
                             + ["Send /switch <name> on or /switch <name> off."])
        name = args[0].lower()
        key, on, off, what = SWITCHES[name]
        want = args[1].lower() if len(args) > 1 else ""
        if want not in ("on", "off"):
            return f"{name} is {state[name]} ({what}). Send /switch {name} on or /switch {name} off."
        if state[name] == want:
            return f"{name} is already {want}."
        if not e.cfg.notify.telegram_allow_update:
            return ("Changing settings from Telegram is off. Set notify.telegram_allow_update: true in config.yaml "
                    f"(on the PC, once), or by hand: memebot set {key}={on if want == 'on' else off}")
        if not e.heartbeat_file:
            return "I'm not running under `memebot supervise`, so nothing would start me again. Not changing it."
        if not e.config_path:
            return "I don't know which config file I was started with. Not changing it."
        if not e.executor.simulated:   # third review, Oct 20: trading settings for real money are changed at the PC
            return f"The bot trades REAL money: change this at the PC (memebot set {key}=...), not from Telegram."
        if getattr(self, "_switch_pending", None):
            return f"A change is waiting for the restart ({self._switch_pending}). Send it again once I'm back."
        value = on if want == "on" else off
        if len(args) < 3 or args[2].lower() != "yes":
            return (f"This sets {key} to {value} in {Path(e.config_path).name} and restarts the bot: it changes what "
                    f"paper buys and starts a new certification test. Send '/switch {name} {want} yes{self._code()}'.")
        if why := await self._second_factor(code, f"/switch {name} {want} yes"):
            return why
        try:
            old = await asyncio.to_thread(write_setting, e.config_path, key, value)
        except Exception as exc:
            return redact(f"Not changed: {exc}", Secrets.from_env().secret_values())
        self._switch_pending = f"/switch {name} {want}"
        e.request_restart(f"/switch {name} {want} on Telegram")
        return (f"{key}: {old if old is not None else '(default)'} -> {value}. Restarting; the 'started' message "
                "follows.")

    async def _update(self, args: list[str], code: str | None = None) -> str:
        from ..utils import version

        e = self.engine
        try:
            plan = await asyncio.to_thread(version.update_plan)
        except Exception as exc:
            return self._safe(f"Couldn't check for updates: {_no_credentials(str(exc))}")
        if plan is None:
            return "The bot is up to date."
        live = not e.executor.simulated
        # the Oct 26 security review: in paper mode with a wallet key in .env, the new code can read the key just
        # the same, and the owner was asked for no more than the hash
        key = live or version.wallet_key_on_this_pc()
        # 16 hex characters (the Oct 26 security review, finding 8): a second commit sharing 12 (48 bits) with the
        # one the owner checked can be made in GPU-hours
        confirm = f"/update {plan.target[:16]}" + (" live" if key else "")
        ask = confirm + self._code()
        if not args:
            return plan.text() + f"\n\nTo install exactly this version and restart, send '{ask}'."
        if not e.cfg.notify.telegram_allow_update:
            return (plan.text() + "\n\nUpdating from Telegram is off. Set notify.telegram_allow_update: true in "
                    "config.yaml (on the PC, once), or update at the PC: `memebot update`.")
        if not e.heartbeat_file:
            return "I'm not running under `memebot supervise`, so nothing would start me again. Not updating."
        want = args[0].lower()
        # the confirmation names the commit that was listed: a push made after the listing is never installed
        if len(want) < 16 or not plan.target.startswith(want):
            return plan.text() + f"\n\nThat is not the version on offer now. To install this one, send '{ask}'."
        if plan.overwrites:   # the Oct 26 security review: git would replace them silently
            return (f"Not installing: this update would overwrite this PC's own {', '.join(plan.overwrites)} (your "
                    "settings, keys or journal). Tell Claude; nothing changed.")
        if key and (len(args) < 2 or args[1].lower() != "live"):
            return ("The bot trades REAL money and the new code gets the wallet key." if live else
                    "A wallet key is set up on this PC (.env): the new code can read it, in paper mode too.") \
                + f" Install only a version you expect (the hash Claude gave you). Send '{ask}' to go ahead."
        if plan.risky:
            return ("This update changes " + ", ".join(plan.risky) + " (libraries or start-up scripts): install it "
                    "on the PC, not from Telegram.")
        if why := await self._second_factor(code, confirm):
            return why
        res = await asyncio.to_thread(version.install_exact, plan.target)
        if not res.ok:
            return self._safe(f"Not updated: {_no_credentials(res.message)}.")
        e.request_restart(f"updated from Telegram ({res.message})")
        return f"Installed {res.message}. Restarting on the new version; the 'started' message follows."
