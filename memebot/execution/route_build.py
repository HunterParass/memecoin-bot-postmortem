"""Swaps from Jupiter's fee-free router (Ideas #86): cheaper than PumpPortal and Jupiter's /order.

PumpPortal charges 0.5% of every bonding-curve trade, and Jupiter's /order a platform fee (10 bps on the
coins tested Sept 29; its docs say 50 bps for tokens under a day old). Jupiter's /swap/v2/build charges
nothing: it returns the route's instructions (pump.fun's bonding curve, PumpSwap and every other DEX
Jupiter routes) and the bot turns them into a transaction itself: its own compute budget and priority
fee, then Jupiter's setup, swap and cleanup instructions, signed here and sent through our RPC. That is
~1 point a round trip without hand-building pump.fun's instructions, which change often (Jupiter keeps
up with them).

The transaction is checked before it is signed: only our wallet signs, every instruction belongs to a
program a swap needs, and none of the plain System / SPL Token / ATA instructions around the swap sends our
SOL, our tokens or an account's rent to anyone but us (check_route). The executor then simulates it like
any other (#133) before sending.
"""

from __future__ import annotations

import base64
import hashlib
from dataclasses import dataclass

from solders.address_lookup_table_account import AddressLookupTableAccount
from solders.compute_budget import set_compute_unit_limit, set_compute_unit_price
from solders.hash import Hash
from solders.instruction import AccountMeta, Instruction
from solders.message import MessageV0
from solders.pubkey import Pubkey
from solders.signature import Signature
from solders.transaction import VersionedTransaction

from ..constants import (ASSOCIATED_TOKEN_PROGRAM, PUMP_AMM_PROGRAM, PUMP_PROGRAM, SOL_MINT, TOKEN_2022_PROGRAM,
                         TOKEN_PROGRAM)

COMPUTE_BUDGET = "ComputeBudget111111111111111111111111111111"
SYSTEM_PROGRAM = "11111111111111111111111111111111"
JUPITER_V6 = "JUP6LkbZbjS1jKKwapdHNy74zcZ3tLUZoi5QNyVTaV4"
MEMO_PROGRAMS = {"MemoSq4gqABAXKb96qnH8TysNcWxMyWCqXgDLGmfcHr", "Memo1UhkJRfHyvLMcVucJwxXeuD728EqVDDwQDxFMNo"}
POOL_PROGRAMS = {PUMP_PROGRAM, PUMP_AMM_PROGRAM}   # pump.fun's bonding curve and PumpSwap
# The programs a Jupiter swap may call. Anything else is refused before signing.
SWAP_PROGRAMS = {
    JUPITER_V6,                    # Jupiter aggregator v6 (the /build route's swap instruction)
    ASSOCIATED_TOKEN_PROGRAM,      # associated token accounts
    TOKEN_PROGRAM,                 # SPL Token
    TOKEN_2022_PROGRAM,            # Token-2022
    SYSTEM_PROGRAM,                # System (wrapping SOL, account rent)
    COMPUTE_BUDGET,
    *POOL_PROGRAMS,
    *MEMO_PROGRAMS,
}
# The only System and SPL Token instructions a swap's setup and cleanup need. A Token instruction is its first
# data byte (the same in Token-2022); a System one a little-endian u32.
SYS_CREATE_ACCOUNT, SYS_TRANSFER = 0, 2
TOK_TRANSFER, TOK_CLOSE_ACCOUNT, TOK_TRANSFER_CHECKED, TOK_SYNC_NATIVE = 3, 9, 12, 17
TOKEN_OP_NAMES = {4: "Approve", 6: "SetAuthority", 7: "MintTo", 8: "Burn", 13: "ApproveChecked", 15: "BurnChecked"}


def _anchor(name: str) -> bytes:
    return hashlib.sha256(f"global:{name}".encode()).digest()[:8]


