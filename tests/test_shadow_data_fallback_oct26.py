"""Oct 26, round 4: the shadow book's results when pump.fun's swap-api is refused (data/gecko_shadow.py).
GeckoTerminal's curve and pool candles stand in, on a request schedule, and each trade records which source scored
it."""

import json

import pytest
from solders.keypair import Keypair

from memebot.config import Config
from memebot.data import gecko_shadow as gs
from memebot.data.gecko_shadow import GeckoShadowApi, NotDue, ShadowDataFallback, merge_candles
from memebot.data.geckoterminal import GtPool
from memebot.data.pool_price import bonding_curve_address, canonical_pool
from memebot.portfolio.store import Store
from memebot.risk.costs import CostModel
from memebot.strategy.boost import ShadowBook
from memebot.strategy.certify import policy_fingerprint

from .test_boost import NOW, FakeSwapApi, old_levels, trig


class FakeGt:
    """GeckoTerminal with a pool record per address (created_at, or None: unknown) and candles per pool address."""

    def __init__(self, pools=None, candles=None):
        self.pools, self.candles, self.calls = pools or {}, candles or {}, []

    async def pool(self, address, network="solana"):
        self.calls.append(("pool", address))
        g = self.pools.get(address)
        return None if g is None else GtPool(address, "X / SOL", None, "pumpswap", g, None, None)

    async def ohlcv(self, pool, timeframe="minute", aggregate=1, before=None, limit=1000, network="solana",
                    currency="usd"):
        self.calls.append(("ohlcv", pool, currency))
        assert currency == "token" and timeframe == "minute"
        return [r for r in self.candles.get(pool, []) if before is None or r[0] < before]


class Clock:
    def __init__(self, t=NOW):
        self.t = t

    def __call__(self):
        return self.t


class Blocked:
    """swap-api behind Cloudflare: every lookup raises."""

    def __init__(self):
        self.calls = 0

    async def graduated_at(self, mint):
        self.calls += 1
        raise RuntimeError("pumpswap-api GET /v1/pools/pump-pool -> HTTP 403")

    async def candles(self, mint, created_ms, before_s, currency="SOL", limit=1000):
        self.calls += 1
        raise RuntimeError("pumpswap-api GET /v2/coins/x/candles -> HTTP 403")

    async def trades_between(self, mint, since_s, before_s, pages=10):
        return [], True


def new_mint() -> str:
    return str(Keypair().pubkey())


def rows(p0, start, n, step=0.0):
    return [[start + 60 * i, p0 * (1 + step * i), p0 * (1 + step * i) * 1.02, p0 * (1 + step * i) * 0.98,
             p0 * (1 + step * (i + 1)), 1.0] for i in range(n)]


def test_merge_joins_the_graduation_minute_and_drops_old_candles():
    curve = [[NOW, 1.0, 1.2, 0.9, 1.1, 5.0], [NOW + 60, 1.1, 1.3, 1.0, 1.25, 5.0]]
    pool = [[NOW + 60, 1.25, 1.4, 0.7, 0.8, 9.0], [NOW + 120, 0.8, 0.9, 0.6, 0.7, 1.0], ["bad", 1, 1, 1, 1, 1]]
    out = merge_candles(curve, pool)
    assert out[0] == (NOW, 1.0, 1.2, 0.9, 1.1)
    assert out[1] == (NOW + 60, 1.1, 1.4, 0.7, 0.8)   # the curve's open, the pool's close, the high and low of both
    assert out[2] == (NOW + 120, 0.8, 0.9, 0.6, 0.7) and len(out) == 3
    assert merge_candles(curve, pool, since_s=NOW + 60)[0][0] == NOW + 60


