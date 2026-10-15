"""The outside review's live-path audit (ChatGPT, read-only, at 9e606a0, Oct 15): ten findings, all checked against
the code and all holding. One test (or more) per finding, written as the review proposed them: inject the fault,
then check the books. Fakes only: no network, real signing where a transaction is built."""

import asyncio
import base64
import shutil

import pytest
from solders.keypair import Keypair
from solders.transaction import VersionedTransaction

from memebot.config import Config, ExecutionConfig
from memebot.engine import BUYS_IN_FLIGHT_KEY, LOOKUP_GRACE_S, UNKNOWN_OUTCOME
from memebot.execution.live import LiveExecutor
from memebot.execution.paper import PaperExecutor
from memebot.execution.wallet import Wallet
from memebot.models import Fill, OrderRequest, Side, Stage
from memebot.portfolio.store import IN_FLIGHT, Store
from memebot.utils.clock import SimClock

from .test_audit_fixes import open_position
from .test_concurrency_audit_oct11 import PROCEEDS, Chain, at_g31, live
from .test_engine import make_engine
from .test_hybrid_audit import Pools
from .test_live_executor import COIN, FakeJupiter, FakeRpc, token_account, tx_record, unsigned_tx_for


@pytest.fixture(autouse=True)
def fast_settling(monkeypatch):
    monkeypatch.setattr(LiveExecutor, "poll_s", 0.0)
    monkeypatch.setattr(LiveExecutor, "meta_wait_s", 0.0)
    monkeypatch.setattr(LiveExecutor, "expiry_wait_s", 0.2)


class FakePP:
    def __init__(self, kp):
        self.kp = kp

    async def build_trade(self, **kw):
        return unsigned_tx_for(self.kp.pubkey())


class SimRpc(FakeRpc):
    """A node whose simulation says `sim` (or raises it) and whose transaction records are `records`."""

    def __init__(self, sim, decimals=6, records=None):
        super().__init__(decimals=decimals)
        self.sim, self.records = sim, records

    async def simulate_transaction(self, b64, watch=None):
        if isinstance(self.sim, Exception):
            raise self.sim
        return {"value": self.sim}

    async def get_transaction(self, sig):
        if self.records == "none":
            return None
        return await super().get_transaction(sig)


def sale(urgent=False, **kw):
    return OrderRequest(mint=COIN, side=Side.SELL, stage=Stage.CURVE, token_amount=5.0, decimals=6, slippage_bps=2500,
                        sol_price_usd=117.0, urgent=urgent, **kw)


# --- 1: an urgent sale can't sign a third party's transaction unchecked -------------------------------------------

async def test_1_an_urgent_jupiter_order_sale_is_not_signed_when_its_simulation_is_unavailable():
    kp = Keypair()
    rpc = SimRpc(RuntimeError("rpc down"))
    rpc.token_raw = 5 * 10**6
    jup = FakeJupiter(kp.pubkey(), out_amount=250_000_000)
    ex = LiveExecutor(ExecutionConfig(router="jupiter"), Wallet(kp), rpc, jup, None)
    fill = await ex.sell(sale(urgent=True))
    assert not fill.success and "simulation unavailable" in fill.error and jup.executed is None
    # nor one whose simulation doesn't show the wallet: an attacker's transfer could hide there
    rpc.sim = {"err": None, "accounts": []}
    fill = await ex.sell(sale(urgent=True))
    assert not fill.success and "didn't return the wallet" in fill.error and jup.executed is None


# --- 2: a stop mid-trade keeps what was sent, and the restart settles it ------------------------------------------

class CrashingChain(Chain):
    """Chain (a live executor on a fake chain) whose sale lands and then the bot dies: the journal is copied the
    moment the transaction goes out, which is what a restart finds."""

    def __init__(self, db, crash_db, **kw):
        super().__init__(**kw)
        self.db, self.crash_db = db, crash_db

    async def sell(self, req):
        sig = f"SIG{len(self.sent)}"
        req.on_send(sig)                                # what the live executor does just before sending
        shutil.copy(self.db, self.crash_db)             # the bot dies here: this is the journal on disk
        self.sent.append(sig)
        self.tokens[req.mint] = 0
        self.sol += PROCEEDS
        self.landed[sig] = Fill(True, Side.SELL, req.mint, sol_amount=PROCEEDS, token_amount=req.token_amount,
                                fees_sol=0.0001, signature=sig)
        raise asyncio.CancelledError


