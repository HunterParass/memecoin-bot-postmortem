"""Market data provider interface plus the live implementation.

The engine only talks to a `MarketData`, so the same engine code runs on
live APIs (LiveMarketData) or on the synthetic simulator (backtest.sim).
"""

from __future__ import annotations

import logging
import time
from typing import Protocol

from ..analysis.flow import FlowFeatures
from ..analysis.safety import SafetyInspector
from ..models import Candidate, MarketSnapshot, SafetyReport
from .dexscreener import DexScreener
from .jupiter import Jupiter, JupTokenInfo, parse_token, token_to_snapshot

log = logging.getLogger(__name__)


class MarketData(Protocol):
    async def snapshots(self, mints: list[str], enrich: bool = True) -> dict[str, MarketSnapshot]: ...

    async def sol_price(self) -> float | None: ...

    async def sol_change_24h(self) -> float | None: ...

    async def safety(self, cand: Candidate, snap: MarketSnapshot | None, flow: FlowFeatures | None) -> SafetyReport: ...

    async def pretrade_check(self, cand: Candidate, snap: MarketSnapshot | None,
                             size_sol: float | None = None) -> tuple[bool, str]: ...


class LiveMarketData:
    """DexScreener (price, liquidity, txns) merged with Jupiter Tokens V2 (organic score, audit, holders)."""

    def __init__(self, dex: DexScreener, jup: Jupiter, inspector: SafetyInspector, use_jupiter_snapshots: bool = True):
        self.dex = dex
        self.jup = jup
        self.inspector = inspector
        self.use_jupiter_snapshots = use_jupiter_snapshots
        self._jup_info: dict[str, tuple[float, JupTokenInfo]] = {}
        self._sol: tuple[float, float | None] = (0.0, None)
        self._sol_chg: tuple[float, float | None] = (0.0, None)
        self.reputation = None  # set by the CLI when the reputation DB is enabled

    async def snapshots(self, mints: list[str], enrich: bool = True) -> dict[str, MarketSnapshot]:
        """DexScreener for everything; Jupiter enrichment (organic score, holders) when `enrich`
        or when DexScreener doesn't know the token. Jupiter's free tier is 1 req/s, so the
        fast position-monitoring loop passes enrich=False."""
        mints = list(dict.fromkeys(mints))
        out: dict[str, MarketSnapshot] = {}
        try:
            out = await self.dex.snapshots(mints)
        except Exception as exc:
            log.warning("dexscreener snapshots failed: %s", exc)
        jup_mints = mints if (enrich and self.use_jupiter_snapshots) else [m for m in mints if m not in out]
        if jup_mints:
            try:
                now = time.time()
                for d in await self.jup.search_tokens(jup_mints):
                    mint = d.get("id")
                    if not mint or mint not in mints:
                        continue
                    self._jup_info[mint] = (now, parse_token(d))
                    js = token_to_snapshot(d, now)
                    if mint in out:
                        out[mint].merge(js)
                    else:
                        out[mint] = js
            except Exception as exc:
                log.warning("jupiter snapshots failed: %s", exc)
        sol = await self.sol_price()
        for s in out.values():
            if s.sol_price_usd is None:
                s.sol_price_usd = sol
        return out

    async def sol_price(self) -> float | None:
        ts, px = self._sol
        if px is not None and time.time() - ts < 30:
            return px
        try:
            px = await self.jup.sol_price()
        except Exception as exc:
            log.warning("SOL price fetch failed: %s", exc)
        if px is not None:
            self._sol = (time.time(), px)
        return px or self._sol[1]

    async def sol_change_24h(self) -> float | None:
        ts, chg = self._sol_chg
        if chg is not None and time.time() - ts < 300:
            return chg
        try:
            chg = await self.jup.sol_change_24h()
            self._sol_chg = (time.time(), chg)
        except Exception as exc:
            log.debug("SOL change fetch failed: %s", exc)
        return chg

    async def safety(self, cand: Candidate, snap: MarketSnapshot | None, flow: FlowFeatures | None) -> SafetyReport:
        cached = self._jup_info.get(cand.mint)
        jup = cached[1] if cached and time.time() - cached[0] < 120 else None
        return await self.inspector.inspect(cand, snap=snap, flow=flow, jup=jup)

    async def pretrade_check(self, cand: Candidate, snap: MarketSnapshot | None,
                             size_sol: float | None = None) -> tuple[bool, str]:
        return await self.inspector.pretrade_check(cand, snap, size_sol)
