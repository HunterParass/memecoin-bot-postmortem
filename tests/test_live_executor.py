"""Live executor against fake Jupiter / RPC / PumpPortal. No network, real signing."""

import pytest
import base64

from solders.hash import Hash
from solders.keypair import Keypair
from solders.message import MessageV0
from solders.signature import Signature
from solders.system_program import TransferParams, transfer
from solders.transaction import VersionedTransaction

from memebot.config import ExecutionConfig
from memebot.data.jupiter import parse_order
from memebot.data.solana_rpc import MintInfo
from memebot.execution.live import LiveExecutor
from memebot.execution.wallet import Wallet
from memebot.models import OrderRequest, Side, Stage

COIN = "4VzfVh87yd2aNgUpS9275DQoAJvxbpBxYivTsWZ7pump"   # a real address: our token accounts for it are derived


@pytest.fixture(autouse=True)
def unchecked_routers_for_these_tests(monkeypatch):
    """These tests drive the /order and PumpPortal paths themselves (their own guards); a real run refuses those
    routers outright since round 5 (live.UNCHECKED_ROUTER), which test_live_path_audit_oct15 covers."""
    monkeypatch.setattr(LiveExecutor, "unchecked_routers", True)


def token_account(amount: int) -> dict:
    raw = bytes(64) + amount.to_bytes(8, "little") + bytes(93)
    return {"lamports": 2_039_280, "data": [base64.b64encode(raw).decode(), "base64"]}


def unsigned_tx_for(pubkey) -> bytes:
    ix = transfer(TransferParams(from_pubkey=pubkey, to_pubkey=Keypair().pubkey(), lamports=1))
    msg = MessageV0.try_compile(pubkey, [ix], [], Hash.default())
    return bytes(VersionedTransaction.populate(msg, [Signature.default()]))


@pytest.fixture(autouse=True)
def fast_settling(monkeypatch):
    monkeypatch.setattr(LiveExecutor, "poll_s", 0.0)
    monkeypatch.setattr(LiveExecutor, "meta_wait_s", 0.0)
    monkeypatch.setattr(LiveExecutor, "expiry_wait_s", 0.2)


def tx_record(owner, mint, sol_before, sol_after, raw_before, raw_after, decimals, fee=5000, err=None):
    """What getTransaction returns for a landed swap: our SOL and token balances before and after it."""
    def tok(raw):
        return [{"accountIndex": 1, "owner": owner, "mint": mint,
                 "uiTokenAmount": {"amount": str(raw), "decimals": decimals}}] if raw else []
    return {"transaction": {"message": {"accountKeys": [owner, "ATA"]}},
            "meta": {"err": err, "fee": fee, "preBalances": [int(sol_before * 1e9), 0],
                     "postBalances": [int(round(sol_after * 1e9)), 2_039_280],
                     "preTokenBalances": tok(raw_before), "postTokenBalances": tok(raw_after)}}


class FakeRpc:
    def __init__(self, decimals=9, token_raw=0):
        self.decimals = decimals
        self.token_raw = token_raw
        self.sent = []
        self.owner = self.mint = None

    async def get_balance_sol(self, owner):
        self.owner = owner
        return 10.0

    async def get_transaction(self, sig):
        """A buy (nothing held yet) gets 1,000 tokens for 0.5 SOL; a sell gives everything held for 0.25 SOL."""
        if self.token_raw:
            return tx_record(self.owner, self.mint, 10.0, 10.25, self.token_raw, 0, self.decimals)
        return tx_record(self.owner, self.mint, 10.0, 9.5, 0, 1_000 * 10**self.decimals, self.decimals)

    async def get_mint_info(self, mint):
        return MintInfo(mint=mint, program="x", decimals=self.decimals, supply=1, mint_authority=None, freeze_authority=None)

    async def get_token_balance(self, owner, mint):
        self.owner, self.mint = owner, mint
        return self.token_raw, self.decimals

    async def send_transaction(self, b64, skip_preflight=True):
        self.sent.append(b64)
        return "SIG"

    async def get_token_accounts(self, owner):
        return []

    async def simulate_transaction(self, b64, watch=None):
        """As a node answers: the wallet after a 0.5 SOL buy (or a 0.25 SOL sale) and our token accounts."""
        self.simulated = getattr(self, "simulated", 0) + 1
        sol = 10.25 if self.token_raw else 9.5
        toks = [token_account(0 if self.token_raw else 2_000 * 10**self.decimals) for _ in (watch or [])[1:]]
        return {"value": {"err": None, "accounts": [{"lamports": int(sol * 1e9)}, *toks]}}

    async def signature_status(self, sig):
        return {"confirmationStatus": "confirmed", "err": None}