async def test_2_a_sale_the_bot_died_during_is_booked_from_its_record_after_the_restart(tmp_path):
    db, crash_db = tmp_path / "j.db", tmp_path / "crash.db"
    chain = CrashingChain(db, crash_db, sol=1.0)
    eng, clock = live(chain, Store(db))
    a = at_g31(eng, clock)
    chain.tokens["AAA"] = 55_555
    eng.store.upsert_position(a)
    with pytest.raises(asyncio.CancelledError):
        await eng._sell(a, 1.0, "hybrid exit", False, clock.now(), a.entry_price_usd)
    [row] = Store(crash_db).query("SELECT * FROM trades WHERE side='sell'")
    assert row["signature"] == "SIG0" and row["error"] == IN_FLIGHT and row["position_id"] == a.id
    # the restart: the position is open, its tokens are gone, the journal has the sale's signature
    plain = Chain(sol=chain.sol)
    plain.landed, plain.tokens = chain.landed, chain.tokens
    eng2, clock2 = live(plain, Store(crash_db), clock=SimClock(clock.now() + 60))
    eng2.pool_prices = Pools({"AAA": 0.98})
    eng2.restore_state()
    b = eng2.portfolio.positions["AAA"]
    await eng2._sell(b, 1.0, "hybrid exit", False, clock2.now(), b.entry_price_usd)
    clock2.advance(31)
    await eng2._sell(b, 1.0, "hybrid exit", False, clock2.now(), b.entry_price_usd)
    assert not b.is_open and b.realized_sol == pytest.approx(PROCEEDS) and plain.sent == []
    assert "landed for 0.0600 SOL" in b.exit_reason


async def test_2_a_settled_sale_and_its_position_are_one_write_and_replace_the_in_flight_row(tmp_path):
    chain = Chain(sol=1.0)
    eng, clock = live(chain, Store(tmp_path / "j.db"))
    a = at_g31(eng, clock)
    chain.tokens["AAA"] = 55_555
    inner = chain.sell

    async def sell(req):
        req.on_send("SIG0")
        return await inner(req)
    chain.sell = sell
    await eng._sell(a, 1.0, "hybrid exit", False, clock.now(), a.entry_price_usd)
    rows = eng.store.query("SELECT success, error FROM trades WHERE signature='SIG0'")
    assert [(r["success"], r["error"]) for r in rows] == [(1, None)]       # the in-flight row became the outcome
    saved = eng.store.query("SELECT status, realized_sol FROM positions WHERE id=?", (a.id,))[0]
    assert saved["status"] == "closed" and saved["realized_sol"] == pytest.approx(PROCEEDS)


class BuyChain(Chain):
    """Chain that also knows landed buys: `bought` is what each signature's record says."""

    def __init__(self, **kw):
        super().__init__(**kw)
        self.bought = {}

    async def landed_buy(self, signature, mint):
        return self.bought.get(signature)


async def test_2_a_buy_the_bot_died_during_becomes_a_managed_position_after_the_restart(tmp_path):
    db, crash_db = tmp_path / "j.db", tmp_path / "crash.db"
    eng, market, clock = make_engine()
    eng.store = Store(db)

    async def crashing_buy(req):
        req.on_send("SIGB")
        shutil.copy(db, crash_db)                       # the bot dies with the buy out
        raise asyncio.CancelledError
    eng.executor.buy = crashing_buy
    with pytest.raises(asyncio.CancelledError):
        await open_position(eng, clock)
    j = Store(crash_db)
    [row] = j.query("SELECT * FROM trades WHERE side='buy'")
    assert row["signature"] == "SIGB" and row["error"] == IN_FLIGHT and row["sol_amount"] > 0
    info = j.kv_get(BUYS_IN_FLIGHT_KEY)["SIGB"]
    assert info["mint"] == "GOOD" and info["strategy"] == "momentum" and info["stage"]
    j.close()
    # the restart: the tokens are in the wallet, the record says what the buy cost
    chain = BuyChain(sol=1.0)
    chain.tokens["GOOD"] = 2_000_000
    chain.bought["SIGB"] = Fill(True, Side.BUY, "GOOD", sol_amount=0.0512, token_amount=2.0, fees_sol=0.0002,
                                signature="SIGB")
    eng2, _ = live(chain, Store(crash_db), clock=SimClock(clock.now() + 60))
    eng2.restore_state()
    assert await eng2._adopt_buys() == 1
    p = eng2.portfolio.positions["GOOD"]
    assert p.strategy == "momentum" and p.entry_sol == pytest.approx(0.0512) and p.tokens == 2.0 and p.is_open
    assert eng2.store.kv_get(BUYS_IN_FLIGHT_KEY) == {}
    [row] = eng2.store.query("SELECT success, position_id FROM trades WHERE signature='SIGB'")
    assert row["success"] == 1 and row["position_id"] == p.id
    assert await eng2._adopt_buys() == 0                                    # once