# pump.fun / PumpSwap trades (Anchor discriminators): one called directly must trade the order's own coin
POOL_TRADES = {_anchor(n) for n in ("buy", "sell", "buy_exact_sol_in", "buy_exact_quote_in")}
# ...the ones that spend SOL for the coin (pump.fun's curve; PumpSwap's canonical pools, the coin as base and SOL as
# quote): only a buy order may carry one, and only a sale order a `sell` (fix review, Oct 15: the amounts were
# checked without the direction, so a sale's token budget could stand in for a buy's SOL limit)
POOL_BUYS = {_anchor(n) for n in ("buy", "buy_exact_sol_in", "buy_exact_quote_in")}
# the only other pump.fun instructions a route may carry: our own volume account (create_pool, deposit, withdraw,
# create, set_creator... could put our tokens in someone's pool or make us pay for theirs)
POOL_SETUP = {_anchor(n) for n in ("init_user_volume_accumulator", "sync_user_volume_accumulator")}
# Jupiter v6's exact-in swaps (jup-ag/jupiter-cpi idl.json). Both end in in_amount u64, quoted_out_amount u64,
# slippage_bps u16, platform_fee_bps u8: what the program enforces on-chain, whatever the JSON says.
JUP_ROUTE, JUP_SHARED = _anchor("route"), _anchor("shared_accounts_route")
# Their v2 (the program's on-chain IDL; what /build returns since ~Oct 2026, found by the fork rehearsal, Ideas #311):
# the amounts come first (after shared's u8 id): in_amount u64, quoted_out_amount u64, slippage_bps u16,
# platform_fee_bps u16, positive_slippage_bps u16 (a share of any output above the quote), then the route plan
JUP_ROUTE_V2, JUP_SHARED_V2 = _anchor("route_v2"), _anchor("shared_accounts_route_v2")
JUP_V2_AT = {JUP_ROUTE_V2: 8, JUP_SHARED_V2: 9}
# (authority, our source, our destination) account positions in each
JUP_ACCOUNTS = {JUP_ROUTE: (1, 2, 3), JUP_SHARED: (2, 3, 6), JUP_ROUTE_V2: (0, 1, 2), JUP_SHARED_V2: (1, 2, 5)}
# the optional destination_token_account of the non-shared routes (the program id stands for None)
JUP_DEST = {JUP_ROUTE: 4, JUP_ROUTE_V2: 7}


class BuildError(ValueError):
    pass


class UnsafeRoute(BuildError):
    """A route that calls a program we don't know or could send our funds elsewhere: never signed."""


@dataclass
class BuiltSwap:
    message: MessageV0
    in_amount: int
    out_amount: int
    min_out: int
    route: list[str]
    price_impact_pct: float | None
    last_valid_block_height: int | None

    def unsigned_b64(self) -> str:
        """The transaction with an empty signature, for simulating without a key (sigVerify off)."""
        n = self.message.header.num_required_signatures
        return base64.b64encode(bytes(VersionedTransaction.populate(self.message, [Signature.default()] * n))).decode()


def _ix(d: dict) -> Instruction:
    program = d["programId"]
    if program not in SWAP_PROGRAMS:
        raise UnsafeRoute(f"unexpected program {program} in the route")
    metas = [AccountMeta(Pubkey.from_string(a["pubkey"]), bool(a["isSigner"]), bool(a["isWritable"]))
             for a in d.get("accounts") or []]
    return Instruction(Pubkey.from_string(program), base64.b64decode(d.get("data") or ""), metas)


def _blockhash(meta: dict | None) -> Hash:
    bh = (meta or {}).get("blockhash")
    if isinstance(bh, list):
        return Hash(bytes(bh))
    if isinstance(bh, str):
        return Hash.from_string(bh)
    raise BuildError("no blockhash in the build response")


