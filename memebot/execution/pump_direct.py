"""pump.fun's own trade instructions, built here (Ideas #86 revisited, Nov 8 2026; research/COSTS_CUT_NOV08.md).

A prototype, not on the live path: the curve `buy` / `buy_exact_sol_in` and the PumpSwap `sell`, assembled into one
v0 transaction without Jupiter's router. Jupiter's /build is already fee-free, so this saves no fee; what it saves is
the router's wrapper (fewer compute units and accounts), the SOL wrapping a Jupiter curve buy needs, and a third
party's API on the sale's path. Account layouts: @pump-fun/pump-sdk 4.3.1 (its IDLs and its own builders' remaining
accounts), checked against live transactions of Nov 8 (tests/test_pump_direct.py). Nothing here signs or sends.
"""

from __future__ import annotations

import base64
import struct
from dataclasses import dataclass

from solders.compute_budget import set_compute_unit_limit, set_compute_unit_price
from solders.hash import Hash
from solders.instruction import AccountMeta, Instruction
from solders.message import MessageV0
from solders.pubkey import Pubkey
from solders.signature import Signature
from solders.transaction import VersionedTransaction

from ..constants import (
    ASSOCIATED_TOKEN_PROGRAM,
    PUMP_AMM_PROGRAM,
    PUMP_PROGRAM,
    SOL_MINT,
    TOKEN_2022_PROGRAM,
    TOKEN_PROGRAM,
)
from ..data.solana_rpc import derive_ata, derive_pda
from .route_build import SYSTEM_PROGRAM, TOK_CLOSE_ACCOUNT, _anchor, check_route

FEE_PROGRAM = "pfeeUxB6jkeY1Hxd7CsFCAjcbHA9rWtchMGdZ6VojVZ"
DEFAULT_PUBKEY = "11111111111111111111111111111111"
# PDAs the programs share: pump.fun's Global, its event authority and volume accumulator, PumpSwap's GlobalConfig and
# event authority, each program's FeeConfig in the fee program (seeds ["fee_config", <that program id>])
PUMP_GLOBAL = derive_pda([b"global"], PUMP_PROGRAM)
PUMP_EVENT_AUTHORITY = derive_pda([b"__event_authority"], PUMP_PROGRAM)
PUMP_GLOBAL_VOLUME = derive_pda([b"global_volume_accumulator"], PUMP_PROGRAM)
PUMP_FEE_CONFIG = derive_pda([b"fee_config", PUMP_PROGRAM], FEE_PROGRAM)
AMM_GLOBAL_CONFIG = derive_pda([b"global_config"], PUMP_AMM_PROGRAM)
AMM_EVENT_AUTHORITY = derive_pda([b"__event_authority"], PUMP_AMM_PROGRAM)
AMM_FEE_CONFIG = derive_pda([b"fee_config", PUMP_AMM_PROGRAM], FEE_PROGRAM)
# pump.fun's eight buyback vaults (fee program PDAs); every trade names one, the SDK picks it at random
BUYBACK_VAULTS = tuple(derive_pda([b"buyback-vault", bytes([i])], FEE_PROGRAM) for i in range(8))
IX_BUY, IX_BUY_EXACT_SOL, IX_SELL = _anchor("buy"), _anchor("buy_exact_sol_in"), _anchor("sell")
CURVE_FEE_BPS = 125            # 95 protocol + 30 creator on the bonding curve (pump.fun/docs/fees; live Nov 8)
CURVE_ACCOUNT_LEN, POOL_ACCOUNT_LEN, GLOBAL_LEN, CONFIG_LEN = 166, 245, 386, 313


class DirectBuildError(ValueError):
    pass


