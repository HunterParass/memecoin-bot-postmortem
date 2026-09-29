"""Swaps from Jupiter's fee-free router (Ideas #86): cheaper than PumpPortal and Jupiter's /order.

PumpPortal charges 0.5% of every bonding-curve trade, and Jupiter's /order a platform fee (10 bps on the
coins tested Sept 29; its docs say 50 bps for tokens under a day old). Jupiter's /swap/v2/build charges
nothing: it returns the route's instructions (pump.fun's bonding curve, PumpSwap and every other DEX
Jupiter routes) and the bot turns them into a transaction itself: its own compute budget and priority
fee, then Jupiter's setup, swap and cleanup instructions, signed here and sent through our RPC. That is
~1 point a round trip without hand-building pump.fun's instructions, which change often (Jupiter keeps
up with them).

The transaction is checked before it is signed: only our wallet signs, and every instruction belongs to
a program a swap needs. The executor then simulates it like any other (#133) before sending.
"""

from __future__ import annotations

import base64
from dataclasses import dataclass

from solders.address_lookup_table_account import AddressLookupTableAccount
from solders.compute_budget import set_compute_unit_limit, set_compute_unit_price
from solders.hash import Hash
from solders.instruction import AccountMeta, Instruction
from solders.message import MessageV0
from solders.pubkey import Pubkey
from solders.signature import Signature
from solders.transaction import VersionedTransaction

COMPUTE_BUDGET = "ComputeBudget111111111111111111111111111111"
# The programs a Jupiter swap may call. Anything else is refused before signing.
SWAP_PROGRAMS = {
    "JUP6LkbZbjS1jKKwapdHNy74zcZ3tLUZoi5QNyVTaV4",   # Jupiter aggregator v6
    "ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJA8knL",  # associated token accounts
    "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",   # SPL Token
    "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb",   # Token-2022
    "11111111111111111111111111111111",              # System (wrapping SOL, account rent)
    COMPUTE_BUDGET,
}


class BuildError(ValueError):
    pass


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
        raise BuildError(f"unexpected program {program} in the route")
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


def assemble(build: dict, payer: str, compute_units: int, priority_fee_sol: float) -> BuiltSwap:
    """One v0 transaction message from a /build response. Jupiter's compute budget is replaced by ours:
    `compute_units` as the limit and a price that pays `priority_fee_sol` in total."""
    if not isinstance(build, dict) or not build.get("swapInstruction"):
        err = (build or {}).get("error") if isinstance(build, dict) else None
        raise BuildError(f"no route: {err or build!r}"[:200])
    price = int(max(0.0, priority_fee_sol) * 1e15 / compute_units)   # micro-lamports per compute unit
    ixs = [set_compute_unit_limit(compute_units), set_compute_unit_price(price)]
    extra = [d for d in (build.get("setupInstructions") or []) if d.get("programId") != COMPUTE_BUDGET]
    ixs += [_ix(d) for d in extra]   # a second compute budget would make the transaction invalid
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
    impact = build.get("priceImpactPct")
    try:
        impact_pct = abs(float(impact)) * 100.0 if impact is not None else None   # a decimal ratio
    except (TypeError, ValueError):
        impact_pct = None
    return BuiltSwap(
        message=msg,
        in_amount=int(build.get("inAmount") or 0),
        out_amount=int(build.get("outAmount") or 0),
        min_out=int(build.get("otherAmountThreshold") or 0),
        route=[(r.get("swapInfo") or {}).get("label") or "?" for r in build.get("routePlan") or []],
        price_impact_pct=impact_pct,
        last_valid_block_height=(build.get("blockhashWithMetadata") or {}).get("lastValidBlockHeight"),
    )


ATA_PROGRAM = "ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJA8knL"
TOKEN_PROGRAMS = ("TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA", "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb")


def token_accounts(owner: str, mint: str) -> list[str]:
    """`owner`'s associated token account for `mint` under both token programs (pump.fun's newer coins
    are Token-2022): the swap fills one of them."""
    o, m, ata = Pubkey.from_string(owner), Pubkey.from_string(mint), Pubkey.from_string(ATA_PROGRAM)
    return [str(Pubkey.find_program_address([bytes(o), bytes(Pubkey.from_string(tp)), bytes(m)], ata)[0])
            for tp in TOKEN_PROGRAMS]


def token_amount(account: dict | None) -> int | None:
    """Raw token amount from a simulated (base64) token account, or None if it doesn't exist."""
    if not account or not account.get("data"):
        return None
    data = account["data"]
    raw = base64.b64decode(data[0] if isinstance(data, list) else data)
    return int.from_bytes(raw[64:72], "little") if len(raw) >= 72 else None
