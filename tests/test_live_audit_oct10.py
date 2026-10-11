"""Live-path audit, Oct 10 (Solana at 200 ms slots: a blockhash lives ~150 blocks = ~30 s, blocks hold less compute).

Each test describes a problem in the live executor or the engine's exit loop that would cost time or money with
real funds. They failed on the code as audited and pass since the fixes of Oct 11 (Ideas #299). Fakes only: no
network, real signing."""

import asyncio
import base64

import pytest
from solders.hash import Hash
from solders.keypair import Keypair
from solders.transaction import VersionedTransaction

from memebot.config import ExecutionConfig
from memebot.execution.live import LiveExecutor
from memebot.execution.route_build import COMPUTE_BUDGET, token_accounts
from memebot.execution.wallet import Wallet
from memebot.models import OrderRequest, Side, Stage
from memebot.utils.clock import SimClock

from .test_route_build import MINT, BuildJupiter, BuildRpc, build_response

SLOT_S = 0.2              # SIMD-0525: 200 ms slots
BLOCKHASH_LIFE = 150      # blocks a blockhash stays valid
PRIORITY_FEE_SOL = 0.0001 # execution.priority_fee_sol, what a BOOST sale pays


@pytest.fixture(autouse=True)
def no_real_waits(monkeypatch):
    # the fakes advance the simulated clock instead (one 0.8 s poll per status read)
    monkeypatch.setattr(LiveExecutor, "poll_s", 0.0)
    monkeypatch.setattr(LiveExecutor, "meta_wait_s", 0.0)


def boost_sale(slippage_bps=1000):
    """The BOOST sale after graduation: PumpSwap, not urgent, sell_slippage_bps 1000."""
    return OrderRequest(mint=MINT, side=Side.SELL, stage=Stage.MIGRATED, token_amount=1.0, slippage_bps=slippage_bps,
                        sol_price_usd=150.0)


class SlotRpc(BuildRpc):
    """The chain at 200 ms slots: the block height follows the clock (5 blocks a second). Holds 1.0 token, the sale
    pays 0.059 SOL. `lands`: whether the sale ever lands; `slow_first_sim_s`: how long the first simulation takes
    (an RPC timing out and retrying: 10 s timeout x 3 attempts in utils/http.py)."""

    def __init__(self, clock, lands=True, slow_first_sim_s=0.0):
        super().__init__(after_sol=10.059, after_tokens=0, token_raw=1_000_000)
        self.clock, self.t0, self.base = clock, clock.now(), 1_000_000
        self.lands, self.slow_first_sim_s, self.sims = lands, slow_first_sim_s, 0
        self.first_send: dict[str, tuple[str, int, float]] = {}   # signature -> (blockhash, height, time) at first send

    def height(self) -> int:
        return self.base + int((self.clock.now() - self.t0) / SLOT_S + 1e-9)

    async def get_block_height(self):
        return self.height()

    async def simulate_transaction(self, b64, watch=None):
        self.sims += 1
        if self.sims == 1 and self.slow_first_sim_s:
            self.clock.advance(self.slow_first_sim_s)
        return await super().simulate_transaction(b64, watch)

    async def send_transaction(self, b64, skip_preflight=True):
        tx = VersionedTransaction.from_bytes(base64.b64decode(b64))
        sig = str(tx.signatures[0])
        self.first_send.setdefault(sig, (str(tx.message.recent_blockhash), self.height(), self.clock.now()))
        self.sent.append(b64)
        return sig

    async def signature_status(self, sig, search_history=False):
        if self.lands:
            return {"confirmationStatus": "confirmed", "err": None}
        if not search_history:
            self.clock.advance(0.8)   # LiveExecutor.poll_s between reads
        return None


class FreshJupiter(BuildJupiter):
    """/build with a new blockhash each call, valid for 150 blocks from the chain's height at that moment."""

    def __init__(self, rpc: SlotRpc, taker):
        super().__init__(build_response(taker, out=60_000_000, min_out=54_000_000))
        self.rpc, self.last_valid = rpc, {}

    async def build(self, input_mint, output_mint, amount, taker, slippage_bps):
        resp = dict(await super().build(input_mint, output_mint, amount, taker, slippage_bps))
        bh = str(Hash.new_unique())
        self.last_valid[bh] = self.rpc.height() + BLOCKHASH_LIFE
        resp["blockhashWithMetadata"] = {"blockhash": bh, "lastValidBlockHeight": self.last_valid[bh]}
        return resp


