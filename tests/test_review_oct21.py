"""The fifth outside review's Part A (Oct 21, at dbdab92): each finding checked and fixed."""

import json
from datetime import datetime, timezone

from memebot.config import Config
from memebot.portfolio.store import Store
from memebot.strategy.boost import NIGHT_RECORD, PACE_RECORD, ShadowBook

from .test_report_audit_oct11 import shadow

DAY = datetime(2026, 10, 25, tzinfo=timezone.utc).timestamp()


def night_book(tmp_path):
    store = Store(str(tmp_path / "j.db"))
    book = ShadowBook(Config().strategies.boost, store)
    now = DAY + 3 * 86400
    for k in range(70):
        ts = now - 71 * 3600 + k * 3600
        night = datetime.fromtimestamp(ts, tz=timezone.utc).hour < 6
        book.trades.append(shadow(k, ts, 40.0 if night else 10.0, decision="skipped hour" if night else "bought"))
    return book, now


def test_the_report_hides_the_night_tests_coins_until_it_has_read_them(tmp_path):
    """Finding 2: the report's night line and its "skipped hour" group are the night test's own data."""
    book, now = night_book(tmp_path)
    lines = book.scorecard(now)
    night = [x for x in lines if "skipped hours" in x]
    assert len(night) == 1 and "their results stay hidden until research/night_test.py has read them" in night[0]
    assert "averaged" not in night[0]
    groups = book.decision_lines(now)[0]
    assert "skipped hour 17 (results hidden until its test reads them)" in groups and "bought 53 (avg +10%" in groups
    (tmp_path / NIGHT_RECORD[0]).write_text(json.dumps({"night": {"verdict": "PASS: keep the night skip"}}))
    lines = book.scorecard(now)
    assert any("they did at least as well as the coins bought" in x for x in lines)
    assert "skipped hour 17 (avg +40%" in book.decision_lines(now)[0]


def test_a_verdict_kept_only_in_the_log_counts_too(tmp_path):
    book, now = night_book(tmp_path)
    (tmp_path / NIGHT_RECORD[0]).with_suffix(".log").write_text(json.dumps(["night", {"verdict": "x"}]) + "\n")
    assert book.verdict_kept(NIGHT_RECORD) is True and book.verdict_kept(PACE_RECORD) is False
    assert ShadowBook(Config().strategies.boost).verdict_kept(NIGHT_RECORD) is None   # no journal file: not hidden


def test_the_report_hides_the_slow_market_coins_until_p_has_read_them(tmp_path):
    from .test_slow_market_oct19 import paced

    book = ShadowBook(Config().strategies.boost, Store(str(tmp_path / "j.db")))
    book.cfg.skip_hours_utc = []
    for k in range(30):
        slow = k % 3 == 0
        book.trades.append(paced(k, DAY + k * 3600, -20.0 if slow else 10.0, 35 if slow else 55))
    now = DAY + 3 * 86400
    line = next(x for x in book.scorecard(now) if x.startswith("  slow market (40 or fewer"))
    assert "10 buys, the rest 20; their results stay hidden until P's forward check has read them" in line
    (tmp_path / PACE_RECORD[0]).write_text(json.dumps({"P_confirm": {"verdict": "NO"}}))
    line = next(x for x in book.scorecard(now) if x.startswith("  slow market (40 or fewer"))
    assert "averaged -20.0%" in line


# ---------------------------------------------------------------- findings 6, 9 and 10: Telegram

def tg_api(answer):
    """A commander whose Telegram answers every request with answer(path, request)."""
    import httpx

    from memebot.notify.telegram_bot import TelegramCommander

    from .test_engine import make_engine

    eng, _, _ = make_engine()
    calls = []

    def handler(request):
        path = request.url.path.rsplit("/", 1)[-1]
        calls.append(path)
        return answer(path, request)
    tg = TelegramCommander("123:SECRETTOKEN", "987654321", eng,
                           client=httpx.AsyncClient(transport=httpx.MockTransport(handler)), poll_timeout=0)
    return tg, eng, calls


async def no_sleep(*_):
    return None


