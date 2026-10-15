"""Regression tests for the round-3 pipeline audit."""

from memebot.analysis.outcomes import OutcomeTracker
from memebot.models import Fill, Side, Stage
from memebot.portfolio.store import Store
from memebot.utils.net import NetHealth

from .conftest import make_candidate, make_snapshot
from .test_engine import make_engine


async def open_position(eng, clock, mint="GOOD"):
    await eng.add_candidate(make_candidate(mint))
    await eng.evaluate_once()
    clock.advance(25)
    await eng.evaluate_once()
    [p] = eng.portfolio.open_positions()
    return p


async def test_outage_does_not_trigger_stale_price_emergency_sells():
    eng, market, clock = make_engine()
    p = await open_position(eng, clock)
    net = NetHealth(offline_after_s=45, clock=clock.now)
    eng.net = net

    async def no_data(mints, enrich=True):
        return {}

    real = market.snapshots
    market.snapshots = no_data
    for _ in range(5):
        net.fail()
    clock.advance(60)
    await eng.check_network_once()
    assert eng.offline_since is not None
    clock.advance(15 * 60)                       # 15 minutes without prices
    await eng.manage_positions_once()
    assert p.is_open                             # no emergency sell at a stale price

    market.snapshots = real
    net.ok()
    p.failed_sells = 7
    await eng.check_network_once()
    assert p.last_update == clock.now() and p.failed_sells == 0
    await eng.manage_positions_once()
    assert p.is_open


async def test_positions_that_cannot_be_sold_are_written_off_and_counted():
    eng, market, clock = make_engine()
    p = await open_position(eng, clock)

    async def no_route(req):
        return Fill(False, Side.SELL, req.mint, error="jupiter order not executable: no route")

    eng.executor.sell = no_route
    market.price *= 0.5                           # stop loss wants out
    for _ in range(40):
        clock.advance(60)
        await eng.manage_positions_once()
        if not p.is_open:
            break
    assert not p.is_open and p.exit_reason.startswith("unsellable")
    assert p.failed_sells >= eng.cfg.risk.unsellable_min_attempts
    assert p.mint in eng.risk.state.blacklist
    assert eng.risk.state.consecutive_losses == 1         # the loss counts for the circuit breakers
    assert eng._closed_pnls["momentum"][-1] < 0           # and for the strategy review


async def test_tokens_gone_from_wallet_still_count_as_a_closed_trade():
    eng, market, clock = make_engine()
    p = await open_position(eng, clock)

    async def gone(req):
        return Fill(False, Side.SELL, req.mint, error="no token balance")

    eng.executor.sell = gone
    await eng.sell_position(p.mint)
    assert p.is_open                       # one zero read proves nothing (live-path audit Oct 15, finding 3)
    clock.advance(31)
    await eng.sell_position(p.mint)        # still none 30 s later: gone
    assert not p.is_open and eng.stats.exits == 1
    assert eng.risk.state.consecutive_losses == 1


async def test_migrated_tokens_stay_watched_for_the_migration_window():
    eng, market, clock = make_engine()
    now = clock.now()
    cand = make_candidate("MIG", Stage.MIGRATED, migrated_at=now)
    await eng.add_candidate(cand)
    eng.watchlist["MIG"].cand.stage = Stage.MIGRATED
    clock.advance(60 * 60)                        # past watch_minutes (45) but inside the 90-minute window
    assert not eng._watch_expired(eng.watchlist["MIG"], clock.now())
    clock.advance(31 * 60)
    assert eng._watch_expired(eng.watchlist["MIG"], clock.now())
    est = make_candidate("EST", Stage.ESTABLISHED)
    await eng.add_candidate(est)
    clock.advance(46 * 60)
    assert eng._watch_expired(eng.watchlist["EST"], clock.now())


class EmptyMarket:
    def __init__(self):
        self.calls = 0
        self.data = {}

    async def snapshots(self, mints, enrich=True):
        self.calls += 1
        return {m: self.data[m] for m in mints if m in self.data}


async def test_outcome_labels_are_not_corrupted_by_a_data_outage():
    store = Store(":memory:")
    tr = OutcomeTracker(store)
    t0 = 1_790_000_000.0
    for i in range(6):
        cand = make_candidate(f"T{i}")
        tr.record("first", cand, make_snapshot(f"T{i}", now=t0), t0, {}, "watch")
    market = EmptyMarket()
    n = await tr.update(market, t0 + 16 * 60)
    assert n == 0 and all(o.next_idx == 0 for o in tr.open.values())   # deferred, not labeled
    market.data = {f"T{i}": make_snapshot(f"T{i}", now=t0 + 17 * 60) for i in range(6)}
    await tr.update(market, t0 + 17 * 60)
    assert all(o.next_idx == 1 for o in tr.open.values())
