"""A coin's pump.fun curve trades read from the chain (Nov 6): pump.fun's trade list (swap-api) has answered 403 since
about Oct 30, and two recordings depend on it: the tape, the trades before a trigger (Ideas #137; the registered T
and M tests read it), and the crowd in the minutes before a buy (#180, the proposed test C).

Helius's getTransactionsForAddress returns an address's transactions in full, newest first, up to 1,000 a call (10
credits per 100 returned, rounded up), each with its logs. A bonding curve takes part in every trade on it, so its
transactions hold every curve trade, and pump.fun's TradeEvent in each gives the same row as pump.fun's list:
[ts, wallet, is_buy, sol, tokens, price_sol] (tokens in whole units, the price in SOL a token). It reads only
transactions before the given moment (blockTime filter), so a tape fetched later holds nothing the trigger couldn't
have seen. Only the tape and the crowd use it: second-by-second paths around graduation would cost hundreds of credits
a coin, too many for Helius's free plan (research/RPC_BUDGET_OCT26.md).
"""

from __future__ import annotations

import base64
import hashlib
import math
import struct
from typing import Any

import base58

from ..utils.usage import METER
from .pool_price import bonding_curve_address

TRADE_EVENT = hashlib.sha256(b"event:TradeEvent").digest()[:8]   # pump.fun's (pump-public-docs idl/pump.json)
EVENT_IX_TAG = bytes.fromhex("e445a52e51cb9a1d")                   # anchor's emit_cpi! prefix
PAGE = 100                    # pump.fun's page: trades_before(pages=3) meant its latest 300 trades
TOKEN_DECIMALS = 6
CREDITS_PER_100 = 10          # Helius: full transactions cost 10 credits per 100 returned, rounded up


def event_payloads(tx: dict) -> list[bytes]:
    """The transaction's anchor events ("Program data:" logs and emit_cpi! inner instructions), each once: a program
    that both logs an event and emits it as an instruction would otherwise count every trade twice."""
    meta = tx.get("meta") or {}
    out: list[bytes] = []
    for line in meta.get("logMessages") or []:
        if isinstance(line, str) and line.startswith("Program data: "):
            try:
                out.append(base64.b64decode(line[14:]))
            except ValueError:
                continue
    for inner in meta.get("innerInstructions") or []:
        for ix in inner.get("instructions") or []:
            data = ix.get("data")
            if isinstance(data, str):
                try:
                    raw = base58.b58decode(data)
                except ValueError:
                    continue
                if raw[:8] == EVENT_IX_TAG:
                    out.append(raw[8:])
    seen, uniq = set(), []
    for raw in out:
        if raw not in seen:
            seen.add(raw)
            uniq.append(raw)
    return uniq


def trades_of(tx: dict, mint: str) -> list[list]:
    """This coin's curve trades in one transaction, in their order: [ts, wallet, is_buy, sol, tokens, price_sol]."""
    from solders.pubkey import Pubkey

    rows = []
    for raw in event_payloads(tx):
        if raw[:8] != TRADE_EVENT or len(raw) < 113:
            continue
        try:
            if str(Pubkey.from_bytes(raw[8:40])) != mint:
                continue
            sol = struct.unpack_from("<Q", raw, 40)[0] / 1e9
            tokens = struct.unpack_from("<Q", raw, 48)[0] / 10**TOKEN_DECIMALS
            wallet = str(Pubkey.from_bytes(raw[57:89]))
            ts = float(struct.unpack_from("<q", raw, 89)[0]) or float(tx.get("blockTime") or 0)
        except (ValueError, struct.error):
            continue
        rows.append([ts, wallet, bool(raw[56]), sol, tokens, sol / tokens if tokens > 0 else 0.0])
    return rows


def _page(res: Any) -> tuple[list[dict], str | None]:
    """(the transactions, the next page's token) of one answer, whatever its wrapping."""
    if isinstance(res, list):
        return [x for x in res if isinstance(x, dict)], None
    if not isinstance(res, dict):
        return [], None
    txs = res.get("data") if isinstance(res.get("data"), list) else res.get("transactions") or []
    return [x for x in txs if isinstance(x, dict)], res.get("paginationToken") or None


