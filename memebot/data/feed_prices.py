"""Curve prices from the on-chain feed's last write, where that is the chain's state (Nov 8, round 6;
research/RPC_CUT_NOV08.md).

With the scanner finding coins on-chain (data/curve_feed.py), the RPC node already pushes every write to every bonding
curve between ~25% and ~99% of the graduation market cap, and the completion. A bonding curve changes only when
someone trades on it, so a curve the feed last saw N seconds ago, on a connection that has been up since, reads
exactly that on-chain: the 2 s getMultipleAccounts that priced held coins, the 10 s read of watched coins the feed
showed quiet, and the insider watch's curve read were asking the node for what it had just sent. This wraps
PoolPriceWatcher: `curve_prices` answers from the feed when its state is trusted and reads the chain for the rest, in
one request, pushing what it read back into the feed.

Trusted means: the feed is live and this curve's last write arrived on the connection that is still up (a connection
that dropped may have missed a trade; the first read after it refreshes the state, which is then trusted again); a
completed curve is final and trusted at any time; and the state is younger than the caller's `chain_every_s`, the
backstop read for a quiet coin (a coin held on the curve: every CURVE_LOW_EVERY_S, so a graduation the websocket
somehow didn't deliver is seen within 10 s with PumpPortal's event down too; a watched coin: once a minute, its
label's cadence since Oct 26). The engine asks for the feed's word only where it did the reading itself
(Engine._curve_read); `curve_prices` stays the chain's, so the paper fill's quote, the buy's read and the graduation
check are unchanged. No trading decision moves (tests/test_rpc_cut_nov08.py).
"""

from __future__ import annotations

import logging
from collections import Counter
from typing import Any

from ..constants import PUMP_CURVE_K, PUMP_PROGRAM
from .pool_price import CurvePrice, bonding_curve_address, decode_curve

log = logging.getLogger(__name__)


class FeedCurvePrices:
    """PoolPriceWatcher with `curve_prices` served from the curve feed where it can be. Everything else (pool prices,
    the vault lookups, the mint checks) is the wrapped watcher's."""

    def __init__(self, chain, feed) -> None:
        self.chain, self.feed = chain, feed
        self.served: Counter = Counter()   # "feed" / "chain": how many mints each answered (memebot doctor, tests)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.chain, name)

    def trusted(self, mint: str, now: float, chain_every_s: float | None):
        """The feed's state for `mint` when it is the chain's, else None."""
        feed = self.feed
        st = feed.curves.get(feed.by_mint.get(mint, ""))
        if st is None:
            return None
        if st.complete:
            return st
        if chain_every_s is not None and now - st.updated_at >= chain_every_s:
            return None
        if feed.connected_at is None or st.updated_at < feed.connected_at or st.curve in feed._stale \
                or not feed.live(now):
            return None
        return st

    async def curve_prices(self, mints: list[str]) -> dict[str, CurvePrice]:
        """As the wrapped watcher's: the chain (the paper fill's quote, the graduation check, the buy's read)."""
        self.served["chain"] += len(mints)
        return await self.chain.curve_prices(mints)

    async def curve_prices_fed(self, mints: list[str], chain_every_s: float | None) -> dict[str, CurvePrice]:
        """The feed's state for each mint it is trusted for, the chain for the rest (one request). `chain_every_s`:
        a state older than this is read on-chain anyway (None: never for that reason; 0 or less: always the chain)."""
        if not mints:
            return {}
        if chain_every_s is not None and chain_every_s <= 0:
            return await self.curve_prices(mints)
        now = self.feed.clock()
        out: dict[str, CurvePrice] = {}
        need = []
        for m in mints:
            st = self.trusted(m, now, chain_every_s)
            if st is None:
                need.append(m)
            else:
                out[m] = _price(st)
        self.served["feed"] += len(out)
        if need:
            self.served["chain"] += len(need)
            out.update(await self._read(need, now))
        return out

    async def _read(self, mints: list[str], now: float) -> dict[str, CurvePrice]:
        """The chain, one request, as PoolPriceWatcher.curve_prices reads it; each curve the feed follows gets the
        answer as a write, so the next call needn't ask again."""
        curves = [bonding_curve_address(m) for m in mints]
        res = await self.chain.rpc.call("getMultipleAccounts",
                                        [curves, {"encoding": "base64", "commitment": "confirmed"}])
        slot = int(((res or {}).get("context") or {}).get("slot") or 0)
        out: dict[str, CurvePrice] = {}
        for mint, curve, acc in zip(mints, curves, (res or {}).get("value") or []):
            data = (acc or {}).get("data")
            if not (acc and acc.get("owner") == PUMP_PROGRAM and isinstance(data, list) and data):
                continue
            cp = decode_curve(data[0])
            if cp is None:
                continue
            out[mint] = cp
            if self.feed.by_mint.get(mint) == curve:   # known to the feed: the read is a write it can trust
                try:
                    self.feed.on_write(curve, data[0], slot, now)
                except Exception as exc:   # the feed's bookkeeping must never cost a price
                    log.debug("feed write from a read for %s: %s", mint, exc)
        return out


def _price(st) -> CurvePrice:
    """A CurvePrice from a feed state: on the standard curve price = v_sol / v_tok and v_sol * v_tok = k. A completed
    curve has no price (decode_curve reads 0 once the migration zeroes the reserves); the creator fee isn't kept by
    the feed (0: the buy's own read, always on-chain, checks it)."""
    v_sol = st.v_sol
    price = v_sol * v_sol / PUMP_CURVE_K if v_sol > 0 and not st.complete else 0.0
    return CurvePrice(price, v_sol, st.complete, 0, st.mayhem)
