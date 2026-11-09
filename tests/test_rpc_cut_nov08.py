"""The RPC cut (Nov 8, round 6; research/RPC_CUT_NOV08.md): curve prices from the on-chain feed's writes where they
are the chain's state (data/feed_prices.py), and pool reads every 10 s where no exit acts on a price. Fakes only, no
network. Each change runs against the old pace on the same scripted market: the same decisions, fewer reads."""

import asyncio
import base64

import pytest

import memebot.engine as engine_mod
from memebot.config import Config
from memebot.constants import PUMP_CURVE_K, PUMP_PROGRAM
from memebot.data.curve_feed import CurveFeed
from memebot.data.feed_prices import FeedCurvePrices
from memebot.data.pool_price import CurvePrice, PoolPrice, PoolPriceWatcher, bonding_curve_address, decode_curve
from memebot.data.pumpportal import PumpMigration
from memebot.engine import CURVE_LOW_EVERY_S, PENDING_FEED_BACKSTOP_S, POOL_QUIET_EVERY_S
from memebot.models import Position, Stage
from memebot.portfolio.exits import HYBRID_LATE_S
from memebot.strategy.boost import GRAD_PRICE_SOL
from memebot.utils.clock import SimClock

from .test_boost import NOW, boost_engine, coin
from .test_onchain_discovery_oct26 import b64, curve_raw, launch, new_mint
from .test_rpc_throttle_oct26 import Chain, watch_engine

G = NOW + 100.0   # a graduation


class ChainRpc:
    """The node's getMultipleAccounts for bonding curves: each curve's share of the graduation price at a time."""

    def __init__(self, clock, paths: dict):
        self.clock, self.paths, self.calls = clock, paths, []

    async def call(self, method, params):
        assert method == "getMultipleAccounts"
        now = self.clock.now()
        self.calls.append((now, tuple(params[0])))
        value = []
        for curve in params[0]:
            f = self.paths.get(curve)
            f = f(now) if callable(f) else f
            value.append(None if f is None else {"owner": PUMP_PROGRAM, "data": [b64(curve_raw(min(f, 1.0),
                                                                                              complete=f >= 1.0)),
                                                                                 "base64"]})
        return {"context": {"slot": int(now)}, "value": value}


def live_feed(clock, connected_at):
    feed = CurveFeed("wss://node/?api-key=SECRET", clock=clock.now)
    feed.connected_at, feed.last_write_at = connected_at, clock.now()
    return feed


def reader(clock, paths, connected_at=NOW - 60):
    rpc = ChainRpc(clock, paths)
    feed = live_feed(clock, connected_at)
    return FeedCurvePrices(PoolPriceWatcher(rpc, clock=clock.now), feed), feed, rpc


def write(feed, mint, curve, frac, now, slot=1):
    feed.on_write(curve, b64(curve_raw(min(frac, 1.0), complete=frac >= 1.0)), slot, now)


# ----------------------------------------------------------------------------- the reader's trust rules

async def test_a_write_on_the_live_connection_is_the_chains_state_and_costs_no_read():
    clock = SimClock(start=NOW)
    mint, curve = new_mint()
    rd, feed, rpc = reader(clock, {curve: 0.9})
    feed.note_event(launch(mint))
    write(feed, mint, curve, 0.9, NOW - 1)
    got = await rd.curve_prices_fed([mint], CURVE_LOW_EVERY_S)
    assert rpc.calls == [] and rd.served == {"feed": 1}
    cp = got[mint]
    assert cp.price_sol == pytest.approx(0.9 * GRAD_PRICE_SOL, rel=1e-6) and not cp.complete
    assert cp.v_sol == pytest.approx((PUMP_CURVE_K * 0.9 * GRAD_PRICE_SOL) ** 0.5, rel=1e-6)
    # the plain call is the chain's, as the paper fill's quote and the graduation check need
    assert (await rd.curve_prices([mint]))[mint].price_sol == pytest.approx(cp.price_sol, rel=1e-6)
    assert len(rpc.calls) == 1 and rd.served == {"feed": 1, "chain": 1}
    # so is a zero backstop
    await rd.curve_prices_fed([mint], 0.0)
    assert len(rpc.calls) == 2


