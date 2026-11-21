"""A coin's trades in a time window, read from the chain, for the decision paths (Nov 21; strategy/boost.py,
ShadowBook.decision_paths_once). pump.fun's trade list has refused the home PC since ~Oct 30, so every decision path
failed (`memebot doctor`, Nov 15: 807 kept, 0 complete). The chain holds every trade:

- the bonding curve's transactions until the migration: pump.fun's TradeEvent, priced after the trade from the curve's
  virtual reserves (the number pump.fun's list called priceSol);
- the canonical PumpSwap pool's after it: BuyEvent / SellEvent, priced after the trade from the trade's own amounts
  and the pool's token reserve. The pool's price carries its virtual SOL (pool_price.py), which the event doesn't hold,
  but constant product does without it: a buy of b tokens for q SOL (fees out) from B tokens leaves the price at
  q/b + (q + lp_fee)/(B - b), a sale at q/b - (q - lp_fee)/(B + b). A transaction that moves the pool's two vaults
  with no event (the buyback agent's boost_buy_and_burn, which burns straight out of the pool's token vault) is priced
  the same way from the vaults' balances;
- the pool's boost vault: the agent's ~29 buys, the vault's only spending, so its whole run is one read.

All through Helius's getTransactionsForAddress, as data/chain_tape.py reads the tape: newest first from the window's
end with a blockTime filter, 100 full transactions a call (10 credits), until a page reaches before the window's start
(the trade standing then is the window's opening price). The filter goes straight to the moment, so a window weeks
old costs what today's does: the source reaches back as far as Helius's archive does (the whole chain).

What it costs. A busy pool's successful transactions are mostly an MEV bot's trade-less probes (CHAIN_CANDLES_NOV08:
97% of one sale minute; SALE_LANDING_NOV08: ~10 a second around the sale), so a pool's first 7 minutes in full cost
~300+ credits. The book reads the pool only around the moments its exits act on (boost.CHAIN_GRAD_WINDOW,
CHAIN_SALE_WINDOW): ~80-110 credits a graduate, ~20-30 a coin that never graduated. Paced so it can't push the month
over: nothing while the meter is `tight` or the month's projection is over PROJECTED_MAX of its budget, at most
DAY_CREDITS a UTC day, spread through the day (journal kv "chain_paths", which `memebot doctor` shows), and a call
cap a window and a coin. The cap is what the month's projection allows at a billing month's start, when it runs at
the last day's rate: ~0.73M of the bot's own plus 5,000 a day is ~0.88M of the free plan's 1M.
"""

from __future__ import annotations

import base64
import logging
import math
import struct
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable

from ..constants import PUMP_AMM_PROGRAM, SOL_MINT, TOKEN_PROGRAM
from ..utils.usage import KV_KEY as USAGE_KEY
from ..utils.usage import METER, budget_tight, cycle_bounds
from .chain_candles import BUY_EVENT, SELL_EVENT
from .chain_tape import CREDITS_PER_100, TRADE_EVENT, _page, event_payloads
from .pool_price import bonding_curve_address, canonical_pool
from .solana_rpc import derive_ata, derive_pda

log = logging.getLogger(__name__)

PAGE = 100                  # full transactions a call: one call is 10 credits whatever it returns
DAY_CREDITS = 5_000         # a UTC day's most (~150k a month): with the bot's ~0.73M the month stays under ~0.88M
PROJECTED_MAX = 0.9         # ...and nothing while the month's projection is over this share of its budget
PACE_AHEAD_S = 3600.0       # the day's share comes as the day goes, this much of it ahead
WINDOW_CALLS = 12           # a window's reads (1,200 transactions) before it is kept as not covered
OPEN_CALLS = 2              # more reads past a window's start to find the trade standing at it
COIN_CALLS = 40             # a coin's reads (400 credits): a monster pool can't take the day
MIGRATION_CALLS = 3         # the curve's newest successful transactions read to find its migration
MIN_LAMPORTS = 1_000        # a pool trade under this many lamports gets no price (its amounts are all rounding)
KV_KEY = "chain_paths"
SOURCE = "chain"
CURVE_PROGRAM, POOL_PROGRAM = "pump", "pump_amm"
LAMPORTS, TOKEN_UNITS = 1e9, 1e6
# a decision path's raw row (boost._raw_trades' layout): slot, place in the slot, time, buy?, SOL, tokens, the price
# after the trade, the trade's own price (fees in), program, wallet, transaction
R_SLOT, R_IDX, R_TS, R_BUY, R_SOL, R_TOK, R_PX, R_FILL, R_PROG, R_WALLET, R_TX = range(11)


