"""A coin's trades in a time window, read from the chain, for the decision paths (Nov 21; strategy/boost.py,
ShadowBook.decision_paths_once). pump.fun's trade list has refused the home PC since ~Oct 30, so every decision path
failed (`memebot doctor`, Nov 15: 807 kept, 0 complete). The chain holds every trade:

- the bonding curve's transactions until the migration: pump.fun's TradeEvent, priced after the trade from the curve's
  virtual reserves (the number pump.fun's list called priceSol);
- the canonical PumpSwap pool's after it: BuyEvent / SellEvent, priced after the trade from the trade's own amounts
  and the pool's token reserve before it. The pool's price carries its virtual SOL (pool_price.py), which these events
  don't hold, but constant product does without it: a buy of b tokens for q SOL (fees out) from B tokens leaves the
  price at q/b + (q + lp_fee)/(B - b), a sale at q/b - (q - lp_fee)/(B + b). The buyback agent's boost_buy_and_burn
  emits BoostBuyAndBurnEvent, which holds the pool's SOL, virtual SOL and tokens after the buy: priced exactly (as
  research/quote_boost_study.py does). Each event's token reserve is checked against the pool's token vault in the
  transaction's balances; a mismatch, or the pool's vaults moving like a trade with no event to say how, leaves the
  window not covered;
- the pool's boost vault: the agent's ~29 buys, so its whole run is one read.

All through Helius's getTransactionsForAddress, as data/chain_tape.py reads the tape: newest first from the window's
end with a blockTime filter, 100 full transactions a call (10 credits), until a page reaches before the window's start
(the trade standing then is the window's opening price). The filter goes straight to the moment, so a window weeks
old costs what today's does: the source reaches back as far as Helius's archive does (the whole chain).

What it costs. A busy pool's successful transactions are mostly an MEV bot's trade-less probes (CHAIN_CANDLES_NOV08:
97% of one sale minute; SALE_LANDING_NOV08: ~10 a second around the sale), so a pool's first 7 minutes in full cost
~300+ credits. The book reads the pool only around the moments its exits act on (boost.CHAIN_GRAD_WINDOW,
CHAIN_SALE_WINDOW): ~80-110 credits a graduate, ~20-30 a coin that never graduated. Paced so it can't push the month
over: a day's allowance of DAY_CREDITS at most, less when the month's course (the meter's projection, this recorder's
own last day taken out and its allowance put in for every day left) would pass PROJECTED_MAX of the budget; spread
through the day, no hour over HOUR_SHARE_X of its share, nothing while the meter is `tight`; a call cap a window and
a coin (journal kv "chain_paths", which `memebot doctor` shows). A refused read (rate limit, server error, a method the
plan lacks) pauses the reads HOLD_S and spends no try; only a coin's own problem (ChainError) does.
"""

from __future__ import annotations

import base64
import hashlib
import logging
import math
import struct
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable

from ..constants import PUMP_AMM_PROGRAM, SOL_MINT, TOKEN_PROGRAM
from ..utils.pressure import PRESSURE
from ..utils.usage import KV_KEY as USAGE_KEY
from ..utils.usage import METER, budget_tight, cycle_bounds, host_of, project
from .chain_candles import BUY_EVENT, SELL_EVENT
from .chain_tape import CREDITS_PER_100, TRADE_EVENT, _page, event_payloads
from .pool_price import bonding_curve_address, canonical_pool
from .solana_rpc import derive_ata, derive_pda

log = logging.getLogger(__name__)

BOOST_EVENT = hashlib.sha256(b"event:BoostBuyAndBurnEvent").digest()[:8]   # pump_amm's (pump-sdk 4.3.1's IDL)
PAGE = 100                  # full transactions a call: one call is 10 credits whatever it returns
DAY_CREDITS = 5_000         # a UTC day's most (~150k a month): with the bot's ~0.73M the month stays under ~0.88M
PROJECTED_MAX = 0.9         # the month's course (with this recorder at its allowance) stays under this share
PACE_AHEAD_S = 3600.0       # the day's allowance comes as the day goes, this much of it ahead
HOUR_SHARE_X = 2.0          # ...and no hour takes more than this many hours' worth: no catch-up bursts
HOLD_S = 300.0              # a refused read pauses the reads this long (no try spent)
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
    """This coin's own problem on the chain (an unreadable curve, a migration not found): it spends one of the coin's
    tries. Anything else a read raises is the RPC's (refused, rate-limited, down) and spends none."""


