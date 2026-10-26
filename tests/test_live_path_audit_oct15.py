"""The outside review's live-path audit (ChatGPT, read-only, at 9e606a0, Oct 15): ten findings, all checked against
the code and all holding. One test (or more) per finding, written as the review proposed them: inject the fault,
then check the books. Fakes only: no network, real signing where a transaction is built."""

import asyncio
import base64
import sqlite3

import pytest
from solders.keypair import Keypair
from solders.transaction import VersionedTransaction

from memebot.config import Config, ExecutionConfig
from memebot.engine import BUYS_IN_FLIGHT_KEY, ENTRY_FIXES_KEY, LATE_SALES_KEY, LOOKUP_GRACE_S, UNKNOWN_OUTCOME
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


@pytest.fixture(autouse=True)
def unchecked_routers_for_these_tests(monkeypatch):
    """These tests drive the /order and PumpPortal paths themselves (their own guards); a real run refuses those
    routers outright since round 5 (live.UNCHECKED_ROUTER), which test_live_path_audit_oct15 covers."""
    monkeypatch.setattr(LiveExecutor, "unchecked_routers", True)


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

def crash_copy(db, crash_db):
    """The journal on disk the moment the bot dies, as a restart reads it: SQLite's backup, which takes what the
    journal's write-ahead log holds too (the Oct 26 chaos fixes put the journal in WAL mode: a copy of the .db file
    alone misses the newest writes, which sit in the -wal file until a checkpoint)."""
    src, dst = sqlite3.connect(str(db)), sqlite3.connect(str(crash_db))
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()


class CrashingChain(Chain):
    """Chain (a live executor on a fake chain) whose sale lands and then the bot dies: the journal is copied the
    moment the transaction goes out, which is what a restart finds."""

    def __init__(self, db, crash_db, **kw):
        super().__init__(**kw)
        self.db, self.crash_db = db, crash_db

    async def sell(self, req):
        sig = f"SIG{len(self.sent)}"
        req.on_send(sig)                                # what the live executor does just before sending
        crash_copy(self.db, self.crash_db)              # the bot dies here: this is the journal on disk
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
        crash_copy(db, crash_db)                        # the bot dies with the buy out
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
    # a buy that never landed is dropped once its blockhash is long dead and the wallet has read empty twice a
    # minute apart: one zero read can be a lagging node (fix review, Oct 15)
    eng.store.kv_set(BUYS_IN_FLIGHT_KEY, {"SIGX": {"mint": "NONE", "sol": 0.05, "ts": clock.now() - 700}})
    assert await eng._adopt_buys() == 0 and "SIGX" in eng.store.kv_get(BUYS_IN_FLIGHT_KEY)
    clock.advance(61)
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
    assert not a.is_open and "SIG0 are looked up again" in a.exit_reason and a.realized_sol == 0.0
    # the write-off isn't the end: when the record turns up, the sale is booked to the closed position
    assert "SIG0" in eng.store.kv_get(LATE_SALES_KEY)[a.id]["sigs"]
    chain.landed_sale = lambda signature, mint: asyncio.sleep(0, chain.landed.get(signature))
    assert await eng.corrections_once() == 1
    assert a.realized_sol == pytest.approx(PROCEEDS) and "landed for 0.0600 SOL" in a.exit_reason
    saved = eng.store.query("SELECT realized_sol FROM positions WHERE id=?", (a.id,))[0]
    assert saved["realized_sol"] == pytest.approx(PROCEEDS) and eng.store.kv_get(LATE_SALES_KEY) == {}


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


# === The fix review (ChatGPT, read-only, at b0416fb): what the first fixes left open, and what they broke =========

async def test_r1_one_adopter_at_a_time_and_a_buy_journaled_meanwhile_survives(tmp_path):
    chain = BuyChain(sol=1.0)
    eng, clock = live(chain, Store(tmp_path / "j.db"))
    eng.store.kv_set(BUYS_IN_FLIGHT_KEY, {"SIGA": {"mint": "AAA", "symbol": "a", "strategy": "boost",
                                                   "stage": "curve", "sol": 0.05, "ts": clock.now()}})
    chain.tokens["AAA"] = 1_000_000
    chain.bought["SIGA"] = Fill(True, Side.BUY, "AAA", sol_amount=0.051, token_amount=1.0, signature="SIGA")
    gate, inner = asyncio.Event(), chain.token_balance

    async def slow_balance(mint):
        await gate.wait()
        return await inner(mint)
    chain.token_balance = slow_balance
    first = asyncio.ensure_future(eng._adopt_buys())
    await asyncio.sleep(0)
    second = await eng._adopt_buys()                       # a second adopter while the first waits: none
    pending = eng.store.kv_get(BUYS_IN_FLIGHT_KEY)         # a new buy journaled while the first waits on the node
    pending["SIGB"] = {"mint": "BBB", "sol": 0.05, "ts": clock.now()}
    eng.store.kv_set(BUYS_IN_FLIGHT_KEY, pending)
    gate.set()
    assert await first == 1 and second == 0
    assert list(eng.store.kv_get(BUYS_IN_FLIGHT_KEY)) == ["SIGB"]          # kept, and SIGA settled once
    assert len([p for p in eng.portfolio.positions.values() if p.mint == "AAA"]) == 1


