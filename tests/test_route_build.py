"""The fee-free swap route (Jupiter /build, assembled and signed here): no network, real signing."""

import base64
import json
from pathlib import Path

import pytest
from solders.keypair import Keypair
from solders.transaction import VersionedTransaction

from memebot.config import ExecutionConfig
from memebot.constants import LAMPORTS_PER_SOL, PUMP_PROGRAM, SOL_MINT
from memebot.execution.live import LiveExecutor
from memebot.execution.route_build import (COMPUTE_BUDGET, BuildError, UnsafeRoute, _anchor, assemble,
                                           token_accounts, token_amount)
from memebot.execution.wallet import Wallet, WalletError
from memebot.models import Fill, OrderRequest, Side, Stage
from memebot.risk.costs import CostModel
from memebot.utils.http import ApiError

JUP = "JUP6LkbZbjS1jKKwapdHNy74zcZ3tLUZoi5QNyVTaV4"
TOKEN = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"
ATA = "ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJA8knL"
SYSTEM = "11111111111111111111111111111111"
MEMO = "MemoSq4gqABAXKb96qnH8TysNcWxMyWCqXgDLGmfcHr"
MINT = "4VzfVh87yd2aNgUpS9275DQoAJvxbpBxYivTsWZ7pump"
EVENT_AUTHORITY = "D8cy77BBepLMngZx6ZukaTff5hCt1HrWyKk3Hnd9oitf"


def acc(pubkey, signer=False, writable=False):
    return {"pubkey": str(pubkey), "isSigner": signer, "isWritable": writable}


def jupiter_route(taker, in_mint, out_mint, in_amount, out, min_out, pool=(), signers=()):
    """Jupiter v6 `route` as in its IDL: our authority, our source and destination accounts, no separate destination
    or platform fee account (the program id stands for None), the AMM leg's accounts after; data: the route plan,
    in_amount, quoted_out_amount, slippage_bps (what makes min_out on-chain), platform_fee_bps."""
    me = str(taker)
    slip = (out - min_out) * 10_000 // out if out else 0
    data = (_anchor("route") + (1).to_bytes(4, "little") + bytes([33, 100, 0, 1]) + in_amount.to_bytes(8, "little")
            + out.to_bytes(8, "little") + slip.to_bytes(2, "little") + bytes([0]))
    accounts = [acc(TOKEN), acc(me, signer=True), acc(token_accounts(me, in_mint)[0], writable=True),
                acc(token_accounts(me, out_mint)[0], writable=True), acc(JUP), acc(out_mint), acc(JUP),
                acc(EVENT_AUTHORITY), acc(JUP)] + [acc(p, writable=True) for p in pool] + [acc(s, signer=True) for s in signers]
    return {"programId": JUP, "accounts": accounts, "data": base64.b64encode(data).decode(),
            "fit": [str(taker), out, min_out, list(pool), [str(s) for s in signers]]}