def boost_authority(pool: str) -> str:
    """The PDA ["boost_vault", pool]: it owns the boost vault, and the agent's buys name it as the buyer."""
    return derive_pda([b"boost_vault", pool], PUMP_AMM_PROGRAM)


def boost_vault(pool: str) -> str:
    """The pool's boost vault, the wrapped-SOL account of the PDA ["boost_vault", pool] (strategy/buyback_watch.py)."""
    return derive_ata(boost_authority(pool), SOL_MINT, TOKEN_PROGRAM)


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


def _head(tx: dict) -> tuple[int, float, str | None]:
    return int(tx.get("slot") or 0), float(tx.get("blockTime") or 0), _signature(tx)


def _u64(raw: bytes, at: int) -> int:
    return struct.unpack_from("<Q", raw, at)[0]


def _key(raw: bytes, at: int) -> str:
    from solders.pubkey import Pubkey

    return str(Pubkey.from_bytes(raw[at:at + 32]))


def curve_rows(tx: dict, mint: str, order: int) -> tuple[list[list], int, int]:
    """This coin's curve trades in one transaction (raw rows), how many of its trade events couldn't be read, and 0
    (nothing to check them against)."""
    slot, ts, sig = _head(tx)
    rows, skipped = [], 0
    for raw in event_payloads(tx):
        if raw[:8] != TRADE_EVENT:
            continue
        try:
            if len(raw) < 113:
                raise ValueError("short trade event")
            if _key(raw, 8) != mint:
                continue
            sol, tok = struct.unpack_from("<QQ", raw, 40)
            wallet = _key(raw, 57)
            v_sol, v_tok = struct.unpack_from("<QQ", raw, 97)
        except (ValueError, struct.error):
            skipped += 1
            continue
        price = (v_sol / LAMPORTS) / (v_tok / TOKEN_UNITS) if v_tok > 0 else 0.0
        fill = (sol / LAMPORTS) / (tok / TOKEN_UNITS) if tok > 0 else 0.0
        rows.append([slot, order * 64 + len(rows), ts, bool(raw[56]), sol / LAMPORTS, tok / TOKEN_UNITS, price, fill,
                     CURVE_PROGRAM, wallet, sig])
    return rows, skipped, 0


def _vault_move(tx: dict, pool: str, mint: str) -> bool:
    """The pool's two vaults moved the way a trade moves them (tokens out and SOL in, or the reverse): a fee sweep or a
    deposit doesn't."""
    pre, post = _balances(tx, "preTokenBalances", pool), _balances(tx, "postTokenBalances", pool)
    if mint not in pre or mint not in post or SOL_MINT not in pre or SOL_MINT not in post:
        return False
    db, dq = post[mint] - pre[mint], post[SOL_MINT] - pre[SOL_MINT]
    return db < 0 < dq or dq < 0 < db


