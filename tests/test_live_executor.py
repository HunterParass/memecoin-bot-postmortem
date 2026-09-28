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


def unsigned_tx_for(pubkey) -> bytes:
    ix = transfer(TransferParams(from_pubkey=pubkey, to_pubkey=Keypair().pubkey(), lamports=1))
    msg = MessageV0.try_compile(pubkey, [ix], [], Hash.default())
    return bytes(VersionedTransaction.populate(msg, [Signature.default()]))


class FakeRpc:
    def __init__(self, decimals=9, token_raw=0):
        self.decimals = decimals
        self.token_raw = token_raw
        self.sent = []

    async def get_balance_sol(self, owner):
        return 10.0

    async def get_mint_info(self, mint):
        return MintInfo(mint=mint, program="x", decimals=self.decimals, supply=1, mint_authority=None, freeze_authority=None)

    async def get_token_balance(self, owner, mint):
        return self.token_raw, self.decimals

    async def send_transaction(self, b64, skip_preflight=True):
        self.sent.append(b64)
        return "SIG"

    async def simulate_transaction(self, b64, watch=None):
        self.simulated = getattr(self, "simulated", 0) + 1
        return {"value": {"err": None, "accounts": None}}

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
    req = OrderRequest(mint="MINT", side=Side.BUY, stage=Stage.MIGRATED, sol_amount=0.5, sol_price_usd=117.0)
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
    req = OrderRequest(mint="MINT", side=Side.SELL, stage=Stage.MIGRATED, token_amount=1_000, sol_price_usd=117.0)
    fill = await ex.sell(req)
    assert fill.success
    assert jup.orders[-1][2] == 1_000 * 10**9  # sold half, not everything
    assert fill.sol_amount == 0.25


async def test_sell_with_empty_wallet_reports_no_balance():
    kp = Keypair()
    ex = LiveExecutor(ExecutionConfig(), Wallet(kp), FakeRpc(token_raw=0), FakeJupiter(kp.pubkey(), 1), None)
    fill = await ex.sell(OrderRequest(mint="M", side=Side.SELL, stage=Stage.MIGRATED, token_amount=5))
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
            return (0, 6) if not self.sent else (3_000_000 * 10**6, 6)

    rpc = BalRpc()
    ex = LiveExecutor(ExecutionConfig(router="auto"), Wallet(kp), rpc, None, FakePP())
    fill = await ex.buy(OrderRequest(mint="M", side=Side.BUY, stage=Stage.CURVE, sol_amount=0.5,
                                     slippage_bps=1500, sol_price_usd=117.0, priority_fee_sol=0.0002))
    assert fill.success and fill.signature == "SIG"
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
        return ex.buy(OrderRequest(mint="M", side=Side.BUY, stage=Stage.CURVE, sol_amount=0.5,
                                   slippage_bps=1500, sol_price_usd=117.0))

    failing = SimRpc({"err": {"InstructionError": [0, "Custom"]}, "accounts": None})
    fill = await buy(failing)
    assert not fill.success and "simulated transaction fails" in fill.error and not failing.sent
    drain = SimRpc({"err": None, "accounts": [{"lamports": 0}]})            # would empty the 10 SOL wallet
    fill = await buy(drain)
    assert not fill.success and "would take 10.0000 SOL" in fill.error and not drain.sent
    fine = SimRpc({"err": None, "accounts": [{"lamports": int(9.45 * 1e9)}]})
    assert (await buy(fine)).success and fine.sent
    down = SimRpc(RuntimeError("rpc down"))
    fill = await buy(down)
    assert not fill.success and "simulation unavailable" in fill.error      # never buy blind
    ex = LiveExecutor(ExecutionConfig(router="auto"), Wallet(kp), SimRpc(RuntimeError("rpc down")), None, FakePP())
    ex.rpc.token_raw = 5 * 10**6
    sell = await ex.sell(OrderRequest(mint="M", side=Side.SELL, stage=Stage.CURVE, token_amount=5.0, decimals=6,
                                      slippage_bps=2500, sol_price_usd=117.0, urgent=True))
    assert ex.rpc.sent                                                       # an urgent sell still goes out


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
    await ex.buy(OrderRequest(mint="M", side=Side.BUY, stage=Stage.CURVE, sol_amount=0.1, slippage_bps=1500,
                              sol_price_usd=117.0, priority_fee_sol=0.0001))
    ex.rpc.token_raw = 5 * 10**6
    await ex.sell(OrderRequest(mint="M", side=Side.SELL, stage=Stage.CURVE, token_amount=5.0, decimals=6,
                               slippage_bps=2500, sol_price_usd=117.0, urgent=True))
    assert seen[0] == pytest.approx(0.0001)                 # a cheap buy keeps its lower fee
    assert seen[1] == pytest.approx(0.0006)                 # an urgent sell pays the going rate x3