class FakeJupiter:
    def __init__(self, wallet_pubkey, out_amount):
        self.pubkey = wallet_pubkey
        self.out_amount = out_amount
        self.executed = None
        self.orders = []

    async def order(self, in_mint, out_mint, amount, taker=None, slippage_bps=None):
        self.orders.append((in_mint, out_mint, amount, slippage_bps))
        tx = base64.b64encode(unsigned_tx_for(self.pubkey)).decode()
        return parse_order({"requestId": "r1", "transaction": tx, "inAmount": str(amount),
                            "outAmount": str(self.out_amount), "priceImpact": -0.4, "feeBps": 50, "router": "metis"})

    async def execute(self, signed_b64, request_id):
        tx = VersionedTransaction.from_bytes(base64.b64decode(signed_b64))
        assert all(tx.verify_with_results())  # our signature is valid
        self.executed = request_id
        amt_in, amt_out = self.orders[-1][2], self.out_amount
        return {"status": "Success", "signature": "SIG", "code": 0,
                "totalInputAmount": str(amt_in), "totalOutputAmount": str(amt_out)}


async def test_jupiter_buy_uses_onchain_decimals_and_signs():
    kp = Keypair()
    w = Wallet(kp)
    rpc = FakeRpc(decimals=9)
    jup = FakeJupiter(kp.pubkey(), out_amount=2_000 * 10**9)
    ex = LiveExecutor(ExecutionConfig(router="jupiter"), w, rpc, jup, None)
    req = OrderRequest(mint=COIN, side=Side.BUY, stage=Stage.MIGRATED, sol_amount=0.5, sol_price_usd=117.0)
    fill = await ex.buy(req)
    assert fill.success and jup.executed == "r1"
    assert fill.token_amount == 2_000  # 9 decimals respected, not 6
    assert fill.sol_amount == 0.5
    assert fill.price_usd == 0.5 * 117.0 / 2_000


async def test_jupiter_partial_sell_amount():
    kp = Keypair()
    rpc = FakeRpc(decimals=9, token_raw=2_000 * 10**9)
    jup = FakeJupiter(kp.pubkey(), out_amount=250_000_000)
    ex = LiveExecutor(ExecutionConfig(router="jupiter"), Wallet(kp), rpc, jup, None)
    req = OrderRequest(mint=COIN, side=Side.SELL, stage=Stage.MIGRATED, token_amount=1_000, sol_price_usd=117.0,
                       decimals=9)   # the position's decimals: a node saying otherwise is refused (round 5)
    fill = await ex.sell(req)
    assert fill.success
    assert jup.orders[-1][2] == 1_000 * 10**9  # sold half, not everything
    assert fill.sol_amount == 0.25


async def test_sell_with_empty_wallet_reports_no_balance():
    kp = Keypair()
    ex = LiveExecutor(ExecutionConfig(), Wallet(kp), FakeRpc(token_raw=0), FakeJupiter(kp.pubkey(), 1), None)
    fill = await ex.sell(OrderRequest(mint=COIN, side=Side.SELL, stage=Stage.MIGRATED, token_amount=5))
    assert not fill.success and fill.error == "no token balance"


async def test_pumpportal_curve_buy_signs_and_sends():
    kp = Keypair()

    class FakePP:
        async def build_trade(self, **kw):
            assert kw["action"] == "buy" and kw["denominated_in_sol"] is True
            assert kw["priority_fee_sol"] == 0.0002          # the order's own fee beats the default
            return unsigned_tx_for(kp.pubkey())

    class BalRpc(FakeRpc):
        def __init__(self):
            super().__init__(decimals=6)
            self.n = 0

        async def get_balance_sol(self, owner):
            self.n += 1
            return 10.0 if self.n <= 2 else 9.49  # before check, before trade, after trade

        async def get_token_balance(self, owner, mint):
            self.owner, self.mint = owner, mint
            return (0, 6) if not self.sent else (3_000_000 * 10**6, 6)

        async def get_transaction(self, sig):
            return tx_record(self.owner, self.mint, 10.0, 9.49, 0, 3_000_000 * 10**6, 6)

    rpc = BalRpc()
    ex = LiveExecutor(ExecutionConfig(router="auto"), Wallet(kp), rpc, None, FakePP())
    fill = await ex.buy(OrderRequest(mint=COIN, side=Side.BUY, stage=Stage.CURVE, sol_amount=0.5,
                                     slippage_bps=1500, sol_price_usd=117.0, priority_fee_sol=0.0002))
    # the transaction's own signature, never the one the node answers with (round 5)
    assert fill.success and fill.signature not in (None, "SIG") and len(fill.signature) > 60
    assert fill.token_amount == 3_000_000
    assert abs(fill.sol_amount - 0.51) < 1e-9
    assert rpc.sent


