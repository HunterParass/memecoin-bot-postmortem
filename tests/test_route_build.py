"""The fee-free swap route (Jupiter /build, assembled and signed here): no network, real signing."""

import base64

import pytest
from solders.keypair import Keypair
from solders.transaction import VersionedTransaction

from memebot.config import ExecutionConfig
from memebot.constants import LAMPORTS_PER_SOL, SOL_MINT
from memebot.execution.live import LiveExecutor
from memebot.execution.route_build import (COMPUTE_BUDGET, BuildError, assemble, token_accounts,
                                           token_amount)
from memebot.execution.wallet import Wallet, WalletError
from memebot.models import OrderRequest, Side, Stage
from memebot.risk.costs import CostModel
from memebot.utils.http import ApiError

JUP = "JUP6LkbZbjS1jKKwapdHNy74zcZ3tLUZoi5QNyVTaV4"
TOKEN = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"
ATA = "ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJA8knL"
MINT = "4VzfVh87yd2aNgUpS9275DQoAJvxbpBxYivTsWZ7pump"


def acc(pubkey, signer=False, writable=False):
    return {"pubkey": str(pubkey), "isSigner": signer, "isWritable": writable}


def build_response(taker, out=1_000_000, min_out=900_000, extra=None, swap_signers=()):
    pool = [str(Keypair().pubkey()) for _ in range(4)]
    swap_accounts = [acc(TOKEN), acc(taker, signer=True, writable=True)] + [acc(p, writable=True) for p in pool]
    swap_accounts += [acc(s, signer=True) for s in swap_signers]
    d = {
        "inAmount": "50000000", "outAmount": str(out), "otherAmountThreshold": str(min_out),
        "priceImpactPct": "0.004",
        "routePlan": [{"swapInfo": {"label": "Pump.fun"}}],
        "computeBudgetInstructions": [{"programId": COMPUTE_BUDGET, "accounts": [], "data": "AwcGAAAAAAAA"}],
        "setupInstructions": [{"programId": ATA, "accounts": [acc(taker, True, True), acc(pool[0], writable=True),
                                                               acc(taker), acc(MINT), acc(TOKEN)], "data": "AQ=="}],
        "swapInstruction": {"programId": JUP, "accounts": swap_accounts, "data": base64.b64encode(b"route").decode()},
        "cleanupInstruction": {"programId": TOKEN, "accounts": [acc(pool[1], writable=True), acc(taker, writable=True),
                                                                 acc(taker, signer=True)], "data": "CQ=="},
        "otherInstructions": extra or [],
        "tipInstruction": None,
        "addressesByLookupTableAddress": {str(Keypair().pubkey()): pool[2:]},
        "blockhashWithMetadata": {"blockhash": list(range(32)), "lastValidBlockHeight": 123},
    }
    return d


def test_assemble_puts_our_compute_budget_first_and_needs_only_our_signature():
    kp = Keypair()
    swap = assemble(build_response(kp.pubkey()), str(kp.pubkey()), 300_000, 0.0003)
    msg = swap.message
    assert msg.header.num_required_signatures == 1 and msg.account_keys[0] == kp.pubkey()
    progs = [str(msg.account_keys[ix.program_id_index]) for ix in msg.instructions]
    assert progs == [COMPUTE_BUDGET, COMPUTE_BUDGET, ATA, JUP, TOKEN]   # Jupiter's own price dropped
    limit, price = msg.instructions[0].data, msg.instructions[1].data
    assert int.from_bytes(limit[1:5], "little") == 300_000
    assert int.from_bytes(price[1:9], "little") == 1_000_000   # 0.0003 SOL over 300k units: 1 lamport a unit
    assert swap.min_out == 900_000 and swap.route == ["Pump.fun"] and swap.price_impact_pct == pytest.approx(0.4)
    assert len(msg.address_table_lookups) == 1   # the route's lookup table is used


def test_assemble_refuses_foreign_programs_other_signers_and_no_route():
    kp = Keypair()
    me = str(kp.pubkey())
    drain = {"programId": str(Keypair().pubkey()), "accounts": [acc(me, True, True)], "data": ""}
    with pytest.raises(BuildError, match="unexpected program"):
        assemble(build_response(me, extra=[drain]), me, 300_000, 0.0003)
    with pytest.raises(BuildError, match="other signers"):
        assemble(build_response(me, swap_signers=[Keypair().pubkey()]), me, 300_000, 0.0003)
    with pytest.raises(BuildError, match="no route"):
        assemble({"error": "No routes found"}, me, 300_000, 0.0003)


