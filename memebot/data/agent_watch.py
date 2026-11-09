"""See the buyback agent's buy the moment it lands: a websocket `accountSubscribe` on each held graduate's MINT
account (research/SALE_LANDING_NOV08.md; a prototype, not wired into the engine).

pump.fun's buyback agent burns the tokens it buys, so the mint's supply falls at every one of its buys and at nothing
else that happens on the pool (a holder burning their own tokens is the one other cause, rare: fourth review, Oct 20).
Today the engine finds the same fall in its 2 s pool poll (engine.fast_exits_once, Ideas #263), on average ~1 s plus a
round trip after the buy landed. A subscription at `processed` commitment is told as the slot is processed (not
yet timed: research/sale_landing_probe.py ws does it). One subscription a held coin, ~30 notifications a coin:
nothing against the RPC's request budget (Helius bills websockets by the megabyte; a mint account is 82 bytes).

Usage: `w = AgentBuyWatch(ws_url, on_buy)`; `asyncio.create_task(w.run())`; `w.watch(mint)` when a BOOST coin
graduates, `w.unwatch(mint)` when it is sold. `on_buy(mint, slot, supply_raw, burned_raw)` is called (awaited if it
is a coroutine) on each supply fall of at least `min_burn_raw`. The engine's hookup (proposed): on_buy sets the
position's `agent_buy_at` and runs its exit at once instead of waiting for the next poll.
"""

from __future__ import annotations

import asyncio
import base64
import inspect
import json
import logging
import struct
import time
from dataclasses import dataclass, field
from typing import Any, Callable

log = logging.getLogger(__name__)

SUPPLY_AT = 36          # SPL mint layout: COption<mint_authority> (36 bytes), then supply u64
MINT_LEN = 82
SILENT_S = 90.0         # the node's own slot notices aside, a held coin's mint changes every ~11 s: 90 s silent = dead
DEFAULT_MIN_BURN_RAW = 100_000 * 10**6   # 100k tokens (0.01% of the supply): the agent burns ~1-3M a buy


def mint_supply(data_b64: str) -> int | None:
    """The supply of an SPL mint account from its base64 data; None when it isn't one."""
    try:
        raw = base64.b64decode(data_b64)
    except (TypeError, ValueError):
        return None
    if len(raw) < SUPPLY_AT + 8:
        return None
    return struct.unpack_from("<Q", raw, SUPPLY_AT)[0]


def subscribe_request(req_id: int, mint: str) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "method": "accountSubscribe",
            "params": [mint, {"encoding": "base64", "commitment": "processed"}]}


def unsubscribe_request(req_id: int, sub_id: int) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "method": "accountUnsubscribe", "params": [sub_id]}


@dataclass
class BuySeen:
    mint: str
    slot: int
    supply_raw: int
    burned_raw: int
    at: float


@dataclass
class WatchStats:
    connects: int = 0
    drops: int = 0
    notifications: int = 0
    buys: int = 0
    last_error: str | None = None
    subscribed: set = field(default_factory=set)


