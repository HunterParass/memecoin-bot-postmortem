"""Real-time price for tokens we hold, read straight from the pool on-chain.

DexScreener prices come from an indexer and run a few seconds behind the chain. For an
exit that's a long time. A PumpSwap pool keeps its two reserves in token accounts owned
by the pool (the pool's associated token accounts), so one `getMultipleAccounts` call
returns the current reserves of every held pool at once: price = SOL reserve / token
reserve, liquidity = 2 x SOL reserve. It also shows a liquidity pull the moment it lands.

PumpSwap pools of graduated pump.fun coins also carry `virtual_quote_reserves` (an i128 in
lamports at byte 245 of the pool account; pump.fun's IDL): SOL that counts in the price but
isn't in the SOL account. It is how pump.fun's BOOST works (17.585 SOL on every pool checked on
Sept 30 2026), and ignoring it priced graduated coins 17% to 60%+ too low. The pool account is
read in the same call, and its virtual SOL is added to the SOL reserve. Since Sept 30 2026 it can
also be negative (pump.fun's NEGATIVE_VIRTUAL_QUOTE_RESERVES.md): the price is then below the
SOL account's, and pump.fun guarantees the sum is never negative.

Pools whose vaults aren't the pool's associated token accounts (Raydium, Meteora, ...)
fail verification once and stay on the normal price feed, until the coin's pool address changes.
A lookup that finds nothing at all (an RPC node a slot behind, just after the migration, or a
migration that lands late) is tried again instead: a few times quickly, then slowly.

Tokens still on pump.fun's bonding curve are priced from the curve account itself (virtual
reserves), which also says the moment the curve completes (graduation).
"""

from __future__ import annotations

import base64
import logging
import struct
import time
from dataclasses import dataclass
from typing import TYPE_CHECKING, Callable

from solders.pubkey import Pubkey

from ..constants import PUMP_AMM_PROGRAM, PUMP_CURVE_K, PUMP_PROGRAM, SOL_MINT, TOKEN_2022_PROGRAM, TOKEN_PROGRAM
from .solana_rpc import derive_ata, derive_pda

if TYPE_CHECKING:  # pragma: no cover
    from .solana_rpc import SolanaRpc

log = logging.getLogger(__name__)

# pump.fun's BOOST: the virtual SOL in every graduated coin's PumpSwap pool (Sept 30 and Oct 5 2026). The engine
# says when the pools of the coins we hold stop carrying it (Ideas #241).
POOL_BOOST_SOL = 17.585
# A pool whose accounts all read null is looked up again at most this often, this many times...
NULL_RETRY_S = 10.0
NULL_TRIES = 6
# ...and after that every NULL_SLOW_RETRY_S, for as long as the coin is held (Nov 15, research/PAPER_GAP_NOV15.md). It
# was never looked up again: a migration that landed more than ~50 s after the curve completed left the held coin
# without a pool price for good, so the hybrid never judged it, every paper sale failed ("no pool price") and after 30
# minutes the position was written off at zero, a graduate booked as a total loss. One request for all such coins.
NULL_SLOW_RETRY_S = 30.0


@dataclass
class PoolVaults:
    pool: str
    base_vault: str
    quote_vault: str


@dataclass
class PoolPrice:
    price_sol: float
    quote_sol: float     # SOL side of the pool, virtual SOL included (what the price is made of)
    base_tokens: float
    virtual_quote_sol: float = 0.0   # the part of quote_sol that is virtual (pump.fun's BOOST, less kept fees)
    supply_raw: int | None = None    # the mint's supply: pump.fun's buyback agent burns what it buys, so it falls
                                     # at each of its buys (Ideas #263)
    kept_fees_sol: float = 0.0       # protocol + creator fees waiting in the pool's SOL account (Oct 8 release)
    vault_sol: float | None = None   # SOL left in the pool's boost vault (read only with read_boost_vault; #393)

    @property
    def boost_sol(self) -> float:
        """The pool's BOOST: since pump.fun's Oct 8 release, fees kept in the pool are subtracted from its virtual
        SOL until swept, so the BOOST is the virtual SOL plus those fees (pump-public-docs,
        VIRTUAL_QUOTE_RESERVES_FEE_ADJUSTMENT.md)."""
        return self.virtual_quote_sol + self.kept_fees_sol


