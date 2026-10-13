"""Crafted malicious instructions and transactions, and a simulating RPC, for the signing-guard tests (security
audit, Oct 12). Layouts: SPL Token / Token-2022 instruction bytes, System program u32 ops, Anchor discriminators,
and Jupiter v6's `route` instruction as in jup-ag/jupiter-cpi idl.json (accounts: tokenProgram,
userTransferAuthority, userSourceTokenAccount, userDestinationTokenAccount, destinationTokenAccount?,
destinationMint, platformFeeAccount?, eventAuthority, program; args: routePlan, inAmount u64, quotedOutAmount u64,
slippageBps u16, platformFeeBps u8). The simulating RPC answers like a node: every watched account after the
transaction (the wallet's lamports, each token account's 165 bytes), unchanged unless a case says."""


import base64

from solders.hash import Hash
from solders.instruction import AccountMeta, Instruction
from solders.keypair import Keypair
from solders.message import MessageV0
from solders.pubkey import Pubkey
from solders.signature import Signature
from solders.transaction import VersionedTransaction

from memebot.config import ExecutionConfig
from memebot.constants import (LAMPORTS_PER_SOL, PUMP_AMM_PROGRAM, PUMP_PROGRAM, SOL_MINT, TOKEN_2022_PROGRAM,
                               TOKEN_PROGRAM, USDC_MINT)
from memebot.data.jupiter import parse_order
from memebot.execution.accounts import TokenAccount
from memebot.execution.live import LiveExecutor
from memebot.execution.route_build import _anchor, token_accounts
from memebot.execution.wallet import Wallet
from memebot.models import OrderRequest, Side, Stage
from tests.test_route_build import (ATA, JUP, MINT, SYSTEM, TOKEN, BuildRpc, acc, ix, stranger,
                                    token_account_data)

EVENT_AUTH = "D8cy77BBepLMngZx6ZukaTff5hCt1HrWyKk3Hnd9oitf"
U64MAX = 2**64 - 1


def usdc_ata(me):
    return token_accounts(me, USDC_MINT)[0]


def wsol_ata(me):
    return token_accounts(me, SOL_MINT)[0]


def coin_ata(me):
    return token_accounts(me, MINT)[1]   # pump coins are Token-2022


def jup_route(me, src, dst, dest_override=None, in_amount=50_000_000, quoted_out=1_000_000, slippage_bps=1500,
              fee_bps=0, fee_account=None, dest_mint=MINT, name="route"):
    plan = (1).to_bytes(4, "little") + bytes([33, 100, 0, 1])   # one step: some Swap variant, 100%, ledger 0 -> 1
    data = (_anchor(name) + plan + in_amount.to_bytes(8, "little") + quoted_out.to_bytes(8, "little")
            + slippage_bps.to_bytes(2, "little") + bytes([fee_bps]))
    accounts = [acc(TOKEN), acc(me, True, False), acc(src, writable=True), acc(dst, writable=True),
                acc(dest_override or JUP, writable=bool(dest_override)), acc(dest_mint),
                acc(fee_account or JUP, writable=bool(fee_account)), acc(EVENT_AUTH), acc(JUP)]
    accounts += [acc(stranger(), writable=True) for _ in range(4)]   # the AMM leg's pool accounts
    return ix(JUP, accounts, data)


def approve(account, delegate, owner, program=TOKEN, checked=False, mint=MINT):
    if checked:   # ApproveChecked: source, mint, delegate, owner
        return ix(program, [acc(account, writable=True), acc(mint), acc(delegate), acc(owner, signer=True)],
                  bytes([13]) + U64MAX.to_bytes(8, "little") + bytes([6]))
    return ix(program, [acc(account, writable=True), acc(delegate), acc(owner, signer=True)],
              bytes([4]) + U64MAX.to_bytes(8, "little"))


def set_authority(account, owner, new, kind=2, program=TOKEN):
    # kind 2 = AccountOwner, 3 = CloseAccount
    return ix(program, [acc(account, writable=True), acc(owner, signer=True)],
              bytes([6, kind, 1]) + bytes(Pubkey.from_string(new)))


def pumpswap_create_pool(me, base_account, quote_account):
    """PumpSwap create_pool(index u16, base_amount_in u64, quote_amount_in u64, coin_creator) depositing our USDC."""
    data = _anchor("create_pool") + (7).to_bytes(2, "little") + (10**12).to_bytes(8, "little") \
        + (1).to_bytes(8, "little") + bytes(Pubkey.from_string(me))
    accs = [acc(stranger(), writable=True), acc(stranger()), acc(me, True, True), acc(USDC_MINT), acc(SOL_MINT),
            acc(stranger(), writable=True), acc(base_account, writable=True), acc(quote_account, writable=True),
            acc(stranger(), writable=True), acc(stranger(), writable=True), acc(stranger(), writable=True)]
    return ix(PUMP_AMM_PROGRAM, accs, data)


def pump_sell(me, amount, min_sol_out=0):
    data = _anchor("sell") + amount.to_bytes(8, "little") + min_sol_out.to_bytes(8, "little")
    return ix(PUMP_PROGRAM, [acc(stranger()), acc(stranger(), writable=True), acc(MINT), acc(stranger(), writable=True),
                             acc(stranger(), writable=True), acc(coin_ata(me), writable=True), acc(me, True, True)], data)