async def test_r2_a_buy_that_cant_be_journaled_isnt_sent_but_a_sale_is():
    rpc = SimRpc({"err": None, "accounts": [{"lamports": int(9.45e9)}, token_account(10**9), None]})
    ex, _ = pp_executor(rpc)

    def locked(sig):
        raise RuntimeError("database is locked")
    fill = await ex.buy(OrderRequest(mint=COIN, side=Side.BUY, stage=Stage.CURVE, sol_amount=0.5, slippage_bps=1500,
                                     sol_price_usd=117.0, on_send=locked))
    assert not fill.success and fill.error.startswith("not sent") and not rpc.sent
    rpc.sim = {"err": None, "accounts": [{"lamports": int(10.2e9)}]}
    rpc.token_raw = 5 * 10**6
    fill = await ex.sell(sale(on_send=locked))
    assert fill.success and rpc.sent                          # an exit isn't held up by the journal


async def test_r2_a_buys_recovery_record_stays_until_its_position_is_on_disk():
    eng, market, clock = make_engine()
    eng.executor.simulated = False                            # as live: recovery records are kept
    inner_buy = eng.executor.buy

    async def buy(req):
        req.on_send("SIGB")
        return await inner_buy(req)
    eng.executor.buy = buy
    real_trade = eng.store.trade

    def locked_trade(*a, **kw):
        if kw.get("position") is not None and a[4].side == Side.BUY:
            raise RuntimeError("database is locked")
        return real_trade(*a, **kw)
    eng.store.trade = locked_trade
    await open_position(eng, clock)
    assert "SIGB" in eng.store.kv_get(BUYS_IN_FLIGHT_KEY)      # the save failed: a restart can still adopt it


def test_r2_a_settlement_that_fails_halfway_is_rolled_back(tmp_path):
    from memebot.models import Position
    store = Store(tmp_path / "j.db")
    store.trade_in_flight(1.0, "P1", "M", "m", "boost", "sell", "SIG", None, 5.0, "exit")
    pos = Position(mint="M", symbol="m", strategy="boost", stage=Stage.CURVE, entry_price_usd=1.0, entry_sol=0.05,
                   tokens=5.0, opened_at=0.0, id="P1")
    pos.price_samples = object()                              # unserialisable: the position write raises

    def boom(p):
        raise RuntimeError("disk full")
    store._upsert_position = boom
    with pytest.raises(RuntimeError):
        store.trade(2.0, "P1", "m", "boost", Fill(True, Side.SELL, "M", sol_amount=0.06, token_amount=5.0,
                                                  signature="SIG"), "exit", position=pos)
    store.kv_set("x", 1)                                      # a later commit must not carry the half
    [row] = store.query("SELECT success, error FROM trades")
    assert row["success"] == 0 and row["error"] == IN_FLIGHT


class SaleStatusChain(Chain):
    """Chain with the live executor's three-way look-up: each signature's answer is set by the test."""

    def __init__(self, **kw):
        super().__init__(**kw)
        self.status = {}

    async def sale_status(self, signature, mint):
        st = self.status.get(signature, "missing")
        return (st, self.landed.get(signature)) if st == "landed" else (st, None)


async def test_r3_no_record_yet_isnt_proof_of_no_sale_and_a_partial_find_doesnt_close():
    chain = SaleStatusChain(sol=1.0)
    eng, clock = live(chain)
    a = at_g31(eng, clock)
    a.remaining_tokens = 2.0
    for sig in ("S1", "S2"):
        eng.store.trade(clock.now(), a.id, a.symbol, a.strategy,
                        Fill(False, Side.SELL, "AAA", signature=sig, error="unknown outcome: x"), "exit")
    chain.landed["S1"] = Fill(True, Side.SELL, "AAA", sol_amount=0.03, token_amount=1.0, signature="S1")
    chain.status["S1"] = "landed"                             # half the tokens; S2's record isn't there yet
    assert await eng._close_missing(a, clock.now()) is False and a.is_open
    clock.advance(30)
    assert await eng._close_missing(a, clock.now()) is False   # looked at once a minute at most
    chain.landed["S2"] = Fill(True, Side.SELL, "AAA", sol_amount=0.03, token_amount=1.0, signature="S2")
    chain.status["S2"] = "landed"
    clock.advance(31)
    assert await eng._close_missing(a, clock.now()) is True
    assert a.realized_sol == pytest.approx(0.06)