async def test_gecko_api_graduation_and_candles_on_a_schedule():
    mint = new_mint()
    curve, pool = bonding_curve_address(mint), canonical_pool(mint)
    gt = FakeGt(candles={curve: rows(1.0, NOW - 600, 15), pool: rows(1.5, NOW + 240, 10)})
    clock = Clock(NOW + 100)
    api = GeckoShadowApi(gt, clock=clock)
    assert await api.graduated_at(mint) is None
    cs = await api.candles(mint, int((NOW - 3600) * 1000), NOW + 100)   # the same pass: no second schedule slot
    assert gt.calls == [("pool", pool), ("ohlcv", curve, "token")] and cs[-1][0] < NOW + 100
    assert api.requests == 2
    clock.t = NOW + 200
    with pytest.raises(NotDue):   # the next lookup is 10 minutes after the first
        await api.graduated_at(mint)
    assert api.due_in(mint, clock.t) == pytest.approx(gs.LOOKUP_EVERY[0][1] - 100)
    clock.t = NOW + 100 + gs.LOOKUP_EVERY[0][1]
    gt.pools[pool] = NOW + 250.0   # graduated meanwhile
    assert await api.graduated_at(mint) == NOW + 250.0
    cs = await api.candles(mint, int((NOW - 3600) * 1000), clock.t)
    assert ("ohlcv", pool, "token") in gt.calls and api.requests == 5   # pool record, curve, pool candles
    assert [c[0] for c in cs] == sorted({c[0] for c in cs}) and cs[-1][0] == NOW + 660   # the newest before `before_s`
    clock.t += 1
    assert await api.graduated_at(mint) == NOW + 250.0   # known for good: no request, no schedule
    assert api.requests == 5
    assert api.spacing(0) == 600.0 and api.spacing(3600) == 1200.0 and api.spacing(5 * 3600) == 3600.0


async def test_gecko_api_gives_a_coin_up_after_many_lookups():
    mint = new_mint()
    gt = FakeGt()
    clock = Clock(NOW)
    api = GeckoShadowApi(gt, clock=clock)
    for _ in range(gs.MAX_LOOKUPS):
        assert await api.candles(mint, 0, clock.t) == []
        clock.t += 3600.0
    with pytest.raises(NotDue, match="given up"):
        await api.candles(mint, 0, clock.t)
    assert mint in api.given_up and api.requests == 2 * gs.MAX_LOOKUPS


async def test_fallback_switches_after_the_primary_has_failed_for_a_while_and_back():
    mint = new_mint()
    pool = canonical_pool(mint)
    gt = FakeGt(pools={pool: NOW + 60.0}, candles={bonding_curve_address(mint): rows(1.0, NOW - 60, 2)})
    clock = Clock(NOW)
    primary = Blocked()
    w = ShadowDataFallback(primary, GeckoShadowApi(gt, clock=clock), "fallback", after_s=120.0, retry_s=300.0,
                           clock=clock)
    assert hasattr(w, "trades_between") and not hasattr(w, "get")   # everything else passes through to swap-api
    with pytest.raises(RuntimeError):      # one failure isn't a block: the caller retries next pass, as before
        await w.graduated_at(mint)
    clock.t = NOW + 130
    assert await w.graduated_at(mint) == NOW + 60.0 and w.last_source == "gecko" and w.on_fallback
    cs = await w.candles(mint, 0, clock.t)
    assert len(cs) == 2 and w.source(mint) == "gecko" and w.fallback_answers == 2
    calls = primary.calls
    clock.t = NOW + 200
    with pytest.raises(NotDue):            # while on the fallback the primary isn't asked before retry_s
        await w.graduated_at(mint)
    assert primary.calls == calls
    # swap-api answers again: back to it, and the stamp says so
    w.primary = FakeSwapApi(grad=NOW + 61.0, rows=[(NOW, 1, 1, 1, 1)])
    clock.t = NOW + 500
    assert await w.graduated_at(mint) == NOW + 61.0 and w.last_source == "pumpfun"
    assert w.on_fallback   # Nov 23: its pool record answering says nothing of its candles (it 404'd while they 410'd)
    assert await w.candles(mint, 0, clock.t) == [(NOW, 1, 1, 1, 1)] and w.source(mint) == "pumpfun"
    assert not w.on_fallback   # its candles did: back to it


async def test_fallback_modes():
    mint = new_mint()
    gt = FakeGt(pools={canonical_pool(mint): NOW + 5.0})
    clock = Clock(NOW)
    off = ShadowDataFallback(Blocked(), GeckoShadowApi(gt, clock=clock), "pumpfun", after_s=0.0, clock=clock)
    with pytest.raises(RuntimeError):
        await off.graduated_at(mint)
    only = ShadowDataFallback(FakeSwapApi(grad=NOW + 9.0), GeckoShadowApi(gt, clock=clock), "gecko", clock=clock)
    assert await only.graduated_at(mint) == NOW + 5.0 and only.last_source == "gecko"


