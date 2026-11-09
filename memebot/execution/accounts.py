"""Token-account housekeeping: get back the ~0.002 SOL deposit in every token account.

Buying a token creates a token account for it in the wallet, which locks about
0.00204 SOL of "rent". After a full exit the account is empty but still holds
the deposit. Closing it returns the deposit to the wallet. On a 1 SOL bankroll
trading a few tokens a day, unclosed accounts would lock up a quarter of the
bankroll within a month.

Only accounts that are empty are closed automatically. Burning leftover tokens
(worthless rug remains) happens only for mints the user names explicitly.
"""

from __future__ import annotations

import asyncio
import base64
import logging
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Iterable

from solders.compute_budget import set_compute_unit_limit, set_compute_unit_price
from solders.hash import Hash
from solders.instruction import AccountMeta, Instruction
from solders.message import MessageV0
from solders.pubkey import Pubkey
from solders.signature import Signature
from solders.transaction import VersionedTransaction

from ..constants import LAMPORTS_PER_SOL, TOKEN_2022_PROGRAM, TOKEN_PROGRAM

if TYPE_CHECKING:  # pragma: no cover
    from ..data.solana_rpc import SolanaRpc
    from .wallet import Wallet

log = logging.getLogger(__name__)

IX_BURN = 8
IX_CLOSE_ACCOUNT = 9
ACCOUNTS_PER_TX = 8  # keeps each transaction well under the 1232-byte limit
CU_PER_ACCOUNT = 12_000
CU_PRICE_MICRO_LAMPORTS = 20_000  # tiny priority fee: ~0.000002 SOL per transaction


@dataclass
class TokenAccount:
    address: str
    mint: str
    program: str
    amount: int  # raw units
    decimals: int
    state: str  # "initialized" or "frozen"
    lamports: int
    # who else holds a hand on it before any trade (a spam airdrop arrives with the spammer's close authority): the
    # simulation's guard refuses a trade that changes them, not one that leaves them as they were (dry run, Nov 8)
    delegate: str | None = None
    close_authority: str | None = None

    @property
    def rent_sol(self) -> float:
        return self.lamports / LAMPORTS_PER_SOL


@dataclass
class ReclaimResult:
    closed: int = 0
    burned: int = 0
    sol_reclaimed: float = 0.0
    signatures: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)


def parse_token_accounts(value: list[dict] | None, program: str) -> list[TokenAccount]:
    """Parse a jsonParsed getTokenAccountsByOwner result."""
    out: list[TokenAccount] = []
    for item in value or []:
        acc = item.get("account") or {}
        info = (((acc.get("data") or {}).get("parsed") or {}).get("info")) or {}
        amt = info.get("tokenAmount") or {}
        if not info.get("mint"):
            continue
        out.append(TokenAccount(
            address=item.get("pubkey", ""), mint=info["mint"], program=acc.get("owner") or program,
            amount=int(amt.get("amount") or 0), decimals=int(amt.get("decimals") or 0),
            state=info.get("state", "initialized"), lamports=int(acc.get("lamports") or 0),
            delegate=info.get("delegate") or None, close_authority=info.get("closeAuthority") or None,
        ))
    return out


def close_account_ix(account: str, owner: str, program: str) -> Instruction:
    """SPL Token / Token-2022 CloseAccount: the deposit goes back to the owner."""
    own = Pubkey.from_string(owner)
    return Instruction(
        Pubkey.from_string(program), bytes([IX_CLOSE_ACCOUNT]),
        [AccountMeta(Pubkey.from_string(account), False, True), AccountMeta(own, False, True),
         AccountMeta(own, True, False)],
    )


def burn_ix(account: str, mint: str, owner: str, amount: int, program: str) -> Instruction:
    """SPL Token / Token-2022 Burn (needed before an account holding dust can be closed)."""
    return Instruction(
        Pubkey.from_string(program), bytes([IX_BURN]) + int(amount).to_bytes(8, "little"),
        [AccountMeta(Pubkey.from_string(account), False, True), AccountMeta(Pubkey.from_string(mint), False, True),
         AccountMeta(Pubkey.from_string(owner), True, False)],
    )