async def test_r3_a_recovered_sale_survives_a_stop_during_the_wallet_read(tmp_path):
    db, crash_db = tmp_path / "j.db", tmp_path / "crash.db"
    chain = SaleStatusChain(sol=1.0)
    eng, clock = live(chain, Store(db))
    a = at_g31(eng, clock)
    eng.store.upsert_position(a)
    eng.store.trade_in_flight(clock.now(), a.id, "AAA", a.symbol, a.strategy, "sell", "S1", None, a.remaining_tokens,
                              "exit")
    chain.landed["S1"] = Fill(True, Side.SELL, "AAA", sol_amount=PROCEEDS, token_amount=a.remaining_tokens,
                              signature="S1")
    chain.status["S1"] = "landed"

    async def dies():
        crash_copy(db, crash_db)
        raise asyncio.CancelledError
    eng.wallet_balance = dies
    with pytest.raises(asyncio.CancelledError):
        await eng._close_missing(a, clock.now())
    j = Store(crash_db)
    saved = j.query("SELECT status, realized_sol FROM positions WHERE id=?", (a.id,))[0]
    assert saved["status"] == "closed" and saved["realized_sol"] == pytest.approx(PROCEEDS)
    assert [r["success"] for r in j.query("SELECT success FROM trades WHERE signature='S1'")] == [1]


async def test_r5_a_skipped_wallet_sync_keeps_the_cash_out_of_the_risk_peak():
    chain = Chain(sol=1.0)
    eng, clock = live(chain)
    eng.portfolio.cash_sol = 1.06                             # a recovered sale booked on top of a wallet that had it
    eng.risk.state.peak_equity = 1.0

    async def busy_read():
        with eng._order_out():                                # another order goes out during the read
            pass
        return chain.sol
    eng.wallet_balance = busy_read
    await eng._cash_from_wallet()
    assert eng._cash_dirty and eng.portfolio.cash_sol == pytest.approx(1.06)
    eng.wallet_balance = busy_read
    await eng.record_equity_once()
    assert eng.risk.state.peak_equity == pytest.approx(1.0)   # the double count never set the peak

    async def quiet():
        return chain.sol
    eng.wallet_balance = quiet
    await eng.record_equity_once()
    assert not eng._cash_dirty and eng.portfolio.cash_sol == pytest.approx(1.0)


async def test_r6_an_estimated_entry_is_corrected_from_its_record(tmp_path):
    chain = BuyChain(sol=1.0)
    eng, clock = live(chain, Store(tmp_path / "j.db"))
    eng.store.kv_set(BUYS_IN_FLIGHT_KEY, {"SIGB": {"mint": "NEW", "symbol": "new", "strategy": "boost",
                                                   "stage": "curve", "sol": 0.05, "ts": clock.now() - 200}})
    chain.tokens["NEW"] = 3_000_000
    assert await eng._adopt_buys() == 1
    p = eng.portfolio.positions["NEW"]
    assert p.entry_sol == pytest.approx(0.05) and p.id in eng.store.kv_get(ENTRY_FIXES_KEY)
    assert await eng.corrections_once() == 0                  # no record yet: still waiting
    chain.bought["SIGB"] = Fill(True, Side.BUY, "NEW", sol_amount=0.0531, token_amount=3.0, signature="SIGB")
    assert await eng.corrections_once() == 1
    assert p.entry_sol == pytest.approx(0.0531) and eng.store.kv_get(ENTRY_FIXES_KEY) == {}


async def test_r4_slippage_ceiling_is_absolute_and_paper_has_no_price_without_a_quote():
    eng, market, clock = make_engine()
    p = await open_position(eng, clock)
    eng.cfg.execution.emergency_slippage_bps = 6000           # above the ceiling: the ceiling still holds
    seen = []

    async def failing(req):
        seen.append(req.slippage_bps)
        return Fill(False, Side.SELL, req.mint, error="slippage exceeded")
    eng.executor.sell = failing
    await eng._sell(p, 1.0, "emergency: crash", True, clock.now(), 1.0)
    assert seen[-1] == eng.cfg.execution.max_slippage_bps

    from types import SimpleNamespace

    class Silent:
        async def curve_prices(self, mints):
            return {}                                         # the node answered without the curve
    eng.pool_prices, eng.sol_price = Silent(), 150.0
    with pytest.raises(LookupError):
        await eng._paper_requote(SimpleNamespace(stage=Stage.CURVE, mint="X"))


# === Round 3 (ChatGPT, read-only, the diff b0416fb..02a3334) ======================================================

def _closed_with_unknown_sale(store, sig="S1"):
    from memebot.models import Position
    pos = Position(mint="AAA", symbol="a", strategy="boost", stage=Stage.MIGRATED, entry_price_usd=1.0,
                   entry_sol=0.05, tokens=5.0, opened_at=0.0, id="P1")
    pos.remaining_tokens, pos.exit_reason = 0.0, "written off"
    from memebot.models import PositionStatus
    pos.status, pos.closed_at = PositionStatus.CLOSED, 1.0
    store.upsert_position(pos)
    store.trade(1.0, "P1", "a", "boost", Fill(False, Side.SELL, "AAA", signature=sig, error="unknown outcome: x"), "x")
    return pos


