"""Dead man's switch: ping healthchecks.io so YOU get an email when the bot goes silent.

The bot can't email you when the PC has lost power or the internet is down,
so an outside service has to notice the silence. healthchecks.io (free) expects
a ping every few minutes and emails you when the pings stop, and again when
they resume. Put the check's ping URL in .env as HEARTBEAT_URL.
"""

from __future__ import annotations

import asyncio
import logging

import httpx

log = logging.getLogger(__name__)


class Heartbeat:
    def __init__(self, url: str, interval_s: float, client: httpx.AsyncClient | None = None) -> None:
        self.url = url.rstrip("/")
        self.interval_s = interval_s
        self._client = client or httpx.AsyncClient(timeout=10)
        self._owns = client is None

    async def ping_once(self) -> bool:
        try:
            r = await self._client.get(self.url)
            return r.status_code < 400
        except Exception as exc:  # offline: the missing ping IS the alert
            log.debug("heartbeat ping failed: %s", exc)
            return False

    async def run(self) -> None:
        try:
            while True:
                await self.ping_once()
                await asyncio.sleep(self.interval_s)
        finally:
            if self._owns:
                await self._client.aclose()
