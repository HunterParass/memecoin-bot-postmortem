"""Jupiter APIs: Tokens V2 (metadata, audit, organic score), Price V3, Swap V2.

Docs: https://github.com/jup-ag/docs. All endpoints are on api.jup.ag and
take an `x-api-key` header (free key at developers.jup.ag/portal). Without a
key, keyless access is 0.5 req/s.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from ..constants import SOL_MINT
from ..models import MarketSnapshot
from ..utils.http import ApiError, HttpApi

log = logging.getLogger(__name__)
KEYLESS_RATE_PER_S = 0.5


def _f(x: Any) -> float | None:
    try:
        return None if x is None else float(x)
    except (TypeError, ValueError):
        return None


def _parse_iso(ts: str | None) -> float | None:
    if not ts:
        return None
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


@dataclass
class JupTokenInfo:
    mint: str
    symbol: str
    name: str
    decimals: int
    token_program: str | None
    holder_count: int | None
    mint_authority_disabled: bool | None
    freeze_authority_disabled: bool | None
    top_holders_pct: float | None
    is_sus: bool
    organic_score: float | None
    organic_label: str | None
    is_verified: bool
    tags: list[str]
    first_pool_created_at: float | None
    created_at: float | None
    graduated_at: float | None
    launchpad: str | None
    dev: str | None
    dev_balance_pct: float | None
    dev_mints: int | None
    socials: dict[str, str]
    raw: dict


def _socials(d: dict) -> dict[str, str]:
    return {k: d[k] for k in ("twitter", "telegram", "website", "discord") if d.get(k)}


def parse_token(d: dict) -> JupTokenInfo:
    audit = d.get("audit") or {}
    first_pool = d.get("firstPool") or {}
    return JupTokenInfo(
        mint=d.get("id", ""),
        symbol=d.get("symbol", ""),
        name=d.get("name", ""),
        decimals=int(d.get("decimals") or 6),
        token_program=d.get("tokenProgram"),
        holder_count=d.get("holderCount"),
        mint_authority_disabled=audit.get("mintAuthorityDisabled"),
        freeze_authority_disabled=audit.get("freezeAuthorityDisabled"),
        top_holders_pct=_f(audit.get("topHoldersPercentage")),
        # isSus is only present when flagged, so check presence and truthiness
        is_sus=bool(audit.get("isSus")),
        organic_score=_f(d.get("organicScore")),
        organic_label=d.get("organicScoreLabel"),
        is_verified=bool(d.get("isVerified")),
        tags=list(d.get("tags") or []),
        first_pool_created_at=_parse_iso(first_pool.get("createdAt")),
        created_at=_parse_iso(d.get("createdAt")),
        graduated_at=_parse_iso(d.get("graduatedAt")),
        launchpad=d.get("launchpad"),
        dev=d.get("dev"),
        dev_balance_pct=_f(audit.get("devBalancePercentage")),
        dev_mints=int(audit["devMints"]) if audit.get("devMints") is not None else None,
        socials=_socials(d),
        raw=d,
    )


def token_to_snapshot(d: dict, now: float | None = None) -> MarketSnapshot:
    s5 = d.get("stats5m") or {}
    s1 = d.get("stats1h") or {}
    s6 = d.get("stats6h") or {}
    s24 = d.get("stats24h") or {}

    def vol(s: dict) -> float | None:
        b, sl = _f(s.get("buyVolume")), _f(s.get("sellVolume"))
        return None if b is None and sl is None else (b or 0.0) + (sl or 0.0)

    first_pool = d.get("firstPool") or {}
    return MarketSnapshot(
        mint=d.get("id", ""),
        ts=now or time.time(),
        price_usd=_f(d.get("usdPrice")),
        liquidity_usd=_f(d.get("liquidity")),
        market_cap_usd=_f(d.get("mcap")),
        fdv_usd=_f(d.get("fdv")),
        volume_5m=vol(s5),
        volume_1h=vol(s1),
        volume_6h=vol(s6),
        volume_24h=vol(s24),
        buys_5m=s5.get("numBuys"),
        sells_5m=s5.get("numSells"),
        buys_1h=s1.get("numBuys"),
        sells_1h=s1.get("numSells"),
        price_change_5m=_f(s5.get("priceChange")),
        price_change_1h=_f(s1.get("priceChange")),
        price_change_6h=_f(s6.get("priceChange")),
        price_change_24h=_f(s24.get("priceChange")),
        pair_address=first_pool.get("id"),
        pair_created_at=_parse_iso(first_pool.get("createdAt")),
        holder_count=d.get("holderCount"),
        organic_score=_f(d.get("organicScore")),
        organic_buyers_1h=s1.get("numOrganicBuyers"),
        net_buyers_1h=s1.get("numNetBuyers"),
        traders_1h=s1.get("numTraders"),
        traders_24h=s24.get("numTraders"),
        socials=_socials(d),
        sources=["jupiter"],
    )


@dataclass
class SwapOrder:
    request_id: str
    transaction: str | None  # base64; None/"" means quote-only or unbuildable
    in_amount: int
    out_amount: int
    router: str
    mode: str
    fee_bps: int
    price_impact_pct: float | None
    slippage_bps: int | None
    error_code: int | None
    error_message: str | None
    raw: dict


def parse_order(d: dict) -> SwapOrder:
    # `priceImpact` is in percentage points (-0.1 = -0.1%); the deprecated
    # `priceImpactPct` is a decimal ratio. Normalise to a positive percent.
    impact = _f(d.get("priceImpact"))
    if impact is None and _f(d.get("priceImpactPct")) is not None:
        impact = _f(d.get("priceImpactPct")) * 100.0
    return SwapOrder(
        request_id=d.get("requestId", ""),
        transaction=d.get("transaction"),
        in_amount=int(d.get("inAmount") or 0),
        out_amount=int(d.get("outAmount") or 0),
        router=d.get("router", ""),
        mode=d.get("mode", ""),
        fee_bps=int(d.get("feeBps") or 0),
        price_impact_pct=abs(impact) if impact is not None else None,
        slippage_bps=d.get("slippageBps"),
        error_code=d.get("errorCode"),
        error_message=d.get("errorMessage"),
        raw=d,
    )


class Jupiter(HttpApi):
    name = "jupiter"

    def __init__(self, base_url: str, rate_per_s: float, api_key: str | None = None, **kw: Any) -> None:
        headers = {"x-api-key": api_key} if api_key else {}
        if not api_key:
            rate_per_s = min(rate_per_s, KEYLESS_RATE_PER_S)
        super().__init__(base_url, rate_per_s, headers=headers, **kw)
        self._has_key = bool(api_key)

    async def request(self, method: str, path: str, **kw: Any) -> Any:
        try:
            return await super().request(method, path, **kw)
        except ApiError as exc:
            # A wrong key gets 401 on every call, while no key at all works (just slower).
            if exc.status != 401 or not self._has_key:
                raise
            if self.headers.pop("x-api-key", None) is None:
                return await super().request(method, path, **kw)  # another call already dropped it
            self.limiter.rate = min(self.limiter.rate, KEYLESS_RATE_PER_S)
            log.error("Jupiter rejected JUPITER_API_KEY (HTTP 401): the key in .env is wrong or not active. "
                      "Continuing without a key (slower). Fix: copy the key again from "
                      "developers.jup.ag/portal, or leave the line empty: JUPITER_API_KEY=")
            return await super().request(method, path, **kw)

    # ---- Tokens V2 -------------------------------------------------------
    async def search_tokens(self, mints: list[str]) -> list[dict]:
        out: list[dict] = []
        for i in range(0, len(mints), 100):
            chunk = mints[i : i + 100]
            out.extend(await self.get("/tokens/v2/search", params={"query": ",".join(chunk)}) or [])
        return out

    async def token_infos(self, mints: list[str]) -> dict[str, JupTokenInfo]:
        return {t.mint: t for t in (parse_token(d) for d in await self.search_tokens(mints))}

    async def category(self, category: str = "toptrending", interval: str = "1h", limit: int = 50) -> list[dict]:
        return await self.get(f"/tokens/v2/{category}/{interval}", params={"limit": limit}) or []

    async def recent(self) -> list[dict]:
        return await self.get("/tokens/v2/recent") or []

    async def snapshots(self, mints: list[str]) -> dict[str, MarketSnapshot]:
        if not mints:
            return {}
        now = time.time()
        return {d["id"]: token_to_snapshot(d, now) for d in await self.search_tokens(mints) if d.get("id")}

    # ---- Price V3 --------------------------------------------------------
    async def prices(self, mints: list[str]) -> dict[str, float]:
        out: dict[str, float] = {}
        for i in range(0, len(mints), 50):
            data = await self.get("/price/v3", params={"ids": ",".join(mints[i : i + 50])}) or {}
            for mint, v in data.items():
                if isinstance(v, dict) and v.get("usdPrice") is not None:
                    out[mint] = float(v["usdPrice"])
        return out

    async def sol_price(self) -> float | None:
        return (await self.prices([SOL_MINT])).get(SOL_MINT)

    async def sol_change_24h(self) -> float | None:
        data = await self.get("/price/v3", params={"ids": SOL_MINT}) or {}
        return _f((data.get(SOL_MINT) or {}).get("priceChange24h"))

    # ---- Swap V2 (Meta-Aggregator) ---------------------------------------
    async def order(
        self,
        input_mint: str,
        output_mint: str,
        amount: int,
        taker: str | None = None,
        slippage_bps: int | None = None,
    ) -> SwapOrder:
        params: dict[str, Any] = {"inputMint": input_mint, "outputMint": output_mint, "amount": str(amount)}
        if taker:
            params["taker"] = taker
        if slippage_bps is not None:
            params["slippageBps"] = slippage_bps
        return parse_order(await self.get("/swap/v2/order", params=params))

    async def build(
        self,
        input_mint: str,
        output_mint: str,
        amount: int,
        taker: str,
        slippage_bps: int,
        blockhash_slots: int | None = None,
    ) -> dict:
        """The fee-free router (Metis): the route's instructions, for the bot to assemble, sign and send
        itself (memebot.execution.route_build). No Jupiter swap fee, unlike /order. `blockhash_slots`: ask for a
        blockhash that expires this many slots out (blockhashSlotsToExpiry), so a dropped transaction is known
        dead sooner (web round, Oct 11); None: Jupiter's default (~150 slots, ~30 s at 200 ms slots)."""
        params = {"inputMint": input_mint, "outputMint": output_mint, "amount": str(amount), "taker": taker,
                  "slippageBps": slippage_bps}
        if blockhash_slots:
            params["blockhashSlotsToExpiry"] = int(blockhash_slots)
        return await self.get("/swap/v2/build", params=params) or {}

    async def execute(self, signed_tx_b64: str, request_id: str) -> dict:
        return await self.post(
            "/swap/v2/execute", json={"signedTransaction": signed_tx_b64, "requestId": request_id}
        )