async def test_a_reply_that_doesnt_go_out_is_a_problem_with_its_own_alarm(monkeypatch):
    import time

    import httpx

    import memebot.notify.telegram_bot as tb

    tg, eng, _ = tg_api(lambda path, r: httpx.Response(400, json={"ok": False, "description": "Bad Request: chat not "
                                                                                              "found"}))
    sent = []

    class Note:
        async def send(self, kind, text):
            sent.append(text)
    eng.notifier = Note()
    assert await tg.reply("hello") is False
    assert "replies fail since" in tg.health_line() and "TELEGRAM_CHAT_ID is wrong" in tg.health_line()
    tg.send_since = time.time() - tb.ALARM_AFTER_S - 1
    await tg._alarm()
    await tg._alarm()
    assert len(sent) == 1 and sent[0].startswith("Replies to your Telegram commands aren't going out")


async def test_a_broken_answer_from_telegram_doesnt_reset_the_health(monkeypatch):
    import httpx

    import memebot.notify.telegram_bot as tb
    monkeypatch.setattr(tb.asyncio, "sleep", no_sleep)
    tg, _, _ = tg_api(lambda path, r: httpx.Response(200, text="<html>blocked by a filter</html>"))
    tg._trouble("earlier trouble")
    since = tg.problem_since
    await tg.poll_once()
    assert tg.problem_since == since and "isn't a list of messages" in tg.problem      # the clock keeps running


async def test_a_webhook_is_marked_removed_only_when_telegram_confirms_it(monkeypatch):
    import httpx

    import memebot.notify.telegram_bot as tb
    monkeypatch.setattr(tb.asyncio, "sleep", no_sleep)

    def answer(path, r):
        if path == "getUpdates":
            return httpx.Response(409, json={"ok": False, "description": "Conflict: webhook is active"})
        return httpx.Response(500, json={"ok": False})
    tg, _, calls = tg_api(answer)
    for _ in range(5):
        await tg.poll_once()
    assert calls.count("deleteWebhook") == tb.WEBHOOK_TRIES and not tg._webhook_cleared
    assert "removing it failed" in tg.problem and "removed it" not in tg.problem


async def test_raw_errors_lose_the_token_and_the_logs_lose_the_ids(monkeypatch, caplog):
    import httpx

    import memebot.notify.telegram_bot as tb
    monkeypatch.setattr(tb.asyncio, "sleep", no_sleep)
    tg, _, _ = tg_api(lambda path, r: httpx.Response(418, json={"ok": False, "description": "bad bot123:SECRETTOKEN"}))
    await tg.poll_once()
    assert "SECRETTOKEN" not in tg.problem and "SECRETTOKEN" not in tg.health_line()
    assert tb.mask_id(987654321) == "...321"


async def test_the_bots_own_messages_failing_start_the_alarm_clock_too():
    import time

    import httpx

    import memebot.notify.telegram_bot as tb
    from memebot.notify.telegram import TelegramNotifier

    out = TelegramNotifier("123:SECRETTOKEN", "42")
    out._client = httpx.AsyncClient(transport=httpx.MockTransport(
        lambda r: httpx.Response(400, json={"ok": False, "description": "Bad Request: chat not found"})))
    await out.send("status", "hello")
    assert out.problem_since is not None
    tg, eng, _ = tg_api(lambda path, r: httpx.Response(200, json={"ok": True, "result": []}))
    sent = []

    class Note:
        async def send(self, kind, text):
            sent.append(text)
    eng.notifier, eng.telegram_out = Note(), out
    out.problem_since = time.time() - tb.ALARM_AFTER_S - 1
    await tg._alarm()
    assert len(sent) == 1 and sent[0].startswith("The bot's Telegram messages to you aren't going out")


def test_doctor_doesnt_read_a_broken_webhook_answer_as_no_webhook(monkeypatch):
    import httpx

    from memebot.cli import telegram_checks

    cfg = Config()
    cfg.notify.telegram_enabled = True
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:ABC")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "1234")

    def get(url):
        if url.endswith("getMe"):
            return httpx.Response(200, json={"ok": True, "result": {"username": "memebot_x"}})
        return httpx.Response(502, text="bad gateway")
    texts = " | ".join(t for _, t in telegram_checks(cfg, get))
    assert "couldn't check for a webhook (HTTP 502)" in texts and "no webhook set" not in texts