def assemble(build: dict, payer: str, compute_units: int, priority_fee_sol: float,
             mints: tuple[str, ...] = (), max_in: int | None = None) -> BuiltSwap:
    """One v0 transaction message from a /build response. Jupiter's compute budget is replaced by ours:
    `compute_units` as the limit and a price that pays `priority_fee_sol` in total. `mints`: the order's
    input and output mints (check_route). Raises UnsafeRoute for a route that must not be signed."""
    if not isinstance(build, dict) or not build.get("swapInstruction"):
        err = (build or {}).get("error") if isinstance(build, dict) else None
        raise BuildError(f"no route: {err or build!r}"[:200])
    price = int(max(0.0, priority_fee_sol) * 1e15 / compute_units)   # micro-lamports per compute unit
    ixs = [set_compute_unit_limit(compute_units), set_compute_unit_price(price)]
    extra = [d for d in (build.get("setupInstructions") or []) if d.get("programId") != COMPUTE_BUDGET]
    ixs += [_ix(d) for d in extra]   # a second compute budget would make the transaction invalid
    swap_at = len(ixs)
    ixs.append(_ix(build["swapInstruction"]))
    if build.get("cleanupInstruction"):
        ixs.append(_ix(build["cleanupInstruction"]))
    ixs += [_ix(d) for d in (build.get("otherInstructions") or []) if d.get("programId") != COMPUTE_BUDGET]
    if build.get("tipInstruction"):
        raise BuildError("the route carries a tip; build without tipAmount")
    alts = [AddressLookupTableAccount(Pubkey.from_string(k), [Pubkey.from_string(a) for a in v])
            for k, v in (build.get("addressesByLookupTableAddress") or {}).items()]
    me = Pubkey.from_string(payer)
    msg = MessageV0.try_compile(me, ixs, alts, _blockhash(build.get("blockhashWithMetadata")))
    signers = list(msg.account_keys)[:msg.header.num_required_signatures]
    if signers != [me]:
        raise BuildError(f"the route needs other signers: {[str(s) for s in signers]}")
    min_out = int(build.get("otherAmountThreshold") or 0)
    # the compiled message: exactly what would be signed
    check_route(msg, alts, payer, mints, swap_at=swap_at, max_in=max_in, min_out=min_out)
    impact = build.get("priceImpactPct")
    try:
        impact_pct = abs(float(impact)) * 100.0 if impact is not None else None   # a decimal ratio
    except (TypeError, ValueError):
        impact_pct = None
    return BuiltSwap(
        message=msg,
        in_amount=int(build.get("inAmount") or 0),
        out_amount=int(build.get("outAmount") or 0),
        min_out=min_out,
        route=[(r.get("swapInfo") or {}).get("label") or "?" for r in build.get("routePlan") or []],
        price_impact_pct=impact_pct,
        last_valid_block_height=(build.get("blockhashWithMetadata") or {}).get("lastValidBlockHeight"),
    )


ATA_PROGRAM = ASSOCIATED_TOKEN_PROGRAM
TOKEN_PROGRAMS = (TOKEN_PROGRAM, TOKEN_2022_PROGRAM)


def _resolve(msg: MessageV0, alts: list[AddressLookupTableAccount]) -> tuple[list[str], int]:
    """Every account the message uses, by index (its own keys, then the lookup tables' writable and read-only
    ones), and how many are its own keys."""
    keys = [str(k) for k in msg.account_keys]
    tables = {str(a.key): [str(x) for x in a.addresses] for a in alts}
    writable: list[str] = []
    readonly: list[str] = []
    for lk in msg.address_table_lookups:
        addrs = tables.get(str(lk.account_key)) or []
        try:
            writable += [addrs[i] for i in lk.writable_indexes]
            readonly += [addrs[i] for i in lk.readonly_indexes]
        except IndexError:
            raise UnsafeRoute(f"lookup table {lk.account_key} doesn't hold the accounts the route uses") from None
    return keys + writable + readonly, len(keys)


def _ata(owner: str, token_program: str, mint: str) -> str:
    seeds = [bytes(Pubkey.from_string(owner)), bytes(Pubkey.from_string(token_program)), bytes(Pubkey.from_string(mint))]
    return str(Pubkey.find_program_address(seeds, Pubkey.from_string(ATA_PROGRAM))[0])