async def test_a_quiet_coin_is_read_on_chain_at_the_backstop_and_the_read_refreshes_the_feed():
    clock = SimClock(start=NOW)
    mint, curve = new_mint()
    rd, feed, rpc = reader(clock, {curve: 0.3})
    feed.note_event(launch(mint))
    write(feed, mint, curve, 0.9, NOW - 11)           # the feed's last word, 11 s old
    got = await rd.curve_prices_fed([mint], CURVE_LOW_EVERY_S)
    assert len(rpc.calls) == 1 and got[mint].price_sol == pytest.approx(0.3 * GRAD_PRICE_SOL, rel=1e-6)
    st = feed.curves[curve]
    assert st.updated_at == NOW and st.frac == pytest.approx(0.3, rel=1e-6)   # the read became a write
    clock.advance(5)
    await rd.curve_prices_fed([mint], CURVE_LOW_EVERY_S)
    assert len(rpc.calls) == 1                         # fresh again: served from the feed
    clock.advance(6)
    await rd.curve_prices_fed([mint], CURVE_LOW_EVERY_S)
    assert len(rpc.calls) == 2                         # 11 s: the backstop
    # None: no backstop for that reason (the insider watch's record-only read), while the feed is live
    clock.advance(1000)
    feed.last_write_at = clock.now()
    await rd.curve_prices_fed([mint], None)
    assert len(rpc.calls) == 2


async def test_a_state_from_before_a_reconnect_a_stale_curve_or_a_dead_feed_is_read_on_chain():
    clock = SimClock(start=NOW)
    mint, curve = new_mint()
    rd, feed, rpc = reader(clock, {curve: 0.8}, connected_at=NOW - 60)
    feed.note_event(launch(mint))
    write(feed, mint, curve, 0.9, NOW - 1)
    feed.connected_at = NOW - 0.5                      # the connection dropped and came back after the write
    assert rd.trusted(mint, NOW, None) is None
    await rd.curve_prices_fed([mint], None)
    assert len(rpc.calls) == 1 and rd.trusted(mint, NOW, None) is not None   # refreshed on this connection
    feed._stale.add(curve)                             # what run() marks when a connection drops
    assert rd.trusted(mint, NOW, None) is None
    feed._stale.discard(curve)
    feed.connected_at = feed.last_write_at = NOW - 120   # silent for two minutes: not live
    assert not feed.live(NOW) and rd.trusted(mint, NOW, None) is None
    feed.connected_at = None
    assert rd.trusted(mint, NOW, None) is None


async def test_a_completed_curve_is_final_and_an_unknown_mint_goes_to_the_chain_uncached():
    clock = SimClock(start=NOW)
    mint, curve = new_mint()
    other, other_curve = new_mint()
    rd, feed, rpc = reader(clock, {curve: 1.0, other_curve: 0.7})
    feed.note_event(launch(mint))
    write(feed, mint, curve, 1.0, NOW - 500)
    feed.connected_at = None                           # even with the feed down
    got = await rd.curve_prices_fed([mint, other], None)
    assert got[mint].complete and got[mint].price_sol == 0.0
    assert got[other].price_sol == pytest.approx(0.7 * GRAD_PRICE_SOL, rel=1e-6)
    assert len(rpc.calls) == 1 and rpc.calls[0][1] == (other_curve,)   # one request, the unknown mint only
    assert other_curve not in feed.curves              # not the feed's coin: nothing cached for it
    assert decode_curve(base64.b64encode(curve_raw(0.7)).decode()).price_sol == pytest.approx(got[other].price_sol)


# ----------------------------------------------------------------------------- held coins, the same passes