def live(rpc, jup, kp, **exe):
    return LiveExecutor(ExecutionConfig(router="build", **exe), Wallet(kp), rpc, jup, pumpportal=None,
                        clock=rpc.clock)


async def test_a_dropped_sale_is_known_dead_when_its_blockhash_expires_not_15_s_later():
    """CONFIRMED BUG (live.py:483). With the blockhash's lastValidBlockHeight known (every /build swap), _confirm only
    starts asking whether it expired once confirm_timeout_s (45 s) has passed. At 400 ms slots a blockhash lived ~60 s
    so that was early; at 200 ms it is dead at ~30 s, and a dropped BOOST sale holds the position (and the 10 s
    retry) ~15 s past the moment it can no longer land: ~1.2 points of the stake a second (cost_audit_study)."""
    kp = Keypair()
    rpc = SlotRpc(SimClock(), lands=False)
    fill = await live(rpc, FreshJupiter(rpc, kp.pubkey()), kp).sell(boost_sale())
    assert not fill.success and "expired" in (fill.error or ""), fill.error
    [(_, _, sent_at)] = rpc.first_send.values()
    waited = rpc.clock.now() - sent_at
    assert waited <= 36.0, f"gave up on a dead transaction {waited:.0f} s after sending it (dead after ~30 s)"


async def test_a_signed_sale_is_not_broadcast_after_its_blockhash_expired():
    """CONFIRMED BUG (live.py:372-380, solana_rpc.py:186). The swap is signed, then simulated, then sent. The simulation
    is one RPC call that can take ~31 s (10 s timeout, 2 retries, backoff) and runs with replaceRecentBlockhash, so it
    can't notice the blockhash died meanwhile; nothing checks lastValidBlockHeight before the send. At 200 ms slots
    the bot then broadcasts a transaction that can't land and waits 45 s to find out. Fix: before sending, rebuild (or
    refuse) when the height is past lastValidBlockHeight or the build is older than ~20 s."""
    kp = Keypair()
    rpc = SlotRpc(SimClock(), lands=True, slow_first_sim_s=31.0)
    jup = FreshJupiter(rpc, kp.pubkey())
    fill = await live(rpc, jup, kp).sell(boost_sale())
    dead = [(h, jup.last_valid[bh]) for bh, h, _ in rpc.first_send.values() if h > jup.last_valid[bh]]
    assert not dead, f"broadcast at block {dead[0][0]} a transaction valid until block {dead[0][1]}"
    assert fill.success or not rpc.sent


async def test_a_sale_that_lands_and_fails_books_the_fee_it_paid():
    """CONFIRMED BUG (live.py:273-274, 291-292). A transaction that lands with an error (slippage: Jupiter's 6001)
    still pays the base fee and the whole priority fee (price x requested units: 0.0001 SOL). The Fill says
    fees_sol=0, so engine._sell's `cash_sol -= fill.fees_sol` books nothing and the book drifts above the wallet by
    ~0.2 points of a 0.05 SOL stake per failed sale (the 10 s BOOST retries)."""
    kp = Keypair()

    class FailsOnChain(SlotRpc):
        async def signature_status(self, sig, search_history=False):
            return {"confirmationStatus": "confirmed", "err": {"InstructionError": [3, {"Custom": 6001}]}}

        async def get_transaction(self, sig):
            tx = await super().get_transaction(sig)
            tx["meta"].update(err={"InstructionError": [3, {"Custom": 6001}]}, fee=105_000,
                              postBalances=[10 * 10**9 - 105_000], postTokenBalances=tx["meta"]["preTokenBalances"])
            return tx

    rpc = FailsOnChain(SimClock())
    fill = await live(rpc, FreshJupiter(rpc, kp.pubkey()), kp).sell(boost_sale())
    assert not fill.success and "6001" in (fill.error or "")
    assert fill.fees_sol >= PRIORITY_FEE_SOL, f"a landed, failed sale booked {fill.fees_sol} SOL of fees"