def check_route(msg: MessageV0, alts: list[AddressLookupTableAccount], owner: str, mints: tuple[str, ...] = (),
                swap_at: int | None = None, max_in: int | None = None, min_out: int | None = None) -> None:
    """Raise UnsafeRoute for a message that could move our funds to someone else.

    Every instruction must belong to SWAP_PROGRAMS. The System, SPL Token and associated-token instructions
    around the swap may only wrap SOL, create our token accounts and close them back to us: a SOL or token
    transfer, a CloseAccount's rent and a new account must go to our wallet or one of its associated token
    accounts (derived here, never taken from the route), and Approve, SetAuthority, Burn and every other
    instruction are refused. Those accounts of ours must be the message's own keys: a lookup table's contents
    come from the same response and could hold another address on-chain. The swap programs (Jupiter, pump.fun,
    PumpSwap) move funds by their own rules, and the simulation checks that what the route promised arrives;
    a pump.fun or PumpSwap trade called directly must be of the order's own coin.

    With `swap_at` (the swap instruction's index), that instruction is the route's only trade: no other Jupiter
    instruction or pool trade, pump.fun/PumpSwap only for a trade or our volume account, and the limits the program
    enforces on-chain (not the JSON's) hold: at most `max_in` in, at least `min_out` out, no platform fee, from and to
    our own token accounts for the order's mints."""
    keys, n_static = _resolve(msg, alts)
    ixs = []
    for ix in msg.instructions:
        idx = list(ix.accounts)
        if ix.program_id_index >= len(keys) or any(i >= len(keys) for i in idx):
            raise UnsafeRoute("an instruction points past the message's accounts")
        ixs.append((keys[ix.program_id_index], [keys[i] for i in idx], [i < n_static for i in idx], bytes(ix.data)))
    # ours: the wallet and its associated token accounts for every mint the order or the route names
    named = {SOL_MINT, *mints}
    for prog, accs, _, data in ixs:
        if prog == ATA_PROGRAM and len(accs) >= 4:
            named.add(accs[3])
        elif prog in TOKEN_PROGRAMS and data[:1] == bytes([TOK_TRANSFER_CHECKED]) and len(accs) >= 2:
            named.add(accs[1])
    ours = {owner}
    for mint in named:
        try:
            ours.update(_ata(owner, tp, mint) for tp in TOKEN_PROGRAMS)
        except ValueError:   # not an address: nothing of ours
            pass
    coins = {m for m in mints if m != SOL_MINT}
    if swap_at is not None:
        # the route's swap must be a swap: a Jupiter exact-in route or a pump.fun/PumpSwap trade (round 4: anything
        # else in its place, a plain SOL transfer to one of our token accounts, passed the per-instruction checks)
        sp, _, _, sd = ixs[swap_at] if swap_at < len(ixs) else (None, None, None, b"")
        if not ((sp == JUPITER_V6 and sd[:8] in JUP_ACCOUNTS) or (sp in POOL_PROGRAMS and sd[:8] in POOL_TRADES)):
            raise UnsafeRoute(f"instruction {swap_at}, the route's swap, isn't a swap ({sp})")
    buying = len(mints) >= 2 and mints[0] == SOL_MINT
    wsol = {_ata(owner, TOKEN_PROGRAM, SOL_MINT)} if len(mints) >= 2 else set()
    sent = 0

    for n, (prog, accs, static, data) in enumerate(ixs):
        def to_us(i: int, what: str) -> None:
            if len(accs) <= i:
                raise UnsafeRoute(f"instruction {n}: {what} without its accounts")
            if accs[i] not in ours:
                raise UnsafeRoute(f"instruction {n}: {what} to {accs[i]}, not our wallet or its token accounts")
            if not static[i]:
                raise UnsafeRoute(f"instruction {n}: {what} to our {accs[i]} through a lookup table")
        if swap_at is not None and (prog == JUPITER_V6 or (prog in POOL_PROGRAMS and data[:8] in POOL_TRADES)):
            if n != swap_at:
                raise UnsafeRoute(f"instruction {n}: a second swap in the route")
            _check_swap(prog, accs, static, data, owner, mints, max_in, min_out)
        elif swap_at is not None and prog in POOL_PROGRAMS and data[:8] not in POOL_SETUP:
            raise UnsafeRoute(f"instruction {n}: pump.fun/PumpSwap instruction {data[:8].hex()} isn't part of a swap")
        if prog in (COMPUTE_BUDGET, JUPITER_V6) or prog in MEMO_PROGRAMS:
            continue
        if prog in POOL_PROGRAMS:
            if coins and data[:8] in POOL_TRADES and not coins & set(accs):
                raise UnsafeRoute(f"instruction {n}: a pump.fun/PumpSwap trade of another coin")
        elif prog == SYSTEM_PROGRAM:
            op = int.from_bytes(data[:4], "little") if len(data) >= 4 else -1
            if op == SYS_TRANSFER:
                to_us(1, "a SOL transfer")
                if len(mints) >= 2:
                    # SOL leaves the wallet only to wrap a buy's input: into our wrapped-SOL account, at most the
                    # order's amount in all. A sale has nothing to wrap (round 4)
                    if not buying or accs[1] not in wsol:
                        raise UnsafeRoute(f"instruction {n}: a SOL transfer to {accs[1]} in a "
                                          f"{'buy' if buying else 'sale'} order (only a buy wraps SOL, into our "
                                          "wrapped-SOL account)")
                    sent += int.from_bytes(data[4:12], "little") if len(data) >= 12 else 0
                    if max_in is not None and sent > max_in:
                        raise UnsafeRoute(f"the route moves {sent} lamports out of the wallet, the order allows {max_in}")
            elif op == SYS_CREATE_ACCOUNT:
                to_us(1, "a new account")
            else:
                raise UnsafeRoute(f"instruction {n}: System instruction {op} isn't part of a swap")
        elif prog in TOKEN_PROGRAMS:
            op = data[0] if data else -1
            if op == TOK_TRANSFER:
                to_us(1, "a token transfer")
            elif op == TOK_TRANSFER_CHECKED:
                to_us(2, "a token transfer")
            elif op == TOK_CLOSE_ACCOUNT:
                to_us(1, "closing a token account")   # its rent, and any wrapped SOL, go to the destination
            elif op != TOK_SYNC_NATIVE:
                raise UnsafeRoute(f"instruction {n}: token {TOKEN_OP_NAMES.get(op, f'instruction {op}')} "
                                  "isn't part of a swap")
        elif prog == ATA_PROGRAM:
            op = data[0] if data else 0   # empty data is the original Create; 1 is CreateIdempotent
            if op not in (0, 1) or len(accs) < 6:
                raise UnsafeRoute(f"instruction {n}: associated-token instruction {op} isn't part of a swap")
            _, ata, wallet, mint, _, token_program = accs[:6]
            # we'd pay the rent of someone else's token account, and they could close it and keep it
            if wallet != owner or token_program not in TOKEN_PROGRAMS or ata != _ata(owner, token_program, mint):
                raise UnsafeRoute(f"instruction {n}: creates a token account for {wallet}, not for us")
            if not static[1]:
                raise UnsafeRoute(f"instruction {n}: creates our token account {ata} through a lookup table")
        else:
            raise UnsafeRoute(f"instruction {n}: unexpected program {prog} in the route")