def test_wallet_signs_its_own_message_only():
    kp = Keypair()
    swap = assemble(build_response(kp.pubkey()), str(kp.pubkey()), 300_000, 0.0003)
    tx = VersionedTransaction.from_bytes(Wallet(kp).sign_message(swap.message))
    assert all(tx.verify_with_results())
    with pytest.raises(WalletError):
        Wallet(Keypair()).sign_message(swap.message)


def token_account_data(amount: int) -> list:
    raw = bytes(64) + amount.to_bytes(8, "little") + bytes(93)
    return [base64.b64encode(raw).decode(), "base64"]


class BuildRpc:
    """Fake RPC: 10 SOL in the wallet; the simulation leaves `after_sol` and `after_tokens` in our ATA."""

    def __init__(self, after_sol=9.95, after_tokens=1_000_000, token_raw=0, fail=None):
        self.after_sol, self.after_tokens, self.token_raw, self.fail = after_sol, after_tokens, token_raw, fail
        self.sent, self.watched = [], None

    async def get_balance_sol(self, owner):
        self.owner = owner
        return 10.0 if not self.sent else self.after_sol

    async def get_token_balance(self, owner, mint):
        self.owner, self.mint = owner, mint
        return (self.token_raw if not self.sent else self.after_tokens), 6

    async def get_transaction(self, sig):
        tok = lambda raw: ([{"owner": self.owner, "mint": self.mint,  # noqa: E731
                             "uiTokenAmount": {"amount": str(raw), "decimals": 6}}] if raw else [])
        return {"transaction": {"message": {"accountKeys": [self.owner]}},
                "meta": {"err": None, "fee": 5000, "preBalances": [int(10 * LAMPORTS_PER_SOL)],
                         "postBalances": [int(round(self.after_sol * LAMPORTS_PER_SOL))],
                         "preTokenBalances": tok(self.token_raw), "postTokenBalances": tok(self.after_tokens)}}

    async def simulate_transaction(self, b64, watch=None):
        self.watched = watch
        accounts = [{"lamports": int(self.after_sol * LAMPORTS_PER_SOL)}]
        accounts += [{"data": token_account_data(self.after_tokens)}, None][: len(watch or []) - 1]
        return {"value": {"err": self.fail, "accounts": accounts}}

    async def send_transaction(self, b64, skip_preflight=True):
        self.sent.append(b64)
        return "SIG"

    async def signature_status(self, sig):
        return {"confirmationStatus": "confirmed", "err": None}


class BuildJupiter:
    def __init__(self, response=None, error=None):
        self.response, self.error, self.calls = response, error, []

    async def build(self, input_mint, output_mint, amount, taker, slippage_bps):
        self.calls.append((input_mint, output_mint, amount, slippage_bps))
        if self.error:
            raise self.error
        return self.response


def executor(rpc, jup, kp):
    return LiveExecutor(ExecutionConfig(router="build"), Wallet(kp), rpc, jup, pumpportal=None)


def buy(sol=0.05):
    return OrderRequest(mint=MINT, side=Side.BUY, stage=Stage.CURVE, sol_amount=sol, slippage_bps=1500,
                        sol_price_usd=150.0)


async def test_build_route_buys_on_the_curve_without_pumpportal():
    kp = Keypair()
    rpc, jup = BuildRpc(), BuildJupiter(build_response(kp.pubkey()))
    fill = await executor(rpc, jup, kp).buy(buy())
    assert fill.success and fill.sol_amount == pytest.approx(0.05) and fill.token_amount == pytest.approx(1.0)
    assert jup.calls == [(SOL_MINT, MINT, 50_000_000, 1500)]
    assert rpc.watched[1:] == token_accounts(str(kp.pubkey()), MINT)   # our token accounts are checked
    tx = VersionedTransaction.from_bytes(base64.b64decode(rpc.sent[0]))
    assert all(tx.verify_with_results())


