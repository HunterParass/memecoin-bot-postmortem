"""Notifier interface. `kind` is one of: buy, sell, halt, error, daily, status, review."""

from __future__ import annotations

import logging

log = logging.getLogger("memebot.notify")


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


class MultiNotifier(Notifier):
    """Sends every message to several channels (e.g. Telegram and email)."""

    def __init__(self, channels: list[Notifier], kinds: list[str] | None = None) -> None:
        super().__init__(kinds)
        self.channels = channels

    async def send(self, kind: str, text: str) -> None:
        await super().send(kind, text)
        for ch in self.channels:
            try:
                await ch.send(kind, text)
            except Exception as exc:  # one broken channel must not silence the others
                log.debug("notifier %s failed: %s", type(ch).__name__, exc)

    async def close(self) -> None:
        for ch in self.channels:
            await ch.close()