def build_response(taker, out=1_000_000, min_out=900_000, extra=None, swap_signers=()):
    pool = [str(Keypair().pubkey()) for _ in range(4)]
    our_ata = token_accounts(str(taker), MINT)[0]
    d = {
        "inAmount": "50000000", "outAmount": str(out), "otherAmountThreshold": str(min_out),
        "priceImpactPct": "0.004",
        "routePlan": [{"swapInfo": {"label": "Pump.fun"}}],
        "computeBudgetInstructions": [{"programId": COMPUTE_BUDGET, "accounts": [], "data": "AwcGAAAAAAAA"}],
        # CreateIdempotent: payer, the new account, its owner, mint, System, token program
        "setupInstructions": [{"programId": ATA, "accounts": [acc(taker, True, True), acc(our_ata, writable=True),
                                                               acc(taker), acc(MINT), acc(SYSTEM), acc(TOKEN)],
                               "data": "AQ=="}],
        "swapInstruction": jupiter_route(taker, SOL_MINT, MINT, 50_000_000, out, min_out, pool, swap_signers),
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

    async def get_token_accounts(self, owner):
        return []


class BuildJupiter:
    def __init__(self, response=None, error=None):
        self.response, self.error, self.calls = response, error, []

    async def build(self, input_mint, output_mint, amount, taker, slippage_bps):
        self.calls.append((input_mint, output_mint, amount, slippage_bps))
        if self.error:
            raise self.error
        fit = (self.response.get("swapInstruction") or {}).get("fit")
        if fit:   # Jupiter's route for what was asked: from our input token account to our output one
            me, out, min_out, pool, signers = fit
            self.response = dict(self.response, swapInstruction=jupiter_route(me, input_mint, output_mint, amount,
                                                                              out, min_out, pool, signers))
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


# ---- the instruction-level guard (route_build.check_route) ---------------------------------------------------

def ix(program, accounts, data: bytes) -> dict:
    return {"programId": str(program), "accounts": accounts, "data": base64.b64encode(data).decode()}


def sol_transfer(src, dst, lamports=10_000_000):
    return ix(SYSTEM, [acc(src, True, True), acc(dst, writable=True)],
              (2).to_bytes(4, "little") + lamports.to_bytes(8, "little"))


def token_transfer(src, dst, owner, checked=False, amount=1_000_000):
    if checked:
        return ix(TOKEN, [acc(src, writable=True), acc(MINT), acc(dst, writable=True), acc(owner, signer=True)],
                  bytes([12]) + amount.to_bytes(8, "little") + bytes([6]))
    return ix(TOKEN, [acc(src, writable=True), acc(dst, writable=True), acc(owner, signer=True)],
              bytes([3]) + amount.to_bytes(8, "little"))


def close_account(account, dst, owner):
    return ix(TOKEN, [acc(account, writable=True), acc(dst, writable=True), acc(owner, signer=True)], bytes([9]))


def stranger() -> str:
    return str(Keypair().pubkey())


def test_a_clean_sol_wrapping_route_passes():
    """What /build sends for a buy paid in SOL: wrap it in our WSOL account, swap, unwrap back to us; plus a memo
    and a direct pump.fun buy of the order's own coin."""
    kp = Keypair()
    me = str(kp.pubkey())
    wsol = token_accounts(me, SOL_MINT)[0]
    resp = build_response(kp.pubkey())
    resp["setupInstructions"] = [
        ix(ATA, [acc(me, True, True), acc(wsol, writable=True), acc(me), acc(SOL_MINT), acc(SYSTEM), acc(TOKEN)],
           bytes([1])),
        sol_transfer(me, wsol),
        ix(TOKEN, [acc(wsol, writable=True)], bytes([17])),                       # SyncNative
        *resp["setupInstructions"],                                                # our token account for the coin
    ]
    resp["cleanupInstruction"] = close_account(wsol, me, me)
    resp["otherInstructions"] = [ix(MEMO, [acc(me, signer=True)], b"memebot")]
    swap = assemble(resp, me, 300_000, 0.0003, mints=(SOL_MINT, MINT), max_in=50_000_000)
    progs = [str(swap.message.account_keys[i.program_id_index]) for i in swap.message.instructions]
    assert progs[2:] == [ATA, SYSTEM, TOKEN, ATA, JUP, TOKEN, MEMO]
    # a direct pump.fun buy of the order's own coin as the route's swap: buy(tokens out, max SOL in)
    resp["swapInstruction"] = ix(PUMP_PROGRAM, [acc(stranger(), writable=True), acc(MINT), acc(me, True, True)],
                                 _anchor("buy") + (900_000).to_bytes(8, "little") + (50_000_000).to_bytes(8, "little"))
    swap = assemble(resp, me, 300_000, 0.0003, mints=(SOL_MINT, MINT), max_in=50_000_000)
    assert str(swap.message.account_keys[swap.message.instructions[6].program_id_index]) == PUMP_PROGRAM


@pytest.mark.parametrize("case", ["sol to a stranger", "unknown program", "tokens to a stranger",
                                  "checked tokens to a stranger", "close to a stranger", "set authority",
                                  "approve", "our account via a lookup table", "ata for a stranger",
                                  "pump trade of another coin", "system assign"])
async def test_a_route_that_could_move_our_funds_elsewhere_is_never_signed_or_sent(case):
    kp = Keypair()
    me = str(kp.pubkey())
    mine = token_accounts(me, MINT)[0]
    resp = build_response(kp.pubkey())
    who = stranger()
    bad = {
        "sol to a stranger": sol_transfer(me, who),
        "unknown program": ix(stranger(), [acc(me, True, True)], b""),
        "tokens to a stranger": token_transfer(mine, who, me),
        "checked tokens to a stranger": token_transfer(mine, who, me, checked=True),
        "close to a stranger": close_account(mine, who, me),
        "set authority": ix(TOKEN, [acc(mine, writable=True), acc(me, signer=True)],
                            bytes([6, 2, 1]) + bytes(Keypair().pubkey())),
        "approve": ix(TOKEN, [acc(mine, writable=True), acc(who), acc(me, signer=True)],
                      bytes([4]) + (10**12).to_bytes(8, "little")),
        "our account via a lookup table": sol_transfer(me, mine),
        "ata for a stranger": ix(ATA, [acc(me, True, True), acc(token_accounts(who, MINT)[0], writable=True),
                                       acc(who), acc(MINT), acc(SYSTEM), acc(TOKEN)], bytes([1])),
        "pump trade of another coin": ix(PUMP_PROGRAM, [acc(stranger(), writable=True), acc(stranger()),
                                                        acc(me, True, True)], _anchor("buy") + bytes(16)),
        "system assign": ix(SYSTEM, [acc(me, True, True)], (1).to_bytes(4, "little") + bytes(32)),
    }[case]
    resp["otherInstructions"] = [bad]
    if case == "our account via a lookup table":
        # the response says this table holds our token account; on-chain it could hold anyone's
        resp["addressesByLookupTableAddress"][stranger()] = [mine]
    with pytest.raises(UnsafeRoute, match="lookup table" if "lookup" in case else None):
        assemble(resp, me, 300_000, 0.0003, mints=(SOL_MINT, MINT))
    rpc = BuildRpc()
    fill = await executor(rpc, BuildJupiter(resp), kp).buy(buy())
    assert not fill.success and fill.error.startswith("unsafe route") and not rpc.sent and rpc.watched is None


async def test_an_unsafe_route_is_recorded_every_time_and_told_once():
    from .test_audit_fixes import open_position
    from .test_engine import make_engine

    eng, market, clock = make_engine()
    p = await open_position(eng, clock)
    sent = []

    async def send(kind, msg):
        sent.append((kind, msg))

    async def refused(req):
        return Fill(False, Side.SELL, req.mint, error="unsafe route: instruction 7: a SOL transfer to X")
    eng.notifier.send = send
    eng.executor.sell = refused
    await eng.sell_position(p.mint)
    await eng.sell_position(p.mint)
    rows = eng.store.query("SELECT message FROM events WHERE kind='unsafe_route'")
    assert len(rows) == 2 and "a SOL transfer to X" in rows[0]["message"]
    assert [k for k, m in sent if "safety check" in m] == ["error"] and p.is_open


class RentRpc(BuildRpc):
    """A buy that creates our token account: its record shows the account going from 0 to the rent (0.00151384 SOL
    for a Token-2022 account since Solana's rent cut), and the wallet paying the stake, the fee and that rent."""

    RENT = 1_513_840

    def __init__(self):
        super().__init__(after_sol=10 - 0.05 - self.RENT / LAMPORTS_PER_SOL - 0.000005)
        self.balance_reads = 0

    async def get_token_balance(self, owner, mint):
        self.balance_reads += 1
        return await super().get_token_balance(owner, mint)

    async def get_transaction(self, sig):
        tx = await super().get_transaction(sig)
        ata = token_accounts(self.owner, self.mint)[1]           # pump coins are Token-2022
        tx["transaction"]["message"]["accountKeys"].append(ata)
        tx["meta"]["preBalances"].append(0)
        tx["meta"]["postBalances"].append(self.RENT)
        return tx


async def test_a_live_buy_books_the_token_accounts_rent_as_refundable_not_as_a_cost():
    """Ideas #268: the rent comes back when the account is closed after the exit, so booking it as part of the
    buy made every live trade read ~3% worse than it was (0.0015 SOL on a 0.05 SOL trade)."""
    kp = Keypair()
    rpc = RentRpc()
    fill = await executor(rpc, BuildJupiter(build_response(kp.pubkey())), kp).buy(buy())
    assert fill.success and fill.sol_amount == pytest.approx(0.05 + 0.000005 + 0.00001)   # stake, fee, the close's fee
    assert fill.fees_sol == pytest.approx(0.000015)
    # an account that won't be closed: its rent is a cost of the trade
    rpc = RentRpc()
    ex = LiveExecutor(ExecutionConfig(router="build", close_empty_accounts=False), Wallet(kp), rpc,
                      BuildJupiter(build_response(kp.pubkey())), pumpportal=None)
    fill = await ex.buy(buy())
    assert fill.success and fill.sol_amount == pytest.approx(0.05 + 0.000005 + 0.00151384)


async def test_a_build_sale_reads_the_token_balance_once():
    """Ideas #268: each second a BOOST sale lands later costs ~1.2 points; the sale used to read the token balance
    twice (and the wallet before asking for the route): now once, with the SOL read alongside the route."""
    kp = Keypair()
    sell = OrderRequest(mint=MINT, side=Side.SELL, stage=Stage.MIGRATED, token_amount=1.0, slippage_bps=1000,
                        sol_price_usd=150.0)
    rpc = RentRpc()
    rpc.token_raw, rpc.after_tokens, rpc.after_sol = 1_000_000, 0, 10.059
    jup = BuildJupiter(build_response(kp.pubkey(), out=60_000_000, min_out=54_000_000))
    fill = await executor(rpc, jup, kp).sell(sell)
    assert fill.success and fill.sol_amount == pytest.approx(0.059) and rpc.balance_reads == 1
    # a route that fails still reports cleanly with the reads running alongside it
    fill = await executor(RentRpc(), BuildJupiter(error=ApiError("HTTP 400", status=400, body="no route")), kp).buy(buy())
    assert not fill.success and "jupiter build" in fill.error


# ---- Jupiter's v2 routes (Ideas #311: since ~Oct 2026 /build returns route_v2, which the guard didn't know, so every
# live trade on the default route would have been refused as an "unsafe route"; found by research/live_rehearsal.py)

V2_FIXTURE = Path(__file__).parent / "fixtures" / "jupiter_build_v2.json"
TOKEN22 = "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb"


def test_real_v2_build_responses_for_a_pump_coin_pass_the_guard():
    d = json.loads(V2_FIXTURE.read_text())
    me, coin = d["taker"], d["coin"]
    for side, mints, amount in (("buy", (SOL_MINT, coin), 50_000_000), ("sell", (coin, SOL_MINT), 1_000_000_000)):
        resp = d[side]
        assert base64.b64decode(resp["swapInstruction"]["data"])[:8] == _anchor("route_v2")
        swap = assemble(resp, me, 300_000, 0.0001, mints=mints, max_in=amount)
        assert swap.min_out == int(resp["otherAmountThreshold"]) and swap.route == ["Pump.fun Amm"]
        # the amounts are read from the v2 layout (a buy's wrap transfer is held to the order's amount too, round 4)
        with pytest.raises(UnsafeRoute, match="may take|lamports out of the wallet"):
            assemble(resp, me, 300_000, 0.0001, mints=mints, max_in=amount - 1)


def jupiter_route_v2(taker, in_mint, out_mint, in_amount=50_000_000, out=1_000_000, slip=1000, fee=0, surplus=0,
                     dest=None, src=None, authority=None, shared=False):
    """Jupiter v6 `route_v2` / `shared_accounts_route_v2` as in the program's on-chain IDL: in_amount u64,
    quoted_out_amount u64, slippage_bps u16, platform_fee_bps u16, positive_slippage_bps u16 first (after shared's u8
    id), the route plan after."""
    me = str(taker)
    src = src or token_accounts(me, in_mint)[0]
    dst = token_accounts(me, out_mint)[0]
    head = _anchor("shared_accounts_route_v2") + bytes([3]) if shared else _anchor("route_v2")
    data = (head + in_amount.to_bytes(8, "little") + out.to_bytes(8, "little") + slip.to_bytes(2, "little")
            + fee.to_bytes(2, "little") + surplus.to_bytes(2, "little") + (1).to_bytes(4, "little")
            + bytes([77, 16, 39, 0, 1]))
    auth = acc(authority or me, signer=authority is None)
    tail = [acc(in_mint), acc(out_mint), acc(TOKEN), acc(TOKEN22), acc(EVENT_AUTHORITY), acc(JUP)]
    if shared:
        accounts = ([acc(stranger()), auth, acc(src, writable=True), acc(stranger(), writable=True),
                     acc(stranger(), writable=True), acc(dst, writable=True)] + tail)
    else:
        accounts = ([auth, acc(src, writable=True), acc(dst, writable=True)] + tail[:4]
                    + [acc(dest or JUP, writable=bool(dest))] + tail[4:])
    accounts += [acc(stranger(), writable=True) for _ in range(3)]
    return {"programId": JUP, "accounts": accounts, "data": base64.b64encode(data).decode()}


@pytest.mark.parametrize("shared", [False, True])
def test_a_clean_v2_route_passes(shared):
    kp = Keypair()
    me = str(kp.pubkey())
    resp = build_response(kp.pubkey())
    resp["swapInstruction"] = jupiter_route_v2(me, SOL_MINT, MINT, shared=shared)
    swap = assemble(resp, me, 300_000, 0.0003, mints=(SOL_MINT, MINT), max_in=50_000_000)
    assert swap.min_out == 900_000


@pytest.mark.parametrize("case, kw, why", [
    ("platform fee", {"fee": 50}, "platform fee"),
    ("a cut of the output above the quote", {"surplus": 5000}, "above the quote"),
    ("pays another account", {"dest": "stranger"}, "pays to"),
    ("spends from another authority", {"authority": "stranger"}, "another authority"),
    ("takes from someone else's account", {"src": "stranger"}, "takes from"),
    ("takes more than the order", {"in_amount": 60_000_000}, "may take"),
    ("near-zero floor on-chain", {"slip": 9900}, "under the route's minimum"),
])
@pytest.mark.parametrize("shared", [False, True])
def test_a_v2_route_that_could_cost_us_is_refused(case, kw, why, shared):
    if shared and case == "pays another account":
        pytest.skip("the shared route has no separate destination account")
    kp = Keypair()
    me = str(kp.pubkey())
    kw = {k: (stranger() if v == "stranger" else v) for k, v in kw.items()}
    resp = build_response(kp.pubkey())
    resp["swapInstruction"] = jupiter_route_v2(me, SOL_MINT, MINT, shared=shared, **kw)
    with pytest.raises(UnsafeRoute, match=why):
        assemble(resp, me, 300_000, 0.0003, mints=(SOL_MINT, MINT), max_in=50_000_000)


async def test_a_routes_age_runs_from_its_quote_not_from_the_slower_wallet_reads_beside_it():
    """Oct 26 (the attempt-record work): the route's freshness clock started once the wallet reads beside it had also
    come back, so a slow read made a route that had waited 12 s look new. It runs from the route's answer now."""
    import asyncio

    from memebot.utils.clock import SimClock

    kp, clock = Keypair(), SimClock()

    class SlowRead(BuildRpc):
        reads = 0

        async def get_balance_sol(self, owner):
            self.reads += 1
            if self.reads == 2:                   # the read beside the route (the first is the buy's own check)
                await asyncio.sleep(0)            # the route's answer comes first...
                clock.advance(12.0)               # ...then this read takes 12 s
            return await super().get_balance_sol(owner)

    rpc, jup = SlowRead(), BuildJupiter(build_response(kp.pubkey()))
    ex = LiveExecutor(ExecutionConfig(router="build"), Wallet(kp), rpc, jup, pumpportal=None, clock=clock)
    fill = await ex.buy(buy())
    assert fill.success and len(jup.calls) == 2           # 12 s old after its checks: built again before sending