def _check_swap(prog: str, accs: list[str], static: list[bool], data: bytes, owner: str, mints: tuple[str, ...],
                max_in: int | None, min_out: int | None) -> None:
    """The route's one trade: what it may take and must give, as the program will enforce it."""
    if prog == JUPITER_V6:
        where = JUP_ACCOUNTS.get(data[:8])
        at = JUP_V2_AT.get(data[:8])
        if where is None or len(data) < (at + 26 if at else 27):
            raise UnsafeRoute(f"Jupiter instruction {data[:8].hex()} isn't an exact-in route we can check")
        if len(mints) >= 2 and max(where) < len(accs):
            auth, src, dst = where
            if accs[auth] != owner:
                raise UnsafeRoute("the Jupiter route spends from another authority")
            for i, mint, what in ((src, mints[0], "takes from"), (dst, mints[1], "pays to")):
                if accs[i] not in token_accounts(owner, mint) or not static[i]:
                    raise UnsafeRoute(f"the Jupiter route {what} {accs[i]}, not our {mint[:8]} account")
            d = JUP_DEST.get(data[:8])
            if d is not None and (len(accs) <= d or accs[d] not in (JUPITER_V6, accs[dst])):
                raise UnsafeRoute(f"the Jupiter route pays to {accs[d] if len(accs) > d else 'nothing'}")
        elif len(mints) >= 2:
            raise UnsafeRoute("the Jupiter route lacks its accounts")
        if at:
            def u(i: int, n: int) -> int:
                return int.from_bytes(data[at + i:at + i + n], "little")
            amount_in, quoted, slip, fee, surplus = u(0, 8), u(8, 8), u(16, 2), u(18, 2), u(20, 2)
            if surplus:
                raise UnsafeRoute(f"the Jupiter route keeps {surplus} bps of any output above the quote")
        else:
            amount_in, quoted = int.from_bytes(data[-19:-11], "little"), int.from_bytes(data[-11:-3], "little")
            slip, fee = int.from_bytes(data[-3:-1], "little"), data[-1]
        floor_out = quoted * max(0, 10_000 - slip) // 10_000
        if fee:
            raise UnsafeRoute(f"the Jupiter route takes a {fee} bps platform fee")
    else:   # pump.fun / PumpSwap: buy(amount out, max in); sell, buy_exact_*(amount in, min out)
        if len(data) < 24:
            raise UnsafeRoute("a pump.fun/PumpSwap trade without its amounts")
        if len(mints) >= 2:
            is_buy, order_buy = data[:8] in POOL_BUYS, mints[0] == SOL_MINT
            if is_buy != order_buy or (order_buy and mints[1] == SOL_MINT):
                raise UnsafeRoute(f"a pump.fun/PumpSwap {'buy' if is_buy else 'sale'} in a "
                                  f"{'buy' if order_buy else 'sale'} order: its limits would be read in the wrong units")
        a, b = int.from_bytes(data[8:16], "little"), int.from_bytes(data[16:24], "little")
        amount_in, floor_out = (b, a) if data[:8] == _anchor("buy") else (a, b)
    if max_in is not None and amount_in > max_in:
        raise UnsafeRoute(f"the swap may take {amount_in}, the order allows {max_in}")
    if min_out is not None and floor_out < min_out - min_out // 1000:   # 0.1% for rounding
        raise UnsafeRoute(f"the swap accepts {floor_out} out on-chain, under the route's minimum {min_out}")