class ChainError(RuntimeError):
    """A read the chain couldn't answer (tried again later)."""


def boost_vault(pool: str) -> str:
    """The pool's boost vault, the wrapped-SOL account of the PDA ["boost_vault", pool] (strategy/buyback_watch.py)."""
    return derive_ata(derive_pda([b"boost_vault", pool], PUMP_AMM_PROGRAM), SOL_MINT, TOKEN_PROGRAM)


def post_price(buy: bool, base_raw: int, quote_lamports: int, lp_lamports: int, reserve_raw: int) -> float:
    """SOL a token after a constant-product trade of `base_raw` tokens for `quote_lamports` (fees out) against a pool
    holding `reserve_raw` tokens before it, the LP fee staying in the pool; 0.0 when the amounts can't price it."""
    if base_raw <= 0 or reserve_raw <= 0 or quote_lamports < MIN_LAMPORTS or (buy and reserve_raw <= base_raw):
        return 0.0
    b, r = base_raw / TOKEN_UNITS, reserve_raw / TOKEN_UNITS
    q, lp = quote_lamports / LAMPORTS, lp_lamports / LAMPORTS
    return q / b + (q + lp) / (r - b) if buy else q / b - (q - lp) / (r + b)


def _signature(tx: dict) -> str | None:
    sigs = (tx.get("transaction") or {}).get("signatures") or []
    return sigs[0] if sigs and isinstance(sigs[0], str) else None


def _keys(tx: dict) -> list[str]:
    msg = (tx.get("transaction") or {}).get("message") or {}
    loaded = (tx.get("meta") or {}).get("loadedAddresses") or {}
    keys = [k if isinstance(k, str) else (k or {}).get("pubkey") for k in msg.get("accountKeys") or []]
    return [str(k) for k in keys] + list(loaded.get("writable") or []) + list(loaded.get("readonly") or [])


def _balances(tx: dict, which: str, owner: str) -> dict[str, int]:
    """mint -> raw amount of the token accounts `owner` holds in a transaction's pre/postTokenBalances."""
    out: dict[str, int] = {}
    for b in (tx.get("meta") or {}).get(which) or []:
        try:
            if b.get("owner") == owner:
                out[b["mint"]] = out.get(b["mint"], 0) + int(b["uiTokenAmount"]["amount"])
        except (KeyError, TypeError, ValueError):
            continue
    return out


def _account_amount(tx: dict, which: str, address: str, keys: list[str]) -> int | None:
    for b in (tx.get("meta") or {}).get(which) or []:
        try:
            if keys[b["accountIndex"]] == address:
                return int(b["uiTokenAmount"]["amount"])
        except (KeyError, IndexError, TypeError, ValueError):
            continue
    return None


def _head(tx: dict) -> tuple[int, float, str | None]:
    return int(tx.get("slot") or 0), float(tx.get("blockTime") or 0), _signature(tx)


def curve_rows(tx: dict, mint: str, order: int) -> tuple[list[list], int]:
    """This coin's curve trades in one transaction (raw rows), and how many of its trade events couldn't be read."""
    from solders.pubkey import Pubkey

    slot, ts, sig = _head(tx)
    rows, skipped = [], 0
    for raw in event_payloads(tx):
        if raw[:8] != TRADE_EVENT:
            continue
        try:
            if len(raw) < 113:
                raise ValueError("short trade event")
            if str(Pubkey.from_bytes(raw[8:40])) != mint:
                continue
            sol, tok = struct.unpack_from("<QQ", raw, 40)
            wallet = str(Pubkey.from_bytes(raw[57:89]))
            v_sol, v_tok = struct.unpack_from("<QQ", raw, 97)
        except (ValueError, struct.error):
            skipped += 1
            continue
        price = (v_sol / LAMPORTS) / (v_tok / TOKEN_UNITS) if v_tok > 0 else 0.0
        fill = (sol / LAMPORTS) / (tok / TOKEN_UNITS) if tok > 0 else 0.0
        rows.append([slot, order * 64 + len(rows), ts, bool(raw[56]), sol / LAMPORTS, tok / TOKEN_UNITS, price, fill,
                     CURVE_PROGRAM, wallet, sig])
    return rows, skipped