VIRTUAL_QUOTE_OFFSET = 245   # PumpSwap Pool: 8 discriminator, bump, index, 6 pubkeys, lp_supply, coin_creator, 2 flags
# appended Oct 8 after virtual_quote_reserves (i128), creator_fee_bps (u64) and two flags: protocol_fees, creator_fees
KEPT_FEES_OFFSET = 271


def pool_kept_fees_sol(acc: dict | None) -> float:
    """Protocol + creator fees a PumpSwap pool holds until they're swept (pump.fun's Oct 8 release); 0 for older
    pool accounts, other programs, or anything unreadable."""
    try:
        if not acc or acc.get("owner") != PUMP_AMM_PROGRAM:
            return 0.0
        raw = base64.b64decode(acc["data"][0])
        if len(raw) < KEPT_FEES_OFFSET + 16:
            return 0.0
        protocol, creator = struct.unpack_from("<QQ", raw, KEPT_FEES_OFFSET)
        return (protocol + creator) / 1e9
    except (KeyError, IndexError, TypeError, ValueError, struct.error):
        return 0.0


def pool_virtual_quote_sol(acc: dict | None) -> float | None:
    """The virtual SOL reserve of a pool account (from a getMultipleAccounts answer), with its sign (pump.fun
    allows negative values since Sept 30 2026): 0 for a pool of another program, None when the account is
    missing or can't be read (a price without it would be 17-60% too low)."""
    if not acc:
        return None
    if acc.get("owner") != PUMP_AMM_PROGRAM:
        return 0.0
    data = acc.get("data")
    if not isinstance(data, list) or not data or not isinstance(data[0], str):
        return None
    try:
        raw = base64.b64decode(data[0])
    except ValueError:
        return None
    if len(raw) < VIRTUAL_QUOTE_OFFSET + 16:
        return None
    return int.from_bytes(raw[VIRTUAL_QUOTE_OFFSET:VIRTUAL_QUOTE_OFFSET + 16], "little", signed=True) / 1e9


@dataclass
class CurvePrice:
    price_sol: float     # SOL per whole token
    v_sol: float         # virtual SOL reserves
    complete: bool       # the curve sold out: the coin graduated
    creator_fee_bps: int = 0   # a fee the creator set for this coin (0: pump.fun's default applies)
    mayhem: bool = False       # pump.fun's Mayhem mode (an AI agent trades it): the flag at byte 81


QUOTE_MINT_OFFSET = 83   # newer curves: complete at 48, then the creator (32 bytes) and two flags
MAYHEM_OFFSET = 81       # the first of the two flags (Oct 16: 1 on every Mayhem coin checked, 0 on the plain ones)
SOL_QUOTE_BYTES = (bytes(32), bytes(Pubkey.from_string(SOL_MINT)))   # pump.fun writes SOL as the zero address


def bonding_curve_address(mint: str) -> str:
    return derive_pda([b"bonding-curve", mint], PUMP_PROGRAM)


def canonical_pool(mint: str) -> str:
    """The PumpSwap pool pump.fun's migration creates for a SOL-quoted coin: index 0, created by pump.fun's
    pool-authority PDA. Nobody else can create it, so it can't be spoofed (Oct 12: 61/61 pump.fun API pool_address,
    30/30 graduated pools on-chain)."""
    auth = derive_pda([b"pool-authority", mint], PUMP_PROGRAM)
    return derive_pda([b"pool", (0).to_bytes(2, "little"), auth, mint, SOL_MINT], PUMP_AMM_PROGRAM)