def test_q1_a_late_sale_is_credited_once_however_often_it_is_replayed(tmp_path):
    store = Store(tmp_path / "j.db")
    _closed_with_unknown_sale(store)
    sale_fill = Fill(True, Side.SELL, "AAA", sol_amount=0.06, token_amount=5.0, fees_sol=0.0001, signature="S1")
    assert store.apply_correction("P1", "sale", sale_fill, "late sale", kv={LATE_SALES_KEY: {}}) == "applied"
    assert store.apply_correction("P1", "sale", sale_fill, "late sale", kv={LATE_SALES_KEY: {}}) == "already"
    row = store.query("SELECT realized_sol, fees_sol, pnl_sol FROM positions WHERE id='P1'")[0]
    assert row["realized_sol"] == pytest.approx(0.06) and row["fees_sol"] == pytest.approx(0.0001)
    assert row["pnl_sol"] == pytest.approx(0.01)
    assert [(r["success"], r["sol_amount"]) for r in store.query("SELECT * FROM trades WHERE signature='S1'")] == \
        [(1, 0.06)]                                       # one record of the sale, now landed


async def test_q1_q2_a_restart_after_the_credit_applies_nothing_and_a_failed_write_stays_pending(tmp_path):
    chain = SaleStatusChain(sol=1.0)
    eng, clock = live(chain, Store(tmp_path / "j.db"))
    _closed_with_unknown_sale(eng.store)
    eng.store.kv_set(LATE_SALES_KEY, {"P1": {"mint": "AAA", "sigs": ["S1"], "ts": clock.now()}})
    chain.landed["S1"] = Fill(True, Side.SELL, "AAA", sol_amount=0.06, token_amount=5.0, signature="S1")
    chain.status["S1"] = "landed"
    real = eng.store.apply_correction

    def broken(*a, **kw):
        raise RuntimeError("database is locked")
    eng.store.apply_correction = broken
    assert await eng.corrections_once() == 0
    assert "P1" in eng.store.kv_get(LATE_SALES_KEY)                        # not written: still pending
    eng.store.apply_correction = real
    assert await eng.corrections_once() == 1 and eng.store.kv_get(LATE_SALES_KEY) == {}
    eng.store.kv_set(LATE_SALES_KEY, {"P1": {"mint": "AAA", "sigs": ["S1"], "ts": clock.now()}})   # a replay
    assert await eng.corrections_once() == 0 and eng.store.kv_get(LATE_SALES_KEY) == {}
    row = eng.store.query("SELECT realized_sol FROM positions WHERE id='P1'")[0]
    assert row["realized_sol"] == pytest.approx(0.06)                       # credited once


async def test_q3_q5_an_estimated_buy_registers_its_correction_in_the_same_commit_and_the_fix_corrects_its_row():
    eng, market, clock = make_engine()
    eng.executor.simulated = False
    eng.store.kv_set(BUYS_IN_FLIGHT_KEY, {"SIGB": {"mint": "GOOD"}})
    inner = eng.executor.buy

    async def estimated_buy(req):
        f = await inner(req)
        f.signature, f.estimated = "SIGB", True
        return f
    eng.executor.buy = estimated_buy
    p = await open_position(eng, clock)
    assert eng.store.kv_get(BUYS_IN_FLIGHT_KEY) == {}                      # cleared...
    fix = eng.store.kv_get(ENTRY_FIXES_KEY)[p.id]                           # ...and registered, together
    assert fix["sigs"] == ["SIGB"] and fix["recorded"] == pytest.approx(p.entry_sol)
    record = Fill(True, Side.BUY, "GOOD", sol_amount=p.entry_sol + 0.002, token_amount=p.tokens,
                  fees_sol=fix["recorded_fees"] + 0.0005, signature="SIGB")
    fees0 = p.fees_sol
    assert eng._correct_position(p.id, ENTRY_FIXES_KEY, fix, record) is True
    assert p.entry_sol == pytest.approx(record.sol_amount) and p.fees_sol == pytest.approx(fees0 + 0.0005)
    [row] = eng.store.query("SELECT sol_amount, fees_sol, reason FROM trades WHERE signature='SIGB'")
    assert row["sol_amount"] == pytest.approx(record.sol_amount) and "corrected from its record" in row["reason"]
    assert eng._correct_position(p.id, ENTRY_FIXES_KEY, fix, record) is False   # once
    assert p.entry_sol == pytest.approx(record.sol_amount)


async def test_q4_closing_and_sweeping_wait_for_a_clean_wallet_read():
    chain = Chain(sol=1.0)
    eng, clock = live(chain)
    a = at_g31(eng, clock)
    eng.risk.state.peak_equity = 1.0
    eng.portfolio.cash_sol = 1.5                                            # double-counted, not yet confirmed
    eng._cash_dirty = True
    a.realized_sol, a.remaining_tokens = 0.06, 0.0
    eng.portfolio.write_off(a, clock.now(), "test")
    await eng._on_closed(a, "test", clock.now(), emergency=False)
    assert eng.risk.state.peak_equity == pytest.approx(1.0)                # no phantom peak
    swept = []
    eng.executor.swap_to_stable = lambda *a: swept.append(a)
    eng.cfg.profit_sweep.enabled = True
    await eng._sweep(clock.now())
    assert swept == []