@dataclass
class CurveState:
    mint: str
    creator: str
    complete: bool
    virtual_sol: int       # lamports
    virtual_tokens: int    # raw (6 decimals)
    real_tokens: int
    cashback: bool

    def tokens_for_sol(self, sol_in: int) -> int:
        """Tokens `sol_in` lamports buy (its 1.25% fee comes out of it first), as the program computes them."""
        net = sol_in * 10_000 // (10_000 + CURVE_FEE_BPS)
        out = self.virtual_tokens - (self.virtual_sol * self.virtual_tokens) // (self.virtual_sol + net)
        return max(0, min(out, self.real_tokens))

    def sol_for_tokens(self, tokens: int) -> int:
        """SOL (before the 1.25% fee) `tokens` cost, rounded up: the `buy` instruction's max_sol_cost base."""
        if tokens >= self.virtual_tokens:
            raise DirectBuildError("more tokens than the curve holds")
        k = self.virtual_sol * self.virtual_tokens
        return -(-k // (self.virtual_tokens - tokens)) - self.virtual_sol


@dataclass
class PoolState:
    pool: str
    base_mint: str
    quote_mint: str
    base_vault: str
    quote_vault: str
    coin_creator: str
    cashback: bool


def decode_curve_state(mint: str, raw: bytes) -> CurveState:
    """BondingCurve (pump-sdk 4.3.1): reserves at 8-48, complete 48, creator 49, Mayhem 81, cashback 82."""
    if len(raw) < CURVE_ACCOUNT_LEN:
        raise DirectBuildError(f"bonding curve account is {len(raw)} bytes, expected {CURVE_ACCOUNT_LEN}")
    v_tok, v_sol, r_tok = struct.unpack_from("<3Q", raw, 8)
    return CurveState(mint, str(Pubkey.from_bytes(raw[49:81])), bool(raw[48]), v_sol, v_tok, r_tok, raw[82] == 1)


def decode_pool_state(pool: str, raw: bytes) -> PoolState:
    """PumpSwap Pool: creator 11, base/quote/lp mints 43/75/107, vaults 139/171, coin_creator 211, cashback 244."""
    if len(raw) < POOL_ACCOUNT_LEN:
        raise DirectBuildError(f"pool account is {len(raw)} bytes, expected at least {POOL_ACCOUNT_LEN}")
    key = lambda off: str(Pubkey.from_bytes(raw[off:off + 32]))
    return PoolState(pool, key(43), key(75), key(139), key(171), key(211), raw[244] == 1)


def global_fee_recipients(raw: bytes) -> list[str]:
    """pump.fun's Global: fee_recipients[7] at 162, then reserved_fee_recipient at 483 (what pump.fun's own app
    names). A curve trade must name one of these; the legacy fee_recipient field at 41 is refused (NotAuthorized,
    simulated Nov 8)."""
    if len(raw) < GLOBAL_LEN:
        raise DirectBuildError(f"Global account is {len(raw)} bytes, expected at least {GLOBAL_LEN}")
    out = [str(Pubkey.from_bytes(raw[o:o + 32])) for o in range(162, 386, 32)]
    if len(raw) >= 515:
        out.append(str(Pubkey.from_bytes(raw[483:515])))
    return [k for k in dict.fromkeys(out) if k != DEFAULT_PUBKEY]


def global_whitelist(raw: bytes) -> str | None:
    """Global.whitelist_pda (at 451): the one account whose curve trades pay no fee (live Nov 8: its buys and sells
    carried fee 0 while every other trade paid 95 + 30 bps). Informational: nobody else can use it."""
    return str(Pubkey.from_bytes(raw[451:483])) if len(raw) >= 483 else None


def config_protocol_fee_recipients(raw: bytes) -> list[str]:
    """PumpSwap's GlobalConfig: protocol_fee_recipients[8] at 57. A pool trade must name one."""
    if len(raw) < CONFIG_LEN:
        raise DirectBuildError(f"GlobalConfig account is {len(raw)} bytes, expected at least {CONFIG_LEN}")
    out = [str(Pubkey.from_bytes(raw[o:o + 32])) for o in range(57, 313, 32)]
    return [k for k in dict.fromkeys(out) if k != DEFAULT_PUBKEY]


def _meta(key: str, writable: bool = False, signer: bool = False) -> AccountMeta:
    return AccountMeta(Pubkey.from_string(key), signer, writable)


def _ix(program: str, metas: list[AccountMeta], data: bytes) -> Instruction:
    return Instruction(Pubkey.from_string(program), data, metas)


def curve_buy_ix(user: str, curve: CurveState, token_program: str, fee_recipient: str, buyback_vault: str,
                 amount: int, limit: int, exact_sol: bool = False, track_volume: bool = False) -> Instruction:
    """pump.fun `buy` (amount = tokens out, limit = max SOL in) or, with `exact_sol`, `buy_exact_sol_in` (amount =
    SOL in, limit = min tokens out). The two share their 16 accounts; the SDK's two remaining accounts follow. The
    SOL leaves the wallet itself: no wrapped-SOL account, unlike the v3 trades and Jupiter's route."""
    if curve.complete:
        raise DirectBuildError("the curve is complete: trade the pool")
    if buyback_vault not in BUYBACK_VAULTS:
        raise DirectBuildError("not one of pump.fun's buyback vaults")
    bonding_curve = derive_pda([b"bonding-curve", curve.mint], PUMP_PROGRAM)
    metas = [
        _meta(PUMP_GLOBAL),
        _meta(fee_recipient, writable=True),
        _meta(curve.mint),
        _meta(bonding_curve, writable=True),
        _meta(derive_ata(bonding_curve, curve.mint, token_program), writable=True),
        _meta(derive_ata(user, curve.mint, token_program), writable=True),
        _meta(user, writable=True, signer=True),
        _meta(SYSTEM_PROGRAM),
        _meta(token_program),
        _meta(derive_pda([b"creator-vault", curve.creator], PUMP_PROGRAM), writable=True),
        _meta(PUMP_EVENT_AUTHORITY),
        _meta(PUMP_PROGRAM),
        _meta(PUMP_GLOBAL_VOLUME),
        _meta(derive_pda([b"user_volume_accumulator", user], PUMP_PROGRAM), writable=True),
        _meta(PUMP_FEE_CONFIG),
        _meta(FEE_PROGRAM),
        # remaining accounts, as the SDK's getBuyInstructionInternal passes them
        _meta(derive_pda([b"bonding-curve-v2", curve.mint], PUMP_PROGRAM)),
        _meta(buyback_vault, writable=True),
    ]
    disc = IX_BUY_EXACT_SOL if exact_sol else IX_BUY
    # OptionBool track_volume, OptionBool partial_fill (one byte each, as the SDK encodes them)
    data = disc + struct.pack("<QQ", amount, limit) + bytes([1 if track_volume else 0, 0])
    return _ix(PUMP_PROGRAM, metas, data)


def pool_sell_ix(user: str, pool: PoolState, token_program: str, protocol_fee_recipient: str, buyback_vault: str,
                 base_in: int, min_quote_out: int) -> Instruction:
    """PumpSwap `sell`: base_in raw tokens for at least min_quote_out lamports of wrapped SOL into the user's wSOL
    account (which must exist: wsol_setup_ixs). 21 IDL accounts, then the SDK's remaining accounts."""
    if pool.quote_mint != SOL_MINT:
        raise DirectBuildError("not a SOL-quoted pool")
    if buyback_vault not in BUYBACK_VAULTS:
        raise DirectBuildError("not one of pump.fun's buyback vaults")
    metas = [
        _meta(pool.pool, writable=True),
        _meta(user, writable=True, signer=True),
        _meta(AMM_GLOBAL_CONFIG),
        _meta(pool.base_mint),
        _meta(SOL_MINT),
        _meta(derive_ata(user, pool.base_mint, token_program), writable=True),
        _meta(derive_ata(user, SOL_MINT), writable=True),
        _meta(pool.base_vault, writable=True),
        _meta(pool.quote_vault, writable=True),
        _meta(protocol_fee_recipient),
        _meta(derive_ata(protocol_fee_recipient, SOL_MINT), writable=True),
        _meta(token_program),
        _meta(TOKEN_PROGRAM),
        _meta(SYSTEM_PROGRAM),
        _meta(ASSOCIATED_TOKEN_PROGRAM),
        _meta(AMM_EVENT_AUTHORITY),
        _meta(PUMP_AMM_PROGRAM),
    ]
    vault_authority = derive_pda([b"creator_vault", pool.coin_creator], PUMP_AMM_PROGRAM)
    metas += [_meta(derive_ata(vault_authority, SOL_MINT), writable=True), _meta(vault_authority),
              _meta(AMM_FEE_CONFIG), _meta(FEE_PROGRAM)]
    if pool.cashback:
        acc = derive_pda([b"user_volume_accumulator", user], PUMP_AMM_PROGRAM)
        metas += [_meta(derive_ata(acc, SOL_MINT), writable=True), _meta(acc, writable=True)]
    if pool.coin_creator != DEFAULT_PUBKEY:
        metas.append(_meta(derive_pda([b"pool-v2", pool.base_mint], PUMP_AMM_PROGRAM)))
    metas += [_meta(buyback_vault), _meta(derive_ata(buyback_vault, SOL_MINT), writable=True)]
    return _ix(PUMP_AMM_PROGRAM, metas, IX_SELL + struct.pack("<QQ", base_in, min_quote_out))


def create_ata_ix(payer: str, owner: str, mint: str, token_program: str) -> Instruction:
    """Associated-token CreateIdempotent: a no-op when the account exists."""
    metas = [_meta(payer, writable=True, signer=True), _meta(derive_ata(owner, mint, token_program), writable=True),
             _meta(owner), _meta(mint), _meta(SYSTEM_PROGRAM), _meta(token_program)]
    return _ix(ASSOCIATED_TOKEN_PROGRAM, metas, bytes([1]))


def close_account_ix(account: str, owner: str, token_program: str = TOKEN_PROGRAM) -> Instruction:
    """SPL CloseAccount: the account's lamports (its rent, and wrapped SOL) go back to the owner."""
    metas = [_meta(account, writable=True), _meta(owner, writable=True), _meta(owner, signer=True)]
    return _ix(token_program, metas, bytes([TOK_CLOSE_ACCOUNT]))


def compute_budget_ixs(compute_units: int, priority_fee_sol: float) -> list[Instruction]:
    """The same budget route_build.assemble sets: the limit, and a price that pays `priority_fee_sol` in total."""
    price = int(max(0.0, priority_fee_sol) * 1e15 / compute_units)
    return [set_compute_unit_limit(compute_units), set_compute_unit_price(price)]


@dataclass
class DirectSwap:
    message: MessageV0
    swap_at: int        # the trade instruction's index
    in_amount: int
    min_out: int

    def unsigned_b64(self) -> str:
        n = self.message.header.num_required_signatures
        return base64.b64encode(bytes(VersionedTransaction.populate(self.message, [Signature.default()] * n))).decode()


def _compile(payer: str, ixs: list[Instruction], blockhash: str) -> MessageV0:
    return MessageV0.try_compile(Pubkey.from_string(payer), ixs, [], Hash.from_string(blockhash))


def buy_transaction(payer: str, curve: CurveState, token_program: str, fee_recipient: str, buyback_vault: str,
                    sol_in: int, slippage_bps: int, blockhash: str, compute_units: int, priority_fee_sol: float,
                    exact_sol: bool = True, track_volume: bool = False) -> DirectSwap:
    """One transaction: budget, our token account (idempotent), the buy. `exact_sol`: spend `sol_in` for at least
    the quote less `slippage_bps`; otherwise `buy` the quoted tokens for at most `sol_in` x (1 + slippage)."""
    quote = curve.tokens_for_sol(sol_in)
    if quote <= 0:
        raise DirectBuildError("the curve quotes no tokens for that amount")
    if exact_sol:
        amount, limit = sol_in, quote * (10_000 - slippage_bps) // 10_000
        max_in, min_out = sol_in, limit
    else:
        amount, limit = quote, sol_in * (10_000 + slippage_bps) // 10_000
        max_in, min_out = limit, quote
    ixs = compute_budget_ixs(compute_units, priority_fee_sol)
    ixs.append(create_ata_ix(payer, payer, curve.mint, token_program))
    swap_at = len(ixs)
    ixs.append(curve_buy_ix(payer, curve, token_program, fee_recipient, buyback_vault, amount, limit, exact_sol,
                            track_volume))
    msg = _compile(payer, ixs, blockhash)
    # the same guard every /build route passes before signing (fail-closed on anything it doesn't know)
    check_route(msg, [], payer, (SOL_MINT, curve.mint), swap_at=swap_at, max_in=max_in, min_out=min_out)
    return DirectSwap(msg, swap_at, max_in, min_out)


def sell_transaction(payer: str, pool: PoolState, token_program: str, protocol_fee_recipient: str,
                     buyback_vault: str, base_in: int, min_quote_out: int, blockhash: str, compute_units: int,
                     priority_fee_sol: float, close_token_account: bool = False) -> DirectSwap:
    """One transaction: budget, our wrapped-SOL account (idempotent), the sale, the wSOL account closed back to us
    (its SOL unwrapped), and with `close_token_account` the emptied coin account too (its rent back at once,
    instead of a separate transaction after the exit: Ideas #273)."""
    ixs = compute_budget_ixs(compute_units, priority_fee_sol)
    ixs.append(create_ata_ix(payer, payer, SOL_MINT, TOKEN_PROGRAM))
    swap_at = len(ixs)
    ixs.append(pool_sell_ix(payer, pool, token_program, protocol_fee_recipient, buyback_vault, base_in, min_quote_out))
    ixs.append(close_account_ix(derive_ata(payer, SOL_MINT), payer))
    if close_token_account:
        ixs.append(close_account_ix(derive_ata(payer, pool.base_mint, token_program), payer, token_program))
    msg = _compile(payer, ixs, blockhash)
    check_route(msg, [], payer, (pool.base_mint, SOL_MINT), swap_at=swap_at, max_in=base_in, min_out=min_quote_out)
    return DirectSwap(msg, swap_at, base_in, min_quote_out)


def token_program_of(mint_owner: str) -> str:
    """The token program a mint belongs to (its account's owner)."""
    if mint_owner not in (TOKEN_PROGRAM, TOKEN_2022_PROGRAM):
        raise DirectBuildError(f"mint owned by {mint_owner}, not a token program")
    return mint_owner