def pool_rows(tx: dict, pool: str, mint: str, order: int, only_agent: bool = False) -> tuple[list[list], int, int]:
    """This pool's trades in one transaction (raw rows; with `only_agent`, the agent's buys only), how many couldn't be
    read, and how many said a token reserve the pool's vault didn't hold (each event's reserve before it is checked
    against the vault's balance before the transaction, moved by the events before it).

    The agent's boost_buy_and_burn emits two events for its one buy: the pool's BuyEvent (the buyer the PDA
    ["boost_vault", pool], the tokens and the reserve before) and then its BoostBuyAndBurnEvent (the same tokens
    burned, the pool's tokens after). Read as two buys, the second's reserve never matched the vault (every agent buy
    on chain since at least Oct 5: the doctor's "whose events didn't match the pool's vault", Nov 21). The pair is one
    trade: the BoostBuyAndBurnEvent is checked against the vault after the BuyEvent's buy and stands in its row (its
    price is exact)."""
    slot, ts, sig = _head(tx)
    rows, skipped, mismatched, named = [], 0, 0, False
    expect = _balances(tx, "preTokenBalances", pool).get(mint)
    twin: tuple[int, int, str, int | None] | None = None   # the last BuyEvent: (tokens, reserve, buyer, its row)
    agent: str | None = None
    for raw in event_payloads(tx):
        kind = raw[:8]
        if kind not in (BUY_EVENT, SELL_EVENT, BOOST_EVENT):
            continue
        try:
            if kind == BOOST_EVENT:   # mint 16, pool 80, authority 112, quote used 152, burned 160, virtual SOL 168
                #                       (i128), the pool's SOL after 184, its tokens after 192
                if len(raw) < 208:
                    raise ValueError("short agent event")
                if _key(raw, 80) != pool:
                    continue
                buy, wallet, quote, base = True, _key(raw, 112), _u64(raw, 152), _u64(raw, 160)
                virtual = int.from_bytes(raw[168:184], "little", signed=True)
                real_after, base_after = _u64(raw, 184), _u64(raw, 192)
                reserve = base_after + base
                price = ((real_after + virtual) / LAMPORTS) / (base_after / TOKEN_UNITS) \
                    if base_after > 0 and real_after + virtual > 0 else 0.0
                fill = (quote / LAMPORTS) / (base / TOKEN_UNITS) if base > 0 else 0.0
            else:                     # base 16, the pool's tokens before 48, quote 64, LP fee 80, user's quote 112,
                #                       pool 120, user 152
                if len(raw) < 184:
                    raise ValueError("short pool event")
                if _key(raw, 120) != pool:
                    continue
                buy = kind == BUY_EVENT
                base, reserve, quote, lp = _u64(raw, 16), _u64(raw, 48), _u64(raw, 64), _u64(raw, 80)
                user_quote = _u64(raw, 112) or quote
                wallet = _key(raw, 152)
                price = post_price(buy, base, quote, lp, reserve)
                fill = (user_quote / LAMPORTS) / (base / TOKEN_UNITS) if base > 0 else 0.0
        except (ValueError, struct.error):
            skipped += 1
            continue
        named = True
        same = False   # this BoostBuyAndBurnEvent is the BuyEvent just read: the same buy, by the agent's PDA
        if kind == BOOST_EVENT and twin is not None and twin[:2] == (base, reserve):
            agent = agent or boost_authority(pool)
            same = twin[2] == agent
        prev, twin = twin, None
        if expect is not None:
            if reserve != (expect + base if same else expect):   # the twin's buy has moved the vault already
                mismatched += 1
                expect = None   # the rest of this transaction can't be checked: nothing of it is read as a trade
                continue
            if not same:
                expect += -base if buy else base
        if kind == BUY_EVENT:
            twin = (base, reserve, wallet, None)
        if only_agent and kind != BOOST_EVENT:
            continue
        row = [slot, order * 64 + len(rows), ts, buy, quote / LAMPORTS, base / TOKEN_UNITS, price, fill, POOL_PROGRAM,
               wallet, sig]
        if same and prev is not None and prev[3] is not None:
            row[R_IDX] = rows[prev[3]][R_IDX]
            rows[prev[3]] = row   # one row for the one buy: the agent's (its exact price, its signer)
            continue
        if twin is not None:
            twin = (*twin[:3], len(rows))
        rows.append(row)
    if mismatched:
        rows = []
    if not named and not only_agent and _vault_move(tx, pool, mint):
        skipped += 1   # the pool traded with no event saying how: unreadable, not a quiet second
    return rows, skipped, mismatched


@dataclass
class Span:
    """One window's read: the trades from its start to its end in slot order, the last priced trade before its start,
    and whether it is covered: every transaction from the start on was returned (a page reached before it, or the
    address's history began after it), the price standing at the start was found where one is needed, no read cap was
    hit, and every trade event decoded and matched the pool's vault."""
    rows: list[list] = field(default_factory=list)
    before: list | None = None
    covered: bool = True
    capped: bool = False
    skipped: int = 0
    mismatched: int = 0
    calls: int = 0

    def join(self, other: "Span") -> "Span":
        return Span(sorted(self.rows + other.rows, key=lambda r: (r[R_SLOT], r[R_IDX])), self.before or other.before,
                    self.covered and other.covered, self.capped or other.capped, self.skipped + other.skipped,
                    self.mismatched + other.mismatched, self.calls + other.calls)