def token_accounts(owner: str, mint: str) -> list[str]:
    """`owner`'s associated token account for `mint` under both token programs (pump.fun's newer coins
    are Token-2022): the swap fills one of them."""
    return [_ata(owner, tp, mint) for tp in TOKEN_PROGRAMS]


def _authority(raw: bytes, at: int) -> str | None:
    """A token account's COption<Pubkey> at `at` (the delegate at 72, the close authority at 129), or None."""
    return str(Pubkey.from_bytes(raw[at + 4:at + 36])) if raw[at:at + 4] != bytes(4) else None


def token_guard(watched: list[str], after: list, held: dict[str, int], owner: str,
                spend: dict[str, int], before: dict[str, tuple[str | None, str | None]] | None = None) -> str | None:
    """Why a simulated transaction harms our other tokens, or None. `held`: our token accounts holding tokens before
    it (address -> raw amount); `after`: the simulation's watched accounts, in `watched` order; `spend`: what the order
    may take from its own input accounts. Every other account must keep its tokens, its owner, and its delegate and
    close authority as they were (`before`: address -> (delegate, close authority) read before the transaction; an
    account not in it must have none): whatever program moved them (a Jupiter leg, a pool, an Approve, a
    SetAuthority). Nov 8 dry run: a spam airdrop arrives with the spammer's close authority already set, and
    requiring none would have refused every trade of a wallet that received one."""
    me = bytes(Pubkey.from_string(owner))
    for addr, acct in zip(watched, after):
        if addr not in held:
            continue
        data = (acct or {}).get("data") if isinstance(acct, dict) else None
        raw = base64.b64decode(data[0] if isinstance(data, list) else data) if data else b""
        if len(raw) < 165:   # closed: only the order's own input account may go (its tokens sold, wSOL unwrapped)
            if addr not in spend:
                return f"the transaction closes our token account {addr}"
            if held[addr] > spend[addr]:
                # closing it took everything it held, which the order may not (round 5: a close skipped the check)
                return (f"the transaction closes our token account {addr} holding {held[addr]} tokens (the order "
                        f"allows {spend[addr]})")
            continue
        was = (before or {}).get(addr, (None, None))
        if raw[32:64] != me or (_authority(raw, 72), _authority(raw, 129)) != tuple(was):
            return f"the transaction gives someone else a hold on our token account {addr} (owner/delegate/close)"
        taken = held[addr] - int.from_bytes(raw[64:72], "little")
        if taken > spend.get(addr, 0):
            return f"the transaction takes {taken} tokens from our account {addr} (the order allows {spend.get(addr, 0)})"
    return None


def token_amount(account: dict | None) -> int | None:
    """Raw token amount from a simulated (base64) token account, or None if it doesn't exist."""
    if not account or not account.get("data"):
        return None
    data = account["data"]
    raw = base64.b64decode(data[0] if isinstance(data, list) else data)
    return int.from_bytes(raw[64:72], "little") if len(raw) >= 72 else None