async def test_2_a_landed_buy_without_its_record_is_adopted_from_the_wallet_after_a_wait(tmp_path):
    chain = BuyChain(sol=1.0)
    eng, clock = live(chain, Store(tmp_path / "j.db"))
    eng.store.kv_set(BUYS_IN_FLIGHT_KEY, {"SIGB": {"mint": "NEW", "symbol": "new", "strategy": "boost",
                                                   "stage": "curve", "sol": 0.05, "ts": clock.now()}})
    assert await eng._adopt_buys() == 0                    # no tokens: nothing (yet)
    chain.tokens["NEW"] = 3_000_000
    assert await eng._adopt_buys() == 0                    # tokens but no record yet: wait for it
    clock.advance(121)
    assert await eng._adopt_buys() == 1
    p = eng.portfolio.positions["NEW"]
    assert p.stage == Stage.CURVE and p.entry_sol == pytest.approx(0.05) and p.tokens == pytest.approx(3.0)
    # a buy that never landed is dropped once its blockhash is long dead
    eng.store.kv_set(BUYS_IN_FLIGHT_KEY, {"SIGX": {"mint": "NONE", "sol": 0.05, "ts": clock.now() - 700}})
    assert await eng._adopt_buys() == 0 and eng.store.kv_get(BUYS_IN_FLIGHT_KEY) == {}


# --- 3: one zero read, or a look-up that fails, doesn't write a position off ------------------------------------

async def test_3_one_stale_zero_read_doesnt_abandon_the_position():
    chain = Chain(sol=1.0)
    eng, clock = live(chain)
    a = at_g31(eng, clock)
    chain.tokens["AAA"] = 55_555
    reads = []

    async def stale(req):                               # the node behind the sale reads zero; the tokens are there
        reads.append(1)
        return Fill(False, Side.SELL, req.mint, error="no token balance")
    chain.sell = stale
    await eng._sell(a, 1.0, "hybrid exit", False, clock.now(), a.entry_price_usd)
    clock.advance(31)
    await eng._sell(a, 1.0, "hybrid exit", False, clock.now(), a.entry_price_usd)
    assert a.is_open and len(reads) == 2 and "AAA" not in eng._zero_since   # the fresh read found them
    assert a.failed_sells == 0                                              # and no tries count towards a write-off


async def test_3_a_failed_look_up_postpones_the_close_and_a_later_one_books_the_sale():
    chain = Chain(sol=1.0)
    chain.unknown = True
    eng, clock = live(chain)
    a = at_g31(eng, clock)
    chain.tokens["AAA"] = 55_555
    await eng._sell(a, 1.0, "hybrid exit", False, clock.now(), a.entry_price_usd)   # lands, outcome unknown
    landed = chain.landed

    async def down(signature, mint):
        raise RuntimeError("node down")
    chain.landed_sale = down
    for _ in range(2):
        clock.advance(31)
        await eng._sell(a, 1.0, "hybrid exit", False, clock.now(), a.entry_price_usd)
    assert a.is_open                                     # not written off while the record can't be read

    async def up(signature, mint):
        return landed.get(signature)
    chain.landed_sale = up
    clock.advance(31)
    await eng._sell(a, 1.0, "hybrid exit", False, clock.now(), a.entry_price_usd)
    clock.advance(31)
    await eng._sell(a, 1.0, "hybrid exit", False, clock.now(), a.entry_price_usd)
    assert not a.is_open and a.realized_sol == pytest.approx(PROCEEDS)


async def test_3_an_hour_of_failed_look_ups_writes_off_and_names_the_signatures():
    chain = Chain(sol=1.0)
    chain.unknown = True
    eng, clock = live(chain)
    a = at_g31(eng, clock)
    chain.tokens["AAA"] = 55_555
    await eng._sell(a, 1.0, "hybrid exit", False, clock.now(), a.entry_price_usd)

    async def down(signature, mint):
        raise RuntimeError("node down")
    chain.landed_sale = down
    clock.advance(31)
    await eng._sell(a, 1.0, "hybrid exit", False, clock.now(), a.entry_price_usd)
    clock.advance(31)
    await eng._sell(a, 1.0, "hybrid exit", False, clock.now(), a.entry_price_usd)
    assert a.is_open
    clock.advance(LOOKUP_GRACE_S)
    await eng._sell(a, 1.0, "hybrid exit", False, clock.now(), a.entry_price_usd)
    clock.advance(31)
    await eng._sell(a, 1.0, "hybrid exit", False, clock.now(), a.entry_price_usd)
    assert not a.is_open and "check SIG0" in a.exit_reason


# --- 5: no transaction record: never the whole wallet's SOL --------------------------------------------------------

def pp_executor(rpc):
    kp = Keypair()
    return LiveExecutor(ExecutionConfig(router="auto"), Wallet(kp), rpc, None, FakePP(kp)), kp


