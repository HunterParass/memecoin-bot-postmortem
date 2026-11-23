"""GeckoTerminal public API: pools and OHLCV candles for backtesting, and the latest
trades of a pool (a free trade tape for graduated tokens).

Free, no key, but limited to roughly 30 requests/minute. Callers stay well below that.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from ..data.pumpportal import PumpTrade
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


def parse_trades(d: dict, mint: str, sol_price_usd: float | None = None, pool: str = "amm") -> list[PumpTrade]:
    """GeckoTerminal pool trades (the latest 300 from the past 24h) -> trades from `mint`'s side,
    oldest first. SOL amounts are derived from the USD volume, so any quote token works."""
    out: list[PumpTrade] = []
    for item in (d or {}).get("data") or []:
        a = item.get("attributes") or {}
        ts = _iso(a.get("block_timestamp"))
        trader = a.get("tx_from_address")
        if ts is None or not trader:
            continue
        if a.get("to_token_address") == mint:
            is_buy = True
        elif a.get("from_token_address") == mint:
            is_buy = False
        else:
            is_buy = a.get("kind") == "buy"
        tokens = _f(a.get("to_token_amount") if is_buy else a.get("from_token_amount")) or 0.0
        usd = _f(a.get("volume_in_usd"))
        if usd is not None and sol_price_usd:
            sol = usd / sol_price_usd
        else:
            sol = _f(a.get("from_token_amount") if is_buy else a.get("to_token_amount")) or 0.0
        if tokens <= 0 or sol <= 0:
            continue
        out.append(PumpTrade(
            mint=mint, trader=trader, is_buy=is_buy, token_amount=tokens, sol_amount=sol,
            new_token_balance=None, v_sol=None, v_tokens=None, market_cap_sol=None, pool=pool,
            signature=str(item.get("id") or a.get("tx_hash") or f"{trader}:{ts}"), ts=ts,
        ))
    out.sort(key=lambda t: t.ts)
    return out


def parse_ohlcv(d: dict) -> list[list[float]]:
    """Return candles oldest-first as [ts, open, high, low, close, volume_usd]."""
    rows = (((d or {}).get("data") or {}).get("attributes") or {}).get("ohlcv_list") or []
    out = [[float(x) for x in r[:6]] for r in rows if isinstance(r, list) and len(r) >= 6]
    out.sort(key=lambda r: r[0])
    return out


class GeckoTerminal(HttpApi):
    name = "geckoterminal"
    # The free API allows ~30 calls/minute and answers 429 without a Retry-After header.
    rate_limit_wait_s = 20.0
    max_retry_wait_s = 60.0   # keeps its 20 s, 40 s, 60 s back-off (the base class gives up past 30 s)

    def __init__(self, base_url: str, rate_per_s: float = 0.3, **kw: Any) -> None:
        kw.setdefault("max_retries", 4)
        super().__init__(base_url, rate_per_s, headers={"accept": "application/json"}, **kw)
        # Nov 23 (utils/gt_budget.py): the shadow book's client takes the process's one budget, by priority, and a
        # 429 skips (GtBusy) instead of waiting 20-60 s inside the request; the other clients are counted in it
        self.budget = None

    @property
    def no_429_retry(self) -> bool:
        return self.budget is not None

    async def request(self, method: str, path: str, **kw: Any) -> Any:
        from ..utils.gt_budget import GT_BUDGET, GT_PRIORITY

        if self.budget is not None:
            await self.budget.take(GT_PRIORITY.get())
        else:
            try:
                GT_BUDGET.note(GT_PRIORITY.get())
            except Exception:
                pass
        return await super().request(method, path, **kw)

    def _answered(self, resp) -> None:
        """Every answer (Nov 23): a 429 backs the whole process's GeckoTerminal budget off, anything else ends it."""
        from ..utils.gt_budget import GT_BUDGET

        if resp.status_code == 429:
            GT_BUDGET.refused(self._retry_after(resp))
        else:
            GT_BUDGET.answered()

    async def new_pools(self, page: int = 1, network: str = "solana") -> list[GtPool]:
        d = await self.get(f"/networks/{network}/new_pools", params={"page": page})
        return [parse_pool(p) for p in (d or {}).get("data") or []]

    async def trending_pools(self, page: int = 1, network: str = "solana") -> list[GtPool]:
        d = await self.get(f"/networks/{network}/trending_pools", params={"page": page})
        return [parse_pool(p) for p in (d or {}).get("data") or []]

    async def token_pools(self, mint: str, network: str = "solana") -> list[GtPool]:
        """Every pool trading `mint` (for pump.fun tokens: the bonding curve and, once graduated,
        the PumpSwap pool)."""
        d = await self.get(f"/networks/{network}/tokens/{mint}/pools", allow_404=True)
        return [parse_pool(p) for p in (d or {}).get("data") or []]

    async def pool(self, address: str, network: str = "solana") -> GtPool | None:
        """One pool by address (its `created_at` is a PumpSwap pool's graduation; Oct 26, round 4), or None when
        GeckoTerminal doesn't know it."""
        d = await self.get(f"/networks/{network}/pools/{address}", allow_404=True)
        p = (d or {}).get("data")
        return parse_pool(p) if isinstance(p, dict) else None

    async def pool_trades(self, pool: str, mint: str, sol_price_usd: float | None = None,
                          network: str = "solana") -> list[PumpTrade]:
        d = await self.get(f"/networks/{network}/pools/{pool}/trades", allow_404=True)
        return parse_trades(d or {}, mint, sol_price_usd)

    async def ohlcv(
        self,
        pool: str,
        timeframe: str = "minute",
        aggregate: int = 1,
        before: int | None = None,
        limit: int = 1000,
        network: str = "solana",
        currency: str = "usd",
    ) -> list[list[float]]:
        """Candles oldest first, [ts, open, high, low, close, volume_usd]; `currency` "token" prices the base token
        in the quote token (SOL for pump.fun's pools; Oct 26, round 4)."""
        params = {
            "aggregate": aggregate,
            "before_timestamp": before or int(time.time()),
            "limit": limit,
            "currency": currency,
            "token": "base",
        }
        d = await self.get(f"/networks/{network}/pools/{pool}/ohlcv/{timeframe}", params=params)
        return parse_ohlcv(d)
