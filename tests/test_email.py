"""Email reports: queueing, digests, retries, alert caps, SMTP error messages, daily report."""

import smtplib
import time

import pytest

from memebot.config import NotifyConfig, Secrets
from memebot.notify import email as email_mod
from memebot.notify.base import MultiNotifier, Notifier
from memebot.notify.email import EmailError, EmailNotifier, send_email

from .conftest import make_candidate
from .test_engine import make_engine


class FakeSender:
    def __init__(self, fail=False):
        self.fail = fail
        self.sent = []

    def __call__(self, host, port, user, password, to, subject, body):
        if self.fail:
            raise EmailError("offline")
        self.sent.append((to, subject, body, password))


def make_notifier(sender, **cfg):
    t = [1000.0]
    n = EmailNotifier(NotifyConfig(**cfg), "bot@gmail.com", "abcdefghijklmnop", None, sender=sender,
                      clock=lambda: t[0])
    return n, t


async def test_instant_alert_goes_out_right_away():
    sender = FakeSender()
    n, t = make_notifier(sender)
    await n.send("halt", "Kill switch: drawdown 30%\nmore detail")
    assert await n.flush() == 1
    to, subject, body, pw = sender.sent[0]
    assert to == "bot@gmail.com" and subject == "[memebot] Kill switch: drawdown 30%" and "more detail" in body
    assert "abcdefghijklmnop" not in repr(n)


async def test_trades_are_bundled_into_a_digest():
    sender = FakeSender()
    n, t = make_notifier(sender, email_digest_minutes=60)
    await n.send("buy", "BUY 0.08 SOL of CAT")
    await n.send("sell", "CLOSED CAT +12%")
    assert await n.flush() == 0          # digest not due yet
    t[0] += 3601
    assert await n.flush() == 1
    subject, body = sender.sent[0][1], sender.sent[0][2]
    assert subject == "[memebot] 2 updates" and "BUY 0.08 SOL of CAT" in body and "CLOSED CAT" in body


async def test_each_trade_mode():
    sender = FakeSender()
    n, _ = make_notifier(sender, email_digest_minutes=0)
    await n.send("buy", "BUY X")
    assert await n.flush() == 1


async def test_failed_sends_are_kept_and_retried():
    sender = FakeSender(fail=True)
    n, t = make_notifier(sender)
    await n.send("status", "Internet connection lost")
    assert await n.flush() == 0 and len(n.queue) == 1
    sender.fail = False
    assert await n.flush() == 0          # still inside the retry backoff
    t[0] += 1000
    assert await n.flush() == 1 and not n.queue


async def test_alert_storm_is_folded_into_the_digest():
    sender = FakeSender()
    n, t = make_notifier(sender, email_max_per_hour=3)
    for i in range(10):
        await n.send("error", f"error {i}")
    assert len(n.queue) == 3 and len(n.digest) == 7


async def test_close_flushes_everything():
    sender = FakeSender()
    n, _ = make_notifier(sender)
    await n.send("sell", "SOLD 50% of CAT")
    await n.close()
    assert len(sender.sent) == 1


async def test_multi_notifier_survives_a_broken_channel():
    class Broken(Notifier):
        async def send(self, kind, text):
            raise RuntimeError("boom")

    sender = FakeSender()
    n, _ = make_notifier(sender)
    multi = MultiNotifier([Broken(), n])
    await multi.send("halt", "x")
    assert len(n.queue) == 1


def test_app_password_spaces_are_removed(monkeypatch):
    monkeypatch.setenv("EMAIL_ADDRESS", " me@gmail.com ")
    monkeypatch.setenv("EMAIL_APP_PASSWORD", "abcd efgh ijkl mnop")
    s = Secrets.from_env()
    assert s.email_address == "me@gmail.com" and s.email_app_password == "abcdefghijklmnop"
    assert "abcd" not in repr(s)


class FakeSMTP:
    instances = []
    auth_ok = True

    def __init__(self, host, port, context=None, timeout=None):
        self.host, self.port = host, port
        self.sent = []
        FakeSMTP.instances.append(self)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def starttls(self, context=None):
        self.tls = True

    def login(self, user, pw):
        if not FakeSMTP.auth_ok:
            raise smtplib.SMTPAuthenticationError(535, b"bad credentials")

    def send_message(self, msg):
        self.sent.append(msg)


def test_send_email_ssl_and_auth_errors(monkeypatch):
    monkeypatch.setattr(email_mod.smtplib, "SMTP_SSL", FakeSMTP)
    monkeypatch.setattr(email_mod.smtplib, "SMTP", FakeSMTP)
    FakeSMTP.instances, FakeSMTP.auth_ok = [], True
    send_email("smtp.gmail.com", 465, "me@gmail.com", "pw", "me@gmail.com", "hi", "body")
    msg = FakeSMTP.instances[0].sent[0]
    assert msg["Subject"] == "hi" and msg["To"] == "me@gmail.com"
    send_email("smtp.example.com", 587, "me@x.com", "pw", "me@x.com", "hi", "body")
    assert FakeSMTP.instances[1].tls
    FakeSMTP.auth_ok = False
    with pytest.raises(EmailError, match="app password"):
        send_email("smtp.gmail.com", 465, "me@gmail.com", "pw", "me@gmail.com", "hi", "body")


async def test_daily_report_lists_trades_and_health():
    eng, market, clock = make_engine()
    await eng.add_candidate(make_candidate("GOOD"))
    await eng.evaluate_once()
    clock.advance(25)
    await eng.evaluate_once()
    [p] = eng.portfolio.open_positions()
    await eng.sell_position(p.mint)
    eng.outages_today, eng.offline_s_today = 2, 600
    text = eng.daily_report(time.strftime("%Y-%m-%d", time.gmtime(clock.now())))
    assert "Closed that day: 1 trade(s)" in text and p.symbol in text
    assert "2 internet outage(s), 10 min offline" in text and "PAPER" in text