class AgentBuyWatch:
    def __init__(self, url: str, on_buy: Callable[..., Any], min_burn_raw: int = DEFAULT_MIN_BURN_RAW,
                 clock: Callable[[], float] = time.monotonic, connect=None) -> None:
        self.url, self.on_buy, self.min_burn_raw, self.clock = url, on_buy, min_burn_raw, clock
        self._connect = connect            # tests pass a fake websocket factory
        self._want: set[str] = set()       # mints to watch (kept across reconnects)
        self._req_mint: dict[int, str] = {}    # request id -> mint, until the node answers with the subscription id
        self._sub_mint: dict[int, str] = {}    # subscription id -> mint
        self._supply: dict[str, int] = {}
        self._next_id = 1
        self._pending: list[dict] = []     # requests to send on the open connection
        self._stop = asyncio.Event()
        self.stats = WatchStats()
        self.connected_at: float | None = None

    # ---- what to watch ------------------------------------------------------------------------------------------

    def watch(self, mint: str) -> None:
        if mint in self._want:
            return
        self._want.add(mint)
        self._pending.append(self._subscribe(mint))

    def unwatch(self, mint: str) -> None:
        self._want.discard(mint)
        self._supply.pop(mint, None)
        for sub_id, m in list(self._sub_mint.items()):
            if m == mint:
                del self._sub_mint[sub_id]
                self._pending.append(unsubscribe_request(self._take_id(), sub_id))
        self.stats.subscribed.discard(mint)

    def _take_id(self) -> int:
        self._next_id += 1
        return self._next_id - 1

    def _subscribe(self, mint: str) -> dict:
        req_id = self._take_id()
        self._req_mint[req_id] = mint
        return subscribe_request(req_id, mint)

    # ---- messages (pure: no network) -----------------------------------------------------------------------------

    def on_message(self, raw: str | bytes, now: float | None = None) -> BuySeen | None:
        """One websocket message. Returns the agent buy it shows, if any (and calls on_buy for it)."""
        now = self.clock() if now is None else now
        try:
            m = json.loads(raw)
        except (TypeError, ValueError):
            return None
        if not isinstance(m, dict):
            return None
        if "id" in m and m.get("id") in self._req_mint:
            mint = self._req_mint.pop(m["id"])
            if isinstance(m.get("result"), int) and mint in self._want:
                self._sub_mint[m["result"]] = mint
                self.stats.subscribed.add(mint)
            return None
        if m.get("method") != "accountNotification":
            return None
        params = m.get("params") or {}
        mint = self._sub_mint.get(params.get("subscription"))
        res = params.get("result") or {}
        value = res.get("value") or {}
        data = value.get("data")
        if mint is None or not isinstance(data, list) or not data:
            return None
        supply = mint_supply(data[0])
        if supply is None:
            return None
        self.stats.notifications += 1
        last = self._supply.get(mint)
        self._supply[mint] = supply
        if last is None or supply >= last or last - supply < self.min_burn_raw:
            return None
        seen = BuySeen(mint, int((res.get("context") or {}).get("slot") or 0), supply, last - supply, now)
        self.stats.buys += 1
        self._fire(seen)
        return seen

    def _fire(self, seen: BuySeen) -> None:
        try:
            r = self.on_buy(seen.mint, seen.slot, seen.supply_raw, seen.burned_raw)
            if inspect.isawaitable(r):
                asyncio.ensure_future(r)
        except Exception as exc:  # noqa: BLE001  (a callback's bug must not kill the feed)
            log.warning("agent watch callback failed: %s", type(exc).__name__)

    # ---- the connection -------------------------------------------------------------------------------------------

    def stop(self) -> None:
        self._stop.set()

    def _resubscribe_all(self) -> None:
        """A new connection knows nothing: ask for every watched mint again (old ids and supplies are void)."""
        self._req_mint.clear()
        self._sub_mint.clear()
        self.stats.subscribed.clear()
        self._pending = [self._subscribe(m) for m in sorted(self._want)]

    async def run(self) -> None:
        """Keep the connection open, reconnecting with a backoff; a connection silent for SILENT_S is dropped."""
        connect = self._connect
        if connect is None:
            import websockets

            connect = websockets.connect
        backoff = 1.0
        while not self._stop.is_set():
            self._resubscribe_all()
            try:
                async with connect(self.url, ping_interval=20, ping_timeout=20, max_size=2**20) as ws:
                    self.connected_at = self.clock()
                    self.stats.connects += 1
                    while not self._stop.is_set():
                        while self._pending:
                            await ws.send(json.dumps(self._pending.pop(0)))
                        try:
                            raw = await asyncio.wait_for(ws.recv(), 0.5 if self._pending else SILENT_S)
                        except asyncio.TimeoutError:
                            if self._pending:
                                continue
                            raise
                        self.on_message(raw)
                        backoff = 1.0
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001  (any drop: reconnect)
                self.stats.drops += 1
                self.stats.last_error = f"{type(exc).__name__}"[:80]
                log.log(logging.INFO if backoff <= 1.0 else logging.WARNING,
                        "agent watch: %s (reconnecting in %.0fs)", self.stats.last_error, backoff)
            finally:
                self.connected_at = None
            if not self._stop.is_set():
                await asyncio.sleep(backoff)
                backoff = min(60.0, backoff * 2)
