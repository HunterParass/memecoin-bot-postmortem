"""Telegram notifications (optional). Create a bot with @BotFather to get a token."""

from __future__ import annotations

import logging

import httpx

log = logging.getLogger(__name__)


class Notifier:
    """No-op base notifier: logs only."""

    def __init__(self, kinds: list[str] | None = None) -> None:
        self.kinds = set(kinds or [])

    def wants(self, kind: str) -> bool:
        return not self.kinds or kind in self.kinds

    async def send(self, kind: str, text: str) -> None:
        if self.wants(kind):
            log.info("[%s] %s", kind, text)

    async def close(self) -> None:
        return None


class TelegramNotifier(Notifier):
    def __init__(self, token: str, chat_id: str, kinds: list[str] | None = None) -> None:
        super().__init__(kinds)
        self._url = f"https://api.telegram.org/bot{token}/sendMessage"
        self._chat = chat_id
        self._client = httpx.AsyncClient(timeout=10)

    async def send(self, kind: str, text: str) -> None:
        await super().send(kind, text)
        if not self.wants(kind):
            return
        try:
            await self._client.post(self._url, json={"chat_id": self._chat, "text": text[:4000],
                                                     "disable_web_page_preview": True})
        except Exception as exc:  # notifications must never crash trading
            log.debug("telegram send failed: %s", exc)

    async def close(self) -> None:
        await self._client.aclose()
