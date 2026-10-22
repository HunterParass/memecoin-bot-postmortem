"""pump.fun's own APIs.

- PumpFunApi (frontend-api-v3): a creator's launch history, and the bonding-curve coins traded in the
  last few seconds (the BOOST strategy's scanner). The reputation database only knows launches the bot
  saw while it was running; pump.fun can list every coin a wallet created, so a fresh bot can still
  recognise serial launchers (research/DEEP_RESEARCH.md, #4).
- PumpSwapApi (swap-api): when a coin graduated, and 1-minute candles covering both the curve and the
  pool. The BOOST strategy resolves its shadow trades with these.

Undocumented endpoints; frontend-api rate-limits hard from shared IPs, so callers go slow, cache, and
never block trading when a lookup fails.

Oct 16: the legacy `/coins` list now answers scripts with Cloudflare's browser check (HTTP 403, "Just a moment...";
the home PC's scanner saw no coins for 16 h), and pump.fun's coin records no longer carry the curve's reserves. The
scanner reads the boards pump.fun's own app reads (`/coins/boards/graduating`: the ~150 curve coins nearest
graduation) and falls back to the old list; a creator's launches come from `/coins-v2/user-created-coins`.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from datetime import datetime

from ..utils.http import ApiError, HttpApi

log = logging.getLogger(__name__)
CACHE_S = 6 * 3600
SOLANA_CHAIN = "solana:5eykt4UsFv8P8NJdTREpY1vzqKqZKvdp"   # CAIP-2: the boards also list other chains' coins
BOARD_ROWS = 150          # the most a board returns (its "AIA window"); coins at 60%+ sat as deep as row 56 on Oct 16
CREATED_PAGE, CREATED_MAX = 50, 200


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
        try:
            coins: list[dict] = []
            while len(coins) < CREATED_MAX:   # 50 a page
                d = await self.get(f"/coins-v2/user-created-coins/{creator}",
                                   params={"limit": CREATED_PAGE, "offset": len(coins)})
                page = (d or {}).get("coins") or [] if isinstance(d, dict) else []
                coins += page
                if len(page) < CREATED_PAGE or len(coins) >= int((d or {}).get("count") or 0):
                    break
        except ApiError as exc:
            log.debug("user-created-coins failed (%s): the old list", exc)
            d = await self.get("/coins", params={"creator": creator, "limit": 200, "offset": 0, "includeNsfw": "true"})
            coins = d if isinstance(d, list) else (d or {}).get("coins") or []
        self._cache[creator] = (time.time(), coins)
        return coins

    async def creator_history(self, creator: str, exclude_mint: str | None = None) -> CreatorHistory:
        coins = [c for c in await self.created_coins(creator) if c.get("mint") != exclude_mint]
        return CreatorHistory(len(coins), sum(1 for c in coins if c.get("complete")))

    async def coin(self, mint: str) -> dict | None:
        """One coin's pump.fun record (market cap, boost_mode, ...), or None if pump.fun doesn't know it."""
        return await self.get(f"/coins-v2/{mint}", allow_404=True)  # /coins/{mint} answers 404 on this API

    async def recently_traded(self, limit: int = 100, graduated: bool = False) -> list[dict]:
        """Bonding-curve coins (or with `graduated`, coins on PumpSwap) with the most recent trades. The legacy list:
        behind a browser check for scripts since Oct 16 (scan_coins tries the boards first)."""
        d = await self.get("/coins", params={"offset": 0, "limit": limit, "sort": "last_trade_timestamp",
                                             "order": "DESC", "includeNsfw": "true",
                                             "complete": "true" if graduated else "false"})
        return d if isinstance(d, list) else (d or {}).get("coins") or []

    async def board(self, name: str, limit: int = BOARD_ROWS) -> list[dict]:
        """A pump.fun coin board, Solana coins only: "graduating" (the curve coins nearest graduation),
        "graduated", "new", "movers". Its rows carry no curve reserves."""
        d = await self.get(f"/coins/boards/{name}", params={"limit": limit, "chains": SOLANA_CHAIN})
        if not isinstance(d, dict) or not isinstance(d.get("coins"), list):
            raise ApiError(f"{self.name} board {name}: unexpected answer")
        return d["coins"]

    async def scan_coins(self, graduated: bool = False) -> tuple[list[dict], str]:
        """(coins, source) for the BOOST scanner: the "graduating" board ("graduated" with `graduated`), else the
        legacy recently-traded list. Raises only when both fail."""
        try:
            return await self.board("graduated" if graduated else "graduating"), "board"
        except ApiError as exc:
            log.debug("pump.fun board failed (%s): the old list", exc)
        return await self.recently_traded(100, graduated), "list"


class PumpSwapApi(HttpApi):
    name = "pumpswap-api"
    rate_limit_wait_s = 3.0
    max_retry_wait_s = 15.0

    def __init__(self, base_url: str = "https://swap-api.pump.fun", rate_per_s: float = 4.0, **kw) -> None:
        super().__init__(base_url, rate_per_s, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"},
                         max_retries=2, **kw)

    async def pool(self, mint: str) -> dict | None:
        """The coin's PumpSwap pool ({"address", "timestamp", ...}), or None if it hasn't graduated."""
        return await self.get("/v1/pools/pump-pool", params={"base": mint}, allow_404=True)

    async def graduated_at(self, mint: str) -> float | None:
        """Unix time the coin's PumpSwap pool was created (its graduation), or None if it hasn't graduated."""
        ts = (await self.pool(mint) or {}).get("timestamp")
        return datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp() if ts else None

    async def trades(self, mint: str, before_s: float, pages: int = 3) -> list[list]:
        """Trades before `before_s`, oldest first: [ts, wallet, is_buy, sol, tokens, price_sol].
        Up to `pages` x 100 of the most recent ones (the API pages backwards in time)."""
        return (await self.trades_before(mint, before_s, pages))[0]

    async def trades_before(self, mint: str, before_s: float, pages: int = 3) -> tuple[list[list], bool]:
        """Like trades(), plus whether they reach back to the coin's first trade."""
        return await self.trades_between(mint, None, before_s, pages)

    async def trades_between(self, mint: str, since_s: float | None, before_s: float,
                             pages: int = 10) -> tuple[list[list], bool]:
        """Trades before `before_s` back to `since_s` (or the coin's first trade), oldest first, plus
        whether `pages` pages were enough to get there. Complete only when pump.fun answered with its trades
        list and every trade on those pages could be read (ninth review: an empty non-answer, or trades skipped
        as unreadable, still counted as complete)."""
        cursor, out, complete, skipped = f"9999999999999999999999-{int(before_s * 1000)}", [], False, 0
        for _ in range(pages):
            d = await self.get(f"/v2/coins/{mint}/trades", params={"limit": 100, "cursor": cursor})
            listed = isinstance(d, dict) and isinstance(d.get("trades"), list)
            rows = d["trades"] if listed else []
            for t in rows:
                try:
                    ts = datetime.fromisoformat(t["timestamp"].replace("Z", "+00:00")).timestamp()
                    out.append([ts, t["userAddress"], t["type"] == "buy", float(t["amountSol"]),
                                float(t["baseAmount"]), float(t.get("priceSol") or 0)])
                except (KeyError, TypeError, ValueError, AttributeError):
                    skipped += 1
                    continue
            page = (d or {}).get("pagination") or {}
            if not rows or not page.get("hasMore"):
                complete = listed and not skipped
                break
            if since_s is not None and out and out[-1][0] < since_s:
                complete = not skipped  # the API pages backwards: this page reached `since_s`
                break
            cursor = page["nextCursor"]
        return out[::-1], complete

    async def trades_detail(self, mint: str, since_s: float, before_s: float, pages: int = 10):
        """Trades between `since_s` and `before_s` with their slot, place inside the slot and signature
        (execution.sandwich.Trade), oldest first, plus whether `pages` pages reached `since_s`."""
        from ..execution.sandwich import Trade, parse_slot_index

        cursor, out, complete = f"9999999999999999999999-{int(before_s * 1000)}", [], False
        for _ in range(pages):
            d = await self.get(f"/v2/coins/{mint}/trades", params={"limit": 100, "cursor": cursor})
            rows = (d or {}).get("trades") or []
            for t in rows:
                try:
                    slot, idx = parse_slot_index(t["slotIndexId"])
                    ts = datetime.fromisoformat(t["timestamp"].replace("Z", "+00:00")).timestamp()
                    out.append(Trade(slot, idx, t["userAddress"], t["type"] == "buy", float(t["amountSol"]),
                                     float(t["baseAmount"]), t.get("tx", ""), ts))
                except (KeyError, TypeError, ValueError):
                    continue
            page = (d or {}).get("pagination") or {}
            if not rows or not page.get("hasMore") or (out and out[-1].ts < since_s):
                complete = d is not None
                break
            cursor = page["nextCursor"]
        return sorted((t for t in out if t.ts >= since_s), key=lambda t: (t.slot, t.idx)), complete

    async def candles(self, mint: str, created_ms: int, before_s: float, currency: str = "SOL",
                      limit: int = 1000) -> list[tuple[float, float, float, float, float]]:
        """1-minute (time, open, high, low, close) candles from the coin's creation up to `before_s`,
        prices in SOL (or USD) per whole token."""
        rows = await self.get(f"/v2/coins/{mint}/candles", params={
            "interval": "1m", "currency": currency, "limit": limit, "createdTs": int(created_ms),
            "beforeTs": int(before_s)})
        out = []
        for x in rows or []:
            try:
                out.append((int(x["timestamp"]) / 1000, float(x["open"]), float(x["high"]), float(x["low"]),
                            float(x["close"])))
            except (KeyError, TypeError, ValueError):
                continue
        out.sort()
        return out