def _vault_move(tx: dict, pool: str, mint: str) -> tuple[bool, int, int, int] | None:
    """(buy?, tokens, lamports, the pool's tokens before) from the pool's two vaults' balances, when they moved the
    way a trade moves them (tokens out and SOL in, or the reverse): a fee sweep or a deposit isn't a trade."""
    pre, post = _balances(tx, "preTokenBalances", pool), _balances(tx, "postTokenBalances", pool)
    if mint not in pre or mint not in post or SOL_MINT not in pre or SOL_MINT not in post or pre[mint] <= 0:
        return None
    db, dq = post[mint] - pre[mint], post[SOL_MINT] - pre[SOL_MINT]
    if db < 0 < dq:
        return True, -db, dq, pre[mint]
    if dq < 0 < db:
        return False, db, -dq, pre[mint]
    return None


def pool_rows(tx: dict, pool: str, mint: str, order: int) -> tuple[list[list], int]:
    """This pool's trades in one transaction (raw rows), and how many of its trade events couldn't be read."""
    from solders.pubkey import Pubkey

    slot, ts, sig = _head(tx)
    rows, skipped, named = [], 0, False
    for raw in event_payloads(tx):
        if raw[:8] not in (BUY_EVENT, SELL_EVENT):
            continue
        try:
            if len(raw) < 184:
                raise ValueError("short pool event")
            if str(Pubkey.from_bytes(raw[120:152])) != pool:
                continue
            named = True
            base = struct.unpack_from("<Q", raw, 16)[0]
            reserve = struct.unpack_from("<Q", raw, 48)[0]
            quote, lp = struct.unpack_from("<Q", raw, 64)[0], struct.unpack_from("<Q", raw, 80)[0]
            user_quote = struct.unpack_from("<Q", raw, 112)[0] or quote
            wallet = str(Pubkey.from_bytes(raw[152:184]))
        except (ValueError, struct.error):
            skipped += 1
            continue
        buy = raw[:8] == BUY_EVENT
        fill = (user_quote / LAMPORTS) / (base / TOKEN_UNITS) if base > 0 else 0.0
        rows.append([slot, order * 64 + len(rows), ts, buy, quote / LAMPORTS, base / TOKEN_UNITS,
                     post_price(buy, base, quote, lp, reserve), fill, POOL_PROGRAM, wallet, sig])
    if not named:   # no event for this pool: the agent's buy-and-burn (or any trade without one), from the balances
        mv = _vault_move(tx, pool, mint)
        if mv is not None:
            buy, base, quote, reserve = mv
            keys = _keys(tx)
            rows.append([slot, order * 64 + 63, ts, buy, quote / LAMPORTS, base / TOKEN_UNITS,
                         post_price(buy, base, quote, 0, reserve), (quote / LAMPORTS) / (base / TOKEN_UNITS),
                         POOL_PROGRAM, keys[0] if keys else None, sig])
    return rows, skipped


def agent_rows(tx: dict, vault: str, pool: str, mint: str, order: int) -> tuple[list[list], int]:
    """The buyback agent's buy in one of its vault's transactions: the vault's SOL fell (the migration funds it, so a
    rise isn't one; the last buy closes it). Priced from the pool's vaults; the wallet is the signer."""
    slot, ts, sig = _head(tx)
    keys = _keys(tx)
    pre = _account_amount(tx, "preTokenBalances", vault, keys)
    post = _account_amount(tx, "postTokenBalances", vault, keys)
    spent = (pre or 0) - (post or 0)
    if pre is None or spent <= 0:
        return [], 0
    mv = _vault_move(tx, pool, mint)
    base, quote, reserve = (mv[1], mv[2], mv[3]) if mv is not None and mv[0] else (0, spent, 0)
    price, fill = post_price(True, base, quote, 0, reserve), (quote / LAMPORTS) / (base / TOKEN_UNITS) if base else 0.0
    return [[slot, order * 64, ts, True, quote / LAMPORTS, base / TOKEN_UNITS, price, fill, POOL_PROGRAM,
             keys[0] if keys else None, sig]], 0


@dataclass
class Span:
    """One window's read: the trades from its start to its end in slot order, the last priced trade before its start,
    and whether it is covered: every transaction from the start on was returned (a page reached before it, or the
    address's history began after it), none hit a read cap, and every trade event decoded."""
    rows: list[list] = field(default_factory=list)
    before: list | None = None
    covered: bool = True
    capped: bool = False
    skipped: int = 0
    calls: int = 0

    def join(self, other: "Span") -> "Span":
        return Span(sorted(self.rows + other.rows, key=lambda r: (r[R_SLOT], r[R_IDX])), self.before or other.before,
                    self.covered and other.covered, self.capped or other.capped, self.skipped + other.skipped,
                    self.calls + other.calls)


