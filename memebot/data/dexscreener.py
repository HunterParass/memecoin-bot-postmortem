"""DexScreener public API client.

Limits: profile/boost endpoints ~60 req/min, pair endpoints ~300 req/min.
`/tokens/v1/{chain}/{addresses}` accepts up to 30 comma-separated mints.
"""

from __future__ import annotations

import time
from typing import Any

from ..models import MarketSnapshot
from ..utils.http import HttpApi

CHAIN = "solana"
MAX_BATCH = 30


def _f(x: Any) -> float | None:
    try:
        return None if x is None else float(x)
    except (TypeError, ValueError):
        return None


def _i(x: Any) -> int | None:
    try:
        return None if x is None else int(x)
    except (TypeError, ValueError):
        return None


def parse_socials(info: dict | None) -> dict[str, str]:
    out: dict[str, str] = {}
    if not info:
        return out
    for w in info.get("websites") or []:
        url = w.get("url") if isinstance(w, dict) else None
        if url:
            out.setdefault("website", url)
    for s in info.get("socials") or []:
        if not isinstance(s, dict):
            continue
        kind = (s.get("type") or s.get("platform") or "").lower()
        val = s.get("url") or s.get("handle")
        if kind and val:
            out.setdefault("twitter" if kind in ("twitter", "x") else kind, val)
    return out


def pair_to_snapshot(pair: dict, mint: str | None = None, now: float | None = None) -> MarketSnapshot:
    """Convert a DexScreener pair object to a MarketSnapshot for the base token."""
    base = pair.get("baseToken") or {}
    txns = pair.get("txns") or {}
    vol = pair.get("volume") or {}
    chg = pair.get("priceChange") or {}
    liq = pair.get("liquidity") or {}
    created_ms = pair.get("pairCreatedAt")
    price_usd = _f(pair.get("priceUsd"))
    price_native = _f(pair.get("priceNative"))
    quote_sym = ((pair.get("quoteToken") or {}).get("symbol") or "").upper()
    sol_price = None
    if price_usd and price_native and quote_sym in ("SOL", "WSOL") and price_native > 0:
        sol_price = price_usd / price_native
    return MarketSnapshot(
        mint=mint or base.get("address", ""),
        ts=now or time.time(),
        price_usd=price_usd,
        price_sol=price_native if quote_sym in ("SOL", "WSOL") else None,
        liquidity_usd=_f(liq.get("usd")),
        market_cap_usd=_f(pair.get("marketCap")) or _f(pair.get("fdv")),
        fdv_usd=_f(pair.get("fdv")),
        volume_5m=_f(vol.get("m5")),
        volume_1h=_f(vol.get("h1")),
        volume_6h=_f(vol.get("h6")),
        volume_24h=_f(vol.get("h24")),
        buys_5m=_i((txns.get("m5") or {}).get("buys")),
        sells_5m=_i((txns.get("m5") or {}).get("sells")),
        buys_1h=_i((txns.get("h1") or {}).get("buys")),
        sells_1h=_i((txns.get("h1") or {}).get("sells")),
        price_change_5m=_f(chg.get("m5")),
        price_change_1h=_f(chg.get("h1")),
        price_change_6h=_f(chg.get("h6")),
        price_change_24h=_f(chg.get("h24")),
        pair_address=pair.get("pairAddress"),
        dex_id=pair.get("dexId"),
        pair_created_at=(created_ms / 1000.0) if isinstance(created_ms, (int, float)) else None,
        sol_price_usd=sol_price,
        socials=parse_socials(pair.get("info")),
        sources=["dexscreener"],
    )


def best_pair(pairs: list[dict], mint: str) -> dict | None:
    """Pick the most liquid pair where `mint` is the base token."""
    own = [p for p in pairs if (p.get("baseToken") or {}).get("address") == mint]
    if not own:
        return None
    return max(own, key=lambda p: _f((p.get("liquidity") or {}).get("usd")) or 0.0)


class DexScreener(HttpApi):
    name = "dexscreener"

    async def latest_profiles(self) -> list[dict]:
        data = await self.get("/token-profiles/latest/v1")
        return [d for d in (data or []) if d.get("chainId") == CHAIN]

    async def latest_boosts(self) -> list[dict]:
        data = await self.get("/token-boosts/latest/v1")
        return [d for d in (data or []) if d.get("chainId") == CHAIN]

    async def top_boosts(self) -> list[dict]:
        data = await self.get("/token-boosts/top/v1")
        return [d for d in (data or []) if d.get("chainId") == CHAIN]

    async def token_pairs(self, mint: str) -> list[dict]:
        return await self.get(f"/token-pairs/v1/{CHAIN}/{mint}") or []

    async def tokens(self, mints: list[str]) -> list[dict]:
        """All pairs for up to 30 tokens per call (batched automatically)."""
        out: list[dict] = []
        for i in range(0, len(mints), MAX_BATCH):
            chunk = mints[i : i + MAX_BATCH]
            data = await self.get(f"/tokens/v1/{CHAIN}/{','.join(chunk)}")
            out.extend(data or [])
        return out

    async def snapshots(self, mints: list[str]) -> dict[str, MarketSnapshot]:
        if not mints:
            return {}
        pairs = await self.tokens(mints)
        by_mint: dict[str, list[dict]] = {}
        for p in pairs:
            addr = (p.get("baseToken") or {}).get("address")
            if addr:
                by_mint.setdefault(addr, []).append(p)
        out: dict[str, MarketSnapshot] = {}
        now = time.time()
        for mint in mints:
            bp = best_pair(by_mint.get(mint, []), mint)
            if bp:
                out[mint] = pair_to_snapshot(bp, mint, now)
        return out