async def test_the_dynamic_priority_fee_asks_about_accounts_the_sale_write_locks():
    """CONFIRMED BUG (fees.py:32, live.py:429). getRecentPrioritizationFees reports the fee to land a transaction that
    write-locks the given accounts. The estimator passes pump.fun's program id, which no transaction write-locks, so it
    gets each slot's network-wide minimum (mostly 0, Ideas #272) and every trade pays the 0.00005 floor: with
    execution.dynamic_priority_fee on (#132: "turn on before live") a BOOST sale pays half the fixed fee, whatever the
    contention on its PumpSwap pool. Fix: ask about the route's writable pool accounts (and cap the fee relative to
    the trade's size, since priority_fee_max_sol 0.003 is 6% of a 0.05 SOL stake)."""
    kp = Keypair()
    me = str(kp.pubkey())

    class FeeRpc(SlotRpc):
        def __init__(self, clock):
            super().__init__(clock)
            self.asked = []

        async def call(self, method, params=None):
            assert method == "getRecentPrioritizationFees"
            self.asked.append(list(params[0]))
            return [{"slot": i, "prioritizationFee": 0} for i in range(150)]

    rpc = FeeRpc(SimClock())
    jup = FreshJupiter(rpc, kp.pubkey())
    fill = await live(rpc, jup, kp, dynamic_priority_fee=True).sell(boost_sale())
    assert fill.success and rpc.asked
    ours = {me, *token_accounts(me, MINT)}
    pool = {a["pubkey"] for a in jup.response["swapInstruction"]["accounts"]
            if a["isWritable"] and not a["isSigner"] and a["pubkey"] not in ours}
    assert any(set(accounts) & pool for accounts in rpc.asked), \
        f"priced the fee from {rpc.asked}, none of which the sale write-locks"


async def test_the_compute_limit_follows_what_the_swap_uses():
    """RISK (route_build.py:116-117, config.py:586). Every /build swap asks for 300,000 compute units whatever it uses
    (a PumpSwap sale through Jupiter: ~100-150k). The scheduler ranks by fee per requested unit and reserves the
    requested units against the block's and the pool's write-lock limits, so the same 0.0001 SOL buys ~2.5x less
    priority than it could, and in smaller 200 ms blocks a 300k request is harder to fit. The simulation the bot
    already runs reports unitsConsumed: ask for that plus a margin (re-sign; assembling is local)."""
    kp = Keypair()

    class Units(SlotRpc):
        async def simulate_transaction(self, b64, watch=None):
            res = await super().simulate_transaction(b64, watch)
            res["value"]["unitsConsumed"] = 110_000
            return res

    rpc = Units(SimClock())
    fill = await live(rpc, FreshJupiter(rpc, kp.pubkey()), kp).sell(boost_sale())
    assert fill.success and rpc.sent
    msg = VersionedTransaction.from_bytes(base64.b64decode(rpc.sent[0])).message
    keys = list(msg.account_keys)
    [limit] = [int.from_bytes(bytes(ix.data)[1:5], "little") for ix in msg.instructions
               if str(keys[ix.program_id_index]) == COMPUTE_BUDGET and bytes(ix.data)[:1] == b"\x02"]
    assert limit <= 165_000, f"asked for {limit:,} compute units for a swap that uses 110,000"


