"""Real-time price for tokens we hold, read straight from the pool on-chain.

DexScreener prices come from an indexer and run a few seconds behind the chain. For an
exit that's a long time. A PumpSwap pool keeps its two reserves in token accounts owned
by the pool (the pool's associated token accounts), so one `getMultipleAccounts` call
returns the current reserves of every held pool at once: price = SOL reserve / token
reserve, liquidity = 2 x SOL reserve. It also shows a liquidity pull the moment it lands.

Pools whose vaults aren't the pool's associated token accounts (Raydium, Meteora, ...)
fail verification once and stay on the normal price feed.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING

from ..constants import SOL_MINT, TOKEN_2022_PROGRAM, TOKEN_PROGRAM
from .solana_rpc import derive_ata

if TYPE_CHECKING:  # pragma: no cover
    from .solana_rpc import SolanaRpc

log = logging.getLogger(__name__)


@dataclass
class PoolVaults:
    pool: str
    base_vault: str
    quote_vault: str


@dataclass
class PoolPrice:
    price_sol: float
    quote_sol: float     # SOL side of the pool
    base_tokens: float


def _token_amount(acc: dict | None) -> tuple[float | None, str | None, str | None]:
    """(ui amount, mint, owner) of a jsonParsed token account."""
    if not acc:
        return None, None, None
    info = (((acc.get("data") or {}).get("parsed") or {}).get("info")) if isinstance(acc.get("data"), dict) else None
    if not info:
        return None, None, None
    amt = info.get("tokenAmount") or {}
    ui = amt.get("uiAmount")
    if ui is None:
        try:
            ui = float(amt.get("uiAmountString") or 0)
        except ValueError:
            ui = None
    return ui, info.get("mint"), info.get("owner")


class PoolPriceWatcher:
    def __init__(self, rpc: "SolanaRpc") -> None:
        self.rpc = rpc
        self.vaults: dict[str, PoolVaults | None] = {}  # mint -> vaults, or None when unsupported

    async def _discover(self, items: list[tuple[str, str]]) -> None:
        """Find (and verify) the vaults of pools we haven't seen yet."""
        cands: list[tuple[str, str, list[str]]] = []
        addrs: list[str] = []
        for mint, pool in items:
            options = [derive_ata(pool, mint, TOKEN_PROGRAM), derive_ata(pool, mint, TOKEN_2022_PROGRAM),
                       derive_ata(pool, SOL_MINT, TOKEN_PROGRAM)]
            cands.append((mint, pool, options))
            addrs += options
        accounts = await self.rpc.get_multiple_accounts_parsed(addrs)
        by_addr = dict(zip(addrs, accounts))
        for mint, pool, (base_a, base_b, quote) in cands:
            base = None
            for a in (base_a, base_b):
                _, m, owner = _token_amount(by_addr.get(a))
                if m == mint and owner == pool:
                    base = a
            _, qm, qowner = _token_amount(by_addr.get(quote))
            ok = base is not None and qm == SOL_MINT and qowner == pool
            self.vaults[mint] = PoolVaults(pool, base, quote) if ok else None
            if not ok:
                log.debug("no on-chain price for %s (pool %s is not a PumpSwap-style pool)", mint, pool)

    async def prices(self, items: list[tuple[str, str]]) -> dict[str, PoolPrice]:
        """Current pool price for each (mint, pool). One RPC call for all of them."""
        new = [(m, p) for m, p in items if m not in self.vaults or (self.vaults[m] and self.vaults[m].pool != p)]
        if new:
            await self._discover(new)
        live = [(m, self.vaults[m]) for m, _ in items if self.vaults.get(m)]
        if not live:
            return {}
        addrs = [a for _, v in live for a in (v.base_vault, v.quote_vault)]
        accounts = await self.rpc.get_multiple_accounts_parsed(addrs)
        by_addr = dict(zip(addrs, accounts))
        out: dict[str, PoolPrice] = {}
        for mint, v in live:
            base, _, _ = _token_amount(by_addr.get(v.base_vault))
            quote, _, _ = _token_amount(by_addr.get(v.quote_vault))
            if base and base > 0 and quote is not None:
                out[mint] = PoolPrice(quote / base, quote, base)
        return out

    def forget(self, mint: str) -> None:
        self.vaults.pop(mint, None)