async def test_shadow_book_resolves_on_the_fallback_and_stamps_the_source():
    store = Store(":memory:")
    cfg = old_levels(Config()).strategies.boost
    t = trig(new_mint())
    p0 = t.price_sol
    curve = [[NOW - 120 + 60 * i, p0 * 0.9, p0 * 0.95, p0 * 0.85, p0 * 0.92, 1.0] for i in range(2)]
    pool = [[NOW + 60 * i, p0 * (1 + 0.15 * i), p0 * 1.9, p0 * 0.95, p0 * 1.8, 1.0] for i in range(1, 8)]
    gt = FakeGt(pools={canonical_pool(t.mint): NOW + 60.0},
                candles={bonding_curve_address(t.mint): curve, canonical_pool(t.mint): pool})
    clock = Clock(NOW + 600)
    api = ShadowDataFallback(Blocked(), GeckoShadowApi(gt, clock=clock), "fallback", after_s=0.0, clock=clock)
    book = ShadowBook(cfg, store, api, CostModel(Config().execution))
    book.record(t, traded=False)
    assert await book.resolve_once(NOW + 600) == 1
    [st] = book.trades
    assert st.reason == "sold into BOOST" and st.ret_pct > 0 and st.graduated_at == NOW + 60.0
    assert st.features["candle_src"] == "gecko"
    assert "results from GeckoTerminal's candles (swap-api failed): 1" in book.recording_line(NOW + 600)
    # the same trade scored by swap-api carries the other stamp
    api2 = ShadowDataFallback(FakeSwapApi(grad=NOW + 60.0, rows=[tuple(r[:5]) for r in pool]),
                              GeckoShadowApi(FakeGt(), clock=clock), "fallback", clock=clock)
    book2 = ShadowBook(cfg, Store(":memory:"), api2, CostModel(Config().execution))
    book2.record(trig(new_mint()), traded=False)
    assert await book2.resolve_once(NOW + 600) == 1 and book2.trades[0].features["candle_src"] == "pumpfun"
    # a lookup that isn't due yet leaves the trade open and the pass goes on
    book3 = ShadowBook(cfg, Store(":memory:"), api, CostModel(Config().execution))
    book3.record(trig(new_mint()), traded=False)
    clock.t = NOW + 600
    assert await book3.resolve_once(NOW + 600) == 0 and gt.calls   # first lookup: no candles for it yet
    n = len(gt.calls)
    clock.t = NOW + 700
    assert await book3.resolve_once(NOW + 700) == 0 and len(gt.calls) == n   # NotDue: skipped, no request
    assert not book3.trades[0].done


def test_the_setting_is_off_by_default_and_outside_the_fingerprint():
    cfg = Config()   # off until the owner decides whether its results count (the merge, Oct 26)
    assert cfg.strategies.boost.shadow_data_source == "pumpfun"
    fp = policy_fingerprint(cfg, 5)
    cfg.strategies.boost.shadow_data_source = "pumpfun"
    assert policy_fingerprint(cfg, 5) == fp
    cfg.strategies.boost.shadow_data_source = "gecko"
    assert policy_fingerprint(cfg, 5) == fp


async def test_the_24h_follow_up_reads_the_fallback_too():
    from memebot.strategy.followup import DUE_AFTER_S, FOLLOW_S, followups_once

    mint = new_mint()
    g = NOW
    pool = canonical_pool(mint)
    gt = FakeGt(pools={pool: g}, candles={bonding_curve_address(mint): rows(1.0, g - 300, 5),
                                          pool: rows(1.2, g, 60) + rows(0.5, g + FOLLOW_S - 600, 5)})
    clock = Clock(g + DUE_AFTER_S + 5)
    api = ShadowDataFallback(Blocked(), GeckoShadowApi(gt, clock=clock), "fallback", after_s=0.0, clock=clock)
    store = Store(":memory:")
    store.graduate_put(mint, g, {})
    assert await followups_once(store, api, clock.t) == 1   # two windows, the second inside the first's grace
    data = json.loads(store.conn.execute("SELECT data FROM graduates").fetchone()["data"])
    assert data["after24"]["minutes"] == 65 and data["after24"]["x24h"] is not None
    assert gt.calls.count(("pool", pool)) == 1   # the pool record once; the candles of both windows