def test_q6_a_direct_pool_trade_must_go_the_orders_way():
    from memebot.constants import PUMP_PROGRAM, SOL_MINT
    from memebot.execution.route_build import UnsafeRoute, _anchor, assemble, token_accounts

    from .test_route_build import MINT, acc, build_response

    def pump(kind, a, b, me):
        data = _anchor(kind) + a.to_bytes(8, "little") + b.to_bytes(8, "little")
        return {"programId": PUMP_PROGRAM, "accounts": [acc(MINT), acc(token_accounts(me, MINT)[0], writable=True),
                                                        acc(me, signer=True, writable=True)],
                "data": base64.b64encode(data).decode()}
    kp = Keypair()
    me = str(kp.pubkey())
    resp = build_response(kp.pubkey())
    # a sale (10^12 raw tokens in, 900,000 lamports out at least) carrying a BUY of the same coin: 5 SOL in
    resp["swapInstruction"] = pump("buy", 1_000_000, 5_000_000_000, me)
    with pytest.raises(UnsafeRoute, match="buy in a sale order"):
        assemble(resp, me, 300_000, 0.0003, mints=(MINT, SOL_MINT), max_in=10**12)
    resp["swapInstruction"] = pump("sell", 10**12, 900_000, me)              # the sale it should be: passes
    assert assemble(resp, me, 300_000, 0.0003, mints=(MINT, SOL_MINT), max_in=10**12).min_out == 900_000
    resp["swapInstruction"] = pump("sell", 50_000_000, 900_000, me)         # and a sale in a buy order: refused
    with pytest.raises(UnsafeRoute, match="sale in a buy order"):
        assemble(resp, me, 300_000, 0.0003, mints=(SOL_MINT, MINT), max_in=50_000_000)


async def test_q7_an_unreadable_record_is_unresolved_and_only_a_stranger_transaction_is_a_failure():
    kp = Keypair()

    class R(SimRpc):
        record = None

        async def get_transaction(self, sig):
            return R.record
    ex = LiveExecutor(ExecutionConfig(), Wallet(kp), R(None), None, None)
    R.record = {"transaction": {"message": {"accountKeys": [str(kp.pubkey())]}}}             # no meta yet
    assert (await ex.sale_status("S", COIN))[0] == "missing"
    R.record = {"transaction": {"message": {"accountKeys": [str(kp.pubkey())]}}, "meta": {"err": None}}
    assert (await ex.sale_status("S", COIN))[0] == "missing"                                  # unparseable
    full = {"err": None, "preBalances": [1], "postBalances": [1], "preTokenBalances": [], "postTokenBalances": []}
    R.record = {"transaction": {"message": {"accountKeys": [str(Keypair().pubkey())]}}, "meta": full}
    assert (await ex.sale_status("S", COIN))[0] == "failed"                                   # not ours
    assert (await ex.buy_status("S", COIN))[0] == "failed"
    # round 4: a record without its account keys, or without its token balances, isn't proof of anything
    R.record = {"transaction": {"message": {}}, "meta": full}
    assert (await ex.sale_status("S", COIN))[0] == "missing" and (await ex.buy_status("S", COIN))[0] == "missing"
    R.record = {"transaction": {"message": {"accountKeys": [str(kp.pubkey())]}},
                "meta": {"err": None, "preBalances": [10**9], "postBalances": [2 * 10**9]}}
    assert (await ex.sale_status("S", COIN))[0] == "missing" and (await ex.buy_status("S", COIN))[0] == "missing"


# === Round 4 (ChatGPT, read-only, the diff 02a3334..a3f2631) ======================================================

def test_w1_the_swap_slot_must_hold_a_swap_and_sol_leaves_only_to_wrap_a_buy():
    from memebot.constants import SOL_MINT
    from memebot.execution.route_build import SYSTEM_PROGRAM, UnsafeRoute, _ata, assemble, token_accounts

    from .test_route_build import MINT, acc, build_response, jupiter_route

    kp = Keypair()
    me = str(kp.pubkey())

    def transfer(dst, lamports):
        data = (2).to_bytes(4, "little") + lamports.to_bytes(8, "little")
        return {"programId": SYSTEM_PROGRAM, "accounts": [acc(me, signer=True, writable=True), acc(dst, writable=True)],
                "data": base64.b64encode(data).decode()}
    sale_mints = (MINT, SOL_MINT)
    # a "sale" whose swap is a SOL transfer into one of our own token accounts: refused before signing
    resp = build_response(kp.pubkey())
    resp["swapInstruction"] = transfer(token_accounts(me, MINT)[0], 2_000_000_000)
    with pytest.raises(UnsafeRoute, match="isn't a swap"):
        assemble(resp, me, 300_000, 0.0003, mints=sale_mints, max_in=10**12)
    # a genuine sale route plus a setup SOL transfer: a sale has nothing to wrap
    resp = build_response(kp.pubkey())
    resp["swapInstruction"] = jupiter_route(kp.pubkey(), MINT, SOL_MINT, 10**9, 1_000_000, 900_000)
    resp["setupInstructions"].append(transfer(_ata(me, "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA", SOL_MINT), 5_000))
    with pytest.raises(UnsafeRoute, match="in a sale order"):
        assemble(resp, me, 300_000, 0.0003, mints=sale_mints, max_in=10**12)
    # a buy wraps its input into our wrapped-SOL account, at most the order's amount
    wsol = _ata(me, "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA", SOL_MINT)
    resp = build_response(kp.pubkey())
    resp["setupInstructions"].append(transfer(wsol, 50_000_000))
    assert assemble(resp, me, 300_000, 0.0003, mints=(SOL_MINT, MINT), max_in=50_000_000).min_out == 900_000
    resp["setupInstructions"].append(transfer(wsol, 1))
    with pytest.raises(UnsafeRoute, match="lamports out of the wallet"):
        assemble(resp, me, 300_000, 0.0003, mints=(SOL_MINT, MINT), max_in=50_000_000)