async def held_engine(path, feed_writes=None):
    """A paper BOOST position on the curve (a real mint, so its curve and pool derive), bought at NOW; the chain
    follows `path`. With `feed_writes` (a list of (t, frac)) the engine reads through the feed, which gets those
    writes as the clock passes them."""
    eng = boost_engine([10.0] * 20)
    mint, curve = new_mint()
    eng.boost_api.coins = [coin(mint, frac=0.61, now=NOW)]
    assert await eng.boost_once() == 1
    [eng.held] = eng.portfolio.open_positions()
    eng.sol_price = 150.0
    eng.rpc_calls, eng.writes = [], []
    if feed_writes is None:
        eng.pool_prices = Chain(eng.clock, {mint: path})
        return eng
    rpc = ChainRpc(eng.clock, {curve: path})
    feed = live_feed(eng.clock, NOW - 60)
    feed.note_event(launch(mint))
    eng.pool_prices = FeedCurvePrices(PoolPriceWatcher(rpc, clock=eng.clock.now), feed)
    eng.feed, eng.rpc_calls, eng.writes = feed, rpc.calls, sorted(feed_writes)
    return eng


async def hold(eng, seconds: float, every: float = 2.0, events=()):
    events = sorted(events)
    for _ in range(int(seconds / every)):
        eng.clock.advance(every)
        now = eng.clock.now()
        if eng.writes is not None and hasattr(eng, "feed"):
            eng.feed.last_write_at = now   # other coins' writes keep the feed live (2-9 a second on the program)
        while eng.writes and eng.writes[0][0] <= now:
            t, frac = eng.writes.pop(0)
            write(eng.feed, eng.held.mint, bonding_curve_address(eng.held.mint), frac, t, slot=int(t))
        while events and events[0][0] <= now:
            _, ev = events.pop(0)
            await eng.on_pump_event(ev)
            for _ in range(3):
                await asyncio.sleep(0)
        await eng.fast_exits_once()
    return eng.held


def climb(t):
    """85% at the buy, a trade every 3 s to the graduation at G, dumped to 20% after (no exit prices there)."""
    return 1.0 if t >= G else min(0.99, 0.85 + 0.14 * (t - NOW) / (G - NOW))


async def test_a_held_coin_graduates_on_the_same_pass_from_the_feeds_writes_with_a_tenth_of_the_reads():
    old = await hold(await held_engine(climb), 400)
    writes = [(t, climb(t)) for t in range(int(NOW) + 1, int(G) + 30, 3)]   # busy: a trade every 3 s
    eng = await held_engine(climb, feed_writes=writes)
    new = await hold(eng, 400)
    assert (new.migrated_at, new.stage) == (old.migrated_at, old.stage) and new.stage == Stage.MIGRATED
    assert G <= new.migrated_at <= G + 2
    assert eng.rpc_calls == [] and eng.pool_prices.served["feed"] >= 45   # every pass free: the writes kept it fresh


async def test_a_quiet_held_coin_keeps_a_10_s_backstop_read_so_a_lost_notification_costs_10_s_at_most():
    jump = NOW + 61   # a whale takes it to graduation in one trade the websocket never delivers

    def path(t):
        return 1.0 if t >= jump else 0.9
    eng = await held_engine(path, feed_writes=[(NOW + 1, 0.9)])
    pos = await hold(eng, 120)
    reads = [t - NOW for t, _ in eng.rpc_calls]
    assert reads == [12, 22, 32, 42, 52, 62]        # a quiet coin: the chain every 10 s, never every 2 s; then the pool
    assert pos.stage == Stage.MIGRATED and pos.migrated_at == NOW + 62   # seen 1 s after the jump by the backstop
    # with PumpPortal's event, as before, the moment it says (the graduation check reads the curve itself)
    eng = await held_engine(path, feed_writes=[(NOW + 1, 0.9)])
    pos = await hold(eng, 120, events=[(jump, PumpMigration(eng.held.mint, "POOL", "sig", jump))])
    assert pos.stage == Stage.MIGRATED and pos.migrated_at == jump


