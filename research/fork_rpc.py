"""A mainnet fork for the bot's live path (Ideas #311): the few SolanaRpc calls LiveExecutor makes, answered by
LiteSVM (solders) running pump.fun's, PumpSwap's, Jupiter's and the token programs' REAL deployed code on accounts
copied from mainnet just before each transaction.

Paper mode signs nothing, so the first real trade would be the first time the live path ran. Here it runs for real
(Jupiter's real /build route, the bot's assembly, its signing guard, the programs' own checks, real fees and the
pool's real state) with a throwaway wallet funded inside the fork. Nothing is ever sent to mainnet.

How it works: every account a transaction reads (address lookup tables resolved) is fetched from mainnet and written
into the fork right before the transaction is simulated or sent, except the accounts mainnet doesn't have: those are
ours (the wallet's token accounts, its pump.fun volume accounts), created by our own transactions in the fork, and
they persist. So a coin bought on the curve and held through its graduation is sold into the real pool's state at the
moment of the sale. Programs are loaded once from their mainnet program data. The clock follows mainnet's.

Limits: a pool or curve read from mainnet doesn't include our own earlier trade in it (our ~0.05 SOL is ~0.1% of a
curve near graduation); transactions land at once (no network delay, no other traders between our build and the
send, no sandwich); the fee is what the transaction pays, its priority is not tested against competition.
"""

from __future__ import annotations

import asyncio
import base64
import struct
from dataclasses import dataclass, field
from typing import Any

from solders.account import Account
from solders.address_lookup_table_account import AddressLookupTable
from solders.clock import Clock
from solders.litesvm import LiteSVM
from solders.pubkey import Pubkey
from solders.rent import Rent
from solders.transaction import VersionedTransaction
from solders.transaction_metadata import FailedTransactionMetadata

from memebot.constants import TOKEN_2022_PROGRAM, TOKEN_PROGRAM
from memebot.execution.accounts import TokenAccount

UPGRADEABLE_LOADER = "BPFLoaderUpgradeab1e11111111111111111111111"
LOADER_V2 = "BPFLoader2111111111111111111111111111111111"
CLOCK = "SysvarC1ock11111111111111111111111111111111"
RENT = "SysvarRent111111111111111111111111111111111"
# runtime builtins: LiteSVM has its own
BUILTINS = {
    "11111111111111111111111111111111", "ComputeBudget111111111111111111111111111111",
    "AddressLookupTab1e1111111111111111111111111", "NativeLoader1111111111111111111111111111111",
    "BPFLoader1111111111111111111111111111111111", LOADER_V2, UPGRADEABLE_LOADER,
    "LoaderV411111111111111111111111111111111111", "Ed25519SigVerify111111111111111111111111111",
    "KeccakSecp256k11111111111111111111111111111", "Secp256r1SigVerify1111111111111111111111111",
    "Vote111111111111111111111111111111111111111", "Stake11111111111111111111111111111111111111",
    "Config1111111111111111111111111111111111111",
}
TOKEN_PROGRAMS = (TOKEN_PROGRAM, TOKEN_2022_PROGRAM)


def _skip(key: str) -> bool:
    return key in BUILTINS or key.startswith("Sysvar")


def _acct_json(acct: Account | None) -> dict | None:
    """An account the way simulateTransaction returns it with base64 encoding (None: doesn't exist)."""
    if acct is None or acct.lamports == 0:
        return None
    return {"lamports": acct.lamports, "owner": str(acct.owner), "executable": acct.executable,
            "data": [base64.b64encode(bytes(acct.data)).decode(), "base64"], "rentEpoch": acct.rent_epoch}


@dataclass
class Landed:
    signature: str
    err: str | None
    fee: int
    keys: list[str]
    n_static: int
    loaded: dict
    pre: list[int]
    post: list[int]
    pre_tokens: list[dict]
    post_tokens: list[dict]
    logs: list[str] = field(default_factory=list)
    units: int = 0