PUMP_MINT_EXTENSIONS = {"metadataPointer", "tokenMetadata"}   # all create_v2 sets (Oct 12: 99/99 Token-2022 mints)


def mint_problem(acc: dict | None) -> str | None:
    """Why a jsonParsed mint account isn't a plain pump.fun mint (None if it is): SPL Token or Token-2022, mint and
    freeze authorities revoked, no extension beyond the metadata ones (no transfer fee/hook, permanent delegate,
    default-frozen accounts, ...). Unreadable fails closed."""
    if not acc:
        return "mint account not found"
    if acc.get("owner") not in (TOKEN_PROGRAM, TOKEN_2022_PROGRAM):
        return f"mint owned by {acc.get('owner')}"
    parsed = acc.get("data", {}).get("parsed") if isinstance(acc.get("data"), dict) else None
    if not isinstance(parsed, dict) or parsed.get("type") != "mint":
        return "mint account unreadable"
    info = parsed.get("info") or {}
    if info.get("mintAuthority"):
        return "mint authority not revoked"
    if info.get("freezeAuthority"):
        return "freeze authority set"
    extra = {str(e.get("extension")) for e in info.get("extensions") or [] if isinstance(e, dict)}
    extra -= PUMP_MINT_EXTENSIONS
    return f"Token-2022 extensions: {', '.join(sorted(extra))}" if extra else None


def decode_curve(data_b64: str) -> CurvePrice | None:
    """pump.fun bonding-curve account: 8-byte discriminator, then virtual token reserves, virtual SOL
    reserves, real token reserves, real SOL reserves, total supply (u64 each), complete (bool); newer
    curves then hold the creator, the Mayhem and cashback flags, the quote mint and a creator-set fee
    (u64 at byte 115; pump.fun's IDL). Only the standard curve (30 virtual SOL x 1.073B virtual tokens)
    quoted in SOL is priced."""
    try:
        raw = base64.b64decode(data_b64)
        v_tok, v_sol, _, _, _ = struct.unpack_from("<5Q", raw, 8)
        complete = bool(raw[48])
        fee = struct.unpack_from("<Q", raw, 115)[0] if len(raw) >= 123 else 0
        quote = raw[QUOTE_MINT_OFFSET:QUOTE_MINT_OFFSET + 32] if len(raw) >= QUOTE_MINT_OFFSET + 32 else bytes(32)
        mayhem = len(raw) > MAYHEM_OFFSET and raw[MAYHEM_OFFSET] == 1
    except (ValueError, struct.error, IndexError):
        return None
    v_tok, v_sol = v_tok / 1e6, v_sol / 1e9
    if complete:  # graduated: after the migration the reserves read zero, so there is no curve price
        return CurvePrice(v_sol / v_tok if v_tok > 0 else 0.0, v_sol, True, fee, mayhem)
    if v_tok <= 0 or quote not in SOL_QUOTE_BYTES or abs(v_tok * v_sol / PUMP_CURVE_K - 1) > 0.02:
        return None
    return CurvePrice(v_sol / v_tok, v_sol, False, fee, mayhem)


def nonstandard_curve(data_b64: str) -> bool:
    """Nov 23: a bonding-curve account that decodes whole and is, for good, not pump.fun's standard SOL curve (another
    quote mint, or reserves off the standard curve's constant product): decode_curve says None for it, and nothing a
    trade does can change either. A parse failure or an empty curve is never called non-standard."""
    try:
        raw = base64.b64decode(data_b64)
        v_tok, v_sol = struct.unpack_from("<2Q", raw, 8)
        if len(raw) < 49 or raw[48]:          # too short to read the flag, or complete (graduated): no verdict
            return False
        quote = raw[QUOTE_MINT_OFFSET:QUOTE_MINT_OFFSET + 32] if len(raw) >= QUOTE_MINT_OFFSET + 32 else bytes(32)
    except (ValueError, struct.error, IndexError, TypeError):
        return False
    v_tok, v_sol = v_tok / 1e6, v_sol / 1e9
    if v_tok <= 0 or v_sol <= 0:
        return False
    return quote not in SOL_QUOTE_BYTES or abs(v_tok * v_sol / PUMP_CURVE_K - 1) > 0.02


