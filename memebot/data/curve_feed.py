"""pump.fun coins near graduation found on-chain, for when pump.fun's web APIs refuse the bot
(research/ONCHAIN_DISCOVERY_OCT26.md).

The BOOST scanner reads pump.fun's "graduating" board, behind Cloudflare, which refuses scripts from cloud servers
(Oct 26). The RPC node can push the same coins: a programSubscribe on the pump.fun program, filtered to bonding-curve
accounts whose virtual token reserves have 1 in their 7th byte (2^48..2^49 raw units), sends every write to a curve
between ~25% and ~99% of the graduation market cap; a second one, byte 0, sends the last ~1% and the completion. On
the public RPC on Oct 26: 2-9 writes a second, 3-5 KB/s, against ~380 KB/s for the program's logs.

A curve account doesn't hold its mint. PumpPortal's launch events give it (the curve is derived from the mint here,
never taken from the event); a coin launched before the bot started is looked up once with getTokenAccountsByOwner on
its curve (each mint returned is checked by deriving its curve: anyone can open a token account for a curve), and its
age with getSignaturesForAddress.

`coins()` returns rows shaped like the board's (the fields the scanner reads; pump.fun's own fields left out), marked
scan_source "chain". `ScanSources` is the switch between the board and these rows (strategies.boost.scan_source).
"""

from __future__ import annotations

import asyncio
import base64
import json
import logging
import struct
import time
from dataclasses import dataclass
from typing import Any, Callable

import base58

from ..constants import (
    PUMP_CURVE_K,
    PUMP_GRADUATION_MCAP_SOL,
    PUMP_PROGRAM,
    PUMP_TOTAL_SUPPLY_TOKENS,
    TOKEN_2022_PROGRAM,
    TOKEN_PROGRAM,
)
from ..utils.scrub import URL_SECRET, UUID
from ..utils.usage import METER
from .pool_price import bonding_curve_address, decode_curve

log = logging.getLogger(__name__)

CURVE_DISCRIMINATOR = bytes.fromhex("17b7f83760d8ac60")   # Anchor's sha256("account:BondingCurve")[:8]
ZONE_BYTE_OFFSET = 14   # byte 6 of the virtual token reserves (u64 at byte 8)
# (name, byte 6 of the virtual token reserves): 1 is ~25%..~99% of the graduation market cap, 0 the rest of the way,
# the completion and the migration's zeroed reserves
ZONES = (("zone", 1), ("top", 0))
FRESH_S = 60.0          # a curve with no write for this long is left out of coins(): the engine reads it on-chain
DONE_KEEP_S = 600.0     # a completed curve stays in coins() this long (a watched coin's wait ends "graduated")
CURVE_KEEP_S = 6 * 3600.0
LAUNCH_KEEP_S = 24 * 3600.0
SILENT_S = 60.0         # no write for this long on an open connection: it is dead, reconnect
GRACE_S = 10.0          # a connection that just dropped still counts as up this long (it reconnects in ~1 s)
RETRY_S, MAX_TRIES = 30.0, 4
AGE_PAGES = 3           # getSignaturesForAddress pages (1,000 each) read for a coin's age
RESOLVE_EVERY_S = 1.0
SUB_PACE_S = 0.3        # one narrow subscription request this often: the public RPC allows 40 of a method per 10 s
SLICE_ID = 100          # the narrow slices' request ids start here (the broad zones are 1 and 2)
LOOKUP_MARGIN = 0.15    # a curve's mint is looked up this far below the entry level, so it is known when it gets there
BOARD_RETRY_S = 60.0    # in fallback, the board is asked again this often


def _safe(exc: BaseException) -> str:
    """An error as text without the RPC URL's key (a websocket error can quote the URL)."""
    return UUID.sub("<hidden>", URL_SECRET.sub(r"\1<hidden>", f"{type(exc).__name__}: {exc}"))[:200]


def ws_url(rpc_url: str, ws_rpc_url: str | None = None) -> str:
    """The RPC node's websocket: api.ws_rpc_url, else the HTTP URL with a ws scheme (Helius and the public RPC)."""
    if ws_rpc_url:
        return ws_rpc_url
    if rpc_url.startswith("https://"):
        return "wss://" + rpc_url[len("https://"):]
    if rpc_url.startswith("http://"):
        return "ws://" + rpc_url[len("http://"):]
    return rpc_url