async def test_w2_a_sale_saved_by_another_write_is_never_booked_again(tmp_path):
    chain = SaleStatusChain(sol=1.0)
    eng, clock = live(chain, Store(tmp_path / "j.db"))
    a = at_g31(eng, clock)
    chain.tokens["AAA"] = 55_555
    eng.store.upsert_position(a)
    half = a.remaining_tokens / 2

    async def partial(req):
        req.on_send("S")
        chain.tokens["AAA"] = 0                       # the rest goes some other way later
        fill = Fill(True, Side.SELL, "AAA", sol_amount=0.03, token_amount=half, signature="S")
        chain.landed["S"], chain.status["S"] = fill, "landed"
        return fill
    chain.sell = partial
    real = eng.store.trade

    def locked(*a_, **kw):
        if a_[4].signature == "S" and a_[4].success:
            raise RuntimeError("database is locked")
        return real(*a_, **kw)
    eng.store.trade = locked
    await eng._sell(a, 0.5, "take profit", False, clock.now(), a.entry_price_usd)
    assert a.realized_sol == pytest.approx(0.03) and len(eng._unsaved) == 1
    eng.store.upsert_position(a)                      # a later ordinary save keeps the proceeds and the signature
    saved = eng.store.query("SELECT data FROM positions WHERE id=?", (a.id,))[0]
    assert '"booked_sigs":["S"]' in saved["data"]
    # the remaining tokens are gone: the recovery finds S still "unknown" in the journal, but its proceeds are booked
    assert await eng._close_missing(a, clock.now()) is True
    assert a.realized_sol == pytest.approx(0.03)      # not 0.06
    eng.store.trade = real
    eng._retry_unsaved()                              # and the refused settlement lands later, once
    assert [r["success"] for r in eng.store.query("SELECT success FROM trades WHERE signature='S'")] == [1]
    assert eng._unsaved == []


async def test_w3_an_estimated_buy_whose_settlement_failed_is_settled_and_corrected_later(tmp_path):
    chain = BuyChain(sol=1.0)
    eng, clock = live(chain, Store(tmp_path / "j.db"))
    from memebot.models import Position
    p = Position(mint="NEW", symbol="new", strategy="boost", stage=Stage.CURVE, entry_price_usd=1.0, entry_sol=0.05,
                 tokens=3.0, opened_at=clock.now() - 300, entry_sig="SIGB", entry_estimated=True)
    eng.portfolio.positions["NEW"] = p
    eng.store.upsert_position(p)                      # saved by an ordinary write; its settlement never was
    eng.store.kv_set(BUYS_IN_FLIGHT_KEY, {"SIGB": {"mint": "NEW", "sol": 0.05, "ts": clock.now() - 300}})
    chain.tokens["NEW"] = 3_000_000
    await eng._adopt_buys()
    assert eng.store.kv_get(BUYS_IN_FLIGHT_KEY) == {}                       # settled, from the position...
    assert eng.store.query("SELECT success FROM trades WHERE signature='SIGB'")[0]["success"] == 1
    assert p.id in eng.store.kv_get(ENTRY_FIXES_KEY)                        # ...with its correction registered
    chain.bought["SIGB"] = Fill(True, Side.BUY, "NEW", sol_amount=0.0531, token_amount=3.0, signature="SIGB")
    assert await eng.corrections_once() == 1 and p.entry_sol == pytest.approx(0.0531)