def _mint_supply(acc: dict | None) -> int | None:
    """The raw supply of a jsonParsed mint account (SPL Token or Token-2022), or None."""
    data = (acc or {}).get("data")
    info = ((data.get("parsed") or {}).get("info") or {}) if isinstance(data, dict) else {}
    try:
        return int(info["supply"])
    except (KeyError, TypeError, ValueError):
        return None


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
    def __init__(self, rpc: "SolanaRpc", clock: Callable[[], float] = time.monotonic) -> None:
        self.rpc = rpc
        self.clock = clock
        self.vaults: dict[str, PoolVaults] = {}           # mint -> its pool's vaults
        self.unsupported: dict[str, str] = {}             # mint -> the pool found not to be PumpSwap-style
        self.misses: dict[str, tuple[str, int, float]] = {}  # mint -> (pool, lookups that read null, time of the last)
        # Nov 9 (#393): also read each pool's boost vault in the same call (the vault-keyed sale; off, no change)
        self.read_boost_vault = False
        self.nonstandard: dict[str, float] = {}   # Nov 23: mint -> when its curve read as not the standard SOL one

    def _due(self, mint: str, pool: str, now: float) -> bool:
        """Whether the vaults of this (mint, pool) need looking up this round."""
        v = self.vaults.get(mint)
        if (v is not None and v.pool == pool) or self.unsupported.get(mint) == pool:
            return False
        miss = self.misses.get(mint)
        if miss is None or miss[0] != pool:
            return True
        return now - miss[2] >= (NULL_RETRY_S if miss[1] < NULL_TRIES else NULL_SLOW_RETRY_S)

    async def _discover(self, items: list[tuple[str, str]], now: float) -> None:
        """Find (and verify) the vaults of pools we haven't seen yet."""
        cands: list[tuple[str, str, list[str]]] = []
        addrs: list[str] = []
        for mint, pool in items:
            options = [derive_ata(pool, mint, TOKEN_PROGRAM), derive_ata(pool, mint, TOKEN_2022_PROGRAM),
                       derive_ata(pool, SOL_MINT, TOKEN_PROGRAM)]
            cands.append((mint, pool, options))
            addrs += options + [pool]
        accounts = await self.rpc.get_multiple_accounts_parsed(addrs)
        by_addr = dict(zip(addrs, accounts))
        for mint, pool, (base_a, base_b, quote) in cands:
            base = None
            for a in (base_a, base_b):
                _, m, owner = _token_amount(by_addr.get(a))
                if m == mint and owner == pool:
                    base = a
            _, qm, qowner = _token_amount(by_addr.get(quote))
            pool_acc = by_addr.get(pool)
            self.vaults.pop(mint, None)
            self.unsupported.pop(mint, None)
            if base is not None and qm == SOL_MINT and qowner == pool and (pool_acc or {}).get("owner") == PUMP_AMM_PROGRAM:
                self.vaults[mint] = PoolVaults(pool, base, quote)
                self.misses.pop(mint, None)
            elif any(by_addr.get(a) for a in (base_a, base_b, quote)) \
                    or (pool_acc and pool_acc.get("owner") != PUMP_AMM_PROGRAM):
                # the accounts are there, and they aren't a PumpSwap pool's vaults
                self.unsupported[mint] = pool
                self.misses.pop(mint, None)
                log.debug("no on-chain price for %s (pool %s is not a PumpSwap-style pool)", mint, pool)
            else:
                # nothing there yet (an RPC node a slot behind, just after the migration): look again shortly
                prev = self.misses.get(mint)
                tries = prev[1] + 1 if prev and prev[0] == pool else 1
                self.misses[mint] = (pool, tries, now)
                log.debug("pool %s of %s read empty (%d of %d)", pool, mint, tries, NULL_TRIES)

    async def prices(self, items: list[tuple[str, str]]) -> dict[str, PoolPrice]:
        """Current pool price for each (mint, pool). One RPC call for all of them."""
        now = self.clock()
        new = [(m, p) for m, p in items if self._due(m, p, now)]
        if new:
            await self._discover(new, now)
        live = [(m, v) for m, p in items if (v := self.vaults.get(m)) is not None and v.pool == p]
        if not live:
            return {}
        addrs = [a for m, v in live for a in (v.base_vault, v.quote_vault, v.pool, m)]
        boost = {}
        if self.read_boost_vault:   # one more account a pool in the same request (#393)
            from ..strategy.buyback_watch import boost_vault

            boost = {m: boost_vault(v.pool) for m, v in live}
            addrs += list(boost.values())
        accounts = await self.rpc.get_multiple_accounts_parsed(addrs)
        by_addr = dict(zip(addrs, accounts))
        out: dict[str, PoolPrice] = {}
        for mint, v in live:
            base, _, _ = _token_amount(by_addr.get(v.base_vault))
            quote, _, _ = _token_amount(by_addr.get(v.quote_vault))
            # no pool account, no price: without its virtual SOL the price would read far too low
            virtual = pool_virtual_quote_sol(by_addr.get(v.pool))
            # pump.fun prices against the SOL account plus the virtual SOL, which can be negative; it guarantees the
            # sum isn't, so a sum at or under zero is a misread and gets no price
            if base and base > 0 and quote is not None and virtual is not None and quote + virtual > 0:
                out[mint] = PoolPrice((quote + virtual) / base, quote + virtual, base, virtual,
                                      _mint_supply(by_addr.get(mint)), pool_kept_fees_sol(by_addr.get(v.pool)),
                                      _token_amount(by_addr.get(boost[mint]))[0] if mint in boost else None)
        return out

    async def curve_prices(self, mints: list[str]) -> dict[str, CurvePrice]:
        """Current bonding-curve price of each mint. One RPC call for all of them."""
        if not mints:
            return {}
        addrs = [bonding_curve_address(m) for m in mints]
        res = await self.rpc.call("getMultipleAccounts", [addrs, {"encoding": "base64", "commitment": "confirmed"}])
        out: dict[str, CurvePrice] = {}
        for mint, acc in zip(mints, (res or {}).get("value") or []):
            data = (acc or {}).get("data")
            if acc and acc.get("owner") == PUMP_PROGRAM and isinstance(data, list) and data:
                cp = decode_curve(data[0])
                if cp is not None:
                    out[mint] = cp
                else:
                    self._note_nonstandard(mint, data[0])
        return out

    def _note_nonstandard(self, mint: str, data_b64) -> None:
        """Nov 23: the chain answered for this coin with a curve that is for good not the standard SOL one; the
        scanner then doesn't read it again every minute (Engine._scan_curves). A record only, never raising."""
        try:
            if isinstance(data_b64, str) and nonstandard_curve(data_b64):
                if len(self.nonstandard) > 20_000:
                    self.nonstandard.clear()
                self.nonstandard[mint] = self.clock()
        except Exception as exc:
            log.debug("curve verdict for %s: %s", mint, exc)

    async def mint_problems(self, mints: list[str]) -> dict[str, str | None]:
        """mint_problem() of each mint, one RPC call."""
        accounts = await self.rpc.get_multiple_accounts_parsed(mints)
        return {m: mint_problem(a) for m, a in zip(mints, accounts)}

    def forget(self, mint: str) -> None:
        self.vaults.pop(mint, None)
        self.unsupported.pop(mint, None)
        self.misses.pop(mint, None)