def _instr(d):
    return Instruction(Pubkey.from_string(d["programId"]), base64.b64decode(d["data"]),
                       [AccountMeta(Pubkey.from_string(a["pubkey"]), a["isSigner"], a["isWritable"])
                        for a in d["accounts"]])


def sys_transfer(src, dst, lamports):
    return ix(SYSTEM, [acc(src, True, True), acc(dst, writable=True)],
              (2).to_bytes(4, "little") + lamports.to_bytes(8, "little"))


def advance_nonce(nonce, authority):
    return ix(SYSTEM, [acc(nonce, writable=True), acc("SysvarRecentB1ockHashes11111111111111111111"),
                       acc(authority, signer=True)], (4).to_bytes(4, "little"))


def unsigned_tx(me, ixs) -> bytes:
    """An unsigned v0 transaction as PumpPortal / Jupiter /order would return it."""
    msg = MessageV0.try_compile(Pubkey.from_string(me), [_instr(d) for d in ixs], [], Hash.default())
    return bytes(VersionedTransaction.populate(msg, [Signature.default()] * msg.header.num_required_signatures))


def token_account_bytes(owner, amount, mint=MINT, delegate=None, close_authority=None):
    """A 165-byte SPL token account as simulateTransaction returns it (base64)."""
    raw = bytes(Pubkey.from_string(mint)) + bytes(Pubkey.from_string(owner)) + amount.to_bytes(8, "little")
    raw += ((1).to_bytes(4, "little") + bytes(Pubkey.from_string(delegate))) if delegate else bytes(36)
    raw += bytes([1]) + bytes(12) + ((U64MAX if delegate else 0).to_bytes(8, "little"))
    raw += ((1).to_bytes(4, "little") + bytes(Pubkey.from_string(close_authority))) if close_authority else bytes(36)
    assert len(raw) == 165
    return [base64.b64encode(raw).decode(), "base64"]


class SimRpc(BuildRpc):
    def __init__(self, me, after_sol=9.9499, after_tokens=1_000_000, token_raw=0, usdc=500_000_000, post=None,
                 fail=None, sim_raises=None, no_accounts=False):
        super().__init__(after_sol=after_sol, after_tokens=after_tokens, token_raw=token_raw, fail=fail)
        self.me = me
        self.pre = {usdc_ata(me): TokenAccount(usdc_ata(me), USDC_MINT, TOKEN_PROGRAM, usdc, 6, "initialized", 2039280)}
        if token_raw:
            self.pre[coin_ata(me)] = TokenAccount(coin_ata(me), MINT, TOKEN_2022_PROGRAM, token_raw, 6, "initialized",
                                                  1513840)
        self.post = post or {}
        self.sim_raises, self.no_accounts = sim_raises, no_accounts
        self.simulated_txs = []

    async def get_token_accounts(self, owner):
        return list(self.pre.values())

    async def simulate_transaction(self, b64, watch=None):
        self.watched = watch
        self.simulated_txs.append(b64)
        if self.sim_raises:
            raise self.sim_raises
        if self.no_accounts:
            return {"value": {"err": self.fail, "accounts": None}}
        out = []
        for a in watch or []:
            if a == self.me:
                out.append({"lamports": int(round(self.after_sol * LAMPORTS_PER_SOL))})
            elif a in self.post:
                out.append(self.post[a])
            elif a in self.pre:
                p = self.pre[a]
                amount = p.amount if p.mint != MINT else self.after_tokens
                out.append({"lamports": p.lamports, "owner": p.program,
                            "data": token_account_bytes(self.me, amount, mint=p.mint)})
            elif self.after_tokens:   # our new token account for the coin (the first watched ATA gets the tokens)
                out.append({"lamports": 1513840, "data": token_account_data(self.after_tokens)})
                self.after_tokens_given = True
            else:
                out.append(None)
        return {"value": {"err": self.fail, "accounts": out, "unitsConsumed": 90_000}}

    def simulated_signature_valid(self) -> bool:
        tx = VersionedTransaction.from_bytes(base64.b64decode(self.simulated_txs[0]))
        return all(tx.verify_with_results())


def sell_req(urgent=False, slippage=1500):
    return OrderRequest(mint=MINT, side=Side.SELL, stage=Stage.MIGRATED, token_amount=1.0, slippage_bps=slippage,
                        sol_price_usd=150.0, urgent=urgent)


class EvilPP:
    def __init__(self, me, ixs):
        self.me, self.ixs = me, ixs

    async def build_trade(self, **kw):
        return unsigned_tx(self.me, self.ixs)


def auto(rpc, pp, kp):
    return LiveExecutor(ExecutionConfig(router="auto"), Wallet(kp), rpc, None, pp)


def curve_buy():
    return OrderRequest(mint=MINT, side=Side.BUY, stage=Stage.CURVE, sol_amount=0.05, slippage_bps=1500,
                        sol_price_usd=150.0)


class EvilOrderJupiter:
    def __init__(self, me, ixs):
        self.me, self.ixs, self.executed = me, ixs, None

    async def order(self, in_mint, out_mint, amount, taker=None, slippage_bps=None):
        tx = base64.b64encode(unsigned_tx(self.me, self.ixs)).decode()
        return parse_order({"requestId": "r1", "transaction": tx, "inAmount": str(amount), "outAmount": "1000",
                            "priceImpact": -0.1, "feeBps": 5, "router": "metis"})

    async def execute(self, signed_b64, request_id):
        self.executed = signed_b64
        return {"status": "Success", "signature": "SIG", "totalInputAmount": "1", "totalOutputAmount": "1"}
