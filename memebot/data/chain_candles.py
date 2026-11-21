"""A shadow trade's 1-minute candles built from the coin's own on-chain trades (Nov 8, round 6; prototype, not wired
in: research/CHAIN_CANDLES_NOV08.md).

Why: the shadow book scores a trade on 1-minute candles. pump.fun's candles are Cloudflare-blocked since ~Oct 30 and
GeckoTerminal (data/gecko_shadow.py) never answers for some coins, so the trade stays open and the certification counts
it as a total loss forever (certify.cohorts, "unresolved"). The chain always has the trades: the bonding curve's
TradeEvents (pump.fun; the price from the virtual reserves after each trade) until the coin graduates, then the
PumpSwap pool's Buy/SellEvents. This module turns them into the (t, open, high, low, close) rows in SOL a token that
ShadowBook.resolve_once and replay_variant take, through the same two lookups GeckoShadowApi offers (`graduated_at`,
`candles`), so it could become a third source behind ShadowDataFallback.

Only standard RPC methods (getAccountInfo, getSignaturesForAddress, getTransaction, getBlockTime, getBlock): the public
RPC and Helius both answer them, Helius at 1 credit each. Two ways to read a window:
- "edges": the first and the last successful transaction of every minute (the open and the close exact; the high and
  the low only as far as those trades reach, so stops read slightly late). About 2 transactions a minute of trading.
- "full": every successful transaction (exact high and low). A busy pool trades thousands of times in the ten minutes
  after graduation; on Helius that is getTransactionsForAddress at 10 credits per 100 (chain_tape.py), ~30x "edges".
Signature pages cost 1 credit per 1,000 either way. The graduation time is the migration transaction's blockTime (the
pool's creation, GeckoTerminal's `pool_created_at`), found on the curve's newest signatures once its account says
`complete`.
"""

from __future__ import annotations

import hashlib
import logging
import struct
import time
from dataclasses import dataclass
from typing import Any, Callable

from .chain_tape import TRADE_EVENT, event_payloads
from .gecko_shadow import Candle, NotDue, merge_candles
from .pool_price import bonding_curve_address, canonical_pool, decode_curve

log = logging.getLogger(__name__)

BUY_EVENT = hashlib.sha256(b"event:BuyEvent").digest()[:8]     # pump_amm's (pump-public-docs idl/pump_amm.json)
SELL_EVENT = hashlib.sha256(b"event:SellEvent").digest()[:8]
SLOT_S = 0.4                 # a slot's nominal length; the anchor search corrects the estimate with getBlockTime
POOL_AFTER_S = 600.0         # pool candles to this long after the graduation (the sale is at g+300)
GRAD_LOOKBACK_TXS = 40       # the migration is among the curve's newest successful transactions: after it come fee
#                              sweeps, creator-fee payouts and other wallets' "already migrated" tries (a dozen seen)
# a minute's edge: the first transaction that decodes to a trade among these depths into the minute (an MEV bot's
# probes name the pool, succeed and trade nothing, hundreds in a row in the buyback's busiest seconds: a fixed run of
# 20 tries still left minutes with one trade, so the tries widen like Fibonacci and 15 reads reach 600 deep)
EDGE_DEPTHS = (0, 1, 2, 3, 5, 8, 13, 21, 34, 55, 89, 144, 233, 377, 610)
EDGE_TRIES = len(EDGE_DEPTHS)
# the sale's minutes (g + 240..360 s holds the 300 s sale and its interpolation): when the probes above all miss (the
# probes were ~97% of a busy pool's successful transactions in one coin's sale minute), that edge is swept densely,
# up to this many more reads (at a 3% trade share the expected find is ~33 reads in; 80 misses ~9% of the time)
SALE_WINDOW = (240.0, 360.0)
DEEP_TRIES = 80
CHAIN_TRIES = 3              # scheduled: a coin is asked of the chain at most this often, CHAIN_RETRY_S apart
CHAIN_RETRY_S = 6 * 3600.0
GRACE_S = 60.0               # a lookup's second call (the candles after the graduation) in the same pass is free
PAGE = 1000
SOURCE_CHAIN = "chain"
LAMPORTS, TOKEN_UNITS = 1e9, 1e6


@dataclass
class Trade:
    ts: float        # the block's time (the event's own timestamp is the same second)
    slot: int
    idx: int         # the transaction's place in its block, then the trade's in the transaction
    price: float     # SOL a token after the trade (the curve: virtual SOL / virtual tokens; the pool: see pool_trades)
    paid: float      # SOL a token the trader paid or got, over the whole trade
    sol: float
    is_buy: bool