async def test_pumpportal_transactions_are_simulated_and_refused_when_they_fail_or_drain_the_wallet():
    kp = Keypair()

    class FakePP:
        async def build_trade(self, **kw):
            return unsigned_tx_for(kp.pubkey())

    class SimRpc(FakeRpc):
        def __init__(self, sim):
            super().__init__(decimals=6)
            self.sim = sim

        async def simulate_transaction(self, b64, watch=None):
            if isinstance(self.sim, Exception):
                raise self.sim
            return {"value": self.sim}

    def buy(rpc):
        ex = LiveExecutor(ExecutionConfig(router="auto"), Wallet(kp), rpc, None, FakePP())
        return ex.buy(OrderRequest(mint=COIN, side=Side.BUY, stage=Stage.CURVE, sol_amount=0.5,
                                   slippage_bps=1500, sol_price_usd=117.0))

    failing = SimRpc({"err": {"InstructionError": [0, "Custom"]}, "accounts": None})
    fill = await buy(failing)
    assert not fill.success and "simulated transaction fails" in fill.error and not failing.sent
    drain = SimRpc({"err": None, "accounts": [{"lamports": 0}]})            # would empty the 10 SOL wallet
    fill = await buy(drain)
    assert not fill.success and "would take 10.0000 SOL" in fill.error and not drain.sent
    fine = SimRpc({"err": None, "accounts": [{"lamports": int(9.45 * 1e9)}, token_account(10**9), None]})
    assert (await buy(fine)).success and fine.sent
    down = SimRpc(RuntimeError("rpc down"))
    fill = await buy(down)
    assert not fill.success and "simulation unavailable" in fill.error      # never buy blind
    # an urgent sale isn't signed blind either: PumpPortal builds the whole transaction, and a tampered one could
    # send the wallet away (live-path audit Oct 15, finding 1). It fails and is retried.
    for switch in (True, False):
        ex = LiveExecutor(ExecutionConfig(router="auto", simulate_before_send=switch), Wallet(kp),
                          SimRpc(RuntimeError("rpc down")), None, FakePP())
        ex.rpc.token_raw = 5 * 10**6
        sell = await ex.sell(OrderRequest(mint=COIN, side=Side.SELL, stage=Stage.CURVE, token_amount=5.0,
                                          decimals=6, slippage_bps=2500, sol_price_usd=117.0, urgent=True))
        assert not sell.success and "simulation unavailable" in sell.error and not ex.rpc.sent


async def test_priority_fee_follows_the_network_when_asked_and_stays_clamped():
    from memebot.execution.fees import PriorityFeeEstimator

    class FeeRpc:
        def __init__(self, fees):
            self.fees, self.calls = fees, 0

        async def call(self, method, params=None):
            assert method == "getRecentPrioritizationFees"
            self.calls += 1
            return [{"slot": i, "prioritizationFee": f} for i, f in enumerate(self.fees)]

    rpc = FeeRpc([0, 10_000, 50_000, 100_000, 500_000, 1_000_000, 2_000_000, 4_000_000])
    est = PriorityFeeEstimator(rpc, percentile=75, compute_units=200_000, min_sol=0.00005, max_sol=0.003)
    fee = await est.estimate()          # 75th percentile: 2,000,000 micro-lamports/CU x 200k CU = 0.0004 SOL
    assert fee == pytest.approx(0.0004) and await est.estimate() == fee and rpc.calls == 1
    assert await PriorityFeeEstimator(FeeRpc([0, 0, 0]), min_sol=0.00005).estimate() == 0.00005   # floor
    assert await PriorityFeeEstimator(FeeRpc([10**9] * 4), max_sol=0.003).estimate() == 0.003   # ceiling

    kp = Keypair()
    seen = []

    class FakePP:
        async def build_trade(self, **kw):
            seen.append(kw["priority_fee_sol"])
            return unsigned_tx_for(kp.pubkey())

    class R(FakeRpc):
        async def call(self, method, params=None):
            return [{"prioritizationFee": 1_000_000}] * 4      # -> 0.0002 SOL at 200k CU

    ex = LiveExecutor(ExecutionConfig(router="auto", dynamic_priority_fee=True), Wallet(kp), R(decimals=6), None,
                      FakePP())
    await ex.buy(OrderRequest(mint=COIN, side=Side.BUY, stage=Stage.CURVE, sol_amount=0.1, slippage_bps=1500,
                              sol_price_usd=117.0, priority_fee_sol=0.0001))
    ex.rpc.token_raw = 5 * 10**6
    await ex.sell(OrderRequest(mint=COIN, side=Side.SELL, stage=Stage.CURVE, token_amount=5.0, decimals=6,
                               slippage_bps=2500, sol_price_usd=117.0, urgent=True))
    assert seen[0] == pytest.approx(0.0001)                 # a cheap buy keeps its lower fee
    assert seen[1] == pytest.approx(0.0006)                 # an urgent sell pays the going rate x3