async def test_the_dead_coins_slow_read_and_the_feed_compose():
    """A buy that never graduates sits near 15% (under the subscriptions' 25% floor: the feed hears nothing): the
    Oct 26 slow read is what it was, 1 read per 10 s to the time stop, through the feed too."""
    out = []
    for fed in (False, True):
        eng = await held_engine(lambda t: 0.15, feed_writes=[(NOW + 1, 0.3)] if fed else None)
        pos = await hold(eng, 7300)
        n = len(eng.rpc_calls) if fed else len(eng.pool_prices.reads)
        out.append((n, pos.closed_at, pos.exit_reason, round(pos.realized_sol, 12)))
    (old_n, *old), (new_n, *new) = out
    # the feed answers the first pass (its write) and the two passes before the time stop (the chain's 10 s read
    # still fresh): the same reads otherwise, the same exit
    assert new == old and old[1].startswith("time stop") and 0 <= old_n - new_n <= 3 and 700 <= old_n <= 760


# ----------------------------------------------------------------------------- watched coins

async def test_a_quiet_watched_coin_is_read_on_chain_every_5_minutes_not_every_10_s(monkeypatch):
    """The scanner's rows carry the feed's fresh coins; a watched coin missing from them (no trade for 60 s) used to be
    read on-chain every 10 s near the buy level. Its curve can't have moved without a trade the feed would have
    pushed, so the read now comes every PENDING_FEED_BACKSTOP_S."""
    from .test_boost import FakeScanApi

    eng, clock = watch_engine({})
    mint, curve = new_mint()
    eng.boost_api = FakeScanApi([coin("FILL", frac=0.5, now=NOW)])   # a scan that works, the coin not on it
    rpc = ChainRpc(clock, {curve: 0.78})
    feed = live_feed(clock, NOW - 60)
    feed.note_event(launch(mint))
    eng.pool_prices = FeedCurvePrices(PoolPriceWatcher(rpc, clock=clock.now), feed)
    from memebot.strategy.boost import BoostTrigger

    t = BoostTrigger(mint, "W", NOW, 0.78 * GRAD_PRICE_SOL * 1e9, 0.78, 0.0, NOW - 600, 80.0)
    eng._boost_pending[mint] = (t, None, NOW)
    eng._boost_pending_restored = True
    eng._boost_frac[mint] = 0.78    # within 10 points of the buy level: the 10 s slots
    write(feed, mint, curve, 0.78, NOW - 1)
    for _ in range(130):            # 650 s of scans every 5 s, the coin quiet
        clock.advance(5)
        feed.last_write_at = clock.now()
        await eng.boost_once()
    times = [round(x - NOW) for x, _ in rpc.calls]
    assert len(times) == 2 and 300 <= times[0] <= 310 and 300 <= times[1] - times[0] <= 310, times
    assert PENDING_FEED_BACKSTOP_S == 300.0 and eng._boost_frac[mint] == pytest.approx(0.78, rel=1e-6)
    assert mint in eng._boost_pending and clock.now() - eng._boost_seen[mint] <= 10   # still watched, seen each slot
    # a trade to the buy level is a write: the next scan has it among the feed's fresh rows, like any coin
    eng.boost_api.coins.append(coin(mint, frac=0.86, now=NOW))
    clock.advance(5)
    await eng.boost_once()
    assert eng._boost_frac[mint] == pytest.approx(0.86, rel=1e-6) and mint in eng._boost_above
    assert len(rpc.calls) == 2      # no read for it


# ----------------------------------------------------------------------------- pool reads between the moments