class ForkRpc:
    """The SolanaRpc surface LiveExecutor and reclaim_accounts use, on a LiteSVM mainnet fork. `upstream` is a real
    SolanaRpc for mainnet reads (accounts, the clock, block height, priority fees)."""

    def __init__(self, upstream: Any, me: str, sol: float = 10.0, programs_upstream: Any = None) -> None:
        self.up = upstream
        # program code (~1 MB an account) from this one: some free RPCs refuse responses that big
        self.prog_up = programs_upstream or upstream
        self.me = me
        self.svm = LiteSVM().with_sigverify(False).with_blockhash_check(False)
        self.svm.airdrop(Pubkey.from_string(me), int(sol * 1e9))
        self.programs: set[str] = set()
        self.landed: dict[str, Landed] = {}
        self.sim_log: list[dict] = []    # every simulation: (units, err, logs) for the report
        self.refreshes = 0
        # frozen: accounts already in the fork stay as they are (a round trip measured on the programs alone, without
        # other traders' moves between our buy and our sale); new ones are still copied in
        self.frozen = False
        self.rent_synced = False

    # ---- mainnet -> fork ------------------------------------------------------------------------------------------
    async def _fetch(self, keys: list[str], up: Any = None) -> list[dict | None]:
        out: list[dict | None] = []
        for i in range(0, len(keys), 100):
            for attempt in range(6):   # a free RPC's rate limit: wait it out (the bot's own reads fail fast)
                try:
                    res = await (up or self.up).call("getMultipleAccounts",
                                             [keys[i:i + 100], {"encoding": "base64", "commitment": "processed"}])
                    break
                except Exception:
                    if attempt == 5:
                        raise
                    await asyncio.sleep(2.0 * (attempt + 1))
            out.extend((res or {}).get("value") or [None] * len(keys[i:i + 100]))
        return out

    async def _program(self, key: str, v: dict) -> None:
        if key in self.programs:
            return
        data = base64.b64decode(v["data"][0])
        if v["owner"] == UPGRADEABLE_LOADER:
            pd_key = str(Pubkey.from_bytes(data[4:36]))
            [pd] = await self._fetch([pd_key], self.prog_up)
            elf = base64.b64decode(pd["data"][0])[45:]
        elif v["owner"] == LOADER_V2:
            elf = data
        else:
            raise RuntimeError(f"program {key} has loader {v['owner']}")
        self.svm.add_program(Pubkey.from_string(key), elf)
        self.programs.add(key)

    async def sync_clock(self) -> None:
        if not self.rent_synced:
            # mainnet's rent, not LiteSVM's default: mainnet charges 5,080 lamports a byte (Oct 2026) against LiteSVM's
            # 6,960, and pump.fun's program tops its curve account up to the rent it computes, so with the default
            # every fork buy paid an extra ~0.0001-0.00055 SOL into the curve that real buys never pay
            [r] = await self._fetch([RENT])
            lpb, thr, burn = struct.unpack("<QdB", base64.b64decode(r["data"][0])[:17])
            self.svm.set_rent(Rent(lpb, thr, burn))
            self.rent_synced = True
        [c] = await self._fetch([CLOCK])
        slot, epoch_start, epoch, leader_epoch, unix = struct.unpack("<QqQQq", base64.b64decode(c["data"][0])[:40])
        if slot > self.svm.get_clock().slot:
            self.svm.warp_to_slot(slot)
        self.svm.set_clock(Clock(slot, epoch_start, epoch, leader_epoch, unix))

    async def refresh(self, keys: list[str]) -> None:
        """Copy every account in `keys` from mainnet into the fork, except ours (absent on mainnet)."""
        want = [k for k in dict.fromkeys(keys) if not _skip(k) and k != self.me]
        if self.frozen:
            want = [k for k in want if self.svm.get_account(Pubkey.from_string(k)) is None]
        self.refreshes += 1
        for k, v in zip(want, await self._fetch(want)):
            if v is None:
                continue   # not on mainnet: created by our own transactions in the fork (or not yet anywhere)
            if v.get("executable"):
                await self._program(k, v)
                continue
            self.svm.set_account(Pubkey.from_string(k), Account(
                int(v["lamports"]), base64.b64decode(v["data"][0]), Pubkey.from_string(v["owner"]), False,
                int(v.get("rentEpoch") or 0)))

    async def _keys(self, tx: VersionedTransaction) -> tuple[list[str], int, dict]:
        """All the transaction's accounts (lookup tables resolved), how many are static, the loaded ones."""
        msg = tx.message
        static = [str(k) for k in msg.account_keys]
        lookups = getattr(msg, "address_table_lookups", None) or []
        writable: list[str] = []
        readonly: list[str] = []
        if lookups:
            tables = [str(lk.account_key) for lk in lookups]
            await self.refresh(tables)
            for lk in lookups:
                acct = self.svm.get_account(lk.account_key)
                addrs = AddressLookupTable.deserialize(bytes(acct.data)).addresses
                writable += [str(addrs[i]) for i in lk.writable_indexes]
                readonly += [str(addrs[i]) for i in lk.readonly_indexes]
        return static + writable + readonly, len(static), {"writable": writable, "readonly": readonly}

    async def _prepare(self, b64: str) -> tuple[VersionedTransaction, list[str], int, dict]:
        tx = VersionedTransaction.from_bytes(base64.b64decode(b64))
        keys, n_static, loaded = await self._keys(tx)
        await self.sync_clock()
        await self.refresh(keys)
        return tx, keys, n_static, loaded

    # ---- token reads ----------------------------------------------------------------------------------------------
    def _decimals(self, mint: Pubkey) -> int:
        acct = self.svm.get_account(mint)
        return bytes(acct.data)[44] if acct is not None and len(bytes(acct.data)) > 44 else 0

    def _token_row(self, i: int, key: str) -> dict | None:
        acct = self.svm.get_account(Pubkey.from_string(key))
        if acct is None or str(acct.owner) not in TOKEN_PROGRAMS or len(bytes(acct.data)) < 165:
            return None
        raw = bytes(acct.data)
        mint = Pubkey.from_bytes(raw[:32])
        return {"accountIndex": i, "mint": str(mint), "owner": str(Pubkey.from_bytes(raw[32:64])),
                "programId": str(acct.owner),
                "uiTokenAmount": {"amount": str(int.from_bytes(raw[64:72], "little")),
                                  "decimals": self._decimals(mint)}}

    def _token_accounts(self, owner: str) -> list[TokenAccount]:
        me = bytes(Pubkey.from_string(owner))
        out = []
        for program in TOKEN_PROGRAMS:
            for addr, acct in self.svm.get_program_accounts(Pubkey.from_string(program)):
                raw = bytes(acct.data)
                if len(raw) < 165 or raw[32:64] != me or acct.lamports == 0:
                    continue
                mint = Pubkey.from_bytes(raw[:32])
                out.append(TokenAccount(address=str(addr), mint=str(mint), program=program,
                                        amount=int.from_bytes(raw[64:72], "little"), decimals=self._decimals(mint),
                                        state="frozen" if raw[108] == 2 else "initialized", lamports=acct.lamports))
        return out

    # ---- the SolanaRpc surface ------------------------------------------------------------------------------------
    async def call(self, method: str, params: list | None = None) -> Any:
        return await self.up.call(method, params)   # priority fees, blockhash: mainnet's

    async def get_balance_sol(self, owner: str) -> float:
        return self.svm.get_balance(Pubkey.from_string(owner)) / 1e9 if owner == self.me else \
            await self.up.get_balance_sol(owner)

    async def get_token_accounts(self, owner: str) -> list:
        return self._token_accounts(owner)

    async def get_token_balance(self, owner: str, mint: str) -> tuple[int, int]:
        rows = [a for a in self._token_accounts(owner) if a.mint == mint]
        return sum(a.amount for a in rows), (rows[0].decimals if rows else 0)

    async def get_mint_info(self, mint: str):
        return await self.up.get_mint_info(mint)

    async def get_latest_blockhash(self) -> str:
        return await self.up.get_latest_blockhash()

    async def get_block_height(self) -> int:
        return await self.up.get_block_height()

    async def simulate_transaction(self, tx_b64: str, watch: list[str] | None = None) -> dict:
        tx, keys, _, _ = await self._prepare(tx_b64)
        res = self.svm.simulate_transaction(tx)
        if isinstance(res, FailedTransactionMetadata):
            meta, err, post = res.meta(), str(res.err()), {}
        else:
            meta, err, post = res.meta(), None, {str(k): a for k, a in res.post_accounts()}
        accounts = []
        for w in watch or []:
            accounts.append(_acct_json(post[w]) if w in post else _acct_json(self.svm.get_account(Pubkey.from_string(w))))
        self.sim_log.append({"err": err, "units": meta.compute_units_consumed(), "logs": list(meta.logs())})
        return {"value": {"err": err, "logs": list(meta.logs()), "unitsConsumed": meta.compute_units_consumed(),
                          "accounts": accounts if watch else None}}

    async def send_transaction(self, tx_b64: str, skip_preflight: bool = True) -> str:
        raw = base64.b64decode(tx_b64)
        tx = VersionedTransaction.from_bytes(raw)
        sig = str(tx.signatures[0])
        if sig in self.landed:
            return sig   # a rebroadcast: the same transaction, already processed
        if not all(tx.verify_with_results()):
            raise RuntimeError("sendTransaction: signature verification failed")
        tx, keys, n_static, loaded = await self._prepare(tx_b64)
        pk = [Pubkey.from_string(k) for k in keys]
        pre = [self.svm.get_balance(p) or 0 for p in pk]
        pre_tok = [r for i, k in enumerate(keys) if (r := self._token_row(i, k))]
        res = self.svm.send_transaction(tx)
        if isinstance(res, FailedTransactionMetadata):
            if not skip_preflight:
                raise RuntimeError(f"sendTransaction: preflight failed: {res.err}")
            meta, err = res.meta(), str(res.err())
        else:
            meta, err = res, None
        post = [self.svm.get_balance(p) or 0 for p in pk]
        post_tok = [r for i, k in enumerate(keys) if (r := self._token_row(i, k))]
        fee = int(meta.fee() or 0)
        self.landed[sig] = Landed(sig, err, fee, keys, n_static, loaded, pre, post, pre_tok, post_tok,
                                  list(meta.logs()), meta.compute_units_consumed())
        return sig

    async def signature_status(self, signature: str, search_history: bool = False) -> dict | None:
        rec = self.landed.get(signature)
        if rec is None:
            return None
        return {"err": rec.err, "confirmationStatus": "confirmed"}

    async def get_transaction(self, signature: str) -> dict | None:
        rec = self.landed.get(signature)
        if rec is None:
            return None
        return {"meta": {"err": rec.err, "fee": rec.fee, "preBalances": rec.pre, "postBalances": rec.post,
                         "preTokenBalances": rec.pre_tokens, "postTokenBalances": rec.post_tokens,
                         "loadedAddresses": rec.loaded, "logMessages": rec.logs,
                         "computeUnitsConsumed": rec.units},
                "transaction": {"message": {"accountKeys": rec.keys[:rec.n_static]}}}