def plan_reclaim(
    accounts: Iterable[TokenAccount],
    burn_mints: Iterable[str] = (),
    protect_mints: Iterable[str] = (),
    only_mints: Iterable[str] | None = None,
) -> tuple[list[TokenAccount], list[str]]:
    """Choose which accounts to close. Returns (accounts, reasons for the ones skipped)."""
    burn = set(burn_mints)
    protect = set(protect_mints)
    only = set(only_mints) if only_mints is not None else None
    chosen: list[TokenAccount] = []
    skipped: list[str] = []
    for a in accounts:
        if only is not None and a.mint not in only:
            continue
        if a.program not in (TOKEN_PROGRAM, TOKEN_2022_PROGRAM):
            continue
        if a.mint in protect:
            skipped.append(f"{a.mint[:8]}: open position")
        elif a.state == "frozen":
            skipped.append(f"{a.mint[:8]}: account is frozen by the token issuer")
        elif a.amount > 0 and a.mint not in burn:
            skipped.append(f"{a.mint[:8]}: still holds tokens (use --burn {a.mint} to burn them)")
        else:
            chosen.append(a)
    return chosen, skipped


def build_reclaim_messages(owner: str, accounts: list[TokenAccount], blockhash: str) -> list[MessageV0]:
    payer = Pubkey.from_string(owner)
    bh = Hash.from_string(blockhash)
    msgs: list[MessageV0] = []
    for i in range(0, len(accounts), ACCOUNTS_PER_TX):
        batch = accounts[i : i + ACCOUNTS_PER_TX]
        ixs = [set_compute_unit_limit(10_000 + CU_PER_ACCOUNT * len(batch)),
               set_compute_unit_price(CU_PRICE_MICRO_LAMPORTS)]
        for a in batch:
            if a.amount > 0:
                ixs.append(burn_ix(a.address, a.mint, owner, a.amount, a.program))
            ixs.append(close_account_ix(a.address, owner, a.program))
        msgs.append(MessageV0.try_compile(payer, ixs, [], bh))
    return msgs


def unsigned_tx_bytes(msg: MessageV0) -> bytes:
    n = msg.header.num_required_signatures
    return bytes(VersionedTransaction.populate(msg, [Signature.default()] * n))


async def _wait_confirmed(rpc: "SolanaRpc", sig: str, timeout_s: float = 40.0) -> str | None:
    """None when confirmed, else an error string."""
    waited = 0.0
    while waited < timeout_s:
        st = await rpc.signature_status(sig)
        if st:
            if st.get("err"):
                return f"tx error: {st['err']}"
            if st.get("confirmationStatus") in ("confirmed", "finalized"):
                return None
        await asyncio.sleep(1.0)
        waited += 1.0
    return "confirmation timeout"


async def reclaim_accounts(
    rpc: "SolanaRpc",
    wallet: "Wallet",
    accounts: list[TokenAccount],
    dry_run: bool = False,
) -> ReclaimResult:
    """Close (and, for accounts holding dust, burn then close) the given token accounts."""
    res = ReclaimResult()
    if not accounts:
        return res
    if dry_run:
        res.closed = len(accounts)
        res.burned = sum(1 for a in accounts if a.amount > 0)
        res.sol_reclaimed = sum(a.rent_sol for a in accounts)
        return res
    blockhash = await rpc.get_latest_blockhash()
    msgs = build_reclaim_messages(wallet.pubkey, accounts, blockhash)
    for i, msg in enumerate(msgs):
        batch = accounts[i * ACCOUNTS_PER_TX : (i + 1) * ACCOUNTS_PER_TX]
        try:
            signed = wallet.sign_tx_bytes(unsigned_tx_bytes(msg))
            # Preflight on: a close that would fail (e.g. withheld Token-2022 fees) is refused
            # by the RPC instead of costing a fee.
            sig = await rpc.send_transaction(base64.b64encode(signed).decode(), skip_preflight=False)
            err = await _wait_confirmed(rpc, sig)
        except Exception as exc:
            err, sig = str(exc), None
        if err:
            res.errors.append(err)
            continue
        res.signatures.append(sig or "")
        res.closed += len(batch)
        res.burned += sum(1 for a in batch if a.amount > 0)
        res.sol_reclaimed += sum(a.rent_sol for a in batch)
    return res
