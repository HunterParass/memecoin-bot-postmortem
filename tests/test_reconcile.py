"""Live reconciliation (engine.reconcile_once): the wallet's tokens against the open positions. Fakes only."""

import pytest
from solders.keypair import Keypair

from memebot.config import Config
from memebot.constants import SOL_MINT, USDC_MINT
from memebot.data.pool_price import CurvePrice
from memebot.engine import Engine
from memebot.execution.accounts import TokenAccount
from memebot.execution.live import LiveExecutor
from memebot.execution.wallet import Wallet
from memebot.models import Fill, Position, Side, Stage
from memebot.portfolio.store import Store
from memebot.utils.clock import SimClock

from .test_engine import FakeMarket, make_engine
from .test_live_executor import tx_record

ORPHAN, DUST, HELD, GONE = "ORPHAN", "DUST", "HELD", "GONE"


class FakeLive:
    """A live executor's reconciliation side: the wallet's tokens, per-mint balances, transaction records, sells."""
    simulated = False

    def __init__(self, held=None):
        self.held = dict(held or {})   # mint -> (raw, decimals)
        self.landed: dict[str, Fill] = {}
        self.sold, self.reads = [], 0
        self.fail_read = False

    async def token_holdings(self):
        self.reads += 1
        if self.fail_read:
            raise RuntimeError("rpc down")
        return dict(self.held)

    async def token_balance(self, mint):
        return self.held.get(mint, (0, 6))

    async def landed_sale(self, signature, mint):
        return self.landed.get(signature)

    async def sell(self, req):
        self.sold.append(req)
        self.held.pop(req.mint, None)
        return Fill(True, Side.SELL, req.mint, sol_amount=0.03, token_amount=req.token_amount, signature="S2")

    async def close(self):
        return None


class FakePools:
    def __init__(self, curve=None):
        self.curve = curve or {}   # mint -> SOL per token

    async def curve_prices(self, mints):
        return {m: CurvePrice(p, 30.0, False) for m, p in self.curve.items() if m in mints}

    async def prices(self, items):
        return {}

    def forget(self, mint):
        pass


def live_engine(held=None, sell_orphans=False):
    cfg = Config()
    cfg.strategies.boost.enabled = False
    cfg.execution.reconcile_sell_orphans = sell_orphans
    clock = SimClock()
    ex = FakeLive(held)
    eng = Engine(cfg, FakeMarket(clock), ex, Store(":memory:"), clock=clock)
    eng.pool_prices = FakePools({ORPHAN: 3e-8, DUST: 1e-12})
    eng.sol_price = 117.0
    sent = []

    async def send(kind, msg):
        sent.append((kind, msg))
    eng.notifier.send = send
    return eng, ex, clock, sent


def add_position(eng, mint, tokens=1_000_000.0):
    pos = Position(mint=mint, symbol=mint.lower(), strategy="boost", stage=Stage.CURVE, entry_price_usd=1e-5,
                   entry_sol=0.1, tokens=tokens, opened_at=eng.clock.now())
    eng.portfolio.positions[mint] = pos
    eng.store.upsert_position(pos)
    return pos


async def test_tokens_without_a_position_get_one_alert_and_are_kept_unless_selling_is_on():
    held = {ORPHAN: (1_000_000 * 10**6, 6),       # ~0.03 SOL on the curve
            DUST: (5 * 10**6, 6),                 # worth nothing
            HELD: (10**12, 6),                    # an open position's
            SOL_MINT: (10**9, 9), USDC_MINT: (10**8, 6), "BUYING": (10**12, 6)}
    eng, ex, clock, sent = live_engine(held)
    add_position(eng, HELD)
    eng._buying.add("BUYING")                     # its buy is settling right now
    assert await eng.reconcile_once() == 0        # seen once: could be a buy that is settling
    assert not sent and eng.store.kv_get("reconcile")["orphans"] == {ORPHAN: pytest.approx(0.03)}
    clock.advance(600)
    assert await eng.reconcile_once() == 1
    clock.advance(600)
    await eng.reconcile_once()
    alerts = [m for k, m in sent if ORPHAN in m]
    assert len(alerts) == 1 and "without a position" in alerts[0] and "reconcile_sell_orphans" in alerts[0]
    assert len(eng.store.query("SELECT * FROM events WHERE kind='orphan'")) == 1
    assert not ex.sold and HELD in eng.portfolio.positions
    # a restart doesn't alert again
    eng2 = Engine(eng.cfg, eng.market, ex, eng.store, clock=clock)
    eng2.pool_prices, eng2.sol_price, eng2.notifier.send = eng.pool_prices, 117.0, eng.notifier.send
    for _ in range(2):
        await eng2.reconcile_once()
    assert len([m for k, m in sent if ORPHAN in m]) == 1