def curve_trades(tx: dict, mint: str) -> list[Trade]:
    """This coin's curve trades in one transaction (pump.fun's TradeEvent: after the fields chain_tape reads come the
    virtual SOL and virtual token reserves after the trade, u64 each at bytes 97 and 105)."""
    from solders.pubkey import Pubkey

    out: list[Trade] = []
    ts, slot, idx = float(tx.get("blockTime") or 0), int(tx.get("slot") or 0), int(tx.get("transactionIndex") or 0)
    for raw in event_payloads(tx):
        if raw[:8] != TRADE_EVENT or len(raw) < 113:
            continue
        try:
            if str(Pubkey.from_bytes(raw[8:40])) != mint:
                continue
            sol, tokens = struct.unpack_from("<QQ", raw, 40)
            v_sol, v_tok = struct.unpack_from("<QQ", raw, 97)
        except (ValueError, struct.error):
            continue
        if v_tok <= 0 or tokens <= 0:
            continue
        price = (v_sol / LAMPORTS) / (v_tok / TOKEN_UNITS)
        out.append(Trade(ts, slot, idx * 64 + len(out), price, (sol / LAMPORTS) / (tokens / TOKEN_UNITS),
                         sol / LAMPORTS, bool(raw[56])))   # idx: the caller sets the place in the window
    return out


def pool_trades(tx: dict, pool: str) -> list[Trade]:
    """This pool's trades in one transaction (PumpSwap's BuyEvent/SellEvent: the base amount at byte 16, the pool's
    reserves before the trade at 48 and 56, the quote amount at 64, the user's quote amount (fees in) at 112, the pool
    at 120). `price` is the quote the pool moved over the base amount; `paid` what the trader paid or got, fees in
    (the pool's reserve price carries the buyback's virtual SOL, which the events don't give for buys)."""
    from solders.pubkey import Pubkey

    out: list[Trade] = []
    ts, slot, idx = float(tx.get("blockTime") or 0), int(tx.get("slot") or 0), int(tx.get("transactionIndex") or 0)
    for raw in event_payloads(tx):
        if raw[:8] not in (BUY_EVENT, SELL_EVENT) or len(raw) < 184:
            continue
        try:
            if str(Pubkey.from_bytes(raw[120:152])) != pool:
                continue
            base = struct.unpack_from("<Q", raw, 16)[0]
            quote = struct.unpack_from("<Q", raw, 64)[0]
            user_quote = struct.unpack_from("<Q", raw, 112)[0] or quote
        except (ValueError, struct.error):
            continue
        if base <= 0 or quote <= 0:
            continue
        px = (quote / LAMPORTS) / (base / TOKEN_UNITS)
        out.append(Trade(ts, slot, idx * 64 + len(out), px, (user_quote / LAMPORTS) / (base / TOKEN_UNITS),
                         quote / LAMPORTS, raw[:8] == BUY_EVENT))
    return out


def candles_from(trades: list[Trade], price: Callable[[Trade], float] = lambda t: t.price) -> list[Candle]:
    """1-minute (t, open, high, low, close) rows from trades in any order; minutes without trades are left out, as
    every candle API leaves them out."""
    by_min: dict[float, list[Trade]] = {}
    for t in trades:
        by_min.setdefault(t.ts - t.ts % 60, []).append(t)
    out: list[Candle] = []
    for m in sorted(by_min):
        xs = sorted(by_min[m], key=lambda t: (t.slot, t.idx))
        ps = [price(t) for t in xs]
        out.append((m, ps[0], max(ps), min(ps), ps[-1]))
    return out


def ok_signatures(sigs: list[dict], lo_s: float, hi_s: float) -> list[dict]:
    """The successful signatures with a block time in [lo_s, hi_s], oldest first. The RPC lists newest first, a
    block's transactions included, so the list is reversed, then ordered by time (stable: a block's order stays)."""
    keep = [s for s in reversed(sigs) if s.get("err") is None and s.get("blockTime") is not None
            and lo_s <= float(s["blockTime"]) <= hi_s]
    keep.sort(key=lambda s: (float(s["blockTime"]), int(s.get("slot") or 0)))
    return keep


