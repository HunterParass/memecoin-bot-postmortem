"""Telegram notifications (optional). Create a bot with @BotFather to get a token."""

from __future__ import annotations

import logging

import httpx

from .base import MultiNotifier, Notifier

__all__ = ["MultiNotifier", "Notifier", "TelegramNotifier"]

log = logging.getLogger(__name__)


class TelegramNotifier(Notifier):
    def __init__(self, token: str, chat_id: str, kinds: list[str] | None = None) -> None:
        super().__init__(kinds)
        self._url = f"https://api.telegram.org/bot{token}/sendMessage"
        self._chat = chat_id
        self._client = httpx.AsyncClient(timeout=10)
        self.problem = ""   # why the last message didn't go out ("" when it did; Oct 20: failed sends were silent)
        self.problem_since: float | None = None   # since when (fifth review, Part A: the alarm's clock reads it)
        self.alerted = False
        self._token = token

    async def send(self, kind: str, text: str) -> None:
        if not self.wants(kind):
            return
        try:
            r = await self._client.post(self._url, json={"chat_id": self._chat, "text": text[:4000],
                                                         "disable_web_page_preview": True})
            try:
                ok = r.status_code == 200 and (r.json() or {}).get("ok") is True
            except ValueError:
                ok = False
            if ok:
                self.problem, self.problem_since, self.alerted = "", None, False
            else:
                try:
                    desc = str((r.json() or {}).get("description") or "")
                except ValueError:
                    desc = ""
                self._failed(f"HTTP {r.status_code}" + (f" ({desc[:120]})" if desc else "")
                             + (": TELEGRAM_CHAT_ID is wrong, or you haven't sent the bot /start"
                                if "chat not found" in desc.lower() else ""))
                log.warning("Telegram message not sent: %s", self.problem)
        except Exception as exc:  # notifications must never crash trading
            self._failed(f"can't reach api.telegram.org ({type(exc).__name__})")
            log.debug("telegram send failed: %s", type(exc).__name__)

    def _failed(self, why: str) -> None:
        """Keep why a message didn't go out, with the token and the .env secrets taken out (fifth review, Part A)."""
        import time

        from ..config import Secrets
        from ..utils.logging import redact

        self.problem = redact(why, [self._token, *Secrets.from_env().secret_values()])
        if self.problem_since is None:
            self.problem_since = time.time()

    async def close(self) -> None:
        await self._client.aclose()