class ChainTape:
    """trades_before like PumpFunApi.trades_before, from the chain (one client of its own: a page of 300 full
    transactions mustn't hold up the RPC that prices open positions)."""

    meter_tag = "rpc:tape"

    def __init__(self, rpc) -> None:
        self.rpc = rpc

    async def trades_before(self, mint: str, before_s: float, pages: int = 3) -> tuple[list[list], bool]:
        """The latest `pages` x 100 trades before `before_s`, oldest first, and whether they reach back to the coin's
        first trade (pump.fun's list paged backwards 100 at a time; here one page holds them all)."""
        want = max(1, pages) * PAGE
        cfg: dict[str, Any] = {"transactionDetails": "full", "sortOrder": "desc", "limit": min(1000, want),
                               "encoding": "json", "maxSupportedTransactionVersion": 1, "commitment": "finalized",
                               "filters": {"blockTime": {"lt": int(before_s)}, "status": "succeeded"}}
        keyed: list[tuple] = []   # (blockTime, slot, place in the block, place in the transaction, row)
        token = None
        while True:
            if token:
                cfg["paginationToken"] = token
            res = await self.rpc.call("getTransactionsForAddress", [bonding_curve_address(mint), cfg])
            txs, token = _page(res)
            # the meter counts the call at the method's base price; full transactions cost per 100 returned
            METER.add_credits(self.meter_tag, "getTransactionsForAddress",
                              max(1, math.ceil(len(txs) / 100)) * CREDITS_PER_100 - CREDITS_PER_100)
            for tx in txs:
                for i, row in enumerate(trades_of(tx, mint)):
                    keyed.append((float(tx.get("blockTime") or row[0]), int(tx.get("slot") or 0),
                                  int(tx.get("transactionIndex") or 0), i, row))
            if not token or len(keyed) >= want or not txs:
                break
        keyed.sort(key=lambda k: k[:4])
        rows = [k[4] for k in keyed]
        complete = token is None and len(rows) <= want
        return rows[-want:], complete

    async def last_trades(self, mint: str, until_s: float, n: int = 300, max_pages: int = 6,
                          commitment: str = "confirmed") -> dict:
        """Paper test SD300 (strategy/sd300.py): the coin's last `n` curve trades with a block time at or before
        `until_s`, oldest first, read 100 transactions a page (newest first) until `n` trades, the history's end or
        `max_pages`. Failed transactions are left out by the filter. Returns {"rows", "complete" (the list reaches
        the coin's first trade), "capped" (stopped at the page cap), "pages", "txs", "credits"}."""
        cfg: dict[str, Any] = {"transactionDetails": "full", "sortOrder": "desc", "limit": PAGE, "encoding": "json",
                               "maxSupportedTransactionVersion": 1, "commitment": commitment,
                               # block times are whole seconds: before floor(until) + 1 is at or before until
                               "filters": {"blockTime": {"lt": int(math.floor(until_s)) + 1}, "status": "succeeded"}}
        keyed: list[tuple] = []
        token, pages, ntx, credits = None, 0, 0, 0
        while pages < max_pages:
            if token:
                cfg["paginationToken"] = token
            res = await self.rpc.call("getTransactionsForAddress", [bonding_curve_address(mint), cfg])
            txs, token = _page(res)
            pages += 1
            ntx += len(txs)
            cost = max(1, math.ceil(len(txs) / 100)) * CREDITS_PER_100
            credits += cost
            METER.add_credits(self.meter_tag, "getTransactionsForAddress", cost - CREDITS_PER_100)
            for tx in txs:
                if (tx.get("meta") or {}).get("err") is not None:   # failed: the filter's job, checked again
                    continue
                bt = tx.get("blockTime")
                if bt is not None and float(bt) > until_s:             # likewise the block-time cut
                    continue
                for i, row in enumerate(trades_of(tx, mint)):
                    if bt is None and row[0] > until_s:                # no block time: the trade's own time cuts
                        continue
                    keyed.append((float(bt if bt is not None else row[0]), int(tx.get("slot") or 0),
                                  int(tx.get("transactionIndex") or 0), i, row))
            if not token or not txs or len(keyed) >= n:
                break
        keyed.sort(key=lambda k: k[:4])
        rows = [k[4] for k in keyed]
        ended = token is None or not txs
        return {"rows": rows[-n:], "complete": ended and len(rows) <= n, "capped": not ended and len(rows) < n,
                "pages": pages, "txs": ntx, "credits": credits}

    async def curve_complete(self, mint: str, commitment: str = "confirmed") -> bool:
        """Whether the coin's bonding curve has completed (it graduated): one getAccountInfo, 1 credit. Raises when
        the account can't be read."""
        res = await self.rpc.call("getAccountInfo", [bonding_curve_address(mint),
                                                     {"encoding": "base64", "commitment": commitment}])
        data = ((res or {}).get("value") or {}).get("data")
        try:
            raw = base64.b64decode(data[0]) if isinstance(data, list) and data else b""
        except (TypeError, ValueError):
            raw = b""
        if len(raw) <= 48:
            raise RuntimeError(f"the curve account of {mint[:8]} is unreadable")
        return bool(raw[48])

    async def completion_ts(self, mint: str, now: float, max_pages: int = 2) -> float | None:
        """A completed curve's graduation time: its last trade (the completing buy; after it every trade fails), from
        the newest transactions (~10 credits a page). None when the pages hold no trade."""
        got = await self.last_trades(mint, now, 1, max_pages)
        return float(got["rows"][-1][0]) if got["rows"] else None