def subscribe_request(req_id: int, zone_byte: int, byte5: int | None = None) -> dict:
    """programSubscribe on the curves whose virtual token reserves have `zone_byte` in byte 6 (and `byte5` in byte 5,
    if given: a narrower slice of the zone)."""
    match = bytes([zone_byte]) if byte5 is None else bytes([byte5, zone_byte])
    offset = ZONE_BYTE_OFFSET if byte5 is None else ZONE_BYTE_OFFSET - 1
    filters = [{"memcmp": {"offset": 0, "bytes": base58.b58encode(CURVE_DISCRIMINATOR).decode()}},
               {"memcmp": {"offset": offset, "bytes": base58.b58encode(match).decode()}}]
    return {"jsonrpc": "2.0", "id": req_id, "method": "programSubscribe",
            "params": [PUMP_PROGRAM, {"encoding": "base64", "commitment": "confirmed", "filters": filters}]}


def reserve_bytes(frac: float) -> bytes:
    """The virtual token reserves (raw, little-endian u64) of the standard curve at `frac` of the graduation market
    cap. Higher is lower: the reserves fall as the coin climbs."""
    price = frac * PUMP_GRADUATION_MCAP_SOL / PUMP_TOTAL_SUPPLY_TOKENS
    v_sol = (PUMP_CURVE_K * price) ** 0.5
    return struct.pack("<Q", int(PUMP_CURVE_K / v_sol * 1e6))


def slice_requests(from_frac: float) -> list[dict]:
    """One subscription per value of byte 5 of the reserves from `from_frac` up within the 25-99% zone (memcmp
    matches exact bytes, so a level is many subscriptions: 124 for 45%, the boundary within ~0.3 points of it). With
    the top zone they cover every write from the level up exactly once; the node then doesn't send the writes under
    it, 53% of the stream's bytes on Nov 8 (research/RPC_CUT_NOV08.md), which Helius bills."""
    raw = reserve_bytes(from_frac)
    if raw[6] != 1:
        return []
    return [subscribe_request(SLICE_ID + i, 1, b5) for i, b5 in enumerate(range(raw[5] + 1))]


def narrow_requests(from_frac: float) -> list[dict]:
    """The top zone and the slices from `from_frac` up: the narrow set on its own (research/rpc_cut_ws_probe.py)."""
    return [subscribe_request(2, 0)] + slice_requests(from_frac)


def unsubscribe_request(req_id: int, subscription: int) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "method": "programUnsubscribe", "params": [subscription]}


@dataclass
class Launch:
    mint: str
    created_at: float | None = None
    symbol: str | None = None
    name: str | None = None
    uri: str | None = None
    creator: str | None = None
    src: str = "launch"          # "launch" (PumpPortal's event) or "rpc" (looked up)
    created_src: str | None = None


@dataclass
class CurveState:
    curve: str
    first_at: float
    first_frac: float
    frac: float = 0.0
    v_sol: float = 0.0
    complete: bool = False
    mayhem: bool = False
    creator: str | None = None
    slot: int = 0
    updated_at: float = 0.0
    writes: int = 0
    peak_frac: float = 0.0
    entry_at: float | None = None     # the first write at or above the feed's entry level
    entry_frac: float | None = None
    completed_at: float | None = None
    fee_bps: int = 0                  # the creator-set fee (Nov 15: the paper tests' own check)


@dataclass
class FeedStats:
    writes: int = 0
    bytes: int = 0
    connects: int = 0
    drops: int = 0
    lookups: int = 0           # RPC calls made to resolve curves
    resolved: int = 0
    unresolved: int = 0        # curves given up on
    last_error: str = ""
    narrow: bool = False       # the narrow slices are up and the broad 25-99% zone was let go (fewer bytes)


