"""Minimal async Solana JSON-RPC client.

Only the calls the bot needs: mint inspection (authorities and Token-2022
extensions), holder distribution, balances, and sending/confirming transactions.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from typing import Any

from solders.pubkey import Pubkey

from ..constants import (
    ASSOCIATED_TOKEN_PROGRAM,
    LAMPORTS_PER_SOL,
    PUMP_PROGRAM,
    TOKEN_2022_PROGRAM,
    TOKEN_PROGRAM,
)
from ..utils.http import ApiError, HttpApi
from ..utils.usage import METER


class RpcError(ApiError):
    pass


@dataclass
class MintInfo:
    mint: str
    program: str
    decimals: int
    supply: int  # raw units
    mint_authority: str | None
    freeze_authority: str | None
    extensions: dict[str, dict] = field(default_factory=dict)

    @property
    def is_token2022(self) -> bool:
        return self.program == TOKEN_2022_PROGRAM

    @property
    def ui_supply(self) -> float:
        return self.supply / (10**self.decimals)


def parse_mint_account(mint: str, value: dict | None) -> MintInfo | None:
    """Parse a `getAccountInfo` jsonParsed result for a mint account."""
    if not value:
        return None
    data = value.get("data")
    if not isinstance(data, dict):
        return None
    parsed = data.get("parsed") or {}
    if parsed.get("type") != "mint":
        return None
    info = parsed.get("info") or {}
    exts: dict[str, dict] = {}
    for e in info.get("extensions") or []:
        if isinstance(e, dict) and e.get("extension"):
            exts[e["extension"]] = e.get("state") or {}
    return MintInfo(
        mint=mint,
        program=value.get("owner") or data.get("program", ""),
        decimals=int(info.get("decimals") or 0),
        supply=int(info.get("supply") or 0),
        mint_authority=info.get("mintAuthority"),
        freeze_authority=info.get("freezeAuthority"),
        extensions=exts,
    )


def derive_pda(seeds: list[bytes | str], program: str) -> str:
    """Program-derived address; str seeds are public keys."""
    raw = [Pubkey.from_string(x).__bytes__() if isinstance(x, str) else x for x in seeds]
    pda, _ = Pubkey.find_program_address(raw, Pubkey.from_string(program))
    return str(pda)


def derive_ata(owner: str, mint: str, token_program: str = TOKEN_PROGRAM) -> str:
    pda, _ = Pubkey.find_program_address(
        [bytes(Pubkey.from_string(owner)), bytes(Pubkey.from_string(token_program)), bytes(Pubkey.from_string(mint))],
        Pubkey.from_string(ASSOCIATED_TOKEN_PROGRAM),
    )
    return str(pda)


def pump_bonding_curve(mint: str) -> str:
    pda, _ = Pubkey.find_program_address(
        [b"bonding-curve", bytes(Pubkey.from_string(mint))], Pubkey.from_string(PUMP_PROGRAM)
    )
    return str(pda)


def is_program_owned(owner: str) -> bool:
    """Wallets are ed25519 points; PDAs (pools, curves, lockers) are off-curve."""
    try:
        return not Pubkey.from_string(owner).is_on_curve()
    except ValueError:
        return False


class SolanaRpc(HttpApi):
    name = "rpc"
    # The public RPC answers heavy calls with "retry in 10 s". Waiting inside a safety check or an
    # exit would freeze the bot, so such calls fail fast and are retried on the next pass.
    max_retry_wait_s = 3.0

    def __init__(self, url: str, rate_per_s: float, **kw: Any) -> None:
        kw.setdefault("max_retries", 2)
        super().__init__(url, rate_per_s, **kw)
        self._ids = itertools.count(1)

    async def call(self, method: str, params: list | None = None) -> Any:
        body = {"jsonrpc": "2.0", "id": next(self._ids), "method": method, "params": params or []}
        resp = await self.post("", json=body)
        if resp is None:
            raise RpcError(f"{method}: empty response")
        if "error" in resp:
            err = resp["error"]
            try:   # counted (Nov 22); a count that fails is dropped
                METER.status(getattr(self, "meter_tag", None) or self.name, "rpc_error")
            except Exception:
                pass
            raise RpcError(f"{method}: {err.get('message', err) if isinstance(err, dict) else err}", body=str(err))
        return resp.get("result")

    async def get_mint_info(self, mint: str) -> MintInfo | None:
        res = await self.call("getAccountInfo", [mint, {"encoding": "jsonParsed", "commitment": "confirmed"}])
        return parse_mint_account(mint, (res or {}).get("value"))

    async def get_largest_accounts(self, mint: str) -> list[dict]:
        res = await self.call("getTokenLargestAccounts", [mint, {"commitment": "confirmed"}])
        return (res or {}).get("value") or []

    async def get_multiple_accounts_parsed(self, addresses: list[str]) -> list[dict | None]:
        out: list[dict | None] = []
        for i in range(0, len(addresses), 100):
            res = await self.call(
                "getMultipleAccounts", [addresses[i : i + 100], {"encoding": "jsonParsed", "commitment": "confirmed"}]
            )
            out.extend((res or {}).get("value") or [])
        return out

    async def get_balance_sol(self, owner: str) -> float:
        res = await self.call("getBalance", [owner, {"commitment": "confirmed"}])
        return int((res or {}).get("value") or 0) / LAMPORTS_PER_SOL

    async def get_token_balance(self, owner: str, mint: str) -> tuple[int, int]:
        """(raw amount, decimals) summed across the owner's accounts for `mint`."""
        # A mint filter covers both the SPL Token and Token-2022 programs.
        res = await self.call(
            "getTokenAccountsByOwner",
            [owner, {"mint": mint}, {"encoding": "jsonParsed", "commitment": "confirmed"}],
        )
        total, decimals = 0, 0
        for acc in (res or {}).get("value") or []:
            info = (((acc.get("account") or {}).get("data") or {}).get("parsed") or {}).get("info") or {}
            amt = info.get("tokenAmount") or {}
            total += int(amt.get("amount") or 0)
            decimals = int(amt.get("decimals") or decimals)
        return total, decimals

    async def get_token_accounts(self, owner: str) -> list:
        """Every SPL Token and Token-2022 account the owner has (see execution.accounts)."""
        from ..execution.accounts import parse_token_accounts

        out = []
        for program in (TOKEN_PROGRAM, TOKEN_2022_PROGRAM):
            res = await self.call(
                "getTokenAccountsByOwner",
                [owner, {"programId": program}, {"encoding": "jsonParsed", "commitment": "confirmed"}],
            )
            out.extend(parse_token_accounts((res or {}).get("value"), program))
        return out

    async def get_latest_blockhash(self) -> str:
        res = await self.call("getLatestBlockhash", [{"commitment": "confirmed"}])
        return ((res or {}).get("value") or {})["blockhash"]

    async def send_transaction(self, tx_b64: str, skip_preflight: bool = True) -> str:
        return await self.call(
            "sendTransaction",
            [tx_b64, {"encoding": "base64", "skipPreflight": skip_preflight, "maxRetries": 0}],
        )

    async def simulate_transaction(self, tx_b64: str, watch: list[str] | None = None) -> dict:
        """Dry-run a transaction. With `watch`, the result's value.accounts holds those accounts after it."""
        opts: dict = {"encoding": "base64", "sigVerify": False, "replaceRecentBlockhash": True}
        if watch:
            opts["accounts"] = {"encoding": "base64", "addresses": watch}
        return await self.call("simulateTransaction", [tx_b64, opts])

    async def signature_status(self, signature: str, search_history: bool = False) -> dict | None:
        res = await self.call("getSignatureStatuses", [[signature], {"searchTransactionHistory": search_history}])
        vals = (res or {}).get("value") or [None]
        return vals[0]

    async def get_transaction(self, signature: str) -> dict | None:
        """A landed transaction with its meta (fee, every account's SOL and token balances before and after), or
        None while the node doesn't have it yet. Version 1 accepted: some transactions use it (Oct 2026), and asking
        for 0 makes the node answer those with an error."""
        return await self.call("getTransaction", [signature, {"encoding": "json", "commitment": "confirmed",
                                                              "maxSupportedTransactionVersion": 1}])

    async def get_block_height(self) -> int:
        return int(await self.call("getBlockHeight", [{"commitment": "confirmed"}]))

    async def get_signatures(self, address: str, limit: int = 100) -> list[dict]:
        return await self.call("getSignaturesForAddress", [address, {"limit": limit}]) or []