class ChainPaths:
    """The decision paths' reads from the chain through an async `rpc.call(method, params)` on a Helius endpoint (its
    own client: a page of 100 full transactions mustn't hold up the RPC that prices open positions)."""

    meter_tag = "rpc:dpath"
    source = SOURCE

    def __init__(self, rpc, store=None, day_credits: float = DAY_CREDITS, clock: Callable[[], float] = time.time):
        self.rpc, self.store, self.day_credits, self.clock = rpc, store, float(day_credits), clock
        self._state: dict[str, Any] = {}
        self.coin_credits = 0.0     # this coin's so far (begin() resets it)
        self._coin_calls = 0

    # --- pacing --------------------------------------------------------------------------------------------------

    def state(self, now: float) -> dict:
        """Today's (UTC) reads: {"day", "credits", "coins", "paused"}, kept in the journal across restarts."""
        day = datetime.fromtimestamp(now, tz=timezone.utc).strftime("%Y-%m-%d")
        if self._state.get("day") != day:
            st = (self.store.kv_get(KV_KEY) if self.store is not None else None) or {}
            self._state = st if st.get("day") == day else {"day": day, "credits": 0.0, "coins": 0, "paused": None}
        return self._state

    def _save(self) -> None:
        if self.store is not None:
            self.store.kv_set(KV_KEY, self._state)

    def paused(self, now: float) -> str | None:
        """Why the reads wait (None: they may go): the month's RPC budget or the day's share. Recording only: a path
        read a day late is the same path."""
        st = self.state(now)
        why = None
        # the day's share comes through the day (an hour's worth at once), so the reads keep up with the coins that
        # come due instead of spending it all after midnight
        allowed = self.day_credits * min(1.0, (now % 86400 + PACE_AHEAD_S) / 86400)
        if budget_tight():
            why = "the month's RPC budget is tight"
        elif st["credits"] >= allowed:
            why = (f"today's {self.day_credits:,.0f} credits are spent" if allowed >= self.day_credits else
                   f"today's share so far is spent ({allowed:,.0f} of {self.day_credits:,.0f} credits by now)")
        else:
            m = (self.store.kv_get(USAGE_KEY) if self.store is not None else None) or {}
            budget = float(m.get("budget") or 0.0)
            if budget and m.get("start") == cycle_bounds(now, METER.cycle_day)[0] \
                    and float(m.get("projected") or 0.0) > PROJECTED_MAX * budget:
                why = f"the month's RPC projection is over {PROJECTED_MAX:.0%} of its budget"
        if why != st.get("paused"):
            st["paused"] = why
            self._save()
        return why

    def begin(self) -> None:
        self.coin_credits, self._coin_calls = 0.0, 0

    def end(self, now: float) -> float:
        """A coin's reads are over: its credits go on today's count. Returns them."""
        st = self.state(now)
        st["credits"] = round(st["credits"] + self.coin_credits, 1)
        st["coins"] = st.get("coins", 0) + 1
        st["at"] = round(now, 1)
        self._save()
        return self.coin_credits

    # --- reads ---------------------------------------------------------------------------------------------------

    async def _gtfa(self, address: str, cfg: dict) -> tuple[list[dict], str | None]:
        res = await self.rpc.call("getTransactionsForAddress", [address, cfg])
        txs, token = _page(res)
        # the meter counts the call at the method's 10 credits; full transactions cost 10 per 100 returned
        extra = max(1, math.ceil(len(txs) / PAGE)) * CREDITS_PER_100 - CREDITS_PER_100
        METER.add_credits(self.meter_tag, "getTransactionsForAddress", extra)
        self.coin_credits += CREDITS_PER_100 + extra
        self._coin_calls += 1
        return txs, token

    async def read(self, address: str, decode: Callable[[dict, int], tuple[list[list], int]], a: float, z: float,
                   max_calls: int | None = None) -> Span:
        """The address's trades from `a` to `z` (decode(tx, order) gives a transaction's rows), newest first from z
        until a page reaches before `a`, then on (OPEN_CALLS more at most) until a priced trade before `a` is found.
        Capped (not covered, and final: a second read would end the same) when the reads ran out before `a`, or found
        transactions before it but no trade to give the price standing at it."""
        max_calls = WINDOW_CALLS if max_calls is None else max_calls
        cfg: dict[str, Any] = {"transactionDetails": "full", "sortOrder": "desc", "limit": PAGE, "encoding": "json",
                               "maxSupportedTransactionVersion": 0, "commitment": "finalized",
                               "filters": {"blockTime": {"lt": int(math.floor(z)) + 1}, "status": "succeeded"}}
        sp = Span(covered=False)
        crossed = ended = False   # a page reached before `a`; the address's history ended
        extra = pos = 0
        token = None
        while True:
            if self._coin_calls >= COIN_CALLS or (not crossed and sp.calls >= max_calls) or extra >= OPEN_CALLS:
                break
            if token:
                cfg["paginationToken"] = token
            txs, token = await self._gtfa(address, cfg)
            sp.calls += 1
            extra += crossed
            for tx in txs:
                pos += 1
                ti = tx.get("transactionIndex")
                rows, skipped = decode(tx, int(ti) if isinstance(ti, int) else -pos)
                sp.skipped += skipped
                for r in rows:
                    if r[R_TS] >= a:
                        if r[R_TS] <= z:
                            sp.rows.append(r)
                    elif r[R_PX] > 0 and (sp.before is None or (r[R_SLOT], r[R_IDX]) > (sp.before[R_SLOT],
                                                                                        sp.before[R_IDX])):
                        sp.before = r
            crossed = crossed or bool(txs) and float(txs[-1].get("blockTime") or 0) < a
            if not txs or not token:
                ended = True   # nothing older: a price before `a` was never there to find
                break
            if crossed and sp.before is not None:
                break
        sp.capped = not (crossed or ended) or (crossed and sp.before is None and not ended)
        sp.covered = not sp.capped and not sp.skipped
        sp.rows.sort(key=lambda r: (r[R_SLOT], r[R_IDX]))
        return sp

    async def window(self, mint: str, a: float, z: float, g: float | None) -> Span:
        """The coin's trades from `a` to `z`: the curve's until the graduation `g` (its migration), the pool's after."""
        parts = []
        if g is None or a <= g:
            parts.append(await self.read(bonding_curve_address(mint), lambda tx, o: curve_rows(tx, mint, o), a,
                                         z if g is None else min(z, g)))
        if g is not None and z >= g:
            pool = canonical_pool(mint)
            sp = await self.read(pool, lambda tx, o: pool_rows(tx, pool, mint, o), max(a, g), z)
            if parts:
                sp.before = None   # the window opens on the curve: its standing trade is the curve's
            parts.append(sp)
        out = parts[0]
        for p in parts[1:]:
            out = out.join(p)
        return out

    async def agent_buys(self, mint: str, g: float, z: float) -> Span:
        """The buyback agent's buys from the graduation to `z`: its boost vault's spending (~31 transactions)."""
        pool = canonical_pool(mint)
        vault = boost_vault(pool)
        return await self.read(vault, lambda tx, o: agent_rows(tx, vault, pool, mint, o), g - 5.0, z)

    async def graduated_at(self, mint: str) -> float | None:
        """The migration's block time; None while the curve isn't complete. One getAccountInfo (1 credit), then for a
        complete curve its newest successful transactions until the migration (MigrateV2 that doesn't say "already
        migrated": later tries only log that)."""
        curve = bonding_curve_address(mint)
        res = await self.rpc.call("getAccountInfo", [curve, {"encoding": "base64", "commitment": "finalized"}])
        self.coin_credits += 1
        data = ((res or {}).get("value") or {}).get("data")
        try:
            raw = base64.b64decode(data[0]) if isinstance(data, list) and data else b""
        except (TypeError, ValueError):
            raw = b""
        if len(raw) <= 48:
            raise ChainError(f"curve account of {mint[:8]} unreadable")
        if not raw[48]:
            return None
        cfg: dict[str, Any] = {"transactionDetails": "full", "sortOrder": "desc", "limit": PAGE, "encoding": "json",
                               "maxSupportedTransactionVersion": 0, "commitment": "finalized",
                               "filters": {"blockTime": {"lt": int(self.clock()) + 1}, "status": "succeeded"}}
        for _ in range(MIGRATION_CALLS):
            txs, token = await self._gtfa(curve, cfg)
            for tx in txs:
                logs = [x for x in (tx.get("meta") or {}).get("logMessages") or [] if isinstance(x, str)]
                if any("Instruction: Migrate" in x for x in logs) and not any("already migrated" in x for x in logs):
                    return float(tx.get("blockTime") or 0) or None
            if not txs or not token:
                break
            cfg["paginationToken"] = token
        raise ChainError(f"the curve of {mint[:8]} is complete but its migration wasn't found")
