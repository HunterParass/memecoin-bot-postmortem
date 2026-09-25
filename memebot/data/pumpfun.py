"""pump.fun's own API: a creator's launch history.

The reputation database only knows launches the bot saw while it was running. pump.fun can list every
coin a wallet created, so a fresh bot can still recognise serial launchers. In real data, coins from
creators with 20+ earlier launches, or whose earlier launches never graduated, did 5-10 points a trade
worse after graduation (research/DEEP_RESEARCH.md, #4).

Undocumented endpoint; it rate-limits hard from shared IPs, so lookups are slow, cached, and never
block trading when they fail.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass

from ..utils.http import HttpApi

log = logging.getLogger(__name__)
CACHE_S = 6 * 3600


@dataclass
class CreatorHistory:
    launches: int      # coins this wallet created, not counting the one being checked
    graduated: int     # ...of which graduated


class PumpFunApi(HttpApi):
    name = "pumpfun"
    rate_limit_wait_s = 5.0
    max_retry_wait_s = 15.0

    def __init__(self, base_url: str = "https://frontend-api-v3.pump.fun", rate_per_s: float = 0.3, **kw) -> None:
        super().__init__(base_url, rate_per_s, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"},
                         max_retries=2, **kw)
        self._cache: dict[str, tuple[float, list[dict]]] = {}

    async def created_coins(self, creator: str) -> list[dict]:
        hit = self._cache.get(creator)
        if hit and time.time() - hit[0] < CACHE_S:
            return hit[1]
        d = await self.get("/coins", params={"creator": creator, "limit": 200, "offset": 0, "includeNsfw": "true"})
        coins = d if isinstance(d, list) else (d or {}).get("coins") or []
        self._cache[creator] = (time.time(), coins)
        return coins

    async def creator_history(self, creator: str, exclude_mint: str | None = None) -> CreatorHistory:
        coins = [c for c in await self.created_coins(creator) if c.get("mint") != exclude_mint]
        return CreatorHistory(len(coins), sum(1 for c in coins if c.get("complete")))