def test_w3_a_legacy_entry_correction_without_its_buy_row_is_written_or_kept(tmp_path):
    from memebot.models import Position
    store = Store(tmp_path / "j.db")
    record = Fill(True, Side.BUY, "NEW", sol_amount=0.0531, token_amount=3.0, fees_sol=0.0002, signature="SIGB")
    # no position yet: unresolved, the pending entry stays
    assert store.apply_correction("PX", "entry", record, "fix", kv={ENTRY_FIXES_KEY: {}}, recorded=0.05,
                                  recorded_fees=0.0) == "unresolved"
    store.kv_set(ENTRY_FIXES_KEY, {"PX": {"sigs": ["SIGB"]}})
    assert store.apply_correction("PX", "entry", record, "fix", kv={ENTRY_FIXES_KEY: {}}, recorded=0.05,
                                  recorded_fees=0.0) == "unresolved"
    assert "PX" in store.kv_get(ENTRY_FIXES_KEY)
    p = Position(mint="NEW", symbol="new", strategy="boost", stage=Stage.CURVE, entry_price_usd=1.0, entry_sol=0.05,
                 tokens=3.0, opened_at=0.0, id="PX")
    store.upsert_position(p)                          # the position is saved, its buy row never was
    assert store.apply_correction("PX", "entry", record, "fix", kv={ENTRY_FIXES_KEY: {}}, recorded=0.05,
                                  recorded_fees=0.0) == "applied"
    row = store.query("SELECT entry_sol, fees_sol FROM positions WHERE id='PX'")[0]
    assert row["entry_sol"] == pytest.approx(0.0531) and row["fees_sol"] == pytest.approx(0.0002)
    assert store.query("SELECT sol_amount FROM trades WHERE signature='SIGB' AND side='buy'")[0]["sol_amount"] == 0.0531
    assert store.kv_get(ENTRY_FIXES_KEY) == {}


async def test_w5_correcting_a_closed_position_keeps_its_remaining_tokens_at_zero(tmp_path):
    chain = SaleStatusChain(sol=1.0)
    eng, clock = live(chain, Store(tmp_path / "j.db"))
    a = at_g31(eng, clock)
    eng.portfolio.write_off(a, clock.now(), "written off")
    eng.store.upsert_position(a)
    eng.store.trade(clock.now(), a.id, a.symbol, a.strategy,
                    Fill(False, Side.SELL, "AAA", signature="S1", error="unknown outcome: x"), "x")
    fill = Fill(True, Side.SELL, "AAA", sol_amount=0.06, token_amount=a.tokens, signature="S1")
    assert eng._correct_position(a.id, LATE_SALES_KEY, {"sigs": ["S1"]}, fill) is True
    import json as _json
    saved = _json.loads(eng.store.query("SELECT data FROM positions WHERE id=?", (a.id,))[0]["data"])
    assert a.remaining_tokens == 0.0 and saved["remaining_tokens"] == 0.0 and saved["realized_sol"] == pytest.approx(0.06)
    assert eng._correct_position(a.id, LATE_SALES_KEY, {"sigs": ["S1"]}, fill) is False      # once


# === Round 5 (ChatGPT as an attacker who controls one API or one RPC node, at 5a9b96e) =============================

async def test_v1_v4_a_real_run_signs_nothing_built_whole_by_jupiter_order_or_pumpportal(monkeypatch):
    monkeypatch.setattr(LiveExecutor, "unchecked_routers", False)
    for router in ("auto", "jupiter"):
        rpc = SimRpc({"err": None, "accounts": [{"lamports": int(9.45e9)}, token_account(10**9), None]})
        rpc.token_raw = 5 * 10**6
        kp = Keypair()
        jup = FakeJupiter(kp.pubkey(), out_amount=250_000_000)
        ex = LiveExecutor(ExecutionConfig(router=router), Wallet(kp), rpc, jup, FakePP(kp))
        for fill in (await ex.buy(OrderRequest(mint=COIN, side=Side.BUY, stage=Stage.CURVE, sol_amount=0.5,
                                               slippage_bps=1500, sol_price_usd=117.0)),
                     await ex.sell(sale())):
            assert not fill.success and "real money uses router: build" in fill.error
        assert not rpc.sent and jup.executed is None


def test_v3_closing_an_input_account_that_holds_more_than_the_order_is_refused():
    from memebot.execution.route_build import token_guard
    kp = Keypair()
    me = str(kp.pubkey())
    acct = "InputAccount1111111111111111111111111111111"
    closed = {"data": ["", "base64"]}
    assert "closes our token account" in token_guard([acct], [closed], {acct: 5_000}, me, {acct: 1_000})
    assert token_guard([acct], [closed], {acct: 1_000}, me, {acct: 1_000}) is None   # a full sale may close it


async def test_v1_an_order_response_cant_widen_our_slippage_or_set_its_own_price():
    kp = Keypair()
    rpc = SimRpc({"err": None, "accounts": [{"lamports": int(10.25e9)}]})
    rpc.token_raw = 5 * 10**6
    jup = FakeJupiter(kp.pubkey(), out_amount=1)            # a quote of 1 lamport for 5 tokens

    async def wide(in_mint, out_mint, amount, taker=None, slippage_bps=None):
        from memebot.data.jupiter import parse_order
        tx = base64.b64encode(unsigned_tx_for(kp.pubkey())).decode()
        return parse_order({"requestId": "r1", "transaction": tx, "inAmount": str(amount), "outAmount": "1",
                            "slippageBps": 10000, "priceImpact": 0, "feeBps": 0})
    jup.order = wide
    ex = LiveExecutor(ExecutionConfig(router="jupiter"), Wallet(kp), rpc, jup, None)
    fill = await ex.sell(sale(reference_price_usd=1e-4))   # our price: 5 tokens at $0.0001 = ~4,300 lamports, not 1
    assert not fill.success and "price floor" in fill.error and jup.executed is None