class CurveFeed:
    """Bonding curves near graduation, pushed by the RPC node. `run()` keeps the subscriptions (reconnecting) and
    resolves unknown curves' mints; `coins()` is the scanner's view."""

    def __init__(self, url: str, rpc=None, entry_frac: float = 0.60, lookup_frac: float = 0.45,
                 max_age_s: float = 12 * 3600.0, clock: Callable[[], float] = time.time,
                 connect: Callable[..., Any] | None = None, from_frac: float | None = None) -> None:
        self.url = url
        self.rpc = rpc                    # a SolanaRpc for the lookups (None: launch events only)
        self.entry_frac = entry_frac
        self.lookup_frac = lookup_frac    # a curve's mint is looked up from here, so it is known by the entry level
        self.from_frac = from_frac        # narrow subscriptions from this level up (None: the two broad zones)
        self.narrow_refused = False       # the node refused them: the broad zones from the next connection on
        self.max_age_s = max_age_s
        self.clock = clock
        self._connect = connect
        self.curves: dict[str, CurveState] = {}
        self.launches: dict[str, Launch] = {}       # curve -> its coin
        self.by_mint: dict[str, str] = {}           # mint -> curve
        self._todo: dict[str, tuple[float, int]] = {}   # curve -> (next lookup, tries)
        self._failed: set[str] = set()
        self._stale: set[str] = set()   # curves whose writes a dropped connection may have missed: read again
        # called with each applied write's CurveState (Nov 15: the paper tests follow their held coins write by
        # write, strategy/late_curve.py); a listener's error never reaches the feed
        self.listeners: list[Callable[[CurveState], Any]] = []
        self.stats = FeedStats()
        self.connected_at: float | None = None
        self.dropped_at: float | None = None
        self.last_write_at: float | None = None
        self._stop = asyncio.Event()

    # --- inputs -------------------------------------------------------------------------------------------------

    def note_event(self, ev) -> None:
        """A PumpPortal event (the stream's tap): a launch maps its curve to its mint, free."""
        mint = getattr(ev, "mint", None)
        if not mint or not hasattr(ev, "initial_buy_tokens"):   # launches only (PumpCreate)
            return
        try:
            curve = bonding_curve_address(mint)
        except ValueError:
            return
        claimed = getattr(ev, "curve", None)
        if claimed and claimed != curve:
            log.debug("PumpPortal's curve for %s isn't the derived one: the derived one is used", mint)
        self._add_launch(curve, Launch(mint, ev.ts, ev.symbol or None, ev.name or None, ev.uri, ev.creator or None,
                                       "launch", "launch"))

    def _add_launch(self, curve: str, launch: Launch) -> None:
        self.launches[curve] = launch
        self.by_mint[launch.mint] = curve
        self._todo.pop(curve, None)

    def on_write(self, curve: str, data_b64: str, slot: int = 0, now: float | None = None) -> CurveState | None:
        """One write to a bonding-curve account (a notification of either subscription)."""
        now = self.clock() if now is None else now
        cp = decode_curve(data_b64)
        if cp is None:   # not the standard SOL curve: the scanner can't use it
            self.curves.pop(curve, None)
            return None
        st = self.curves.get(curve)
        if st is not None and slot and slot < st.slot:
            return st   # an older write arriving late
        try:
            raw = base64.b64decode(data_b64)
            creator = base58.b58encode(raw[49:81]).decode() if len(raw) >= 81 and any(raw[49:81]) else None
        except ValueError:
            creator = None
        frac = 1.0 if cp.complete else cp.price_sol * PUMP_TOTAL_SUPPLY_TOKENS / PUMP_GRADUATION_MCAP_SOL
        if st is None:
            st = self.curves[curve] = CurveState(curve, now, frac)
        st.frac, st.v_sol, st.mayhem = frac, cp.v_sol, cp.mayhem
        st.fee_bps = cp.creator_fee_bps
        st.creator = creator or st.creator
        st.slot, st.updated_at = slot or st.slot, now
        st.writes += 1
        self._stale.discard(curve)
        if cp.complete:
            st.complete, st.completed_at = True, st.completed_at or now
        else:
            st.peak_frac = max(st.peak_frac, frac)
            if st.entry_at is None and frac >= self.entry_frac:
                st.entry_at, st.entry_frac = now, frac
            if curve not in self.launches and curve not in self._failed and curve not in self._todo \
                    and frac >= self.lookup_frac:
                self._todo[curve] = (now, 0)
        self.stats.writes += 1
        self.last_write_at = now
        for fn in self.listeners:
            try:
                fn(st)
            except Exception as exc:
                log.debug("curve feed listener: %s", exc)
        return st

    def on_message(self, raw: str | bytes, now: float | None = None) -> tuple | None:
        """A notification is applied; a subscription's answer is returned as (request id, subscription id)."""
        self.stats.bytes += len(raw)
        msg = json.loads(raw)
        if not isinstance(msg, dict):
            return None
        if "id" in msg and msg.get("method") is None:   # a subscription's answer
            if "error" in msg:
                raise RuntimeError(f"subscription refused: {str(msg['error'])[:200]}")
            return msg["id"], msg.get("result")
        if msg.get("method") != "programNotification":
            return
        res = (msg.get("params") or {}).get("result") or {}
        value = res.get("value") or {}
        acc = value.get("account") or {}
        data = acc.get("data")
        if not value.get("pubkey") or acc.get("owner", PUMP_PROGRAM) != PUMP_PROGRAM or not isinstance(data, list) \
                or not data:
            return
        self.on_write(value["pubkey"], data[0], int((res.get("context") or {}).get("slot") or 0), now)

    # --- the scanner's view -------------------------------------------------------------------------------------

    def live(self, now: float | None = None) -> bool:
        """Connected, and writes arriving (or connected only just now, or dropped only just now)."""
        now = self.clock() if now is None else now
        if self.connected_at is None:
            return self.dropped_at is not None and now - self.dropped_at < GRACE_S
        last = max(self.connected_at, self.last_write_at or 0.0)
        return now - last < SILENT_S

    def info(self, mint: str | None, now: float | None = None) -> dict | None:
        """What the feed knows of a coin, kept with its trigger so the sources can be compared later."""
        curve = self.by_mint.get(mint or "")
        st = self.curves.get(curve or "")
        if st is None:
            return None
        now = self.clock() if now is None else now
        launch = self.launches.get(st.curve)
        return {"first_at": round(st.first_at, 1), "first_frac": round(st.first_frac, 4),
                "entry_at": None if st.entry_at is None else round(st.entry_at, 1),
                "entry_frac": None if st.entry_frac is None else round(st.entry_frac, 4),
                "frac": round(st.frac, 4), "peak_frac": round(st.peak_frac, 4), "writes": st.writes,
                "slot": st.slot, "state_age_s": round(now - st.updated_at, 1),
                "mint_src": launch.src if launch else None, "created_src": launch.created_src if launch else None}

    def coins(self, now: float | None = None) -> list[dict]:
        """Board-shaped rows: every curve with a recent write (or a recent completion) whose mint is known."""
        now = self.clock() if now is None else now
        out = []
        for st in self.curves.values():
            launch = self.launches.get(st.curve)
            if launch is None or st.curve in self._stale:
                continue
            if st.complete:
                if now - (st.completed_at or now) <= DONE_KEEP_S:
                    out.append({"mint": launch.mint, "complete": True, "market_cap": PUMP_GRADUATION_MCAP_SOL,
                                "scan_source": "chain"})
                continue
            if now - st.updated_at > FRESH_S:
                continue
            mcap = st.frac * PUMP_GRADUATION_MCAP_SOL
            row = {"mint": launch.mint, "symbol": launch.symbol, "name": launch.name, "complete": False,
                   "market_cap": mcap, "virtual_sol_reserves": st.v_sol * 1e9,
                   "virtual_token_reserves": PUMP_CURVE_K / st.v_sol * 1e6, "program": "pump",
                   "mayhem": st.mayhem, "creator": st.creator or launch.creator, "metadata_uri": launch.uri,
                   "chain_peak_mcap_sol": st.peak_frac * PUMP_GRADUATION_MCAP_SOL, "scan_source": "chain",
                   "chain": self.info(launch.mint, now)}
            if launch.created_at is not None:
                row["created_timestamp"] = launch.created_at * 1000
            out.append(row)
        return out

    def prune(self, now: float | None = None) -> None:
        now = self.clock() if now is None else now
        for c in [c for c, st in self.curves.items() if now - st.updated_at > CURVE_KEEP_S]:
            del self.curves[c]
        self._stale &= set(self.curves)
        # a launch is kept while its curve is followed, or for a day (the scanner skips coins over 12 hours old)
        for c in [c for c, la in self.launches.items() if c not in self.curves
                  and (la.src == "rpc" or now - (la.created_at or now) > LAUNCH_KEEP_S)]:
            self.by_mint.pop(self.launches.pop(c).mint, None)
        if len(self._failed) > 10_000:
            self._failed.clear()

    # --- lookups ------------------------------------------------------------------------------------------------

    async def _call(self, method: str, params: list) -> Any:
        self.stats.lookups += 1
        return await self.rpc.call(method, params)

    async def _mint_of(self, curve: str) -> str | None:
        for program in (TOKEN_2022_PROGRAM, TOKEN_PROGRAM):   # pump.fun's create_v2 coins are Token-2022
            res = await self._call("getTokenAccountsByOwner", [curve, {"programId": program},
                                                                {"encoding": "jsonParsed", "commitment": "confirmed"}])
            for acc in (res or {}).get("value") or []:
                info = ((((acc.get("account") or {}).get("data") or {}).get("parsed") or {}).get("info") or {})
                mint = info.get("mint")
                try:
                    if mint and bonding_curve_address(mint) == curve:
                        return mint
                except ValueError:
                    continue
        return None

    async def _created(self, curve: str, now: float) -> tuple[float | None, str | None]:
        """(creation time, how it is known): the curve's oldest signature within AGE_PAGES pages ("rpc"); or, when
        the pages run out on signatures already older than max_age_s, that one ("rpc-bound": old enough to say the coin
        is too old); else (None, None)."""
        before = None
        for _ in range(AGE_PAGES):
            opts = {"limit": 1000, **({"before": before} if before else {})}
            sigs = await self._call("getSignaturesForAddress", [curve, opts]) or []
            if not sigs:
                return None, None
            oldest = sigs[-1].get("blockTime")
            if len(sigs) < 1000:
                return (float(oldest), "rpc") if oldest else (None, None)
            if oldest and now - oldest > self.max_age_s:
                return float(oldest), "rpc-bound"
            before = sigs[-1].get("signature")
        return None, None

    async def _metadata(self, launches: list[Launch]) -> None:
        """Name, symbol and link from each Token-2022 mint's metadata extension, one request."""
        res = await self._call("getMultipleAccounts", [[la.mint for la in launches],
                                                       {"encoding": "jsonParsed", "commitment": "confirmed"}])
        for la, acc in zip(launches, (res or {}).get("value") or []):
            data = (acc or {}).get("data")
            info = ((data.get("parsed") or {}).get("info") or {}) if isinstance(data, dict) else {}
            for ext in info.get("extensions") or []:
                if isinstance(ext, dict) and ext.get("extension") == "tokenMetadata":
                    state = ext.get("state") or {}
                    la.symbol, la.name = state.get("symbol") or None, state.get("name") or None
                    la.uri = state.get("uri") or None

    async def resolve_once(self, now: float | None = None, batch: int = 5) -> int:
        """Look up the mints (and ages) of curves near the entry level that no launch event named. Returns how many
        were resolved."""
        if self.rpc is None:
            return 0
        now = self.clock() if now is None else now
        due = sorted((c for c, (t, _) in self._todo.items() if t <= now),
                     key=lambda c: -(self.curves[c].frac if c in self.curves else 0.0))[:batch]
        found: list[Launch] = []
        for curve in due:
            tries = self._todo[curve][1] + 1
            created, src = None, None
            try:
                mint = await self._mint_of(curve)
            except Exception as exc:
                self.stats.last_error = _safe(exc)
                mint = None
                if tries < MAX_TRIES:
                    self._todo[curve] = (now + RETRY_S * tries, tries)
                    continue
            if mint:
                try:   # the age is one of the rule's checks: without it the row goes out like a board row without one
                    created, src = await self._created(curve, now)
                except Exception as exc:
                    self.stats.last_error = _safe(exc)
            if curve in self.launches:   # its launch event came in meanwhile
                continue
            if mint is None:
                self._todo.pop(curve, None)
                self._failed.add(curve)
                self.stats.unresolved += 1
                continue
            launch = Launch(mint, created, src="rpc", created_src=src)
            self._add_launch(curve, launch)
            found.append(launch)
            self.stats.resolved += 1
        if found:
            try:
                await self._metadata(found)
            except Exception as exc:   # the symbol is a label: the row goes out without it
                log.debug("curve feed metadata: %s", exc)
        return len(found)

    async def refresh_once(self) -> int:
        """Read again, in one request, the curves a dropped connection may have missed writes to (the public RPC's
        websocket dropped 22 times in 20 minutes on Oct 26). Until then they are left out of coins()."""
        if self.rpc is None or not self._stale or self.connected_at is None:
            return 0
        curves = sorted(self._stale, key=lambda c: -self.curves[c].updated_at if c in self.curves else 0.0)[:100]
        res = await self._call("getMultipleAccounts", [curves, {"encoding": "base64", "commitment": "confirmed"}])
        slot = int(((res or {}).get("context") or {}).get("slot") or 0)
        for curve, acc in zip(curves, (res or {}).get("value") or []):
            data = (acc or {}).get("data")
            if acc and acc.get("owner") == PUMP_PROGRAM and isinstance(data, list) and data:
                self.on_write(curve, data[0], slot)
            else:
                self.curves.pop(curve, None)
            self._stale.discard(curve)
        return len(curves)

    # --- the connection -----------------------------------------------------------------------------------------

    def requests(self, narrow: bool) -> list[dict]:
        """The subscriptions a connection opens first: the two broad zones, so nothing is missed while the narrow
        slices (`narrow`, data from from_frac up only) are added one by one at SUB_PACE_S; once every slice is
        acknowledged the broad 25-99% zone is unsubscribed (run)."""
        return [subscribe_request(i, zone_byte) for i, (_, zone_byte) in enumerate(ZONES, 1)]

    def stop(self) -> None:
        self._stop.set()

    async def _resolve_loop(self) -> None:
        while not self._stop.is_set():
            try:
                await self.refresh_once()
                await self.resolve_once()
                self.prune()
            except Exception as exc:
                log.debug("curve feed lookups: %s", exc)
            await asyncio.sleep(RESOLVE_EVERY_S)

    async def run(self) -> None:
        """Keep both subscriptions open, reconnecting with a backoff; a connection silent for SILENT_S is dropped."""
        connect = self._connect
        if connect is None:
            import websockets

            from .pumpportal import tls_context
            connect = websockets.connect
        resolver = asyncio.create_task(self._resolve_loop())
        backoff = 1.0
        try:
            while not self._stop.is_set():
                tls = {"ssl": tls_context()} if self._connect is None and self.url.startswith("wss://") else {}
                narrow = bool(self.from_frac) and not self.narrow_refused
                self.stats.narrow = False
                try:
                    async with connect(self.url, ping_interval=20, ping_timeout=20, max_size=2**22, **tls) as ws:
                        for req in self.requests(narrow):
                            await ws.send(json.dumps(req))
                        self.connected_at = self.clock()
                        self.stats.connects += 1
                        log.info("curve feed connected (%s)", self.url.split("://")[-1].split("/")[0].split("?")[0])
                        slices = slice_requests(self.from_frac) if narrow else []
                        pending, zone_sub, send_at = {r["id"] for r in slices}, None, time.monotonic() + SUB_PACE_S
                        while not self._stop.is_set():
                            if slices and time.monotonic() >= send_at:
                                await ws.send(json.dumps(slices.pop(0)))
                                send_at = time.monotonic() + SUB_PACE_S
                            if narrow and not slices and not pending and zone_sub is not None and not self.stats.narrow:
                                await ws.send(json.dumps(unsubscribe_request(SLICE_ID - 1, zone_sub)))
                                self.stats.narrow = True
                                log.info("curve feed: narrowed to writes from %.0f%% up", self.from_frac * 100)
                            wait = SILENT_S if not slices else max(0.0, min(SILENT_S, send_at - time.monotonic()))
                            try:
                                raw = await asyncio.wait_for(ws.recv(), wait)
                            except asyncio.TimeoutError:
                                if not slices:
                                    raise   # silent: dropped and reconnected (below)
                                continue
                            METER.websocket("curve_feed", self.url, len(raw))   # Helius bills websockets by the MB
                            ack = self.on_message(raw)
                            backoff = 1.0
                            if ack is not None:
                                if ack[0] == 1:
                                    zone_sub = ack[1]   # the broad 25-99% zone's subscription: let go once narrowed
                                pending.discard(ack[0])
                except asyncio.CancelledError:
                    raise
                except Exception as exc:
                    self.stats.drops += 1
                    self.stats.last_error = _safe(exc)
                    if narrow and isinstance(exc, RuntimeError) and str(exc).startswith("subscription refused"):
                        # too many subscriptions for this node: the two broad zones, as before Nov 8, from now on
                        self.narrow_refused = True
                        log.warning("curve feed: the node refused the narrow subscriptions (%s); using the two broad "
                                    "ones (more bytes) from the next connection", self.stats.last_error)
                    # a working connection that dropped is routine on the public RPC (22 in 20 min, Oct 26)
                    log.log(logging.INFO if backoff <= 1.0 else logging.WARNING, "curve feed: %s (reconnecting in "
                            "%.0fs)", self.stats.last_error, backoff)
                finally:
                    if self.connected_at is not None:
                        self.dropped_at = self.clock()
                    self.connected_at = None
                    cut = self.clock() - FRESH_S
                    self._stale.update(c for c, st in self.curves.items() if not st.complete and st.updated_at >= cut)
                if not self._stop.is_set():
                    await asyncio.sleep(backoff)
                    backoff = min(60.0, backoff * 2)
        finally:
            resolver.cancel()