async def test_a_sale_in_flight_does_not_freeze_the_next_coins_g30_judgement():
    """CONFIRMED BUG (engine.py:1714 + 2512-2523). fast_exits_once runs every position's exit together, but awaits all
    of them, and the loop waits for that before its next pass. So while coin A's sale settles (live: ~2-4 s when it
    lands, 45-90 s when it's dropped or the RPC is down) no other coin is priced or judged: coin B's hybrid decision at
    g+30 waits, and past g+60 (HYBRID_LATE_S) the hybrid gives up on it and holds it to the 300 s sale. The audit of
    Oct 8 made sales in one pass parallel; the next pass still waits. Fix: run each position's job as its own task
    (the per-position lock already prevents a second decision while a sale is in flight)."""
    from memebot.strategy.boost import GRAD_PRICE_SOL

    from .test_hybrid_audit import Pools, graduated, hybrid_engine

    eng, market, clock = hybrid_engine()
    eng.cfg.exits.fast_price_interval_s = 0.01
    a = graduated(eng, clock, "AAA", since=31.0)     # judged now: 0.98x, under 1.1x: sold
    b = graduated(eng, clock, "BBB", since=20.0)     # judged in 10 s
    a.pair_address, b.pair_address = "PoolA", "PoolB"
    eng.pool_prices = Pools({"AAA": GRAD_PRICE_SOL * 0.98, "BBB": GRAD_PRICE_SOL * 0.98})
    release, sells = asyncio.Event(), []
    paper_sell = eng.executor.sell

    async def sell(req):
        sells.append(req.mint)
        if req.mint == "AAA":
            await release.wait()                      # A's transaction is settling
        return await paper_sell(req)

    eng.executor.sell = sell
    loop = asyncio.create_task(eng._loop("fast_exits", eng.fast_exits_once, eng.cfg.exits.fast_price_interval_s))
    try:
        for _ in range(100):
            if sells:
                break
            await asyncio.sleep(0.01)
        assert sells == ["AAA"]
        clock.advance(11.0)                           # B reaches g+31 while A's sale is still in flight
        for _ in range(50):
            if "BBB" in sells:
                break
            await asyncio.sleep(0.01)
        assert "BBB" in sells, "coin B's g+30 sale waited for coin A's transaction to settle"
        assert sells.count("AAA") == 1                # and A is never sold twice
    finally:
        release.set()
        eng.stop()
        await asyncio.wait_for(loop, 5.0)


async def test_the_fallbacks_keep_the_old_behaviour():
    """No unitsConsumed: the configured limit; a swap that uses more than the limit allows never gets a higher one.
    A landed, failed sale whose record the node doesn't return books what it was built to pay."""
    from memebot.execution.live import BASE_FEE_SOL, compute_limit

    assert compute_limit(None, 300_000) == 300_000 and compute_limit(0, 300_000) == 300_000
    assert compute_limit(400_000, 300_000) == 300_000 and compute_limit(100_000, 300_000) == 140_000
    kp = Keypair()

    class NoRecord(SlotRpc):
        async def signature_status(self, sig, search_history=False):
            return {"confirmationStatus": "confirmed", "err": {"InstructionError": [3, {"Custom": 6001}]}}

        async def get_transaction(self, sig):
            return None

    rpc = NoRecord(SimClock())
    fill = await live(rpc, FreshJupiter(rpc, kp.pubkey()), kp).sell(boost_sale())
    assert not fill.success and fill.fees_sol == pytest.approx(PRIORITY_FEE_SOL + BASE_FEE_SOL)


async def test_a_short_blockhash_is_asked_for_only_when_set():
    """execution.build_blockhash_slots (off by default): passed to Jupiter's /build as blockhashSlotsToExpiry, and a
    build that sat longer than half that life during its checks is built again."""
    kp = Keypair()

    class Asks(FreshJupiter):
        def __init__(self, rpc, taker):
            super().__init__(rpc, taker)
            self.asked = []

        async def build(self, input_mint, output_mint, amount, taker, slippage_bps, **kw):
            self.asked.append(kw.get("blockhash_slots"))
            return await super().build(input_mint, output_mint, amount, taker, slippage_bps)

    rpc = SlotRpc(SimClock())
    jup = Asks(rpc, kp.pubkey())
    assert (await live(rpc, jup, kp).sell(boost_sale())).success and jup.asked == [None]
    rpc = SlotRpc(SimClock(), slow_first_sim_s=5.0)        # 5 s > half of 40 slots (4 s): built again
    jup = Asks(rpc, kp.pubkey())
    assert (await live(rpc, jup, kp, build_blockhash_slots=40).sell(boost_sale())).success and jup.asked == [40, 40]
