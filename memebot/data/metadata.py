"""Fetch pump.fun token metadata JSON (name, description, socials) from its URI.

The PumpPortal create event only carries the metadata URI (usually IPFS).
The JSON behind it holds the twitter/telegram/website links, which are the
strongest launch-time graduation signal. Fetches are short and capped in
concurrency because they run for every new launch the curve strategy
considers.
"""

from __future__ import annotations

import asyncio
import logging

import httpx

log = logging.getLogger(__name__)


def parse_metadata(d: dict) -> dict:
    out = {
        "name": d.get("name"),
        "symbol": d.get("symbol"),
        "description": d.get("description"),
    }
    ext = d.get("extensions") if isinstance(d.get("extensions"), dict) else {}
    for key in ("twitter", "telegram", "website"):
        v = d.get(key) or ext.get(key)
        if isinstance(v, str) and v.strip():
            out[key] = v.strip()
    return out


class MetadataFetcher:
    def __init__(self, timeout_s: float = 3.0, max_concurrent: int = 8, client: httpx.AsyncClient | None = None):
        self._client = client or httpx.AsyncClient(timeout=timeout_s, follow_redirects=True)
        self._owns = client is None
        self._sem = asyncio.Semaphore(max_concurrent)
        self.failures = 0

    async def close(self) -> None:
        if self._owns:
            await self._client.aclose()

    async def fetch(self, uri: str | None) -> dict | None:
        if not uri or not uri.startswith(("http://", "https://")):
            return None
        if self._sem.locked():
            return None  # busy: skip rather than queue up behind slow IPFS gateways
        async with self._sem:
            try:
                r = await self._client.get(uri)
                if r.status_code != 200:
                    self.failures += 1
                    return None
                return parse_metadata(r.json())
            except Exception as exc:
                self.failures += 1
                log.debug("metadata fetch failed for %s: %s", uri, exc)
                return None
