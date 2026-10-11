"""Priority fees from what the network is paying right now (Ideas #132).

getRecentPrioritizationFees returns, for recent slots, the lowest price (micro-lamports per compute unit)
that landed a transaction write-locking the given accounts. Ask about the accounts the trade itself write-locks (a
/build swap's pool accounts): pump.fun's program id is never write-locked, so asking about it returns each slot's
network-wide minimum, mostly 0 (live audit, Oct 10). A percentile of those, times a typical pump.fun
trade's compute units, is the fee that lands most of the time. Clamped to a floor and a ceiling so a
quiet network doesn't mean a fee too small to land and a spike doesn't empty the wallet.
"""

from __future__ import annotations

import time

from ..constants import PUMP_PROGRAM


class PriorityFeeEstimator:
    def __init__(self, rpc, percentile: float = 75.0, compute_units: int = 200_000,
                 min_sol: float = 0.00005, max_sol: float = 0.003, ttl_s: float = 20.0) -> None:
        self.rpc = rpc
        self.percentile, self.compute_units = percentile, compute_units
        self.min_sol, self.max_sol, self.ttl_s = min_sol, max_sol, ttl_s
        self._cache: dict[tuple[str, ...], tuple[float, float]] = {}   # accounts -> (when, fee SOL)

    async def estimate(self, accounts: list[str] | None = None) -> float | None:
        """Priority fee in SOL for one trade that write-locks `accounts` (at most 128), or None if the RPC can't
        say (use the configured fee)."""
        now = time.monotonic()
        asked = list(dict.fromkeys(accounts or [PUMP_PROGRAM]))[:128]
        key = tuple(sorted(asked))
        hit = self._cache.get(key)
        if hit and now - hit[0] < self.ttl_s:
            return hit[1]
        try:
            rows = await self.rpc.call("getRecentPrioritizationFees", [asked])
        except Exception:
            return None
        prices = sorted(float(r.get("prioritizationFee") or 0) for r in rows or [])
        if not prices:
            return None
        k = min(len(prices) - 1, int(len(prices) * self.percentile / 100))
        fee = prices[k] * self.compute_units / 1e6 / 1e9      # micro-lamports per CU -> SOL
        fee = max(self.min_sol, min(self.max_sol, fee))
        self._cache = {a: v for a, v in self._cache.items() if now - v[0] < self.ttl_s}
        self._cache[key] = (now, fee)
        return fee