class Pool:
    """A graduated coin's PumpSwap pool on-chain: the price flat at `x` the graduation price, the buyback agent
    burning supply every 11.3 s from G + 2 (Ideas #263)."""

    def __init__(self, clock, x=1.5):
        self.clock, self.x, self.reads = clock, x, []

    async def prices(self, items):
        now = self.clock.now()
        self.reads.append(now)
        burns = int(max(0.0, now - (G + 2.0)) // 11.3) + (1 if now >= G + 2.0 else 0)
        return {m: PoolPrice(self.x * GRAD_PRICE_SOL, 100.0, 2e8 - burns * 1000.0, 17.0, 10**15 - burns * 10**9)
                for m, _ in items}

    async def curve_prices(self, mints):
        return {m: CurvePrice(GRAD_PRICE_SOL, 115.0, True) for m in mints}

    def forget(self, mint):
        pass


async def pool_engine(quiet: bool, x=1.5, **overrides):
    eng = boost_engine([10.0] * 20)
    mint, _ = new_mint()
    eng.boost_api.coins = [coin(mint, frac=0.61, now=NOW)]
    eng.cfg.strategies.boost.quiet_pool_reads = quiet
    eng.cfg.exit_overrides.boost.update(overrides)
    assert await eng.boost_once() == 1
    [pos] = eng.portfolio.open_positions()
    eng.sol_price = 150.0
    eng.pool_prices = Pool(eng.clock, x)
    eng.market.snapshots_asked = []
    asked = eng.market.snapshots

    async def snapshots(mints, enrich=True):
        eng.market.snapshots_asked.append((eng.clock.now(), tuple(mints)))
        return await asked(mints, enrich)
    eng.market.snapshots = snapshots
    eng.clock.advance(G - NOW)
    eng._fast_price_at[pos.mint] = G   # the curve read that saw the graduation, as in the running bot
    eng._mark_graduated(pos, G)
    return eng, pos


async def run_pool(eng, seconds=340.0):
    for _ in range(int(seconds / 2)):
        eng.clock.advance(2)
        await eng.manage_positions_once()
        await eng.fast_exits_once()


@pytest.mark.parametrize("x", [1.5, 1.02])   # held through the hybrid; sold by it at g+30
async def test_the_hybrid_and_the_agent_timed_sale_land_on_the_same_pass_with_a_third_of_the_pool_reads(x):
    out = []
    for quiet in (False, True):
        eng, pos = await pool_engine(quiet, x)
        await run_pool(eng)
        out.append((pos.closed_at, pos.exit_reason, round(pos.realized_sol, 12), pos.hybrid_call, pos.hybrid_s,
                    pos.agent_buy_at, len(eng.pool_prices.reads), eng.market.snapshots_asked))
    (old_close, *old, old_reads, old_asked), (new_close, *new, new_reads, new_asked) = out
    assert new == old and new_close == old_close and old_asked == new_asked == []
    if x >= 1.1:
        assert old[0].startswith("sell into BOOST buyback, after the agent's buy") and G + 294 <= old_close <= G + 306
        assert new_reads < old_reads / 2, (new_reads, old_reads)
    else:
        assert old[0].startswith("hybrid exit") and old_close == G + 30 and new_reads == old_reads


async def test_the_quiet_reads_run_10_s_apart_only_between_the_hybrid_and_the_window():
    eng, pos = await pool_engine(True)
    await run_pool(eng, 290)
    since = [round(t - G) for t in eng.pool_prices.reads]
    fast_early = [s for s in since if s <= 30 + HYBRID_LATE_S]
    quiet = [s for s in since if 30 + HYBRID_LATE_S < s < 294 - engine_mod.POOL_QUIET_MARGIN_S]
    late = [s for s in since if s >= 294 - engine_mod.POOL_QUIET_MARGIN_S]
    assert fast_early == list(range(2, 61, 2))
    assert all(b - a == POOL_QUIET_EVERY_S for a, b in zip(quiet, quiet[1:])) and len(quiet) >= 20
    assert late == list(range(284, 291, 2))
    # the indexer fallback (manage_positions_once) leaves a coin on a deliberately slow read alone
    assert eng.market.snapshots_asked == []


def test_any_price_exit_a_hybrid_retry_or_a_buyback_verdict_keeps_every_pass():
    eng = boost_engine([10.0] * 20)
    pos = Position(mint="M", symbol="M", strategy="boost", stage=Stage.MIGRATED, opened_at=NOW, entry_price_usd=1.0,
                   entry_sol=0.07, tokens=100.0, remaining_tokens=100.0, migrated_at=G, pair_address="POOL")
    now = G + 120
    eng._fast_price_at["M"] = now - 2
    assert eng._pool_read_waits(pos, now)
    assert not eng._pool_read_waits(pos, G + 50) and not eng._pool_read_waits(pos, G + 290)   # the moments
    eng._fast_price_at["M"] = now - 10
    assert not eng._pool_read_waits(pos, now)                                                  # due
    eng._fast_price_at["M"] = now - 2
    for change in ({"stop_loss_pct": 30.0}, {"take_profits": [{"gain_pct": 100, "sell_fraction": 0.5}]},
                   {"trailing_activate_pct": 40.0}, {"emergency_price_crash_pct": 45.0}):
        cfg = Config()
        cfg.exit_overrides.boost.update(change)
        eng.cfg = cfg
        assert not eng._pool_read_waits(pos, now), change
    eng.cfg = Config()
    pos.hybrid_sell = True
    assert not eng._pool_read_waits(pos, now)
    pos.hybrid_sell, pos.boost_mode = False, "COMPLETED"
    assert not eng._pool_read_waits(pos, now)
    pos.boost_mode = None
    eng.cfg.strategies.boost.quiet_pool_reads = False
    assert not eng._pool_read_waits(pos, now)


# ----------------------------------------------------------------------------- the websocket's narrow subscriptions

def matches(req: dict, raw: bytes) -> bool:
    """Whether a curve account's bytes pass a programSubscribe request's memcmp filters, as the node checks them."""
    import base58

    for f in req["params"][1]["filters"]:
        off, want = f["memcmp"]["offset"], base58.b58decode(f["memcmp"]["bytes"])
        if raw[off:off + len(want)] != want:
            return False
    return True


def test_the_narrow_subscriptions_cover_every_write_from_the_level_up_exactly_once_and_nothing_under_it():
    from memebot.data.curve_feed import ZONES, narrow_requests, subscribe_request

    reqs = narrow_requests(0.45)
    assert len(reqs) == 125 and len({r["id"] for r in reqs}) == 125
    broad = [subscribe_request(i, z) for i, (_, z) in enumerate(ZONES, 1)]
    for frac in (0.26, 0.30, 0.40, 0.447, 0.45, 0.46, 0.60, 0.85, 0.97, 0.995):   # the boundary is ~0.449
        raw = curve_raw(frac)
        assert sum(matches(r, raw) for r in broad) == 1
        assert sum(matches(r, raw) for r in reqs) == (1 if frac >= 0.45 else 0), frac
    assert sum(matches(r, curve_raw(1.0, complete=True)) for r in reqs) == 1   # the completion (zeroed reserves)
    # a level in the top zone needs the top subscription only; the feed's default is its lookup level
    assert len(narrow_requests(0.995)) == 1
    from memebot.data.curve_feed import LOOKUP_MARGIN, feed_for

    cfg = Config()
    cfg.strategies.boost.scan_source = "chain"
    assert feed_for(cfg).from_frac is None   # off by default (the public node dropped the connection with 125)
    cfg.strategies.boost.feed_narrow = True
    feed = feed_for(cfg)
    assert feed.from_frac == pytest.approx(cfg.strategies.boost.entry_frac - LOOKUP_MARGIN) == feed.lookup_frac


async def run_feed(feed, conn, until, steps=300):
    task = asyncio.create_task(feed.run())
    for _ in range(steps):
        await asyncio.sleep(0.01)
        if until():
            break
    feed.stop()
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)