async def test_5_a_sale_without_its_record_stays_unresolved_instead_of_reading_the_wallet():
    rpc = SimRpc({"err": None, "accounts": [{"lamports": int(10.2e9)}]}, records="none")
    rpc.token_raw = 5 * 10**6
    ex, _ = pp_executor(rpc)
    fill = await ex.sell(sale())
    assert not fill.success and fill.error.startswith(UNKNOWN_OUTCOME) and fill.signature and rpc.sent


async def test_5_a_buy_without_its_record_reads_its_own_coin_and_the_orders_sol():
    class R(SimRpc):
        reads = 0

        async def get_token_balance(self, owner, mint):
            R.reads += 1
            return (0 if R.reads == 1 else 7_000_000), 6           # nothing before, 7 tokens after

        async def get_balance_sol(self, owner):
            return 10.0 if not self.sent else 3.0                     # other trades moved the wallet meanwhile
    rpc = R({"err": None, "accounts": [{"lamports": int(9.45e9)}, token_account(10**9), None]}, records="none")
    ex, _ = pp_executor(rpc)
    fill = await ex.buy(OrderRequest(mint=COIN, side=Side.BUY, stage=Stage.CURVE, sol_amount=0.5, slippage_bps=1500,
                                     sol_price_usd=117.0))
    assert fill.success and fill.token_amount == pytest.approx(7.0)
    assert 0.5 <= fill.sol_amount < 0.51                               # the order's SOL and fee, not 7 SOL


# --- 6: Jupiter /order: a lost answer is an unknown outcome with our signature ----------------------------------

async def test_6_an_order_execute_that_times_out_is_an_unknown_outcome_journaled_before_it_went_out():
    kp = Keypair()
    rpc = SimRpc({"err": None, "accounts": [{"lamports": int(10.25e9)}]})
    rpc.token_raw = 5 * 10**6
    jup = FakeJupiter(kp.pubkey(), out_amount=250_000_000)
    seen = []

    async def lost(signed_b64, request_id):
        seen.append(("execute", str(VersionedTransaction.from_bytes(base64.b64decode(signed_b64)).signatures[0])))
        raise asyncio.TimeoutError("read timed out")
    jup.execute = lost
    ex = LiveExecutor(ExecutionConfig(router="jupiter"), Wallet(kp), rpc, jup, None)
    fill = await ex.sell(sale(on_send=lambda sig: seen.append(("journal", sig))))
    assert not fill.success and fill.error.startswith(UNKNOWN_OUTCOME)
    assert seen[0][0] == "journal" and seen[0][1] == seen[1][1] == fill.signature   # journaled first, same tx


# --- 7: a wallet read that spans a trade isn't taken for the cash ----------------------------------------------

async def test_7_a_buy_landing_during_the_minutes_wallet_read_isnt_deducted_twice():
    chain = Chain(sol=1.0)
    eng, clock = live(chain)
    eng.portfolio.cash_sol = 1.0

    async def balance():
        with eng._order_out():                          # a buy starts and lands while the read is out
            chain.sol = 0.95
        return chain.sol
    eng.wallet_balance = balance
    await eng.record_equity_once()
    assert eng.portfolio.cash_sol == pytest.approx(1.0)   # the buy's own fill books the 0.05; the next read checks

    async def quiet():
        return chain.sol
    eng.wallet_balance = quiet
    await eng.record_equity_once()
    assert eng.portfolio.cash_sol == pytest.approx(0.95)


# --- 8: a sale that nets less than its fees is a loss, not a gain -----------------------------------------------

async def test_8_a_negative_net_sale_is_booked_negative_live_on_recovery_and_in_paper():
    class R(SimRpc):
        async def get_transaction(self, sig):
            return tx_record(self.owner, self.mint, 10.0, 9.99995, 5 * 10**6, 0, 6)   # the fee beat the proceeds
    rpc = R({"err": None, "accounts": [{"lamports": int(10.2e9)}]})
    rpc.token_raw = 5 * 10**6
    ex, _ = pp_executor(rpc)
    rpc.sim = {"err": None, "accounts": [{"lamports": int(10.00001e9)}]}
    fill = await ex.sell(sale())
    assert fill.success and fill.sol_amount == pytest.approx(-0.00005) and fill.price_usd is None
    rec = await ex.landed_sale("SIG", COIN)
    assert rec.sol_amount == pytest.approx(-0.00005)
    cfg = Config()
    cfg.paper.fail_rate, cfg.paper.extra_slippage_bps = 0.0, 0
    paper = PaperExecutor(cfg.paper, cfg.execution, clock=SimClock(), sleep_for_latency=False)
    dust = await paper.sell(OrderRequest(mint="D", side=Side.SELL, stage=Stage.MIGRATED, token_amount=1.0,
                                         slippage_bps=5000, reference_price_usd=1e-9, liquidity_usd=1e9,
                                         sol_price_usd=150.0))
    assert dust.success and dust.sol_amount < 0