class SettleRpc(FakeRpc):
    """A PumpPortal curve trade whose settling we script: `statuses` are what getSignatureStatuses answers in turn
    (an Exception is raised), `height` the block height, `record` what getTransaction returns."""

    def __init__(self, statuses, record="default", height=0):
        super().__init__(decimals=6)
        self.statuses, self.record, self.height = list(statuses), record, height

    async def signature_status(self, sig, search_history=False):
        st = self.statuses.pop(0) if len(self.statuses) > 1 else self.statuses[0]
        if isinstance(st, Exception):
            raise st
        return st

    async def get_block_height(self):
        return self.height

    async def get_transaction(self, sig):
        return await super().get_transaction(sig) if self.record == "default" else self.record


def curve_buy_executor(rpc, kp):
    class FakePP:
        async def build_trade(self, **kw):
            return unsigned_tx_for(kp.pubkey())
    return LiveExecutor(ExecutionConfig(router="auto", confirm_timeout_s=0.05), Wallet(kp), rpc, None, FakePP())


def curve_buy():
    return OrderRequest(mint=COIN, side=Side.BUY, stage=Stage.CURVE, sol_amount=0.5, slippage_bps=1500,
                        sol_price_usd=117.0)


async def test_a_status_error_after_sending_doesnt_make_a_landed_buy_a_failure():
    kp = Keypair()
    ok = {"confirmationStatus": "confirmed", "err": None}
    rpc = SettleRpc([RuntimeError("429"), RuntimeError("429"), ok])
    fill = await curve_buy_executor(rpc, kp).buy(curve_buy())
    assert fill.success and fill.token_amount == 1_000 and abs(fill.sol_amount - 0.5) < 1e-9


async def test_an_unsettled_send_is_unknown_not_failed_and_a_failed_one_is_failed():
    kp = Keypair()
    fill = await curve_buy_executor(SettleRpc([RuntimeError("rpc down")]), kp).buy(curve_buy())
    assert not fill.success and fill.error.startswith("unknown outcome")       # it may have landed
    fill = await curve_buy_executor(SettleRpc([None]), kp).buy(curve_buy())
    assert not fill.success and "blockhash expired" in fill.error              # waited out its whole life
    fill = await curve_buy_executor(SettleRpc([{"err": {"InstructionError": [2, "x"]}}]), kp).buy(curve_buy())
    assert not fill.success and fill.error.startswith("tx error")


async def test_the_fill_comes_from_the_transactions_own_record_not_the_wallet():
    kp = Keypair()
    ok = {"confirmationStatus": "confirmed", "err": None}

    class Busy(SettleRpc):
        async def get_balance_sol(self, owner):
            self.owner = owner
            return 10.0 if not self.sent else 10.3          # another trade's 0.3 SOL sale landed meanwhile
    fill = await curve_buy_executor(Busy([ok]), kp).buy(curve_buy())
    assert fill.success and abs(fill.sol_amount - 0.5) < 1e-9 and fill.fees_sol >= 0.000005
    # a confirmed buy whose record shows no tokens (or none at all, with a lagging wallet) isn't a 0-token success
    rpc = SettleRpc([ok], record=None)
    fill = await curve_buy_executor(rpc, kp).buy(curve_buy())
    assert not fill.success and fill.error.startswith("unknown outcome")
