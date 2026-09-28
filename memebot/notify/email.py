"""Email reports through Gmail (or any SMTP server).

Setup (Gmail):
  1. Turn on 2-Step Verification on the Google account.
  2. Create an app password at https://myaccount.google.com/apppasswords
  3. In .env:  EMAIL_ADDRESS=you@gmail.com  EMAIL_APP_PASSWORD=abcd efgh ijkl mnop
  4. memebot test-email

What gets sent:
  - right away: kill switch / daily-limit halts, internet lost / back, bot started / stopped /
    restarted, the Claude review (kinds in notify.email_instant)
  - an hourly digest of buys and sells (notify.email_digest_minutes; 0 = one email per trade)
  - the daily summary just after midnight UTC

Emails that fail to send (for example while the internet is down) stay queued and go out
once the connection is back. The app password is read from the environment only.
"""

from __future__ import annotations

import asyncio
import logging
import smtplib
import socket
import ssl
import time
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
from email.message import EmailMessage

from ..config import NotifyConfig
from .base import Notifier

log = logging.getLogger(__name__)

MAX_QUEUE = 200


@dataclass
class Mail:
    subject: str
    body: str


class EmailError(RuntimeError):
    pass


def send_email(host: str, port: int, user: str, password: str, to: str, subject: str, body: str,
               timeout: float = 15.0) -> None:
    """Blocking SMTP send (SSL on port 465, STARTTLS otherwise). Raises EmailError with a
    plain-English reason."""
    msg = EmailMessage()
    msg["From"] = f"memebot <{user}>"
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    ctx = ssl.create_default_context()
    try:
        if port == 465:
            with smtplib.SMTP_SSL(host, port, context=ctx, timeout=timeout) as s:
                s.login(user, password)
                s.send_message(msg)
        else:
            with smtplib.SMTP(host, port, timeout=timeout) as s:
                s.starttls(context=ctx)
                s.login(user, password)
                s.send_message(msg)
    except smtplib.SMTPAuthenticationError as exc:
        raise EmailError(
            "the email server rejected the login. For Gmail: EMAIL_ADDRESS must be the account that "
            "created the app password, EMAIL_APP_PASSWORD must be the 16-letter app password (not your "
            f"normal password), and 2-Step Verification must be on. Server said: {exc.smtp_code}") from exc
    except (socket.gaierror, socket.timeout, ConnectionError, TimeoutError, OSError) as exc:
        raise EmailError(f"could not reach {host}:{port} ({exc}). Check the internet connection.") from exc
    except smtplib.SMTPException as exc:
        raise EmailError(f"email server error: {exc}") from exc


def _subject(kind: str, text: str) -> str:
    first = text.strip().splitlines()[0] if text.strip() else kind
    if len(first) > 90:
        first = first[:87] + "..."
    return f"[memebot] {first}"


class EmailNotifier(Notifier):
    def __init__(self, cfg: NotifyConfig, address: str, app_password: str, to: str | None = None,
                 sender=send_email, clock=time.time) -> None:
        super().__init__(None)
        self.cfg = cfg
        self.address = address
        self._password = app_password
        self.to = to or address
        self._sender = sender
        self.clock = clock
        self.queue: deque[Mail] = deque(maxlen=MAX_QUEUE)
        self.digest: list[str] = []
        self.last_digest = clock()
        self._sent_times: deque[float] = deque()
        self._wake = asyncio.Event()
        self._retry_at = 0.0
        self._failures = 0

    def __repr__(self) -> str:  # never show the password
        return f"EmailNotifier(to={self.to!r})"

    # ------------------------------------------------------------- intake
    async def send(self, kind: str, text: str) -> None:
        now = self.clock()
        stamp = datetime.fromtimestamp(now, tz=timezone.utc).strftime("%H:%M UTC")
        if kind in ("daily", "weekly") or kind in self.cfg.email_instant:
            if kind not in ("daily", "weekly") and self._over_hourly_cap(now):
                self.digest.append(f"{stamp}  {text}")  # alert storm: fold the rest into the digest
                return
            self.queue.append(Mail(_subject(kind, text), text))
            self._wake.set()
        elif kind in self.cfg.email_digest:
            if self.cfg.email_digest_minutes <= 0:
                self.queue.append(Mail(_subject(kind, text), text))
                self._wake.set()
            else:
                self.digest.append(f"{stamp}  {text}")

    def _over_hourly_cap(self, now: float) -> bool:
        while self._sent_times and now - self._sent_times[0] > 3600:
            self._sent_times.popleft()
        if len(self._sent_times) >= self.cfg.email_max_per_hour:
            return True
        self._sent_times.append(now)
        return False

    # ------------------------------------------------------------- output
    def _digest_due(self, now: float) -> bool:
        return bool(self.digest) and now - self.last_digest >= self.cfg.email_digest_minutes * 60

    def _take_digest(self, now: float) -> None:
        n = len(self.digest)
        body = "Trades and events since the last update:\n\n" + "\n".join(self.digest)
        self.queue.append(Mail(f"[memebot] {n} update{'s' if n != 1 else ''}", body))
        self.digest = []
        self.last_digest = now

    async def flush(self, force_digest: bool = False) -> int:
        """Send what's queued. Stops at the first failure and keeps the rest for later."""
        now = self.clock()
        if self.digest and (force_digest or self._digest_due(now)):
            self._take_digest(now)
        if now < self._retry_at and not force_digest:
            return 0
        sent = 0
        while self.queue:
            mail = self.queue[0]
            try:
                await asyncio.to_thread(self._sender, self.cfg.email_smtp_host, self.cfg.email_smtp_port,
                                        self.address, self._password, self.to, mail.subject, mail.body)
            except Exception as exc:
                self._failures += 1
                self._retry_at = now + min(900.0, 30.0 * 2 ** min(self._failures, 5))
                log.warning("email not sent (will retry): %s", exc)
                break
            self.queue.popleft()
            self._failures = 0
            sent += 1
        return sent

    async def run(self) -> None:
        while True:
            try:
                await asyncio.wait_for(self._wake.wait(), timeout=30.0)
            except asyncio.TimeoutError:
                pass
            self._wake.clear()
            try:
                await self.flush()
            except Exception:
                log.exception("email flush failed")

    async def close(self) -> None:
        if self._failures:  # the server was unreachable a moment ago: don't hold up shutdown
            return
        try:
            await asyncio.wait_for(self.flush(force_digest=True), timeout=30)
        except Exception as exc:
            log.debug("final email flush failed: %s", exc)
