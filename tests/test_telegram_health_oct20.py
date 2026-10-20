"""Oct 20: the owner's Telegram commands went unanswered and nothing said why. The bot now knows whether commands get
through and says why not (/status, the daily email, an email alarm after 15 minutes, memebot doctor), removes a
webhook that blocks reading, answers a command that crashed, and notices messages that don't go out."""

import json
import time

import httpx

import memebot.notify.telegram_bot as tb
from memebot.cli import telegram_checks
from memebot.config import Config
from memebot.notify.telegram import TelegramNotifier
from memebot.notify.telegram_bot import TelegramCommander

from .test_engine import make_engine
from .test_telegram_security import msg


class Api:
    """Telegram's API with a chosen answer to getUpdates."""

    def __init__(self, status=200, desc="", updates=()):
        self.status, self.desc, self.updates, self.calls, self.sent = status, desc, list(updates), [], []

    def handler(self, request):
        path = request.url.path.rsplit("/", 1)[-1]
        self.calls.append(path)
        if path == "getUpdates":
            if self.status != 200:
                return httpx.Response(self.status, json={"ok": False, "description": self.desc})
            res = [{"update_id": i + 1, "message": m} for i, m in enumerate(self.updates)]
            if request.url.params.get("limit") == "1":
                self.updates = []
            return httpx.Response(200, json={"ok": True, "result": res})
        if path == "sendMessage":
            self.sent.append(json.loads(request.content)["text"])
        return httpx.Response(200, json={"ok": True, "result": True})

    def commander(self, eng):
        return TelegramCommander("TOKEN", "42", eng, client=httpx.AsyncClient(transport=httpx.MockTransport(self.handler)),
                                 poll_timeout=0)


async def no_sleep(*_):
    return None


async def test_a_webhook_is_removed_once_and_every_failure_is_explained(monkeypatch):
    monkeypatch.setattr(tb.asyncio, "sleep", no_sleep)
    eng, _, _ = make_engine()
    api = Api(409, "Conflict: can't use getUpdates method while webhook is active; use deleteWebhook")
    tg = api.commander(eng)
    await tg.poll_once()
    assert api.calls.count("deleteWebhook") == 1 and "webhook was set" in tg.problem
    await tg.poll_once()
    assert api.calls.count("deleteWebhook") == 1                         # once a process, never a loop
    api.status, api.desc = 409, "Conflict: terminated by other getUpdates request"
    await tg.poll_once()
    assert "another program is reading this bot's messages" in tg.health_line()
    api.status = 401
    await tg.poll_once()
    assert "token was rejected" in tg.health_line() and "NOT WORKING since" in tg.health_line()
    api.status = 200
    await tg.poll_once()
    assert tg.problem == "" and tg.health_line().startswith("Telegram commands: working")


async def test_a_lasting_problem_is_announced_once_by_every_channel(monkeypatch):
    eng, _, _ = make_engine()
    sent = []

    class Note:
        async def send(self, kind, text):
            sent.append((kind, text))
    eng.notifier = Note()
    tg = Api().commander(eng)
    tg._trouble("the bot token was rejected")
    await tg._alarm()
    assert not sent                                                      # not yet: it may pass
    tg.problem_since = time.time() - tb.ALARM_AFTER_S - 1
    await tg._alarm()
    await tg._alarm()
    assert sent == [("error", "Telegram commands aren't working: the bot token was rejected. The bot itself keeps "
                              "running.")]


async def test_an_ignored_command_and_a_crashed_command_are_both_visible(monkeypatch):
    eng, _, _ = make_engine()
    api = Api(updates=[msg("/status", chat=-100, ctype="supergroup"), msg("/status")])
    tg = api.commander(eng)

    async def boom(text):
        raise RuntimeError("something broke")
    monkeypatch.setattr(tg, "handle", boom)
    await tg.poll_once()
    assert api.sent == ["/status failed: RuntimeError: something broke"]   # answered, not silent
    assert "came from a group chat" in tg.health_line()


async def test_a_message_that_doesnt_go_out_is_noticed():
    def handler(request):
        return httpx.Response(400, json={"ok": False, "description": "Bad Request: chat not found"})
    out = TelegramNotifier("TOKEN", "42")
    out._client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    await out.send("status", "hello")
    assert "chat not found" in out.problem and "TELEGRAM_CHAT_ID is wrong" in out.problem
    eng, _, _ = make_engine()
    eng.telegram_out = out
    assert "messages to you fail" in eng.telegram_line() and "telegram_enabled is false" in eng.telegram_line()


def test_doctor_explains_the_telegram_setup(monkeypatch):
    cfg = Config()
    cfg.notify.telegram_enabled = True
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    assert any("both missing" in t for _, t in telegram_checks(cfg))
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:ABC")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "-1001234")

    def get(url):
        if url.endswith("getMe"):
            return httpx.Response(200, json={"ok": True, "result": {"username": "memebot_x"}})
        return httpx.Response(200, json={"ok": True, "result": {"url": "https://hook.example"}})
    checks = telegram_checks(cfg, get)
    texts = " | ".join(t for _, t in checks)
    assert "a group's id" in texts and "@memebot_x" in texts and "a webhook is set" in texts
    assert "123:ABC" not in texts
    assert any("rejects the bot token" in t for _, t in telegram_checks(cfg, lambda url: httpx.Response(401)))