async def test_build_route_refuses_what_doesnt_deliver_or_fails():
    kp = Keypair()
    # the tokens don't arrive (e.g. routed to someone else's account)
    rpc = BuildRpc(after_tokens=10)
    fill = await executor(rpc, BuildJupiter(build_response(kp.pubkey())), kp).buy(buy())
    assert not fill.success and "promised at least 900000" in fill.error and not rpc.sent
    # it would take 0.015 SOL more than the order: fine under a 15% slippage allowance, not on this route
    rpc = BuildRpc(after_sol=9.935)
    fill = await executor(rpc, BuildJupiter(build_response(kp.pubkey())), kp).buy(buy())
    assert not fill.success and "would take 0.0650" in fill.error and not rpc.sent
    # it would take far more SOL than the order
    rpc = BuildRpc(after_sol=9.0)
    fill = await executor(rpc, BuildJupiter(build_response(kp.pubkey())), kp).buy(buy())
    assert not fill.success and "would take" in fill.error and not rpc.sent
    # a program error in the simulation
    rpc = BuildRpc(fail={"InstructionError": [3, {"Custom": 6001}]})
    fill = await executor(rpc, BuildJupiter(build_response(kp.pubkey())), kp).buy(buy())
    assert not fill.success and "fails" in fill.error and not rpc.sent
    # Jupiter has no route: a failed order, not a crash
    fill = await executor(BuildRpc(), BuildJupiter(error=ApiError("HTTP 400", status=400, body="no route")), kp).buy(buy())
    assert not fill.success and "jupiter build" in fill.error


async def test_build_route_sell_must_pay_what_the_route_promised():
    kp = Keypair()
    sell = OrderRequest(mint=MINT, side=Side.SELL, stage=Stage.MIGRATED, token_amount=1.0, slippage_bps=1500,
                        sol_price_usd=150.0)
    resp = build_response(kp.pubkey(), out=60_000_000, min_out=51_000_000)   # promises 0.051+ SOL (15% slippage)
    rpc = BuildRpc(after_sol=10.0001, after_tokens=0, token_raw=1_000_000)    # pays almost nothing
    fill = await executor(rpc, BuildJupiter(resp), kp).sell(sell)
    assert not fill.success and "simulated sell pays" in fill.error and not rpc.sent
    rpc = BuildRpc(after_sol=10.059, after_tokens=0, token_raw=1_000_000)
    jup = BuildJupiter(resp)
    fill = await executor(rpc, jup, kp).sell(sell)
    assert fill.success and fill.sol_amount == pytest.approx(0.059) and jup.calls[0][:3] == (MINT, SOL_MINT, 1_000_000)


def test_token_helpers_and_the_cost_model():
    assert token_amount({"data": token_account_data(42)}) == 42 and token_amount(None) is None
    a, b = token_accounts("vines1vzrYbzLMRdu58ou5XTby4qAqVRLmqo36NKPTg", SOL_MINT)
    assert a == "HrkQ1Cof5kEYWBsy7QHMzVsp9M2XkrdcyYWRmmNokFBc" and a != b   # matches Jupiter's own
    auto, build = CostModel(ExecutionConfig(router="auto")), CostModel(ExecutionConfig(router="build"))
    assert auto.aggregator_fee_pct(Stage.CURVE, 0.1) == 0.5 and build.aggregator_fee_pct(Stage.CURVE, 0.1) == 0.0
    assert build.aggregator_fee_pct(Stage.MIGRATED, 0.1) == 0.0 and auto.aggregator_fee_pct(Stage.MIGRATED, 0.1) == 0.5


async def test_build_route_refuses_a_minimum_out_below_our_own_slippage():
    kp = Keypair()
    sell = OrderRequest(mint=MINT, side=Side.SELL, stage=Stage.MIGRATED, token_amount=1.0, slippage_bps=1500,
                        sol_price_usd=150.0)
    resp = build_response(kp.pubkey(), out=60_000_000, min_out=1_000)          # a near-zero floor: tampered
    rpc = BuildRpc(after_sol=10.059, after_tokens=0, token_raw=1_000_000)
    fill = await executor(rpc, BuildJupiter(resp), kp).sell(sell)
    assert not fill.success and "under our slippage floor" in fill.error and not rpc.sent