async def test_orphans_are_sold_through_the_sell_path_when_asked():
    eng, ex, clock, sent = live_engine({ORPHAN: (1_000_000 * 10**6, 6)}, sell_orphans=True)
    await eng.reconcile_once()
    assert not ex.sold
    clock.advance(600)
    await eng.reconcile_once()
    [req] = ex.sold
    assert req.side == Side.SELL and req.token_amount == 1_000_000 and req.stage == Stage.CURVE
    assert req.slippage_bps == eng.cfg.execution.curve_slippage_bps
    assert eng.store.query("SELECT strategy, success FROM trades")[0]["success"] == 1
    assert eng.store.query("SELECT * FROM events WHERE kind='orphan_sold'")
    clock.advance(600)
    await eng.reconcile_once()
    assert len(ex.sold) == 1 and eng.store.kv_get("reconcile")["orphans"] == {}


async def test_a_position_whose_tokens_are_gone_closes_after_two_sweeps():
    eng, ex, clock, sent = live_engine({HELD: (10**12, 6)})
    pos = add_position(eng, GONE)
    held = add_position(eng, HELD)
    await eng.reconcile_once()
    assert pos.is_open                            # one read can lag a buy that just landed
    ex.fail_read = True
    clock.advance(600)
    await eng.reconcile_once()                    # a failed read never counts as an empty wallet
    assert pos.is_open and eng._missing[GONE] == 1
    ex.fail_read = False
    clock.advance(600)
    assert await eng.reconcile_once() == 1
    assert not pos.is_open and held.is_open
    assert pos.exit_reason == ("sold or missing on-chain (reconciliation): realised amount unknown "
                               "(no sale to look up)")
    assert eng.stats.exits == 1 and eng.store.query("SELECT * FROM events WHERE kind='reconcile'")
    assert any(GONE.lower() in m and "closed" in m for k, m in sent)


async def test_tokens_that_come_back_reset_the_count():
    eng, ex, clock, sent = live_engine({})
    pos = add_position(eng, GONE)
    await eng.reconcile_once()
    ex.held[GONE] = (10**12, 6)
    await eng.reconcile_once()
    ex.held.pop(GONE)
    await eng.reconcile_once()
    assert pos.is_open


async def test_a_gone_position_with_a_sale_of_unknown_outcome_uses_its_transaction_record():
    eng, ex, clock, sent = live_engine({})
    pos = add_position(eng, GONE)
    eng.store.trade(clock.now(), pos.id, pos.symbol, pos.strategy,
                    Fill(False, Side.SELL, GONE, signature="SIGX", error="unknown outcome: rpc down"), "take profit")
    ex.landed["SIGX"] = Fill(True, Side.SELL, GONE, sol_amount=0.25, token_amount=1_000_000.0, fees_sol=0.00001,
                             signature="SIGX")
    await eng.reconcile_once()
    await eng.reconcile_once()
    assert not pos.is_open and pos.realized_sol == pytest.approx(0.25)
    assert "1 sale(s) of unknown outcome landed for 0.2500 SOL" in pos.exit_reason


async def test_paper_mode_never_reconciles():
    eng, market, clock = make_engine()
    assert await eng.reconcile_once() == 0
    assert eng.store.kv_get("reconcile") is None


async def test_live_executor_reads_holdings_and_a_landed_sale():
    kp = Keypair()
    me = str(kp.pubkey())

    class Rpc:
        async def get_token_accounts(self, owner):
            assert owner == me
            return [TokenAccount("a1", "M", "p", 5, 6, "initialized", 1), TokenAccount("a2", "M", "p2", 7, 6, "initialized", 1),
                    TokenAccount("a3", "N", "p", 0, 9, "initialized", 1)]

        async def get_transaction(self, sig):
            return {"S": tx_record(me, "M", 10.0, 10.25, 3 * 10**6, 0, 6),
                    "BUY": tx_record(me, "M", 10.0, 9.5, 0, 10**6, 6)}.get(sig)

    ex = LiveExecutor(Config().execution, Wallet(kp), Rpc(), None, None)
    assert await ex.token_holdings() == {"M": (12, 6), "N": (0, 9)}
    f = await ex.landed_sale("S", "M")
    assert f.success and f.sol_amount == pytest.approx(0.25) and f.token_amount == 3.0
    assert await ex.landed_sale("BUY", "M") is None and await ex.landed_sale("missing", "M") is None
