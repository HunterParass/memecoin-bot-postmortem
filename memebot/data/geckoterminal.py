"""GeckoTerminal public API: pools and OHLCV candles for backtesting.

Free, no key, but limited to roughly 10-30 requests/minute. The fetcher is
deliberately slow.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from ..utils.http import HttpApi


def _f(x: Any) -> float | None:
    try:
        return None if x is None else float(x)
    except (TypeError, ValueError):
        return None


def _iso(ts: str | None) -> float | None:
    if not ts:
        return None
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


@dataclass
class GtPool:
    address: str
    name: str
    base_mint: str | None
    dex: str | None
    created_at: float | None
    reserve_usd: float | None
    fdv_usd: float | None
    raw: dict = field(default_factory=dict)


def parse_pool(d: dict) -> GtPool:
    a = d.get("attributes") or {}
    rel = d.get("relationships") or {}
    base_id = ((rel.get("base_token") or {}).get("data") or {}).get("id") or ""
    dex_id = ((rel.get("dex") or {}).get("data") or {}).get("id")
    return GtPool(
        address=a.get("address") or (d.get("id") or "").removeprefix("solana_"),
        name=a.get("name") or "",
        base_mint=base_id.removeprefix("solana_") or None,
        dex=dex_id,
        created_at=_iso(a.get("pool_created_at")),
        reserve_usd=_f(a.get("reserve_in_usd")),
        fdv_usd=_f(a.get("fdv_usd")),
        raw=a,
    )


def parse_ohlcv(d: dict) -> list[list[float]]:
    """Return candles oldest-first as [ts, open, high, low, close, volume_usd]."""
    rows = (((d or {}).get("data") or {}).get("attributes") or {}).get("ohlcv_list") or []
    out = [[float(x) for x in r[:6]] for r in rows if isinstance(r, list) and len(r) >= 6]
    out.sort(key=lambda r: r[0])
    return out


class GeckoTerminal(HttpApi):
    name = "geckoterminal"

    def __init__(self, base_url: str, rate_per_s: float = 0.3, **kw: Any) -> None:
        super().__init__(base_url, rate_per_s, headers={"accept": "application/json"}, **kw)

    async def new_pools(self, page: int = 1, network: str = "solana") -> list[GtPool]:
        d = await self.get(f"/networks/{network}/new_pools", params={"page": page})
        return [parse_pool(p) for p in (d or {}).get("data") or []]

    async def trending_pools(self, page: int = 1, network: str = "solana") -> list[GtPool]:
        d = await self.get(f"/networks/{network}/trending_pools", params={"page": page})
        return [parse_pool(p) for p in (d or {}).get("data") or []]

    async def ohlcv(
        self,
        pool: str,
        timeframe: str = "minute",
        aggregate: int = 1,
        before: int | None = None,
        limit: int = 1000,
        network: str = "solana",
    ) -> list[list[float]]:
        params = {
            "aggregate": aggregate,
            "before_timestamp": before or int(time.time()),
            "limit": limit,
            "currency": "usd",
            "token": "base",
        }
        d = await self.get(f"/networks/{network}/pools/{pool}/ohlcv/{timeframe}", params=params)
        return parse_ohlcv(d)