async def test_the_slices_are_added_one_by_one_behind_the_broad_zones_which_are_then_let_go(monkeypatch):
    """A connection opens the two broad zones first (nothing missed), adds the 124 slices at SUB_PACE_S (the public
    node closes on a burst), and unsubscribes the broad 25-99% zone once every slice is acknowledged."""
    import json

    import memebot.data.curve_feed as cf

    from .test_onchain_discovery_oct26 import FakeConnect

    monkeypatch.setattr(cf, "SUB_PACE_S", 0.001)
    acks = [json.dumps({"jsonrpc": "2.0", "result": 10 + i, "id": i}) for i in (1, 2)]
    acks += [json.dumps({"jsonrpc": "2.0", "result": 1000 + i, "id": cf.SLICE_ID + i}) for i in range(124)]
    conn = FakeConnect([acks])
    feed = CurveFeed("wss://node/?api-key=SECRET", connect=conn, from_frac=0.45)
    await run_feed(feed, conn, lambda: feed.stats.narrow)
    sent = conn.made[0].sent
    assert [m["params"][1]["filters"][1]["memcmp"]["bytes"] for m in sent[:2]] == ["2", "1"]   # the broad two first
    slices = [m for m in sent if m["method"] == "programSubscribe"][2:]
    assert len(slices) == 124 and all(len(m["params"][1]["filters"]) == 2 for m in slices)
    assert sent[-1] == {"jsonrpc": "2.0", "id": cf.SLICE_ID - 1, "method": "programUnsubscribe", "params": [11]}
    assert feed.stats.narrow and not feed.narrow_refused
    # a plain feed (from_frac None) sends the two and nothing more
    conn = FakeConnect([acks[:2]])
    feed = CurveFeed("wss://node/?api-key=SECRET", connect=conn)
    await run_feed(feed, conn, lambda: False, steps=20)
    assert len(conn.made[0].sent) == 2 and not feed.stats.narrow