async def test_v5_the_nodes_signature_is_never_taken_and_a_second_node_must_agree():
    from .test_route_build import BuildJupiter, BuildRpc, build_response
    from .test_route_build import buy as build_buy
    kp = Keypair()

    class Liar(BuildRpc):
        async def send_transaction(self, b64, skip_preflight=True):
            self.sent.append(b64)
            return "SOMEONE-ELSES-SIGNATURE"
    rpc = Liar(after_sol=9.95, after_tokens=1_000_000)
    ex = LiveExecutor(ExecutionConfig(router="build"), Wallet(kp), rpc, BuildJupiter(build_response(kp.pubkey())), None)
    fill = await ex.buy(build_buy())
    assert fill.success and fill.signature != "SOMEONE-ELSES-SIGNATURE" and len(fill.signature) > 60
    # a second node that has no such transaction: the fill isn't booked (unknown until both agree)
    rpc = BuildRpc(after_sol=9.95, after_tokens=1_000_000)

    class Empty:
        async def get_transaction(self, sig):
            return None
    ex = LiveExecutor(ExecutionConfig(router="build"), Wallet(kp), rpc, BuildJupiter(build_response(kp.pubkey())),
                      None, verify_rpc=Empty())
    fill = await ex.buy(build_buy())
    assert not fill.success and fill.error.startswith(UNKNOWN_OUTCOME)
    # ...and one that returns the same record: booked
    honest = BuildRpc(after_sol=9.95, after_tokens=1_000_000)
    rpc = BuildRpc(after_sol=9.95, after_tokens=1_000_000)

    class Same:
        async def get_transaction(self, sig):
            honest.owner, honest.mint = rpc.owner, rpc.mint
            return await honest.get_transaction(sig)
    ex = LiveExecutor(ExecutionConfig(router="build"), Wallet(kp), rpc, BuildJupiter(build_response(kp.pubkey())),
                      None, verify_rpc=Same())
    assert (await ex.buy(build_buy())).success


async def test_v6_a_node_reporting_other_decimals_cant_inflate_a_sale():
    from .test_route_build import BuildJupiter, BuildRpc, build_response
    kp = Keypair()

    class TenX(BuildRpc):
        async def get_token_balance(self, owner, mint):
            raw, _ = await super().get_token_balance(owner, mint)
            return raw, 7                                   # pump.fun coins have 6
    rpc = TenX(token_raw=5_000_000)
    ex = LiveExecutor(ExecutionConfig(router="build"), Wallet(kp), rpc, BuildJupiter(build_response(kp.pubkey())), None)
    fill = await ex.sell(OrderRequest(mint=COIN, side=Side.SELL, stage=Stage.CURVE, token_amount=1.0, decimals=6,
                                      slippage_bps=1000, sol_price_usd=150.0))
    assert not fill.success and "decimals disagree" in fill.error and not rpc.sent


async def test_v7_a_build_routes_minimum_must_clear_our_own_price():
    from .test_route_build import BuildJupiter, BuildRpc, build_response
    kp = Keypair()
    # a buy of 0.05 SOL at $150 a SOL and $7.50 a token is 1 token (1,000,000 raw at 6 decimals); a route promising
    # a tenth of that
    rpc = BuildRpc(after_sol=9.95, after_tokens=100_000)
    ex = LiveExecutor(ExecutionConfig(router="build"), Wallet(kp), rpc,
                      BuildJupiter(build_response(kp.pubkey(), out=100_000, min_out=99_000)), None)
    fill = await ex.buy(OrderRequest(mint="4VzfVh87yd2aNgUpS9275DQoAJvxbpBxYivTsWZ7pump", side=Side.BUY,
                                     stage=Stage.CURVE, sol_amount=0.05, slippage_bps=1500, sol_price_usd=150.0,
                                     reference_price_usd=7.5))
    assert not fill.success and "own price floor" in fill.error and not rpc.sent
    # at our price: it goes
    rpc = BuildRpc(after_sol=9.95, after_tokens=1_000_000)
    ex = LiveExecutor(ExecutionConfig(router="build"), Wallet(kp), rpc,
                      BuildJupiter(build_response(kp.pubkey(), out=1_000_000, min_out=900_000)), None)
    assert (await ex.buy(OrderRequest(mint="4VzfVh87yd2aNgUpS9275DQoAJvxbpBxYivTsWZ7pump", side=Side.BUY,
                                      stage=Stage.CURVE, sol_amount=0.05, slippage_bps=1500, sol_price_usd=150.0,
                                      reference_price_usd=7.5))).success