def minute_edges(sigs: list[dict], depths: tuple[int, ...] = EDGE_DEPTHS,
                 deep: set[float] | None = None) -> dict[float, tuple[list[dict], list[dict]]]:
    """For each minute with successful signatures (oldest first): the candidates for its first trade and its last, at
    `depths` transactions in from each end (a transaction on the address isn't always a trade). A trade found deep in
    stands for the edge: the latest or earliest one the budget reaches, within the minute. A minute in `deep` gets
    the rest of its transactions after the depths, nearest the edge first, up to DEEP_TRIES more."""
    by_min: dict[float, list[dict]] = {}
    for s in sigs:
        by_min.setdefault(float(s["blockTime"]) - float(s["blockTime"]) % 60, []).append(s)
    out = {}
    for m, xs in by_min.items():
        ds = [d for d in depths if d < len(xs)]
        if deep and m in deep:
            ds += [d for d in range(len(xs)) if d not in ds][:DEEP_TRIES]
        out[m] = ([xs[d] for d in ds], [xs[-1 - d] for d in ds])
    return out


class ChainCandles:
    """GeckoShadowApi's two lookups from the chain, through an async `rpc.call(method, params)` (data/solana_rpc.py or
    a Helius endpoint). `mode` "edges" or "full". `minute_filter` (research) keeps only some of the minutes with
    trades. `detail` holds the last lookup's request counts for the credit arithmetic."""

    name = "chain-candles"
    source = SOURCE_CHAIN

    def __init__(self, rpc, mode: str = "edges", max_pages: int = 200, max_txs: int = 400,
                 minute_filter: Callable[[list[float]], list[float]] | None = None,
                 clock: Callable[[], float] = time.time, page_size: int = PAGE, scheduled: bool = False) -> None:
        self.rpc, self.mode, self.max_pages, self.max_txs = rpc, mode, max_pages, max_txs
        self.page_size, self.scheduled = page_size, scheduled
        self._tries: dict[str, int] = {}
        self._not_before: dict[str, float] = {}
        self._grace: dict[str, float] = {}
        self.given_up: set[str] = set()
        self.minute_filter, self.clock = minute_filter, clock
        self.price = "paid"       # the Trade field the candles read: what the trader paid, fees in, which is what
        #                           GeckoTerminal's candles record (the Nov 8 study); "price": the reserves' price
        self._grad: dict[str, tuple[float, int]] = {}   # mint -> (g, the migration's slot)
        self._txs: dict[str, dict] = {}
        self.requests = 0
        self.detail: dict[str, Any] = {}

    def _admit(self, mint: str) -> None:
        """Scheduled (the shadow book): a coin's lookups are spaced CHAIN_RETRY_S apart and given up after CHAIN_TRIES,
        so a coin whose replay never closes can't drain the RPC budget; NotDue in between (resolve_once skips it)."""
        now = self.clock()
        if not self.scheduled or now < self._grace.get(mint, 0.0):
            return
        if mint in self.given_up:
            raise NotDue(f"{self.name}: {mint[:8]} given up after {CHAIN_TRIES} lookups")
        wait = self._not_before.get(mint, now) - now
        if wait > 0:
            raise NotDue(f"{self.name}: {mint[:8]} due in {wait:.0f}s")
        n = self._tries.get(mint, 0) + 1
        if n > CHAIN_TRIES:
            self.given_up.add(mint)
            log.warning("shadow book: the chain gave no closing candles for %s in %d lookups: given up", mint,
                        CHAIN_TRIES)
            raise NotDue(f"{self.name}: {mint[:8]} given up")
        self._tries[mint], self._not_before[mint], self._grace[mint] = n, now + CHAIN_RETRY_S, now + GRACE_S

    async def _call(self, method: str, params: list) -> Any:
        self.requests += 1
        self.detail[method] = self.detail.get(method, 0) + 1
        return await self.rpc.call(method, params)

    async def _tx(self, sig: str) -> dict | None:
        if sig not in self._txs:
            if len(self._txs) > 5000:
                self._txs.clear()
            self._txs[sig] = await self._call("getTransaction", [sig, {"encoding": "json", "commitment": "confirmed",
                                                                       "maxSupportedTransactionVersion": 1}])
        return self._txs[sig]

    async def _sigs(self, address: str, before: str | None = None, limit: int | None = None) -> list[dict]:
        opts: dict[str, Any] = {"limit": limit or self.page_size, "commitment": "confirmed"}
        if before:
            opts["before"] = before
        return [s for s in await self._call("getSignaturesForAddress", [address, opts]) or []
                if isinstance(s, dict)]

    async def slot_at(self, at_s: float, ref: tuple[int, float] | None = None, tol_s: float = 3.0) -> int:
        """A slot whose block time is within `tol_s` of `at_s`, from a reference (slot, time) or the chain's tip."""
        if ref is None:
            slot = int(await self._call("getSlot", [{"commitment": "confirmed"}]))
            ref = (slot, self.clock())
        slot, t = ref
        slot = max(1, slot + int((at_s - t) / SLOT_S))
        for _ in range(8):
            bt = await self._call("getBlockTime", [slot])
            if bt is None:          # a skipped slot
                slot += 1
                continue
            if abs(float(bt) - at_s) <= tol_s:
                return slot
            slot = max(1, slot + (int((at_s - float(bt)) / SLOT_S) or (1 if at_s > bt else -1)))
        return slot

    async def anchor_before(self, at_s: float, ref: tuple[int, float] | None = None) -> str | None:
        """A signature from a block at about `at_s`, to start an address's signature paging there."""
        slot = await self.slot_at(at_s, ref)
        for _ in range(4):
            blk = await self._call("getBlock", [slot, {"transactionDetails": "signatures", "rewards": False,
                                                       "maxSupportedTransactionVersion": 1}])
            sigs = (blk or {}).get("signatures") or []
            if sigs:
                return sigs[0]
            slot += 1
        return None

    async def signatures_between(self, address: str, lo_s: float, hi_s: float, before: str | None = None,
                                 ref: tuple[int, float] | None = None, anchor_after_pages: int = 2) -> list[dict]:
        """The address's signatures with block times in [lo_s, hi_s], oldest first: paged newest first from `before`
        (else from the tip; if two pages from the tip are still past `hi_s`, from an anchor near `hi_s`). Pages are
        capped; the detail says whether the window's start was reached ("complete")."""
        out: list[dict] = []
        pages, anchored, reached = 0, before is not None, False
        while pages < self.max_pages:
            page = await self._sigs(address, before)
            pages += 1
            self.detail["pages"] = self.detail.get("pages", 0) + 1
            if not page:
                reached = True
                break
            out += page
            oldest = page[-1].get("blockTime")
            if len(page) < self.page_size or oldest is not None and float(oldest) < lo_s:
                reached = True
                break
            before = page[-1]["signature"]
            if not anchored and pages >= anchor_after_pages and oldest is not None and float(oldest) > hi_s + 120:
                before, anchored, out = await self.anchor_before(hi_s + 60, ref), True, []
                if before is None:
                    break
        self.detail["complete"] = self.detail.get("complete", True) and reached
        self.detail["txs_all"] = self.detail.get("txs_all", 0) + sum(
            lo_s <= float(s.get("blockTime") or -1) <= hi_s for s in out)
        ok = ok_signatures(out, lo_s, hi_s)
        self.detail["txs_ok"] = self.detail.get("txs_ok", 0) + len(ok)
        return ok

    async def graduated_at(self, mint: str) -> float | None:
        """The migration's block time (None: the curve isn't complete). One getAccountInfo; once complete, the
        curve's newest signatures and up to GRAD_LOOKBACK_TXS transactions, newest first, to find the one that
        created the pool (pump.fun's MigrateV2 with pump_amm's CreatePool; a later MigrateV2 only logs "already
        migrated"). After graduation most transactions on the curve fail (buys of a sold-out curve), so a page holds
        few successful ones."""
        self._admit(mint)
        if mint in self._grad:
            return self._grad[mint][0]
        curve = bonding_curve_address(mint)
        res = await self._call("getAccountInfo", [curve, {"encoding": "base64", "commitment": "confirmed"}])
        data = ((res or {}).get("value") or {}).get("data")
        cp = decode_curve(data[0]) if isinstance(data, list) and data else None
        if cp is None or not cp.complete:
            return None
        before, tried = None, 0
        for _ in range(3):
            page = await self._sigs(curve, before)
            for s in page:
                if s.get("err") is not None:
                    continue
                tx = await self._tx(s["signature"])
                tried += 1
                logs = ((tx or {}).get("meta") or {}).get("logMessages") or []
                if any("Instruction: Migrate" in x for x in logs if isinstance(x, str)) \
                        and not any("already migrated" in x for x in logs if isinstance(x, str)):
                    g = float(tx.get("blockTime") or s.get("blockTime") or 0)
                    self._grad[mint] = (g, int(tx.get("slot") or s.get("slot") or 0))
                    return g
                if tried >= GRAD_LOOKBACK_TXS:
                    return None
            if len(page) < self.page_size:
                return None
            before = page[-1]["signature"]
        return None

    async def _trades(self, address: str, sigs: list[dict], decode: Callable[[dict], list[Trade]],
                      deep: set[float] | None = None) -> list[Trade]:
        """The trades of a window's signatures (oldest first): all of them ("full") or each minute's edges (`deep`:
        the minutes swept densely when the probes miss). A trade's `idx` is its signature's place in the list
        (getTransaction carries no transactionIndex)."""
        place = {s["signature"]: i for i, s in enumerate(sigs)}

        async def read(s: dict) -> list[Trade]:
            tx = await self._tx(s["signature"])
            rows = decode(tx) if tx else []
            for k, r in enumerate(rows):
                r.idx = place[s["signature"]] * 64 + k
            return rows

        out: list[Trade] = []
        if self.mode == "full":
            for s in sigs[:self.max_txs]:
                out += await read(s)
            self.detail["txs_read"] = self.detail.get("txs_read", 0) + min(len(sigs), self.max_txs)
            return out
        edges = minute_edges(sigs, deep=deep)
        minutes = sorted(edges)
        if self.minute_filter is not None:
            minutes = sorted(set(self.minute_filter(minutes)) & set(edges))
        seen: set[str] = set()
        capped = False
        for m in minutes:
            for cands in edges[m]:
                for s in cands:
                    if s["signature"] in seen:
                        break
                    if len(seen) >= self.max_txs:
                        capped = True
                        break
                    seen.add(s["signature"])
                    rows = await read(s)
                    if rows:
                        out += rows
                        break
        self.detail["txs_read"] = self.detail.get("txs_read", 0) + len(seen)
        self.detail["minutes"] = self.detail.get("minutes", 0) + len(minutes)
        self.detail["capped"] = self.detail.get("capped", False) or capped
        return out

    async def candles(self, mint: str, created_ms: int, before_s: float, **_: Any) -> list[Candle]:
        """The curve's candles from `created_ms` (less a minute) to the graduation or `before_s`, then, once graduated,
        the pool's to g + POOL_AFTER_S (or `before_s`), merged as swap-api and GeckoTerminal merge them."""
        self._admit(mint)
        self.detail = {}
        g = await self.graduated_at(mint)
        since = created_ms / 1000 - 60
        curve_end = min(before_s, g) if g is not None else before_s
        sigs = await self.signatures_between(bonding_curve_address(mint), since, curve_end)
        px = lambda t: getattr(t, self.price)  # noqa: E731
        curve = candles_from(await self._trades(mint, sigs, lambda tx: curve_trades(tx, mint)), px)
        pool_rows: list[Candle] = []
        if g is not None and before_s > g:
            pool = canonical_pool(mint)
            end = min(before_s, g + POOL_AFTER_S)
            ref = (self._grad[mint][1], g)
            before = await self.anchor_before(end + 60, ref)
            psigs = await self.signatures_between(pool, g, end, before=before, ref=ref)
            lo, hi = g + SALE_WINDOW[0], g + SALE_WINDOW[1]
            deep = {m for m in {float(s["blockTime"]) - float(s["blockTime"]) % 60 for s in psigs}
                    if m + 60 > lo and m <= hi}
            pool_rows = candles_from(await self._trades(pool, psigs, lambda tx: pool_trades(tx, pool), deep), px)
        self.detail["graduated"] = g is not None
        self._grace[mint] = self.clock() + GRACE_S   # the answers took a while: the pass's next call is still free
        return merge_candles(curve, pool_rows, since_s=since)


def helius_credits(detail: dict, full_txs: int | None = None) -> dict[str, int]:
    """What a lookup with these request counts costs on Helius: every standard call 1 credit (`as_run`: "edges" or
    "full" through getTransaction), and, given the window's successful transactions (`full_txs`), the same window read
    in full through getTransactionsForAddress at 10 credits per 100 returned in place of the signature pages and the
    transaction reads (`full_via_gtfa`; the other calls, the graduation's among them, stay)."""
    calls = sum(v for k, v in detail.items() if k[:3] == "get" and isinstance(v, int))
    out = {"as_run": calls}
    if full_txs is not None:
        other = calls - detail.get("getTransaction", 0) - detail.get("getSignaturesForAddress", 0)
        out["full_via_gtfa"] = -(-full_txs // 100) * 10 + other
    return out