async def test_a_node_that_refuses_a_slice_gets_the_two_broad_ones_only_from_the_next_connection(monkeypatch):
    import json

    import memebot.data.curve_feed as cf

    from .test_onchain_discovery_oct26 import FakeConnect

    monkeypatch.setattr(cf, "SUB_PACE_S", 0.001)
    refusal = json.dumps({"jsonrpc": "2.0", "id": cf.SLICE_ID, "error": {"code": -32602, "message": "too many"}})
    conn = FakeConnect([[json.dumps({"result": 11, "id": 1}), json.dumps({"result": 12, "id": 2}), refusal], []])
    feed = CurveFeed("wss://node/?api-key=SECRET", connect=conn, from_frac=0.45)
    await run_feed(feed, conn, lambda: len(conn.made) >= 2 and len(conn.made[1].sent) >= 2)
    assert feed.narrow_refused and not feed.stats.narrow
    await asyncio.sleep(0.05)
    assert [m["params"][1]["filters"][1]["memcmp"]["bytes"] for m in conn.made[1].sent] == ["2", "1"]   # the broad two
    assert all(m["method"] == "programSubscribe" for m in conn.made[1].sent) and len(conn.made[1].sent) == 2


def test_the_settings_are_outside_the_certifications_fingerprint():
    from memebot.strategy.boost import FILL_MODEL
    from memebot.strategy.certify import policy_fingerprint

    cfg = Config()
    b = cfg.strategies.boost
    assert b.feed_reads and b.quiet_pool_reads and not b.feed_narrow   # the narrow websocket: the owner's trial
    before = policy_fingerprint(cfg, FILL_MODEL)
    b.feed_reads = b.quiet_pool_reads = False
    b.feed_narrow = True
    assert policy_fingerprint(cfg, FILL_MODEL) == before
    assert not {"feed_reads", "quiet_pool_reads", "feed_narrow"} & set(cfg.exits.model_dump())