def _hour(now: float) -> str:
    return str(int(now // 3600 * 3600))


class ChainPaths:
    """The decision paths' reads from the chain through an async `rpc.call(method, params)` on a Helius endpoint (its
    own client: a page of 100 full transactions mustn't hold up the RPC that prices open positions)."""

    meter_tag = "rpc:dpath"
    source = SOURCE

    def __init__(self, rpc, store=None, day_credits: float = DAY_CREDITS, clock: Callable[[], float] = time.time):
        self.rpc, self.store, self.day_credits, self.clock = rpc, store, float(day_credits), clock
        self._state: dict[str, Any] = {}
        self._hold_until, self._hold_why = 0.0, None
        self.coin_credits = 0.0     # this coin's so far (begin() resets it)
        self._coin_calls = 0

    # --- pacing --------------------------------------------------------------------------------------------------

    def state(self, now: float) -> dict:
        """Today's (UTC) reads: {"day", "credits", "coins", "paused", "allowance", "hours": {hour: credits} over the
        last 24 h}, kept in the journal across restarts."""
        day = datetime.fromtimestamp(now, tz=timezone.utc).strftime("%Y-%m-%d")
        if self._state.get("day") != day:
            st = self._state or (self.store.kv_get(KV_KEY) if self.store is not None else None) or {}
            if st.get("day") != day:
                st = {"day": day, "credits": 0.0, "coins": 0, "paused": st.get("paused"),
                      "hours": {k: v for k, v in (st.get("hours") or {}).items() if float(k) > now - 86400}}
            st.setdefault("hours", {})
            self._state = st
        return self._state

    def _save(self) -> None:
        if self.store is not None:
            self.store.kv_set(KV_KEY, self._state)

    def _month(self, now: float) -> tuple[float, float, float] | None:
        """(budget, the month's projected credits, the billing month's end), None without a budget. A billing month the
        meter hasn't written yet (its first hour) is projected here at the last day's rate, as the meter will."""
        if self.store is None:
            return None
        start, end = cycle_bounds(now, METER.cycle_day)
        m = self.store.kv_get(USAGE_KEY) or {}
        budget = float(m.get("budget") or METER.budget or 0.0)
        if not budget:
            return None
        if m.get("start") == start:
            proj = float(m.get("projected") or 0.0)
        else:
            proj = project(self.store, {"start": start, "credits": 0.0, "metered_s": 0.0}, now, METER.cycle_day)[1]
        return budget, proj, end

    def allowance(self, now: float) -> float:
        """A day's credits now: DAY_CREDITS, or what keeps the month's course under PROJECTED_MAX of the budget with
        this recorder spending it every day left (its own last 24 h taken out of the projection, which runs at the
        last day's rate, so it isn't counted twice)."""
        day = self.day_credits
        mo = self._month(now)
        if mo is not None:
            budget, proj, end = mo
            days = max(1 / 24, (end - now) / 86400)
            mine = sum(v for k, v in self.state(now)["hours"].items() if float(k) > now - 86400)
            day = min(day, max(0.0, (PROJECTED_MAX * budget - (proj - mine * days)) / days))
        return day

    def hold(self, now: float, why: str, for_s: float = HOLD_S) -> None:
        """A refused read: the reads wait `for_s`, saying why (no coin's try is spent)."""
        self._hold_until, self._hold_why = now + for_s, why[:160]
        self.state(now)["paused"] = self._hold_why
        self._save()

    def paused(self, now: float) -> str | None:
        """Why the reads wait (None: they may go). Recording only: a path read a day late is the same path."""
        st = self.state(now)
        why, day = None, None
        host = host_of(getattr(self.rpc, "base_url", "") or "")
        if budget_tight():
            why = "the month's RPC budget is tight"
        elif host and PRESSURE.paused_s(host) > 0:
            # Nov 22 (utils/pressure.py): the node answered 429 just now; the scanner's and the exits' reads go first
            why = "the RPC node answered 429: background reads pause"
        elif now < self._hold_until:
            why = self._hold_why
        else:
            day = self.allowance(now)
            by_now = day * min(1.0, (now % 86400 + PACE_AHEAD_S) / 86400)
            if day <= 0:
                why = f"the month's RPC projection leaves nothing under {PROJECTED_MAX:.0%} of its budget"
            elif st["credits"] >= by_now:
                why = (f"today's {day:,.0f} credits are spent" if by_now >= day else
                       f"today's share so far is spent ({by_now:,.0f} of {day:,.0f} credits by now)")
            elif st["hours"].get(_hour(now), 0.0) >= HOUR_SHARE_X * day / 24:
                why = f"this hour's share is spent ({HOUR_SHARE_X * day / 24:,.0f} credits)"
        if why != st.get("paused") or (day is not None and round(day) != st.get("allowance")):
            st["paused"] = why
            if day is not None:
                st["allowance"] = round(day)
            self._save()
        return why

    def begin(self) -> None:
        self.coin_credits, self._coin_calls = 0.0, 0

    def end(self, now: float) -> float:
        """A coin's reads are over: its credits go on today's and this hour's counts. Returns them."""
        st = self.state(now)
        st["credits"] = round(st["credits"] + self.coin_credits, 1)
        st["coins"] = st.get("coins", 0) + 1
        h = st["hours"]
        h[_hour(now)] = round(h.get(_hour(now), 0.0) + self.coin_credits, 1)
        for k in [k for k in h if float(k) <= now - 86400]:
            del h[k]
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

    async def read(self, address: str, decode: Callable[[dict, int], tuple[list[list], int, int]], a: float, z: float,
                   max_calls: int | None = None, need_open: bool = False) -> Span:
        """The address's trades from `a` to `z` (decode(tx, order) gives a transaction's rows), newest first from z
        until a page reaches before `a`, then on (OPEN_CALLS more at most) until a priced trade before `a` is found.
        An empty page that still names a next one isn't the end of the history: the pages go on (counted). Capped (not
        covered, and final: a second read would end the same) when the reads ran out before `a`, found transactions
        before it but no trade to give the price standing at it, or (`need_open`) found no such trade at all."""
        max_calls = WINDOW_CALLS if max_calls is None else max_calls
        cfg: dict[str, Any] = {"transactionDetails": "full", "sortOrder": "desc", "limit": PAGE, "encoding": "json",
                               "maxSupportedTransactionVersion": 1, "commitment": "finalized",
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
                if (tx.get("meta") or {}).get("err") is not None:
                    continue   # a failed transaction traded nothing, whatever the filter let through
                ti = tx.get("transactionIndex")
                rows, skipped, mismatched = decode(tx, int(ti) if isinstance(ti, int) else -pos)
                sp.skipped += skipped
                sp.mismatched += mismatched
                for r in rows:
                    if r[R_TS] >= a:
                        if r[R_TS] <= z:
                            sp.rows.append(r)
                    elif r[R_PX] > 0 and (sp.before is None or (r[R_SLOT], r[R_IDX]) > (sp.before[R_SLOT],
                                                                                        sp.before[R_IDX])):
                        sp.before = r
            crossed = crossed or bool(txs) and float(txs[-1].get("blockTime") or 0) < a
            if not token:
                ended = True   # nothing older: a price before `a` was never there to find
                break
            if crossed and sp.before is not None:
                break
        sp.capped = (not (crossed or ended) or (crossed and sp.before is None and not ended)
                     or (need_open and sp.before is None))
        sp.covered = not sp.capped and not sp.skipped and not sp.mismatched
        sp.rows.sort(key=lambda r: (r[R_SLOT], r[R_IDX]))
        return sp

    async def window(self, mint: str, a: float, z: float, g: float | None, need_open: bool = False) -> Span:
        """The coin's trades from `a` to `z`: the curve's until the graduation `g` (its migration), the pool's after.
        `need_open`: the price standing at `a` must be found for the window to be covered."""
        parts = []
        if g is None or a <= g:
            parts.append(await self.read(bonding_curve_address(mint), lambda tx, o: curve_rows(tx, mint, o), a,
                                         z if g is None else min(z, g), need_open=need_open))
        if g is not None and z >= g:
            pool = canonical_pool(mint)
            sp = await self.read(pool, lambda tx, o: pool_rows(tx, pool, mint, o), max(a, g), z,
                                 need_open=need_open and not parts)
            if parts:
                sp.before = None   # the window opens on the curve: its standing trade is the curve's
            parts.append(sp)
        out = parts[0]
        for p in parts[1:]:
            out = out.join(p)
        return out

    async def agent_buys(self, mint: str, g: float, z: float) -> Span:
        """The buyback agent's buys from the graduation to `z`: its boost vault's transactions (~31), each buy read
        from its BoostBuyAndBurnEvent."""
        pool = canonical_pool(mint)
        return await self.read(boost_vault(pool), lambda tx, o: pool_rows(tx, pool, mint, o, only_agent=True),
                               g - 5.0, z)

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
                               "maxSupportedTransactionVersion": 1, "commitment": "finalized",
                               "filters": {"blockTime": {"lt": int(self.clock()) + 1}, "status": "succeeded"}}
        for _ in range(MIGRATION_CALLS):
            txs, token = await self._gtfa(curve, cfg)
            for tx in txs:
                if (tx.get("meta") or {}).get("err") is not None:
                    continue
                logs = [x for x in (tx.get("meta") or {}).get("logMessages") or [] if isinstance(x, str)]
                if any("Instruction: Migrate" in x for x in logs) and not any("already migrated" in x for x in logs):
                    return float(tx.get("blockTime") or 0) or None
            if not token:
                break
            cfg["paginationToken"] = token
        raise ChainError(f"the curve of {mint[:8]} is complete but its migration wasn't found")