def feed_for(cfg) -> CurveFeed:
    """The feed on the bot's settings: the RPC node's websocket, and its own lookup client (2 calls a second, no
    retries) so a lookup never waits behind the reads that price positions."""
    from .solana_rpc import SolanaRpc

    bc, a = cfg.strategies.boost, cfg.api
    rpc = SolanaRpc(a.rpc_url, 2.0, timeout_s=a.timeout_s, max_retries=0)
    lookup_frac = max(0.3, bc.entry_frac - LOOKUP_MARGIN)
    # feed_narrow (Nov 8): the node sends writes from the lookup level up only; under it the feed used nothing
    return CurveFeed(ws_url(a.rpc_url, a.ws_rpc_url), rpc, entry_frac=bc.entry_frac, lookup_frac=lookup_frac,
                     max_age_s=bc.max_age_hours * 3600, from_frac=lookup_frac if bc.feed_narrow else None)


class ScanSources:
    """Where the BOOST scanner's coins come from (strategies.boost.scan_source): "chain" reads only the curve feed;
    "fallback" reads pump.fun's board, and the feed's rows while the board has failed for `fallback_after_s` (asking
    the board again every BOARD_RETRY_S). Board rows get the feed's view of the coin (row "chain"), so the two can be
    compared later; each trigger records the source that found it (scan_source)."""

    def __init__(self, board, feed: CurveFeed, mode: str = "fallback", fallback_after_s: float = 300.0,
                 clock: Callable[[], float] = time.time) -> None:
        self.board, self.feed, self.mode, self.after_s, self.clock = board, feed, mode, fallback_after_s, clock
        self.down_since: float | None = None
        self.retry_at = 0.0
        self.on_chain = False

    async def scan_coins(self) -> tuple[list[dict], str]:
        now = self.clock()
        if self.mode == "chain":
            if not self.feed.live(now):
                raise RuntimeError(f"the on-chain curve feed is down ({self.feed.stats.last_error or 'not connected'})")
            return self.feed.coins(now), "chain"
        if self.on_chain and now < self.retry_at and self.feed.live(now):
            return self.feed.coins(now), "chain"
        try:
            coins, source = await self.board.scan_coins()
        except Exception as exc:
            self.down_since = self.down_since if self.down_since is not None else now
            if now - self.down_since < self.after_s or not self.feed.live(now):
                raise
            if not self.on_chain:
                log.warning("BOOST scanner: pump.fun's board has failed for %.0f s (%s): finding coins on-chain",
                            now - self.down_since, exc)
            self.on_chain, self.retry_at = True, now + BOARD_RETRY_S
            return self.feed.coins(now), "chain"
        if self.on_chain:
            log.warning("BOOST scanner: pump.fun's board answers again: back to the board")
        self.on_chain, self.down_since = False, None
        for c in coins:
            seen = self.feed.info(c.get("mint"), now) if isinstance(c, dict) else None
            if seen is not None:
                c["chain"] = seen
        return coins, source

    async def coin(self, mint: str):
        """pump.fun's record of one coin (the buyback status): the board's API, whatever the scan source."""
        return await self.board.coin(mint)
