"""BOOST strategy: scanner, shadow-trade replay, on/off switch, curve pricing and engine wiring."""

import base64
import struct

import httpx
import pytest
import respx

from memebot.config import Config, ExecutionConfig
from memebot.constants import PUMP_CURVE_K, PUMP_GRADUATION_MCAP_SOL, SOL_MINT, USDC_MINT
from memebot.data.pool_price import decode_curve
from memebot.engine import Engine
from memebot.execution.paper import PaperExecutor
from memebot.models import Position, Stage
from memebot.portfolio.exits import decide_exit
from memebot.portfolio.store import Store
from memebot.risk.costs import CostModel
from memebot.config import ShadowVariant
from memebot.strategy.boost import BoostScanner, ShadowBook, SideCosts, replay_variant, simulate
from memebot.utils.clock import SimClock

from .test_engine import FakeMarket

NOW = 1_790_000_000.0
GRAD = PUMP_GRADUATION_MCAP_SOL


def coin(mint="M1", frac=0.62, age_min=20.0, ath_ratio=1.0, standard=True, complete=False, now=NOW):
    """A pump.fun list entry on the standard curve at `frac` of the graduation market cap."""
    mcap = frac * GRAD
    # price = v_sol / v_tok and v_sol * v_tok = k  ->  v_sol = sqrt(k * price)
    price = mcap / 1e9
    v_sol = (PUMP_CURVE_K * price) ** 0.5
    v_tok = v_sol / price
    if not standard:
        v_tok *= 0.4
    usd = mcap * 150.0
    return {"mint": mint, "symbol": mint, "complete": complete, "market_cap": mcap, "usd_market_cap": usd,
            "ath_market_cap": usd * ath_ratio, "virtual_sol_reserves": v_sol * 1e9,
            "virtual_token_reserves": v_tok * 1e6, "created_timestamp": (now - age_min * 60) * 1000}


def test_scanner_triggers_once_at_the_entry_level():
    sc = BoostScanner(old_levels(Config()).strategies.boost)
    assert sc.scan([coin(frac=0.55)], NOW) == []
    [t] = sc.scan([coin(frac=0.63)], NOW + 5)
    assert t.mint == "M1" and t.frac == pytest.approx(0.63) and t.price_sol == pytest.approx(0.63 * GRAD / 1e9)
    assert sc.scan([coin(frac=0.70)], NOW + 10) == []        # judged once


def test_scanner_skips_late_old_rejected_odd_and_graduated_coins():
    sc = BoostScanner(old_levels(Config()).strategies.boost)
    coins = [coin("LATE", frac=0.85), coin("OLD", age_min=13 * 60), coin("REJ", ath_ratio=1.3),
             coin("ODD", standard=False), coin("DONE", complete=True), coin("OK")]
    assert [t.mint for t in sc.scan(coins, NOW)] == ["OK"]
    # a coin first seen past max_frac is never bought later either
    assert sc.scan([coin("LATE", frac=0.65)], NOW + 5) == []


def test_scanner_skips_coins_not_quoted_in_sol():
    # pump.fun gives SOL coins the zero address (or wrapped SOL) as quote_mint; a USDC coin doesn't fit the
    # trigger math even when its curve numbers look standard
    sc = BoostScanner(old_levels(Config()).strategies.boost)
    coins = [coin("USDC") | {"quote_mint": USDC_MINT}, coin("ZERO") | {"quote_mint": "1" * 32},
             coin("WSOL") | {"quote_mint": SOL_MINT}, coin("NONE")]
    assert [t.mint for t in sc.scan(coins, NOW)] == ["ZERO", "WSOL", "NONE"]


COSTS = SideCosts(buy_pct=0.0, sell_amm_pct=0.0, sell_curve_pct=0.0, fixed_pct=0.0)


def old_levels(cfg: Config) -> Config:
    """The mechanics tests use coins at 60-80% of graduation, bought at the trigger (before Sept 28)."""
    cfg.strategies.boost.entry_frac, cfg.strategies.boost.max_frac = 0.60, 0.80
    cfg.strategies.boost.buy_frac = None
    return cfg


def old_exits(cfg: Config) -> Config:
    """The BOOST exits before Sept 28 (-30% stop, crash exit, sell 180 s after graduation), for the tests of
    exit mechanics that still exist under other settings."""
    cfg.exit_overrides.boost.update(stop_loss_pct=30.0, emergency_price_crash_pct=45.0, time_stop_minutes=30.0,
                                    boost_sell_after_s=180.0, exit_after_graduation_s=300.0)
    return cfg


def candles(prices, start=NOW):
    """1-minute candles starting the minute after `start`; each is (open, high, low, close)."""
    return [(start + 60 * (i + 1), *p) for i, p in enumerate(prices)]


def test_simulate_sells_into_boost_three_minutes_after_graduation():
    cs = candles([(1.0, 1.2, 0.9, 1.1), (1.1, 1.6, 1.0, 1.5), (1.5, 1.7, 1.4, 1.6), (1.6, 1.7, 1.5, 1.6),
                  (1.7, 1.8, 1.6, 1.7), (1.8, 1.9, 1.7, 1.8)])
    g = NOW + 120  # graduated during the second candle after entry
    t, ret, why = simulate(NOW, 1.0, cs, g, NOW + 3600, COSTS)
    assert why == "sold into BOOST" and t == NOW + 300 and ret == pytest.approx(70.0)


def test_simulate_stops_out_and_fills_gaps_at_the_open():
    cs = candles([(1.0, 1.0, 0.8, 0.8), (0.5, 0.6, 0.4, 0.45)])
    t, ret, why = simulate(NOW, 1.0, cs, None, NOW + 3600, COSTS)
    assert why == "stop" and ret == pytest.approx(-50.0)       # gapped from 0.8 to 0.5: filled at 0.5
    cs = candles([(1.0, 1.0, 0.65, 0.7)])
    # through the stop inside the minute: halfway from the stop (0.70) to the low (0.65)
    assert simulate(NOW, 1.0, cs, None, NOW + 3600, COSTS)[1] == pytest.approx(-32.5)
    assert simulate(NOW, 1.0, cs, None, NOW + 3600, COSTS, stop_fill=0.0)[1] == pytest.approx(-30.0)


def test_simulate_waits_while_the_trade_is_open_and_times_out_after_6_hours():
    cs = candles([(1.0, 1.1, 0.9, 1.0)] * 3)
    assert simulate(NOW, 1.0, cs, None, NOW + 300, COSTS) is None
    t, ret, why = simulate(NOW, 1.0, cs, None, NOW + 7 * 3600, COSTS)
    assert why == "6 h" and ret == pytest.approx(0.0)


def test_simulate_charges_both_sides_and_network_fees():
    costs = SideCosts.from_model(CostModel(ExecutionConfig(router="auto", priority_fee_sol=0.0005)), 0.07)
    assert costs.buy_pct > costs.sell_amm_pct > 2.5 and 1.0 < costs.fixed_pct < 2.0
    cs = candles([(1.0, 1.0, 1.0, 1.0)] * 5)
    _, ret, _ = simulate(NOW, 1.0, cs, NOW + 30, NOW + 3600, costs)
    assert -12 < ret < -6  # a flat price loses the round-trip cost


class FakeSwapApi:
    def __init__(self, grad=None, rows=None):
        self.grad, self.rows, self.calls = grad, rows or [], 0

    async def graduated_at(self, mint):
        return self.grad

    async def candles(self, mint, created_ms, before_s, currency="SOL", limit=1000):
        self.calls += 1
        return [r for r in self.rows if r[0] < before_s]


def trig(mint="M1", ts=NOW, frac=0.62):
    sc = BoostScanner(old_levels(Config()).strategies.boost)
    [t] = sc.scan([coin(mint, frac=frac, now=ts)], ts)
    return t


async def test_shadow_book_resolves_trades_and_persists_them():
    store = Store(":memory:")
    cfg = old_levels(Config()).strategies.boost
    t = trig()
    p0 = t.price_sol
    rows = [(NOW + 60 * i, p0 * (1 + 0.15 * i), p0 * 1.9, p0 * 0.95, p0 * 1.8) for i in range(1, 8)]
    api = FakeSwapApi(grad=NOW + 60, rows=rows)
    book = ShadowBook(cfg, store, api, CostModel(Config().execution))
    book.record(t, traded=False)
    assert await book.resolve_once(NOW + 30) == 0 and api.calls == 0   # too fresh to look up
    assert await book.resolve_once(NOW + 600) == 1
    [st] = book.trades
    assert st.reason == "sold into BOOST" and st.ret_pct > 0
    again = ShadowBook(cfg, store)
    assert again.trades[0].ret_pct == pytest.approx(st.ret_pct)


def closed_book(rets, now=NOW, mode="average", graduated=None):
    cfg = old_levels(Config()).strategies.boost
    cfg.shadow_gate_mode = mode
    book = ShadowBook(cfg)
    for i, r in enumerate(rets):
        st = book.record(trig(f"M{i}", ts=now - 3600), traded=False)
        st.exit_ts, st.ret_pct, st.reason = now - 60 + i * 0.01, r, "test"
        if graduated is not None and graduated[i]:
            st.graduated_at = st.exit_ts - 300
    return book


def healthy_book(now=NOW):
    """A shadow book whose switch is on under the default rule: 50 recent trades, all graduated."""
    return closed_book([10.0] * 50, now=now, mode="graduation", graduated=[True] * 50)


def test_the_switch_reads_the_graduation_share_and_ignores_cold_streaks_between_jackpots():
    # Ideas #222: 50 trades that all lost a little but 90% graduated (a cold streak): the old average-based
    # switch turns off, the graduation switch stays on
    rets, grads = [-8.0] * 50, [i % 10 != 0 for i in range(50)]
    assert closed_book(rets, mode="average").gate(NOW)[0] is False
    ok, why = closed_book(rets, mode="graduation", graduated=grads).gate(NOW)
    assert ok and "90% of the last 50 shadow trades graduated" in why
    # a broken BOOST: only half graduate
    ok, why = closed_book([5.0] * 50, mode="graduation", graduated=[i % 2 == 0 for i in range(50)]).gate(NOW)
    assert not ok and "only 50%" in why and "looks broken" in why
    from memebot.engine import _decision
    assert _decision(why) == "switch off"
    ok, why = closed_book([5.0] * 30, mode="graduation", graduated=[True] * 30).gate(NOW)
    assert not ok and "warming up: 30/50" in why
    # only the last 50 count: 40 old failures, then 50 healthy trades
    book = closed_book([-90.0] * 40 + [10.0] * 50, mode="graduation", graduated=[False] * 40 + [True] * 50)
    assert book.gate(NOW)[0] is True
    assert Config().strategies.boost.shadow_gate_mode == "graduation"


def test_gate_warms_up_then_follows_the_recent_shadow_average():
    ok, why = closed_book([10.0] * 5).gate(NOW)
    assert not ok and "warming up" in why
    assert closed_book([10.0] * 12 + [-20.0] * 8).gate(NOW)[0] is False   # (120 - 160) / 20 = -2%: off
    assert closed_book([30.0] * 10 + [-20.0] * 10).gate(NOW)[0] is False   # +5%: not above the +5% bar
    assert closed_book([40.0] * 10 + [-20.0] * 10).gate(NOW)[0] is True    # +10%: on
    book = closed_book([30.0] * 20)
    for st in book.trades:
        st.exit_ts = NOW - 25 * 3600                                       # all older than the 24 h window
    assert book.gate(NOW)[0] is False


def test_curve_account_decoding():
    v_sol, v_tok = 60.0, PUMP_CURVE_K / 60.0
    raw = bytes(8) + struct.pack("<5Q", int(v_tok * 1e6), int(v_sol * 1e9), 0, 0, 10**15) + bytes([1]) + bytes(32)
    cp = decode_curve(base64.b64encode(raw).decode())
    assert cp.complete and cp.v_sol == pytest.approx(60.0) and cp.price_sol == pytest.approx(v_sol / v_tok)
    odd = bytes(8) + struct.pack("<5Q", int(v_tok * 1e6), int(11.5e9), 0, 0, 10**15) + bytes([0]) + bytes(32)
    assert decode_curve(base64.b64encode(odd).decode()) is None           # not the standard curve
    assert decode_curve("!!") is None


def test_curve_accounts_quoted_in_another_asset_are_not_priced():
    from solders.pubkey import Pubkey

    def enc(b):
        return base64.b64encode(bytes(b)).decode()

    v_sol = 60.0
    raw = bytearray(151)
    struct.pack_into("<5Q", raw, 8, int(PUMP_CURVE_K / v_sol * 1e6), int(v_sol * 1e9), 0, 0, 0)
    struct.pack_into("<Q", raw, 115, 150)
    assert decode_curve(enc(raw)).creator_fee_bps == 150                 # quote mint (byte 83) zero: SOL
    raw[83:115] = bytes(Pubkey.from_string(SOL_MINT))
    assert decode_curve(enc(raw)).creator_fee_bps == 150                 # wrapped SOL
    raw[83:115] = bytes(Pubkey.from_string(USDC_MINT))
    assert decode_curve(enc(raw)) is None                                # the same reserves, in USDC
    raw[48] = 1
    assert decode_curve(enc(raw)).complete                               # a graduation still shows


def test_boost_exit_overrides_and_the_post_graduation_fallback():
    cfg = Config()
    ex = cfg.exits_for("boost")
    # Sept 28 rules: no stop (and no one-update crash exit), sell 300 s after graduation, fallback at 360 s
    assert ex.stop_loss_pct == 100 and ex.emergency_price_crash_pct > 1e6 and ex.take_profits == []
    assert ex.boost_sell_after_s == 300 and ex.exit_after_graduation_s == 360 and ex.time_stop_minutes == 120
    assert cfg.strategies.boost.buy_frac == 0.85 and cfg.strategies.boost.entry_frac == 0.60
    assert cfg.strategies.boost.sizing_stop_pct == 30
    curve = Position(mint="M", symbol="M", strategy="boost", stage=Stage.CURVE, opened_at=NOW, entry_price_usd=1.0,
                     entry_sol=0.07, tokens=100.0, remaining_tokens=100.0, high_price_usd=1.0)
    assert decide_exit(curve, 0.2, ex, NOW + 60, prev_price_usd=1.0) is None      # -80% in one update: held
    pos = Position(mint="M", symbol="M", strategy="boost", stage=Stage.MIGRATED, opened_at=NOW, entry_price_usd=1.0,
                   entry_sol=0.07, tokens=100.0, remaining_tokens=100.0, high_price_usd=1.0)
    pos.migrated_at = NOW
    assert decide_exit(pos, 1.5, ex, NOW + 200) is None
    d = decide_exit(pos, 1.5, ex, NOW + 310)                   # inside the window, which now runs past 270 s
    assert d.boost and d.sell_fraction == 1.0
    pos.boost_sold = True                                                   # the BOOST sell failed
    assert decide_exit(pos, 1.5, ex, NOW + 340) is None
    assert "graduated" in decide_exit(pos, 1.5, ex, NOW + 365).reason


class FakeScanApi:
    """pump.fun's list as the scanner reads it (scan_coins: the board, Oct 16)."""
    def __init__(self, coins):
        self.coins = coins

    async def recently_traded(self, limit=100):
        return self.coins

    async def scan_coins(self):
        return await self.recently_traded(), "list"


def boost_engine(gate_rets):
    cfg = old_levels(Config())
    cfg.strategies.migration.enabled = False
    cfg.paper.fail_rate = 0.0
    cfg.paper.extra_slippage_bps = 0
    clock = SimClock(start=NOW)
    eng = Engine(cfg, FakeMarket(clock), PaperExecutor(cfg.paper, cfg.execution, clock=clock, sleep_for_latency=False),
                 Store(":memory:"), clock=clock)
    eng.boost_scanner = BoostScanner(cfg.strategies.boost)
    eng.shadow = closed_book(gate_rets, now=NOW)
    eng.boost_api = FakeScanApi([coin("NEW", frac=0.61, now=NOW)])
    return eng


async def test_engine_buys_boost_triggers_only_while_the_gate_is_on():
    eng = boost_engine([10.0] * 20)
    assert await eng.boost_once() == 1
    [p] = eng.portfolio.open_positions()
    assert p.strategy == "boost" and p.stage == Stage.CURVE
    assert eng.shadow.trades[-1].mint == "NEW" and eng.shadow.trades[-1].traded

    eng = boost_engine([-5.0] * 20)
    eng.cfg.strategies.boost.paper_ignores_switch = False
    assert await eng.boost_once() == 0
    assert not eng.portfolio.open_positions()
    assert eng.shadow.trades[-1].mint == "NEW" and not eng.shadow.trades[-1].traded
    # by default a paper run measures the rule itself: it buys with the switch off (real money never does)
    eng = boost_engine([-5.0] * 20)
    assert await eng.boost_once() == 1
    assert eng._boost_can_buy(NOW)[1].startswith("switch off")


async def test_watch_mode_polls_slower_and_fills_and_sales_record_their_price_feed():
    from memebot.models import MarketSnapshot

    eng = boost_engine([10.0] * 20)
    assert eng._insider_poll_s() == 10.0                               # watch mode only records
    eng.cfg.strategies.boost.insider_alarm = True
    assert eng._insider_poll_s() == 2.0                                # the selling alarm stays fast
    assert await eng.boost_once() == 1
    st = eng.shadow.trades[-1]
    assert st.features["buy_price_src"] == "pumpfun"                   # no on-chain read: the list's price
    [p] = eng.portfolio.open_positions()
    snap = MarketSnapshot(mint=p.mint, ts=NOW, price_usd=p.entry_price_usd, sources=["dexscreener"])
    assert await eng._sell(p, 0.5, "test", False, NOW, p.entry_price_usd, snap)
    assert st.features["sale_price_src"] == "dexscreener"
    assert await eng._sell(p, 1.0, "test", False, NOW, p.entry_price_usd)
    assert st.features["sale_price_src"] == "last known price"


class FakeCurves:
    def __init__(self, complete):
        self.complete = complete

    async def curve_prices(self, mints):
        from memebot.data.pool_price import CurvePrice

        return {m: CurvePrice(0.6 * PUMP_GRADUATION_MCAP_SOL / 1e9, 80.0, self.complete) for m in mints}

    async def prices(self, items):
        return {}

    def forget(self, mint):
        pass


async def test_on_chain_curve_price_and_graduation_for_held_curve_positions():
    eng = boost_engine([10.0] * 20)
    await eng.boost_once()
    [p] = eng.portfolio.open_positions()
    eng.sol_price = 150.0
    eng.pool_prices = FakeCurves(complete=False)
    assert await eng.fast_exits_once() == 1 and p.last_price_usd == pytest.approx(0.6 * GRAD / 1e9 * 150)
    eng.pool_prices = FakeCurves(complete=True)
    await eng.fast_exits_once()
    assert p.stage == Stage.MIGRATED and p.migrated_at == eng.clock.now() and p.pair_address is None


@respx.mock
async def test_pumpswap_api_parses_pools_and_candles():
    from memebot.data.pumpfun import PumpFunApi, PumpSwapApi

    respx.get("https://swap-api.pump.fun/v1/pools/pump-pool").mock(side_effect=[
        httpx.Response(200, json={"address": "POOL", "timestamp": "2026-09-25T16:39:39.000Z"}),
        httpx.Response(404, json={"message": "No pump pool found"})])
    respx.get("https://swap-api.pump.fun/v2/coins/M/candles").mock(return_value=httpx.Response(200, json=[
        {"timestamp": 1790000060000, "open": "2", "high": "3", "low": "1", "close": "2.5", "volume": "9"},
        {"timestamp": 1790000000000, "open": "1", "high": "2", "low": "1", "close": "2", "volume": "9"}]))
    respx.get("https://frontend-api-v3.pump.fun/coins").mock(return_value=httpx.Response(200, json=[coin()]))
    api = PumpSwapApi(rate_per_s=100)
    assert await api.graduated_at("M") == pytest.approx(1790354379.0)
    assert await api.graduated_at("N") is None
    rows = await api.candles("M", 1789990000000, 1790001000)
    assert rows == [(1790000000.0, 1.0, 2.0, 1.0, 2.0), (1790000060.0, 2.0, 3.0, 1.0, 2.5)]
    pf = PumpFunApi(rate_per_s=100)
    assert (await pf.recently_traded())[0]["mint"] == "M1"
    await api.close()
    await pf.close()


def test_a_migrated_curve_account_reads_as_graduated():
    raw = bytes(8) + struct.pack("<5Q", 0, 0, 0, 0, 10**15) + bytes([1]) + bytes(32)   # reserves zeroed
    cp = decode_curve(base64.b64encode(raw).decode())
    assert cp is not None and cp.complete


def test_scanner_does_not_rejudge_coins_after_a_restart():
    book = closed_book([])
    book.record(trig("M1", ts=NOW - 600), traded=True)
    sc = BoostScanner(old_levels(Config()).strategies.boost, already_seen=book.seen())
    assert sc.scan([coin("M1", frac=0.7), coin("M2", frac=0.7)], NOW)[0].mint == "M2"


async def test_boost_buys_at_the_live_curve_price_and_skips_coins_that_already_graduated():
    eng = boost_engine([10.0] * 20)
    live = 0.66 * GRAD / 1e9

    class Curves(FakeCurves):
        async def curve_prices(self, mints):
            from memebot.data.pool_price import CurvePrice

            return {m: CurvePrice(live, 88.0, self.complete) for m in mints}

    eng.pool_prices = Curves(complete=True)
    assert await eng.boost_once() == 0 and not eng.portfolio.open_positions()
    eng = boost_engine([10.0] * 20)
    eng.pool_prices = Curves(complete=False)
    assert await eng.boost_once() == 1
    [p] = eng.portfolio.open_positions()
    assert p.entry_price_usd == pytest.approx(live * 117.0, rel=0.05)     # paper fill near the on-chain price


async def test_coins_with_a_high_creator_set_fee_are_skipped():
    import base64
    import struct

    from memebot.constants import PUMP_CURVE_K
    from memebot.data.pool_price import CurvePrice, decode_curve

    # a newer curve account (151 bytes) with a 3% creator fee at byte 115
    v_sol = 60.0
    raw = bytearray(151)
    struct.pack_into("<5Q", raw, 8, int(PUMP_CURVE_K / v_sol * 1e6), int(v_sol * 1e9), 0, 0, 0)
    struct.pack_into("<Q", raw, 115, 300)
    cp = decode_curve(base64.b64encode(bytes(raw)).decode())
    assert cp is not None and cp.creator_fee_bps == 300 and not cp.complete
    assert decode_curve(base64.b64encode(bytes(raw[:60])).decode()).creator_fee_bps == 0   # older, shorter curves
    eng = boost_engine([10.0] * 20)
    live = 0.66 * GRAD / 1e9

    class Curves(FakeCurves):
        async def curve_prices(self, mints):
            return {m: CurvePrice(live, 88.0, False, 300) for m in mints}

    eng.pool_prices = Curves(complete=False)
    assert await eng.boost_once() == 0 and not eng.portfolio.open_positions()
    assert eng.shadow.trades[-1].decision == "creator fee too high"
    assert eng.shadow.trades[-1].features["creator_fee_bps"] == 300


async def test_indexer_prices_dont_drive_fresh_curve_positions_or_fake_crashes():
    from memebot.models import MarketSnapshot

    eng = boost_engine([10.0] * 20)
    old_exits(eng.cfg)
    await eng.boost_once()
    [p] = eng.portfolio.open_positions()
    eng.pool_prices = FakeCurves(complete=False)
    seen = []

    async def snaps(mints, enrich=True):
        seen.extend(mints)
        return {}

    eng.market.snapshots = snaps
    await eng.manage_positions_once()
    assert seen == []                                  # opened seconds ago: the on-chain loop prices it
    # a lagging indexer quote 50% below the on-chain one is not a "crash in one update"
    eng._price_src[p.mint] = "onchain-curve"
    p.last_price_usd = p.entry_price_usd * 2                             # on-chain: up 100%
    lag = MarketSnapshot(mint=p.mint, ts=eng.clock.now(), price_usd=p.entry_price_usd, sources=["dexscreener"])
    await eng._manage_position(p, lag, eng.clock.now())
    assert p.is_open                                                     # -50% vs the other feed: ignored
    same = MarketSnapshot(mint=p.mint, ts=eng.clock.now(), price_usd=p.entry_price_usd * 0.52, sources=["dexscreener"])
    await eng._manage_position(p, same, eng.clock.now())
    assert not p.is_open and "crash" in p.exit_reason


async def test_scanner_backs_off_and_warns_when_pump_fun_refuses_it():
    eng = boost_engine([10.0] * 20)

    class Refusing:
        calls = 0

        async def scan_coins(self):
            Refusing.calls += 1
            raise RuntimeError("HTTP 429")

    eng.boost_api = Refusing()
    for _ in range(4):
        await eng.boost_once()
    assert Refusing.calls == 4
    await eng.boost_once()                                  # 5th failure: back off
    await eng.boost_once()
    assert Refusing.calls == 5
    for _ in range(30):
        eng.clock.advance(130)
        await eng.boost_once()
    assert any("rate-limited" in r["message"] for r in eng.store.query("SELECT message FROM events WHERE kind='error'"))


async def test_boost_buys_pay_the_lower_priority_fee():
    eng = boost_engine([10.0] * 20)
    await eng.boost_once()
    [row] = eng.store.query("SELECT fees_sol, sol_amount FROM trades WHERE side='buy'")
    cfg = Config()   # the defaults since Oct 5: fee-free route, 0.0001 SOL buys (#218)
    fee = cfg.strategies.boost.priority_fee_sol
    size = row["sol_amount"] - (0.000005 + fee) - CostModel(cfg.execution).account_cost_sol()
    venue = size * 1.25 / 100
    assert row["fees_sol"] == pytest.approx(venue + 0.000005 + fee + 0.00001, rel=1e-3)
    cm = CostModel(ExecutionConfig(router="auto", priority_fee_sol=0.0005))   # a buy fee under the sells' fee
    assert cm.fixed_cost_sol(Stage.CURVE, 0.0002) < cm.fixed_cost_sol(Stage.CURVE)
    lo = SideCosts.from_model(cm, 0.07, buy_priority_fee_sol=0.0002).fixed_pct
    hi = SideCosts.from_model(cm, 0.07).fixed_pct
    assert hi - lo == pytest.approx(0.0003 / 0.07 * 100)


def test_boost_time_stop_frees_the_slot_of_a_coin_stuck_on_the_curve():
    ex = Config().exits_for("boost")
    pos = Position(mint="M", symbol="M", strategy="boost", stage=Stage.CURVE, opened_at=NOW, entry_price_usd=1.0,
                   entry_sol=0.07, tokens=100.0, remaining_tokens=100.0, high_price_usd=1.0)
    assert decide_exit(pos, 1.1, ex, NOW + 119 * 60) is None
    assert "time stop" in decide_exit(pos, 1.1, ex, NOW + 121 * 60).reason
    pos.migrated_at = NOW + 120 * 60                      # graduated at minute 120: the BOOST exit decides
    assert decide_exit(pos, 1.1, ex, NOW + 121 * 60) is None
    cs = candles([(1.0, 1.1, 0.9, 1.0)] * 40)
    assert simulate(NOW, 1.0, cs[:19], None, NOW + 20 * 60, COSTS, curve_time_stop_s=1800) is None
    t, ret, why = simulate(NOW, 1.0, cs, None, NOW + 40 * 60, COSTS, curve_time_stop_s=1800)
    assert why == "time stop" and t == NOW + 1800 and ret == pytest.approx(0.0)


def test_shadow_trades_keep_trigger_features_and_export_to_csv(tmp_path):
    import csv

    c = coin("M1", frac=0.62)
    c.update(reply_count=7, is_currently_live=True, twitter="https://x.com/a", creator="CRE", is_holder_reward=True)
    [t] = BoostScanner(old_levels(Config()).strategies.boost).scan([c], NOW)
    assert t.features["replies"] == 7 and t.features["live"] and t.features["age_min"] == pytest.approx(20.0)
    assert t.features["holder_reward"] and not t.features["creator_named"]
    book = ShadowBook(old_levels(Config()).strategies.boost, Store(":memory:"))
    st = book.record(t, traded=False)
    st.exit_ts, st.ret_pct, st.reason, st.graduated_at = NOW + 300, 55.0, "sold into BOOST", NOW + 120
    out = tmp_path / "s.csv"
    assert book.export_csv(str(out)) == 1
    [row] = list(csv.DictReader(out.open()))
    assert row["replies"] == "7" and row["creator"] == "CRE" and row["graduated"] == "True"
    assert row["minutes_to_graduation"] == "2.0" and row["ret_pct"] == "55.0"


async def test_boost_losing_streaks_dont_pause_it_or_trigger_the_cooldown():
    eng = boost_engine([10.0] * 20)
    eng.cfg.risk.strategy_review_trades = 3
    for i in range(6):
        p = Position(mint=f"L{i}", symbol="L", strategy="boost", stage=Stage.CURVE, opened_at=NOW, entry_price_usd=1.0,
                     entry_sol=0.05, tokens=1.0, remaining_tokens=0.0, high_price_usd=1.0, realized_sol=0.03)
        await eng._on_closed(p, "stop", NOW, emergency=False)
    assert "boost" not in eng.paused_strategies
    assert eng.risk.state.consecutive_losses == 0 and not eng.risk.pause(NOW)
    for i in range(4):                                            # other strategies still count
        p = Position(mint=f"M{i}", symbol="M", strategy="migration", stage=Stage.MIGRATED, opened_at=NOW,
                     entry_price_usd=1.0, entry_sol=0.05, tokens=1.0, remaining_tokens=0.0, high_price_usd=1.0,
                     realized_sol=0.03)
        await eng._on_closed(p, "stop", NOW, emergency=False)
    assert "migration" in eng.paused_strategies and eng.risk.pause(NOW).startswith("loss-streak cooldown")


async def test_a_kill_switch_reset_reaches_a_running_bot():
    import time as _time

    eng = boost_engine([10.0] * 20)
    eng.restore_state()
    eng.risk.state.kill_switch, eng.risk.state.kill_reason = True, "drawdown 31% from peak"
    eng.risk.state.halted_until_day = "2099-01-01"
    eng.risk.state.day_start_equity = 20.0                             # today's loss would re-trip the limit
    await eng.record_equity_once()
    assert eng.risk.state.kill_switch                                  # nothing asked for a reset yet
    eng.store.kv_set("kill_switch_reset_at", _time.time())             # what `memebot reset-kill-switch` writes
    await eng.record_equity_once()
    assert not eng.risk.state.kill_switch and eng.risk.state.halted_until_day is None
    assert not eng.risk.pause(eng.clock.now())
    assert eng.store.kv_get("risk_state")["kill_switch"] is False      # and the bot saves the reset, not the old state


def test_reset_command_clears_the_daily_limit_and_says_what_it_cleared(tmp_path, capsys):
    import yaml

    from memebot.cli import main

    db = tmp_path / "j.db"
    cfg = tmp_path / "c.yaml"
    cfg.write_text(yaml.safe_dump({"storage": {"db_path": str(db)}}))
    Store(str(db)).kv_set("risk_state", {"kill_switch": False, "halted_until_day": "2099-01-01"})
    assert main(["--config", str(cfg), "reset-kill-switch"]) == 0
    assert "daily loss limit" in capsys.readouterr().out
    assert Store(str(db)).kv_get("risk_state")["halted_until_day"] is None
    assert main(["--config", str(cfg), "resume-trading"]) == 0
    assert "Nothing was paused" in capsys.readouterr().out


async def test_paper_sells_of_graduated_coins_pay_the_pumpswap_fee():
    from memebot.models import OrderRequest, Side
    from memebot.risk.costs import venue_fee_pct

    ex = PaperExecutor(Config().paper, ExecutionConfig(router="auto", priority_fee_sol=0.0005), sleep_for_latency=False)
    ex.rng.random = lambda: 0.99                                             # no simulated failure
    ex._slip_pct = lambda urgent: 0.0
    req = OrderRequest(mint="M", side=Side.SELL, stage=Stage.MIGRATED, token_amount=1e6, reference_price_usd=1e-5,
                       sol_price_usd=150.0, market_cap_usd=450 * 150.0, liquidity_usd=1e9, token_age_hours=0.1,
                       dex_id="pumpswap")
    fill = await ex.sell(req)
    gross = 1e6 * 1e-5 / 150.0
    assert fill.fees_sol >= gross * (1.20 + 0.5) / 100                       # PumpSwap tier + Jupiter, not 0.25%
    assert venue_fee_pct(Stage.MIGRATED, 400 * 150.0, "pumpswap", 150.0) == 1.25
    assert venue_fee_pct(Stage.MIGRATED, 1000 * 150.0, "pumpswap", 150.0) == 1.20
    assert venue_fee_pct(Stage.MIGRATED, 200_000 * 150.0, "pumpswap", 150.0) == 0.30


def test_shadow_trades_live_in_their_own_table_and_old_ones_move_there():
    import time

    store = Store(":memory:")
    # the book loads the last KEEP_S of real time: trades at the fixed NOW aged out of it on Oct 21
    old = closed_book([10.0], now=time.time())
    store.kv_set("boost_shadow", [asdict_(t) for t in old.trades])        # the old key-value format
    book = ShadowBook(old_levels(Config()).strategies.boost, store)
    assert len(book.trades) == 1 and store.kv_get("boost_shadow") is None
    assert len(store.shadow_load()) == 1


def asdict_(t):
    from dataclasses import asdict

    return asdict(t)


def test_live_readiness_needs_enough_shadow_trades_days_and_profit():
    cfg = old_levels(Config()).strategies.boost
    cfg.skip_hours_utc = []   # trades at every hour; the night skip (#285) has its own tests
    book = ShadowBook(cfg)
    ready, why = book.readiness(NOW)
    assert not ready and "no shadow trades" in why
    for i in range(250):
        st = book.record(trig(f"R{i}", ts=NOW - 15 * 86400 + i * 4000), traded=False)
        st.exit_ts, st.ret_pct, st.reason = st.ts + 300, 6.0 if i % 3 else -4.0, "test"
    ready, why = book.readiness(NOW)
    assert ready and "averaged" in why
    for st in book.trades:
        st.ret_pct = -1.0
    assert not book.readiness(NOW)[0]
    for i, st in enumerate(book.trades):   # +2.0% on average, all of it one +500% winner
        st.ret_pct = 500.0 if i == 249 else 0.0
    ready, why = book.readiness(NOW)
    assert not ready and "could be luck" in why
    for st in book.trades:                   # the candles say +6%, the second-by-second replay -3%
        st.ret_pct, st.tick_ret_pct = 6.0, -3.0
    assert not book.readiness(NOW)[0]
    young = ShadowBook(cfg)
    for i in range(250):
        st = young.record(trig(f"Y{i}", ts=NOW - 3 * 86400 + i * 600), traded=False)
        st.exit_ts, st.ret_pct = st.ts + 300, 10.0
    ready, why = young.readiness(NOW)
    assert not ready and "of 14 days" in why


async def test_live_mode_boost_waits_for_readiness_but_paper_does_not():
    eng = boost_engine([10.0] * 20)
    eng.executor.simulated = False                      # pretend live: the readiness gate applies
    assert await eng.boost_once() == 0
    assert "not ready for real money" in eng.store.query("SELECT message FROM events WHERE kind='boost_trigger'")[-1]["message"]
    eng = boost_engine([10.0] * 20)                      # paper: shadow switch only
    assert await eng.boost_once() == 1


def test_breakdown_and_paper_vs_shadow_explain_the_shadow_results():
    book = closed_book([])
    rows = [("sold into BOOST", 90.0, True, 2.0, 0.62), ("stop", -36.0, True, 20.0, 0.72),
            ("stop", -36.0, False, 3.0, 0.61), ("sold into BOOST", -10.0, True, 300.0, 0.66)]
    for i, (reason, ret, grad, age, frac) in enumerate(rows):
        st = book.record(trig(f"B{i}", ts=NOW - 3600), traded=True)
        st.exit_ts, st.ret_pct, st.reason, st.frac = NOW - 60, ret, reason, frac
        st.graduated_at = NOW - 3000 if grad else None
        st.features["age_min"] = age
    text = "\n".join(book.breakdown(NOW))
    assert "75% of the coins graduated" in text and "sold into BOOST 2 (50%) avg +40%" in text
    assert "stopped, then graduated anyway 1" in text and "1 of 2 in profit, the winners averaged +90%" in text
    assert "2 h+: -10% (1)" in text and "under 88%: +2% (4, 75% graduated)" in text
    assert "jackpots (3x or more): 0 of 4 (0.0 per 100); without them the rest averaged +2.0%" in text
    positions = [{"strategy": "boost", "mint": "B0", "entry_sol": 0.05, "pnl_sol": 0.04},
                 {"strategy": "migration", "mint": "B1", "entry_sol": 0.05, "pnl_sol": 0.0}]
    line = book.paper_vs_shadow(positions)
    assert "1 paper BOOST trades averaged +80.0%" in line and "gap -10.0 points" in line


def test_stale_settings_are_flagged_with_the_reason():
    from memebot.config import stale_settings

    raw = {"strategies": {"migration": {"enabled": True}, "boost": {"shadow_min_avg_pct": 0}}}
    msgs = stale_settings(raw)
    assert len(msgs) == 2 and "loses ~7% a trade" in msgs[0] and "78% to 50%" in msgs[1]
    assert stale_settings({"strategies": {"migration": {"enabled": False}, "boost": {"shadow_min_avg_pct": 5}}}) == []
    assert stale_settings({}) == []


async def test_boost_health_alerts_switch_flips_quiet_scanner_and_stuck_resolver():
    eng = boost_engine([10.0] * 20)
    now = eng.clock.now()
    await eng._boost_health(now)                                     # first look: switch ON, no alert yet
    for st in eng.shadow.trades:
        st.ret_pct = -20.0
    await eng._boost_health(now + 60)
    kinds = [(r["kind"], r["message"]) for r in eng.store.query("SELECT kind, message FROM events")]
    assert any(k == "boost_switch" and "switched OFF" in m for k, m in kinds)
    eng._last_trigger_at = now - 3 * 3600                            # nothing found for 3 hours
    await eng._boost_health(now + 120)
    assert any("No BOOST triggers for" in r["message"] for r in eng.store.query("SELECT message FROM events"))
    never = eng.shadow.record(trig("NEVER", ts=now - 2 * 3600), traded=False)
    never.no_entry = True                                            # the rule never bought it: done, not overdue
    eng._health_started = now - 2 * 3600
    await eng._boost_health(now + 150)
    assert not any("unresolved" in r["message"] for r in eng.store.query("SELECT message FROM events"))
    st = eng.shadow.record(trig("OLD", ts=now - 2 * 3600), traded=False)   # overdue and never resolved
    await eng._boost_health(now + 180)
    assert any("unresolved" in r["message"] for r in eng.store.query("SELECT message FROM events"))
    n = len(eng.store.query("SELECT 1 FROM events WHERE kind='error'"))
    await eng._boost_health(now + 240)                               # no repeat within the hour
    assert len(eng.store.query("SELECT 1 FROM events WHERE kind='error'")) == n


async def test_a_failed_boost_sell_is_retried_every_10_seconds():
    from memebot.models import Fill, Side

    eng = boost_engine([10.0] * 20)
    old_exits(eng.cfg)
    await eng.boost_once()
    [p] = eng.portfolio.open_positions()
    p.stage, p.migrated_at = Stage.MIGRATED, eng.clock.now()
    real_sell, calls = eng.executor.sell, []

    async def flaky(req):
        calls.append(eng.clock.now())
        if len(calls) == 1:
            return Fill(False, Side.SELL, req.mint, error="dropped")
        return await real_sell(req)

    eng.executor.sell = flaky
    from memebot.models import MarketSnapshot

    def snap():
        return MarketSnapshot(mint=p.mint, ts=eng.clock.now(), price_usd=p.entry_price_usd * 1.5,
                              sol_price_usd=117.0, sources=["dexscreener"])

    eng.clock.advance(185)
    await eng._manage_position(p, snap(), eng.clock.now())
    assert p.is_open and not p.boost_sold and len(calls) == 1
    eng.clock.advance(5)
    await eng._manage_position(p, snap(), eng.clock.now())
    assert len(calls) == 1                                           # too soon to retry
    eng.clock.advance(6)
    await eng._manage_position(p, snap(), eng.clock.now())
    assert len(calls) == 2 and not p.is_open and "BOOST" in p.exit_reason


def test_simulate_can_take_a_big_pop_before_the_boost_exit():
    cs = candles([(1.0, 1.1, 0.9, 1.0), (1.0, 1.5, 1.0, 1.4), (1.4, 2.4, 1.4, 2.2), (2.2, 2.3, 1.6, 1.7),
                  (1.7, 1.8, 1.6, 1.7)])
    g = NOW + 60
    assert simulate(NOW, 1.0, cs, g, NOW + 3600, COSTS)[2] == "sold into BOOST"
    t, ret, why = simulate(NOW, 1.0, cs, g, NOW + 3600, COSTS, take_pct=100)
    assert why == "took the pop" and t == NOW + 180 and ret == pytest.approx(100.0)
    # before take_after_s the target doesn't count
    assert simulate(NOW, 1.0, cs, g, NOW + 3600, COSTS, take_pct=100, take_after_s=150)[2] == "sold into BOOST"


def replay(v, cs, g=None, features=None, frac=0.62, costs=COSTS):
    """The variant's result without its graduated-while-held flag (tests/test_prereg_review_oct16.py checks it)."""
    r = replay_variant(NOW, 1.0, frac, features or {}, v, cs, g, NOW + 7 * 3600, costs, 30.0, 180.0, 1800.0)
    if r is not None:
        r.pop("grad", None)
    return r


def test_rule_variants_replay_stops_splits_confirmation_and_filters():
    dip = candles([(1.0, 1.0, 0.78, 0.8), (0.8, 0.9, 0.66, 0.7), (0.7, 1.6, 0.7, 1.5), (1.5, 1.6, 1.4, 1.5),
                   (1.5, 1.6, 1.4, 1.5), (1.5, 1.6, 1.4, 1.5), (1.5, 1.6, 1.4, 1.5)])
    g = NOW + 150
    assert replay(ShadowVariant(), dip, g) == {"ret": pytest.approx(-32.0), "reason": "stop"}
    assert replay(ShadowVariant(stop_pct=40), dip, g) == {"ret": pytest.approx(50.0), "reason": "sold into BOOST"}
    # half stopped at -20%, half rode the dip into the BOOST sale; the extra sell's fee is charged
    costs = SideCosts(0.0, 0.0, 0.0, 0.0, extra_sell_pct=0.5)
    split = replay(ShadowVariant(split_stop=(20, 35)), dip, g, costs=costs)
    assert split["ret"] == pytest.approx((-21 + 50) / 2 - 0.5) and split["reason"] == "stop / sold into BOOST"
    # confirmation: enter at the close of the first minute if it held 97% of the trigger price
    held = candles([(1.0, 1.1, 0.95, 1.05), (1.05, 1.1, 1.0, 1.1), (1.1, 1.3, 1.1, 1.2), (1.2, 1.3, 1.1, 1.2),
                    (1.2, 1.3, 1.1, 1.2), (1.2, 1.3, 1.1, 1.26)])
    r = replay(ShadowVariant(confirm_pct=97), held, NOW + 150)
    assert r["reason"] == "sold into BOOST" and r["ret"] == pytest.approx((1.2 / 1.05 - 1) * 100, abs=1e-3)
    assert replay(ShadowVariant(confirm_pct=97), dip, g) == {"ret": None, "reason": "not confirmed"}
    assert replay(ShadowVariant(confirm_pct=97), held, NOW + 70)["reason"] == "graduated before the confirmation"
    # filters skip the trade (ret None), they don't lose on it
    assert replay(ShadowVariant(max_below_peak_pct=5), dip, g, {"below_peak_pct": 8.0})["ret"] is None
    assert replay(ShadowVariant(max_below_peak_pct=5), dip, g, {"below_peak_pct": 2.0})["ret"] == pytest.approx(-32)
    assert replay(ShadowVariant(min_frac=0.65), dip, g)["ret"] is None
    hour = __import__("datetime").datetime.fromtimestamp(NOW, tz=__import__("datetime").timezone.utc).hour
    assert replay(ShadowVariant(skip_hours_utc=[hour]), dip, g)["ret"] is None
    # the exit time and the curve time stop
    assert replay(ShadowVariant(exit_after_s=240), held, NOW + 90)["ret"] == pytest.approx(20.0)
    flat = candles([(1.0, 1.05, 0.9, 1.0)] * 40)
    assert replay(ShadowVariant(curve_time_stop_min=15), flat)["reason"] == "time stop"
    assert replay(ShadowVariant(), flat[:10]) is not None  # 7 h later: the 30-min stop resolved long ago


async def test_shadow_book_settles_variants_after_the_trade_closes_and_backfills_old_trades():
    store = Store(":memory:")
    cfg = old_levels(Config()).strategies.boost
    cfg.shadow_variants = {"stop -40%": ShadowVariant(stop_pct=40), "within 5%": ShadowVariant(max_below_peak_pct=5)}
    t = trig()
    p0 = t.price_sol
    # dips 35% (stops the current rules), then recovers; graduation comes later
    rows = [(NOW + 60, p0, p0, p0 * 0.65, p0 * 0.7), (NOW + 120, p0 * 0.7, p0, p0 * 0.7, p0)]
    api = FakeSwapApi(grad=None, rows=rows)
    book = ShadowBook(cfg, store, api, CostModel(Config().execution))
    book.record(t, traded=False)
    assert await book.resolve_once(NOW + 300) == 1
    [st] = book.trades
    assert st.reason == "stop" and st.variants == {"within 5%": {"ret": pytest.approx(st.ret_pct, abs=1e-3), "reason": "stop",
                                                                 "grad": False}}
    api.grad = NOW + 200
    api.rows += [(NOW + 60 * i, p0 * 1.5, p0 * 1.6, p0 * 1.4, p0 * 1.5) for i in range(3, 10)]
    assert await book.resolve_once(NOW + 900) == 0   # the current rules already closed
    assert st.variants["stop -40%"]["reason"] == "sold into BOOST" and st.variants["stop -40%"]["ret"] > 30
    assert st.variants["stop -40%"]["grad"] and not st.variants["within 5%"]["grad"]   # held through it, or not (Oct 16)
    calls = api.calls
    await book.resolve_once(NOW + 1000)
    assert api.calls == calls                         # everything settled: no more lookups
    # a variant added later is replayed on the recorded history, once
    cfg.shadow_variants["stop -25%"] = ShadowVariant(stop_pct=25)
    await book.resolve_once(NOW + 1100)
    assert "stop -25%" in st.variants and api.calls == calls + 1
    assert set(ShadowBook(cfg, store).trades[0].variants) == {"stop -40%", "within 5%", "stop -25%"}


def test_variant_report_compares_on_the_same_triggers_and_calls_a_leader_only_outside_the_noise(tmp_path):
    cfg = old_levels(Config()).strategies.boost
    cfg.shadow_variants = {"better": ShadowVariant(stop_pct=40), "same": ShadowVariant(stop_pct=25),
                           "picky": ShadowVariant(max_below_peak_pct=5)}
    book = ShadowBook(cfg)
    for i in range(60):
        st = book.record(trig(f"V{i}", ts=NOW - 3600), traded=False)
        base = 20.0 if i % 2 else -30.0
        st.exit_ts, st.ret_pct, st.reason = NOW - 60, base, "test"
        st.variants = {"better": {"ret": base + 5 + (i % 3), "reason": "x"},
                       "same": {"ret": base + (1 if i % 4 else -3), "reason": "x"},
                       "picky": {"ret": base if i % 2 else None, "reason": "x"}}
    book.record(trig("PENDING", ts=NOW - 3600), traded=False).ret_pct = 5.0   # variants not settled: left out
    text = "\n".join(book.variant_lines(NOW))
    assert "same 60 shadow triggers" in text and "the current rules bought 60 and averaged -5.0% a trade" in text
    better = next(x for x in text.splitlines() if "better" in x)
    same = next(x for x in text.splitlines() if " same " in x)
    picky = next(x for x in text.splitlines() if "picky" in x)
    assert "60 trades" in better and "+6.0 points a trigger" in better and better.endswith("LEADS")
    assert "LEADS" not in same and "TRAILS" not in same
    # skipping the losers: 30 trades, all winners, +15 points a trigger over the current rules
    assert "30 trades, avg  +20.0%, win 100%" in picky and "+15.0 points" in picky and picky.endswith("LEADS")
    few = ShadowBook(cfg)
    few.trades = book.trades[:10]
    assert "too few triggers" in few.variant_lines(NOW)[-1] and "LEADS" not in "".join(few.variant_lines(NOW))
    assert book.export_csv(str(tmp_path / "s.csv")) == 61
    header = (tmp_path / "s.csv").read_text().splitlines()[0]
    assert "variant: better" in header and "no trade" in (tmp_path / "s.csv").read_text()


def test_curve_tape_features_describe_the_curve_before_the_trigger():
    from memebot.analysis.tape import curve_tape_features

    T0 = NOW - 600
    trades = [[T0, "DEV", True, 1.0, 100.0, 1e-8], [T0 + 2, "SNIPE", True, 3.0, 250.0, 1e-8],
              [T0 + 100, "SNIPE", False, 2.0, 200.0, 1e-8], [NOW - 200, "A", True, 0.5, 40.0, 1e-8],
              [NOW - 30, "B", True, 2.0, 100.0, 1e-8], [NOW - 10, "DEV", False, 0.3, 50.0, 1e-8],
              [NOW + 5, "LATE", True, 9.0, 999.0, 1e-8]]            # after the trigger: ignored
    f = curve_tape_features(trades, NOW, complete=True)
    assert f["n_trades"] == 6 and f["buyers"] == 4
    # still held: DEV 50, SNIPE 50, A 40, B 100 -> top wallet B holds 100 of 240
    assert f["top1_share"] == pytest.approx(100 / 240) and f["top10_share"] == pytest.approx(1.0)
    assert f["flipper_share"] == pytest.approx(4.0 / 6.5)   # SNIPE sold 80% of its buy, DEV half
    assert f["vol_1m_sol"] == pytest.approx(2.3) and f["net_5m_sol"] == pytest.approx(2.2)
    assert f["age_min"] == pytest.approx(10.0) and f["launch_5s_share"] == pytest.approx(4.0 / 6.5)
    assert f["creator_sold"] == pytest.approx(0.5) and f["creator_holds"] == pytest.approx(50 / 240)
    assert "age_min" not in curve_tape_features(trades, NOW, complete=False)


class FakeTapeApi(FakeSwapApi):
    def __init__(self, trades, fail=False):
        super().__init__()
        self.tape, self.fail, self.tape_calls = trades, fail, []

    async def trades_before(self, mint, before_s, pages=3):
        self.tape_calls.append((mint, before_s, pages))
        if self.fail:
            raise httpx.ConnectError("blocked")
        return [t for t in self.tape if t[0] < before_s], True


async def test_curve_trades_before_each_trigger_are_saved_with_their_features():
    store = Store(":memory:")
    tape = [[NOW - 300, "DEV", True, 1.0, 100.0, 1e-8], [NOW - 20, "A", True, 2.0, 50.0, 1e-8]]
    api = FakeTapeApi(tape)
    book = ShadowBook(old_levels(Config()).strategies.boost, store, api, CostModel(Config().execution))
    st = book.record(trig(), traded=False)
    assert await book.tapes_once(NOW + 5) == 0 and not api.tape_calls      # too fresh: the index lags
    assert await book.tapes_once(NOW + 30) == 1
    assert api.tape_calls == [("M1", NOW, 3)]
    assert st.features["tape_n_trades"] == 2 and st.features["tape_complete"] is True
    assert st.features["tape_top1_share"] == pytest.approx(100 / 150, abs=1e-4) and st.features["tape_age_min"] == 5.0
    assert store.tape_get("M1")["trades"] == tape
    assert await book.tapes_once(NOW + 90) == 0                               # done once
    assert ShadowBook(old_levels(Config()).strategies.boost, store).trades[0].features["tape_n_trades"] == 2
    # a failing lookup is retried a few times, then given up
    bad = FakeTapeApi([], fail=True)
    book = ShadowBook(old_levels(Config()).strategies.boost, None, bad, CostModel(Config().execution))
    book.record(trig("M2"), traded=False)
    for k in range(5):
        await book.tapes_once(NOW + 30 + 60 * k)
    assert len(bad.tape_calls) == 1                  # a failure waits 5 minutes before the next try
    for k in range(5):
        await book.tapes_once(NOW + 400 + 400 * k)
    assert len(bad.tape_calls) == 3                  # then gives up after three
    cfg = old_levels(Config()).strategies.boost
    cfg.record_trigger_context = False
    off = ShadowBook(cfg, None, api, CostModel(Config().execution))
    off.record(trig("M3"), traded=False)
    assert await off.tapes_once(NOW + 30) == 0


class FakeHolderRpc:
    def __init__(self, largest, owners):
        self.largest, self.owners = largest, owners

    async def get_largest_accounts(self, mint):
        return self.largest

    async def get_multiple_accounts_parsed(self, addrs):
        return [{"data": {"parsed": {"info": {"owner": self.owners[a]}}}} for a in addrs]


async def test_holders_are_read_at_the_trigger_leaving_out_the_bonding_curve():
    from solders.keypair import Keypair

    from memebot.data.solana_rpc import pump_bonding_curve

    mint = "So11111111111111111111111111111111111111112"
    dev, whale, small = (str(Keypair().pubkey()) for _ in range(3))
    largest = [{"address": "ACC_CURVE", "uiAmount": 4.0e8}, {"address": "ACC_W", "uiAmount": 6.0e7},
               {"address": "ACC_DEV", "uiAmount": 3.0e7}, {"address": "ACC_S", "uiAmount": 1.0e7}]
    owners = {"ACC_CURVE": pump_bonding_curve(mint), "ACC_W": whale, "ACC_DEV": dev, "ACC_S": small}
    book = ShadowBook(old_levels(Config()).strategies.boost, Store(":memory:"), rpc=FakeHolderRpc(largest, owners))
    t = trig()
    t.mint, t.features["creator"] = mint, dev
    st = book.record(t, traded=False)
    assert await book.holders_at_trigger(st)
    f = st.features
    assert f["holders_top1_pct"] == pytest.approx(6.0) and f["holders_top10_pct"] == pytest.approx(10.0)
    assert f["holders_creator_pct"] == pytest.approx(3.0) and f["holders_program_pct"] == pytest.approx(40.0)
    assert not await ShadowBook(old_levels(Config()).strategies.boost).holders_at_trigger(st)   # no RPC: nothing


async def test_holders_use_the_real_supply_when_a_coin_minted_more():
    from types import SimpleNamespace

    from solders.keypair import Keypair

    from memebot.data.solana_rpc import pump_bonding_curve

    mint = "So11111111111111111111111111111111111111112"
    whale = str(Keypair().pubkey())
    largest = [{"address": "ACC_CURVE", "uiAmount": 1.4e9}, {"address": "ACC_W", "uiAmount": 2.0e8}]
    owners = {"ACC_CURVE": pump_bonding_curve(mint), "ACC_W": whale}

    class Rpc(FakeHolderRpc):
        supply = 2_000_000_000 * 10 ** 6

        async def get_mint_info(self, mint):
            return SimpleNamespace(supply=self.supply, decimals=6)

    rpc = Rpc(largest, owners)
    book = ShadowBook(old_levels(Config()).strategies.boost, Store(":memory:"), rpc=rpc)
    t = trig()
    t.mint = mint
    st = book.record(t, traded=False)
    assert await book.holders_at_trigger(st)   # 2 billion minted: 70% on the curve, 10% in the top wallet
    assert st.features["holders_program_pct"] == pytest.approx(70.0) and st.features["holders_top1_pct"] == pytest.approx(10.0)
    rpc.supply = 0   # supply unknown: the 1 billion default gives 160%, which is not recorded
    st2 = book.record(trig("M2"), traded=False)
    assert not await book.holders_at_trigger(st2) and "holders_top10_pct" not in st2.features


async def test_engine_reads_holders_for_every_trigger_in_the_background():
    eng = boost_engine([-5.0] * 20)
    calls = []

    class Rpc(FakeHolderRpc):
        async def get_largest_accounts(self, mint):
            calls.append(mint)
            return []

    eng.shadow.rpc = Rpc([], {})
    await eng.boost_once()
    while eng._bg_tasks:
        await __import__("asyncio").gather(*list(eng._bg_tasks))
    assert calls == ["NEW"] and eng.shadow.trades[-1].features["holders_top10_pct"] == 0.0


@respx.mock
async def test_pumpswap_trades_before_says_whether_it_reached_the_first_trade():
    from memebot.data.pumpfun import PumpSwapApi

    row = {"timestamp": "2026-09-25T10:00:01.000Z", "userAddress": "A", "type": "buy", "amountSol": "1",
           "baseAmount": "10", "priceSol": "0.1"}
    route = respx.get("https://swap-api.pump.fun/v2/coins/M/trades")
    route.mock(return_value=httpx.Response(200, json={"trades": [row], "pagination": {"hasMore": False}}))
    api = PumpSwapApi(rate_per_s=100)
    rows, complete = await api.trades_before("M", NOW)
    assert len(rows) == 1 and complete
    route.mock(return_value=httpx.Response(200, json={"trades": [row], "pagination": {"hasMore": True,
                                                                                       "nextCursor": "c"}}))
    rows, complete = await api.trades_before("M", NOW, pages=2)
    assert len(rows) == 2 and not complete
    await api.close()


def test_tick_replay_fills_orders_at_the_price_after_our_reaction_time():
    from memebot.strategy.boost import simulate_ticks

    g = NOW + 100
    ticks = [(NOW - 5, 1.0), (NOW + 2, 1.02), (NOW + 50, 1.3), (NOW + 281, 1.9), (NOW + 290, 1.7)]
    # buy 2 s after the trigger (1.02), sell 2 s after graduation + 180 s (1.9)
    t, ret, why = simulate_ticks(NOW, ticks, g, NOW + 400, COSTS)
    assert why == "sold into BOOST" and t == NOW + 282 and ret == pytest.approx((1.9 / 1.02 - 1) * 100)
    # a crash inside one minute: candles fill the stop halfway to the low (-45%), the ticks say -60%
    crash = [(NOW - 5, 1.0), (NOW + 30, 0.95), (NOW + 31, 0.5), (NOW + 32, 0.4), (NOW + 34, 0.4), (NOW + 40, 0.45)]
    t, ret, why = simulate_ticks(NOW, crash, None, NOW + 400, COSTS)
    assert why == "stop" and t == NOW + 34 and ret == pytest.approx(-60.0)
    assert simulate(NOW, 1.0, candles([(1.0, 1.0, 0.4, 0.45)]), None, NOW + 3600, COSTS)[1] == pytest.approx(-45.0)
    # one wick through the stop, bought straight back: no stop
    wick = [(NOW - 5, 1.0), (NOW + 30, 1.0), (NOW + 30.2, 0.6), (NOW + 30.4, 1.0), (NOW + 60, 1.2)]
    assert simulate_ticks(NOW, wick, g, NOW + 400, COSTS)[2] == "sold into BOOST"
    # several trades in the same second: the fill is their median, not whichever came last
    busy = [(NOW - 5, 1.0), (NOW + 2, 1.0), (NOW + 2, 0.7), (NOW + 2, 1.02), (NOW + 60, 1.2)]
    assert simulate_ticks(NOW, busy, g, NOW + 400, COSTS)[1] == pytest.approx(20.0)
    # quiet coin: the BOOST sale happens at the deadline even without a trade after it, if the window covers it
    quiet = [(NOW - 5, 1.0), (NOW + 60, 1.4)]
    assert simulate_ticks(NOW, quiet, g, NOW + 400, COSTS)[1:] == (pytest.approx(40.0), "sold into BOOST")
    assert simulate_ticks(NOW, quiet, g, NOW + 200, COSTS) is None          # the window ends before the sale
    # still on the curve after the curve time stop
    assert simulate_ticks(NOW, quiet, None, NOW + 2000, COSTS, curve_time_stop_s=1800)[2] == "time stop"
    assert simulate_ticks(NOW, [(NOW + 10, 1.0)], g, NOW + 400, COSTS) is None  # no price at the entry


class FakePathApi(FakeSwapApi):
    def __init__(self, rows, covered=True):
        super().__init__()
        self.path_rows, self.covered, self.path_calls = rows, covered, []

    async def trades_between(self, mint, since_s, before_s, pages=10):
        self.path_calls.append((mint, since_s, before_s))
        return [r for r in self.path_rows if r[0] < before_s], self.covered


async def test_closed_shadow_trades_get_a_second_level_replay_and_a_stored_path():
    store = Store(":memory:")
    cfg = old_levels(Config()).strategies.boost
    t = trig()
    p0 = t.price_sol
    rows = [[NOW - 10, "A", True, 1.0, 1.0, p0], [NOW + 40, "B", False, 1.0, 1.0, p0 * 0.9],
            [NOW + 40.5, "C", False, 1.0, 1.0, p0 * 0.5], [NOW + 60, "D", True, 1.0, 1.0, p0 * 0.55]]
    api = FakePathApi(rows)
    book = ShadowBook(cfg, store, api, CostModel(Config().execution), curve_time_stop_s=1800.0)
    st = book.record(t, traded=False)
    assert await book.paths_once(NOW + 600) == 0 and not api.path_calls        # not closed yet
    st.exit_ts, st.ret_pct, st.reason = NOW + 60, -33.0, "stop"
    assert await book.paths_once(NOW + 120) == 0                                # the exit is too recent
    assert await book.paths_once(NOW + 600) == 1
    assert api.path_calls == [("M1", NOW - 180, NOW + 180)]
    assert st.tick_reason == "stop" and st.tick_ret_pct < st.ret_pct - 10       # the crash filled near -50%
    path = store.path_get("M1")
    assert path["t0"] == NOW and [s for s, _ in path["path"]] == [-10, 40, 60]  # one price a second
    assert await book.paths_once(NOW + 700) == 0                                # done once
    line = book.ticks_vs_candles(NOW + 700)
    assert "1 shadow trades" in line and "vs -33.0% on 1-minute candles" in line and "stops filled at" in line
    # a coin too busy to page through is given up at once
    busy = FakePathApi(rows, covered=False)
    book = ShadowBook(cfg, None, busy, CostModel(Config().execution))
    st = book.record(trig("M2"), traded=False)
    st.exit_ts, st.ret_pct, st.reason = NOW + 60, -30.0, "stop"
    await book.paths_once(NOW + 600)
    await book.paths_once(NOW + 700)
    assert len(busy.path_calls) == 1 and st.tick_reason == "too many trades to replay" and st.tick_ret_pct is None


@respx.mock
async def test_pumpswap_trades_between_stops_paging_once_it_reaches_the_start_time():
    from memebot.data.pumpfun import PumpSwapApi

    def row(sec):
        return {"timestamp": f"2026-09-25T10:00:{sec:02d}.000Z", "userAddress": "A", "type": "buy",
                "amountSol": "1", "baseAmount": "10", "priceSol": "0.1"}

    pages = [httpx.Response(200, json={"trades": [row(50), row(40)], "pagination": {"hasMore": True, "nextCursor": "c1"}}),
             httpx.Response(200, json={"trades": [row(30), row(20)], "pagination": {"hasMore": True, "nextCursor": "c2"}}),
             httpx.Response(200, json={"trades": [row(10)], "pagination": {"hasMore": False}})]
    route = respx.get("https://swap-api.pump.fun/v2/coins/M/trades").mock(side_effect=pages)
    api = PumpSwapApi(rate_per_s=100)
    from datetime import datetime, timezone
    t0 = datetime(2026, 9, 25, 10, 0, 0, tzinfo=timezone.utc).timestamp()
    rows, covered = await api.trades_between("M", t0 + 35, t0 + 60)
    assert covered and route.call_count == 2 and [r[0] - t0 for r in rows] == [20, 30, 40, 50]
    await api.close()


async def test_engine_records_tapes_and_paths_in_its_own_loop():
    eng = boost_engine([-5.0] * 20)
    rows = [[NOW - 10, "A", True, 1.0, 1.0, 1e-7], [NOW + 30, "B", True, 1.0, 1.0, 1.1e-7]]

    class Api(FakePathApi):
        async def trades_before(self, mint, before_s, pages=3):
            return [r for r in rows if r[0] < before_s], True

    api = Api(rows)
    eng.shadow.api, eng.shadow.costs = api, COSTS
    st = eng.shadow.trades[0]
    st.ts, st.exit_ts, st.graduated_at = NOW - 3600, NOW - 3000, None
    rows[:] = [[st.ts - 10, "A", True, 1.0, 1.0, 1e-7], [st.ts + 30, "B", True, 1.0, 1.0, 0.5e-7],
               [st.ts + 31, "C", True, 1.0, 1.0, 0.5e-7], [st.ts + 32, "C", True, 1.0, 1.0, 0.5e-7]]
    assert await eng.boost_record_once() >= 2
    assert "tape_n_trades" in st.features and st.tick_reason == "stop"
    eng.shadow.cfg.record_trigger_context = False   # the bot passes cfg.strategies.boost itself
    assert await eng.boost_record_once() == 0


def test_switch_simulation_only_looks_at_trades_closed_before_each_trigger():
    from memebot.strategy.boost import switch_on

    rows = [(0.0, 10.0, 20.0), (5.0, 50.0, 20.0), (20.0, 30.0, -50.0), (40.0, 45.0, 10.0), (60.0, 70.0, 5.0)]
    # at 5 nothing had closed; at 20 only the first (+20) -> on; at 40 +20 and -50 -> off; at 60 four
    # closed and average exactly 0 -> off (the bar is "above")
    assert switch_on(rows, 1000.0, 1, 5.0) == [False, False, True, False, False]
    assert switch_on(rows, 25.0, 1, 5.0)[4] is True           # a short window forgets the -50 at 30
    assert switch_on(rows, 1000.0, 3, 5.0)[:4] == [False] * 4  # not enough closed trades yet


async def test_settled_trades_keep_their_candles_and_backtest_boost_compares_rules(tmp_path, capsys):
    from memebot.cli import main
    from memebot.strategy.boost import backtest_lines

    db = tmp_path / "j.db"
    store = Store(str(db))
    cfg = old_levels(Config()).strategies.boost
    cfg.shadow_variants = {}
    book = ShadowBook(cfg, store, None, CostModel(Config().execution))
    for i in range(30):
        t = trig(f"T{i}", ts=NOW + i * 3600)
        p0 = t.price_sol
        if i % 3:   # graduates 2 minutes after the trigger: sold into BOOST at +50%
            cs = candles([(p0, p0 * 1.1, p0 * 0.95, p0)] * 2 + [(p0 * 1.5, p0 * 1.6, p0 * 1.4, p0 * 1.5)] * 5, t.ts)
            g = t.ts + 120
        else:       # dips 35%, then dies
            cs = candles([(p0, p0, p0 * 0.65, p0 * 0.7)] + [(p0 * 0.5, p0 * 0.5, p0 * 0.3, p0 * 0.3)] * 40, t.ts)
            g = None
        book.api = FakeSwapApi(grad=g, rows=cs)
        book.record(t, traded=False)
        await book.resolve_once(t.ts + 3 * 3600)
    saved = store.candles_all()
    assert len(saved) == 30 and saved["T1"]["g"] == NOW + 3600 + 120
    text = "\n".join(backtest_lines(book.trades, saved, ShadowVariant(stop_pct=40), "stop -40%", book.costs,
                                    30.0, 180.0, 1800.0, window_h=24, min_trades=5, bar_pct=5.0))
    assert "30 triggers" in text and "current rules" in text and "stop -40%" in text
    assert "worse, beyond the noise" in text       # -40% lets the dips fall to the curve time stop at -70%
    # a rule without its own entry level buys where the current rules do (85%), not at the trigger
    same = backtest_lines(book.trades, saved, ShadowVariant(stop_pct=40), "stop -40%", book.costs, 30.0, 180.0,
                          1800.0, base_entry_frac=0.85)
    counts = [line.split()[2] for line in same if line.strip().startswith(("current", "stop"))]
    assert counts == ["0", "0"]   # none closed a minute at 85% before graduating (it bought all 30 at 62% before)
    # the same from the command line, with a variant from the config
    assert main(["backtest-boost", "--db", str(db), "--variant", "stop -30%", "--min-trades", "5"]) == 0
    out = capsys.readouterr().out
    assert "stop -30%" in out and "30 triggers" in out
    assert main(["backtest-boost", "--db", str(db), "--variant", "nope"]) == 2
    assert main(["backtest-boost", "--db", str(db), "--confirm", "97", "--skip-hours", "1,2"]) == 0
    assert "your rules" in capsys.readouterr().out
    assert main(["backtest-boost", "--db", str(db), "--old-rules", "--min-trades", "5"]) == 0
    assert "old rules (60%, -30%)" in capsys.readouterr().out
    assert main(["backtest-boost", "--db", str(db), "--entry-frac", "0.7", "--max-climb", "3"]) == 0
    assert "your rules" in capsys.readouterr().out
    assert main(["backtest-boost", "--db", str(db), "--max", "age_min=5", "--min", "replies=0"]) == 0
    assert "  your rules                  0" in capsys.readouterr().out     # every trigger was 20 min old


async def test_a_drop_since_a_price_hours_old_is_a_stop_not_a_crash_in_one_update():
    from memebot.models import MarketSnapshot

    eng = boost_engine([10.0] * 20)
    old_exits(eng.cfg)
    await eng.boost_once()
    [p] = eng.portfolio.open_positions()
    now = eng.clock.now()
    eng._price_src[p.mint] = "dexscreener"
    p.last_price_usd, p.last_update = p.entry_price_usd, now - 4 * 3600   # the bot was off for 4 hours
    snap = MarketSnapshot(mint=p.mint, ts=now, price_usd=p.entry_price_usd * 0.4, sources=["dexscreener"])
    await eng._manage_position(p, snap, now)
    assert not p.is_open and "crash" not in p.exit_reason and "stop" in p.exit_reason


async def test_triggers_record_what_the_bot_saw_the_creator_do_before():
    from memebot.analysis.reputation import CreatorRep

    eng = boost_engine([-5.0] * 20)
    eng.boost_api = FakeScanApi([dict(coin("NEW", frac=0.61, now=NOW), creator="CRE")])

    class Rep:
        def get(self, creator):
            return CreatorRep(creator, launches=4, graduated=1, rugged=2)

    eng.reputation = Rep()
    await eng.boost_once()
    f = eng.shadow.trades[-1].features
    assert (f["creator_launches_seen"], f["creator_graduated_seen"], f["creator_rugged_seen"]) == (4, 1, 2)


def test_variants_can_filter_on_recorded_trigger_features():
    cs = candles([(1.0, 1.1, 0.95, 1.05)] * 3 + [(1.5, 1.6, 1.4, 1.5)] * 4)
    v = ShadowVariant(feature_min={"tape_buy_count_share_5m": 0.6}, feature_max={"holders_top10_pct": 30})
    ok = {"tape_buy_count_share_5m": 0.7, "tape_n_trades": 300, "holders_top10_pct": 20}
    assert replay(v, cs, NOW + 60, ok)["reason"] == "sold into BOOST"
    assert replay(v, cs, NOW + 60, {**ok, "tape_buy_count_share_5m": 0.5})["reason"] == "filtered out"
    assert replay(v, cs, NOW + 60, {**ok, "holders_top10_pct": 45})["reason"] == "filtered out"
    # the tape comes a minute after the trigger: wait for it, then give up once its tries are spent
    assert replay(v, cs, NOW + 60, {"holders_top10_pct": 20}) is None
    assert replay(v, cs, NOW + 60, {"holders_top10_pct": 20, "tape_tries": 3}) == {"ret": None, "reason": "no data"}
    assert replay(v, cs, NOW + 60, {"tape_buy_count_share_5m": 0.7, "tape_n_trades": 1}) == {"ret": None,
                                                                                             "reason": "no data"}


async def test_closed_trades_waiting_only_for_their_tape_are_not_looked_up_again():
    cfg = old_levels(Config()).strategies.boost
    cfg.shadow_variants = {"tape": ShadowVariant(feature_min={"tape_buy_count_share_5m": 0.6})}
    t = trig()
    p0 = t.price_sol
    api = FakeSwapApi(grad=None, rows=[(NOW + 60, p0, p0, p0 * 0.6, p0 * 0.6)])
    book = ShadowBook(cfg, None, api, CostModel(Config().execution))
    st = book.record(t, traded=False)
    await book.resolve_once(NOW + 300)
    assert st.closed and "tape" not in st.variants and api.calls == 1
    await book.resolve_once(NOW + 400)
    assert api.calls == 1                                   # nothing to do until the tape is in
    st.features.update(tape_n_trades=100, tape_buy_count_share_5m=0.5)
    await book.resolve_once(NOW + 500)
    assert api.calls == 2 and st.variants["tape"]["reason"] == "filtered out"


async def test_shadow_trades_scored_under_older_replay_rules_are_rescored():
    from memebot.strategy.boost import FILL_MODEL

    cfg = old_levels(Config()).strategies.boost
    cfg.shadow_variants = {"stop -40%": ShadowVariant(stop_pct=40)}
    t = trig()
    p0 = t.price_sol
    api = FakeSwapApi(grad=None, rows=[(NOW + 60, p0, p0, p0 * 0.5, p0 * 0.5)] + [(NOW + 60 * i, p0 * 0.5, p0 * 0.5,
                                                                                       p0 * 0.5, p0 * 0.5)
                                                                                      for i in range(2, 40)])
    book = ShadowBook(cfg, Store(":memory:"), api, CostModel(ExecutionConfig(router="auto", priority_fee_sol=0.0005)))
    st = book.record(t, traded=False)
    st.exit_ts, st.ret_pct, st.reason, st.variants = NOW + 60, -36.8, "stop", {"stop -40%": {"ret": -46.0, "reason": "stop"}}
    st.tick_ret_pct, st.tick_reason, st.path_tries = -40.0, "stop", 3     # replayed under the old rules
    assert st.fill_model == 0
    assert await book.resolve_once(NOW + 3000) == 0          # not a new close...
    assert st.fill_model == FILL_MODEL and st.ret_pct < -45   # ...but re-scored: the dip went to -50%, not -30%
    assert st.variants["stop -40%"]["ret"] < -46
    assert st.tick_ret_pct is None and st.path_tries == 0     # and queued for a second-by-second replay again


def flat_api(frac: float) -> FakeSwapApi:
    """Candles for every coin flat at `frac` of the graduation price: under the 85% buy level, so it stays open."""
    from memebot.strategy.boost import GRAD_PRICE_SOL

    return FakeSwapApi(rows=[(NOW + 60 * i, *(frac * GRAD_PRICE_SOL,) * 4) for i in range(-30, 400)])


async def test_the_resolver_keeps_checks_for_closed_trades_while_many_are_open():
    book = ShadowBook(Config().strategies.boost, None, flat_api(0.65), CostModel(Config().execution))
    opened = [book.record(trig(f"O{i}", ts=NOW), traded=False) for i in range(25)]
    old = [book.record(trig(f"C{i}", ts=NOW), traded=False) for i in range(3)]
    for st in old:
        st.exit_ts, st.ret_pct, st.reason = NOW + 200, 10.0, "test"     # closed under older replay rules
    await book.resolve_once(NOW + 300)
    assert [st.checks for st in old] == [1, 1, 1]                     # 25 open used to take all 20 lookups
    assert sum(st.checks for st in opened) == 17 and not any(st.done for st in opened)


async def test_open_shadow_trades_far_from_graduation_are_looked_up_every_10_minutes():
    costs = CostModel(Config().execution)
    slow_book = ShadowBook(Config().strategies.boost, None, flat_api(0.65), costs)
    near_book = ShadowBook(Config().strategies.boost, None, flat_api(0.80), costs)
    slow = slow_book.record(trig("SLOW", ts=NOW), traded=False)
    near = near_book.record(trig("NEAR", ts=NOW), traded=False)
    for dt in (300, 360):                                              # young: every pass
        await slow_book.resolve_once(NOW + dt)
    assert slow.checks == 2
    for dt in (1900, 1960, 2020):                                      # 30 min on, at 65%: once in 10 minutes
        await slow_book.resolve_once(NOW + dt)
        await near_book.resolve_once(NOW + dt)
    assert slow.checks == 3 and near.checks == 3                       # at 80% it is still looked up every pass
    await slow_book.resolve_once(NOW + 1900 + 600)
    assert slow.checks == 4 and not slow.done


def test_dotenv_ignores_empty_template_lines_and_the_last_value_wins(tmp_path, monkeypatch):
    from memebot.config import load_dotenv

    env = tmp_path / ".env"
    env.write_text("HELIUS_API_KEY=\nOTHER=first\n# pasted later:\nHELIUS_API_KEY=abc123\nOTHER=second\n")
    for k in ("HELIUS_API_KEY", "OTHER"):
        monkeypatch.delenv(k, raising=False)
    load_dotenv(env)
    import os
    assert os.environ["HELIUS_API_KEY"] == "abc123" and os.environ["OTHER"] == "second"
    monkeypatch.setenv("OTHER", "from the shell")   # a real environment variable still wins
    load_dotenv(env)
    assert os.environ["OTHER"] == "from the shell"


def test_report_line_says_how_many_triggers_got_their_context_recorded():
    book = closed_book([])
    a = book.record(trig("A", ts=NOW - 3600), traded=False)
    book.record(trig("B", ts=NOW - 3600), traded=False)
    a.features.update(tape_n_trades=300)
    line = book.recording_line(NOW)
    assert "2 triggers: curve trades 1, holders 0" in line and "HELIUS_API_KEY" in line
    a.features.update(holders_top10_pct=40.0)
    assert "HELIUS" not in book.recording_line(NOW)


def test_the_boost_sale_is_priced_inside_the_minute_it_happens():
    # graduation at +30 s: the 180 s sale falls halfway through the candle starting at +180 s... +210 s
    cs = candles([(1.0, 1.0, 1.0, 1.0)] * 2 + [(1.2, 1.9, 1.2, 1.8), (2.0, 2.0, 2.0, 2.0)])
    t, ret, why = simulate(NOW, 1.0, cs, NOW + 30, NOW + 3600, COSTS)
    assert why == "sold into BOOST" and t == NOW + 180 and ret == pytest.approx(50.0)   # 1.2 + (1.8-1.2) * 0.5


def test_a_variant_can_enter_later_than_the_trigger():
    from memebot.strategy.boost import GRAD_PRICE_SOL

    gp = GRAD_PRICE_SOL
    cs = candles([(0.6 * gp, 0.7 * gp, 0.6 * gp, 0.7 * gp), (0.7 * gp, 0.85 * gp, 0.7 * gp, 0.82 * gp),
                  (0.84 * gp, 0.9 * gp, 0.8 * gp, 0.9 * gp)] + [(1.1 * gp, 1.2 * gp, 1.0 * gp, 1.1 * gp)] * 6)
    v = ShadowVariant(entry_frac=0.8, stop_pct=100, exit_after_s=180)
    r = replay_variant(NOW, 0.6 * gp, 0.6, {}, v, cs, NOW + 250, NOW + 7200, COSTS, 30.0, 180.0, 1800.0)
    # bought at first sight of 80% (the second candle's high), 3% above it, sold 180 s after graduation (1.1)
    assert r["reason"] == "sold into BOOST" and r["ret"] == pytest.approx((1.1 / 0.824 - 1) * 100, abs=1e-2)
    # a coin that graduates seconds after touching the level couldn't have been bought
    fast = candles([(0.6 * gp, 0.7 * gp, 0.6 * gp, 0.7 * gp), (0.7 * gp, 0.9 * gp, 0.7 * gp, 0.9 * gp)]
                   + [(1.1 * gp,) * 4] * 6)
    assert replay_variant(NOW, 0.6 * gp, 0.6, {}, v, fast, NOW + 95, NOW + 7200, COSTS, 30.0, 180.0,
                          1800.0)["ret"] is None
    # graduated before ever reaching 80% on the curve: no trade
    early = candles([(0.6 * gp, 0.7 * gp, 0.6 * gp, 0.7 * gp)] + [(1.1 * gp,) * 4] * 6)
    assert replay_variant(NOW, 0.6 * gp, 0.6, {}, v, early, NOW + 60, NOW + 7200, COSTS, 30.0, 180.0,
                          1800.0)["ret"] is None
    # still on the curve and short of 80%: wait
    assert replay_variant(NOW, 0.6 * gp, 0.6, {}, v, cs[:1], None, NOW + 600, COSTS, 30.0, 180.0, 1800.0) is None


async def test_every_trigger_keeps_why_it_was_or_wasnt_bought():
    from memebot.engine import _decision

    eng = boost_engine([10.0] * 20)
    await eng.boost_once()
    assert eng.shadow.trades[-1].decision == "bought"
    eng = boost_engine([-5.0] * 20)
    await eng.boost_once()
    assert eng.shadow.trades[-1].decision == "bought, switch off"      # paper measures the rule anyway
    eng = boost_engine([-5.0] * 20)
    eng.cfg.strategies.boost.paper_ignores_switch = False
    await eng.boost_once()
    assert eng.shadow.trades[-1].decision == "switch off"
    eng = boost_engine([10.0] * 20)
    eng.risk.state.kill_switch, eng.risk.state.kill_reason = True, "drawdown 35% from peak"
    await eng.boost_once()
    assert eng.shadow.trades[-1].decision == "bought, real money paused"   # paper keeps measuring
    eng = boost_engine([10.0] * 20)
    eng.risk.ignore_pauses = False
    eng.risk.state.kill_switch, eng.risk.state.kill_reason = True, "drawdown 35% from peak"
    await eng.boost_once()
    assert eng.shadow.trades[-1].decision == "kill switch"
    assert _decision("warming up: 3/20 shadow trades closed") == "switch warming up"
    assert _decision("max positions reached for boost") == "slots full"
    book = closed_book([])
    for i, (d, r) in enumerate((("bought", 40.0), ("switch off", -30.0), ("switch off", -36.0))):
        st = book.record(trig(f"D{i}", ts=NOW - 3600), traded=d == "bought")
        st.exit_ts, st.ret_pct, st.reason, st.decision = NOW - 60, r, "test", d
    line = book.decision_lines(NOW)[0]
    assert "switch off 2 (avg -33%, sum -66%)" in line and "bought 1 (avg +40%" in line


def test_new_journal_keeps_the_old_one_and_doctor_runs(tmp_path, monkeypatch, capsys):
    from memebot.cli import main

    db = tmp_path / "j.db"
    cfgf = tmp_path / "config.yaml"
    cfgf.write_text(f"storage:\n  db_path: {db}\n")
    store = Store(str(db))
    book = ShadowBook(old_levels(Config()).strategies.boost, store)
    book.record(trig("DOC", ts=__import__("time").time() - 600), traded=False)
    store.conn.close()
    monkeypatch.setattr("memebot.utils.version.commits_behind", lambda timeout_s=15.0: 2)
    main(["--config", str(cfgf), "doctor"])
    out = capsys.readouterr().out
    assert "last BOOST trigger" in out and "2 update(s) available" in out and "HELIUS_API_KEY" in out
    assert main(["--config", str(cfgf), "new-journal", "--name", "test"]) == 0
    assert not db.exists() and len(list(tmp_path.glob("j-test-*.db"))) == 1
    assert main(["--config", str(cfgf), "new-journal"]) == 0          # nothing to move: fine


def test_prune_raw_drops_old_tapes_and_paths_only():
    store = Store(":memory:")
    store.tape_put("OLD", NOW - 200 * 86400, {"trades": []})
    store.tape_put("NEW", NOW, {"trades": []})
    store.path_put("OLD", NOW - 200 * 86400, {"path": []})
    assert store.prune_raw(NOW - 120 * 86400) == 2
    assert store.tape_get("NEW") is not None and store.tape_get("OLD") is None and store.size_mb() == 0.0


async def test_boost_without_a_stop_is_sized_as_if_the_stop_were_30_percent_away():
    eng = boost_engine([10.0] * 20)
    await eng.boost_once()
    [p] = eng.portfolio.open_positions()
    wide = boost_engine([10.0] * 20)
    wide.cfg.strategies.boost.sizing_stop_pct = None           # size from the (absent) stop: much smaller
    await wide.boost_once()
    [q] = wide.portfolio.open_positions()
    assert p.entry_sol > 2 * q.entry_sol


def test_an_old_chase_limit_in_a_config_file_is_flagged():
    from memebot.config import stale_settings

    warnings = stale_settings({"strategies": {"boost": {"entry_frac": 0.60, "max_frac": 0.80}}})
    assert len(warnings) == 1 and "97%" in warnings[0]
    assert not stale_settings({"strategies": {"boost": {"entry_frac": 0.60, "max_frac": 0.97}}})


def test_feature_report_calls_a_feature_consistent_only_when_it_holds_in_both_halves():
    from memebot.strategy.boost import feature_report

    book = closed_book([])
    for i in range(120):
        st = book.record(trig(f"F{i}", ts=NOW - 86400 + i * 60), traded=False)
        big = i % 3 == 0
        st.features.update(holders_top1_pct=40.0 if big else 3.0 + i % 5, noise=float(i % 7), live=bool(i % 2))
        st.exit_ts, st.reason = NOW, "test"
        st.ret_pct = (-80.0 if big else 20.0) + (i % 4)
        st.graduated_at = None if big else NOW
    text = "\n".join(feature_report(book.trades))
    assert "CONSISTENT holders_top1_pct" in text and "100%->0%" in text
    assert "CONSISTENT noise" not in text and "CONSISTENT live" not in text
    assert "graduation noise" not in text
    assert "needs 60+" in feature_report(book.trades[:10])[0]


def test_climb_speed_variant_skips_coins_that_took_long_to_get_from_60_percent_to_the_trigger():
    from memebot.strategy.boost import GRAD_PRICE_SOL

    gp = GRAD_PRICE_SOL
    v = ShadowVariant(max_climb_min=3)
    after = candles([(0.9 * gp, 1.0 * gp, 0.9 * gp, 1.0 * gp)] * 8, NOW)
    slow = [(NOW - 600, 0.6 * gp, 0.62 * gp, 0.6 * gp, 0.61 * gp)] + after     # 10 minutes from 60%
    fast = [(NOW - 120, 0.6 * gp, 0.8 * gp, 0.6 * gp, 0.7 * gp)] + after      # 2 minutes
    args = (NOW + 60, NOW + 7200, COSTS, 100.0, 300.0, 7200.0)
    assert replay_variant(NOW, 0.86 * gp, 0.86, {}, v, slow, *args) == {"ret": None, "reason": "filtered out"}
    assert replay_variant(NOW, 0.86 * gp, 0.86, {}, v, fast, *args)["reason"] == "sold into BOOST"


def test_graduation_model_is_only_called_useful_when_it_predicts_the_other_half():
    import random

    from memebot.analysis.grad_model import graduation_model_report

    rng = random.Random(3)

    def book_with(signal: bool):
        book = closed_book([])
        for i in range(200):
            st = book.record(trig(f"G{i}", ts=NOW - 86400 + i * 60), traded=False)
            x = rng.random()
            grads = (x > 0.4) if signal else (rng.random() > 0.4)
            st.features.update(tape_buy_count_share_5m=x, noise=rng.random())
            st.exit_ts, st.reason = NOW, "test"
            st.graduated_at = NOW if grads else None
            st.ret_pct = 30.0 if grads else -88.0
        return book

    good = "\n".join(graduation_model_report(book_with(True).trades))
    assert "USEFUL in both directions" in good and "tape_buy_count_share_5m +" in good
    bad = "\n".join(graduation_model_report(book_with(False).trades))
    assert "not useful yet" in bad
    assert "needs 100+" in graduation_model_report(book_with(True).trades[:50])[0]


def test_graduation_model_is_refitted_weekly_and_scores_only_later_triggers():
    import random

    from memebot.analysis.grad_model import GradModel
    from memebot.strategy.boost import GRAD_PRICE_SOL, MODEL_KEY

    rng = random.Random(5)
    store = Store(":memory:")
    book = ShadowBook(old_levels(Config()).strategies.boost, store)
    for i in range(150):
        st = book.record(trig(f"G{i}", ts=NOW - 3 * 86400 + i * 60), traded=False)
        x = rng.random()
        st.features.update(tape_vol_1m_sol=x * 100, tape_n_trades=50)
        st.exit_ts, st.reason = NOW - 86400, "test"
        st.graduated_at = NOW - 86400 if x > 0.4 else None
        st.ret_pct = 30.0 if x > 0.4 else -88.0
    book._persist(book.trades)
    early = book.trades[0]
    msg = book.retrain(NOW)
    assert msg and "150 closed shadow trades" in msg and "passed" in msg
    assert book.retrain(NOW + 3600) is None                       # not again within the week
    assert GradModel.from_dict(store.kv_get(MODEL_KEY)).n == 150   # kept in the journal
    hot = book.record(trig("HOT", ts=NOW + 60), traded=False)
    cold = book.record(trig("COLD", ts=NOW + 60), traded=False)
    waiting = book.record(trig("WAIT", ts=NOW + 60), traded=False)
    hot.features.update(tape_vol_1m_sol=95.0, tape_n_trades=40)
    cold.features.update(tape_vol_1m_sol=5.0, tape_n_trades=40)
    assert book.score_once(NOW + 120) == 2                      # WAIT's curve tape isn't in yet
    assert hot.features["grad_rank"] > 0.67 > 0.33 > cold.features["grad_rank"]
    assert hot.features["grad_p"] > cold.features["grad_p"]
    assert "grad_rank" not in early.features and "grad_rank" not in waiting.features   # trained on / pending
    # a variant on the score waits for the tape, then has no data if the trigger was never scored
    v = ShadowVariant(feature_min={"grad_rank": 0.67})
    args = ([], None, NOW + 7200, book.costs, 30.0, 180.0, None)
    assert replay_variant(NOW, 0.62 * GRAD_PRICE_SOL, 0.62, waiting.features, v, *args) is None
    assert replay_variant(NOW, 0.62 * GRAD_PRICE_SOL, 0.62, {"tape_n_trades": 3}, v, *args)["reason"] == "no data"
    assert replay_variant(NOW, 0.62 * GRAD_PRICE_SOL, 0.62, cold.features, v, *args)["reason"] == "filtered out"
    assert ShadowBook(old_levels(Config()).strategies.boost, store).model.trained_at == NOW   # survives a restart
    assert book.retrain(NOW + 8 * 86400) is not None             # a week later: refitted


async def test_mayhem_coins_are_watched_but_not_bought():
    eng = boost_engine([10.0] * 20)   # the switch is on
    may = coin("MAY", frac=0.61, now=NOW)
    may["mayhem_state"] = "active"
    eng.boost_api = FakeScanApi([may])
    assert await eng.boost_once() == 0 and not eng.portfolio.open_positions()
    st = eng.shadow.trades[-1]
    assert st.mint == "MAY" and st.features["mayhem"] and st.decision == "Mayhem coin (no BOOST)"
    assert replay_variant(NOW, 1.0, 0.9, st.features, ShadowVariant(), [], None, NOW + 60, None, 30.0, 180.0, None,
                          skip_mayhem=True) == {"ret": None, "reason": "Mayhem coin: not bought"}
    eng = boost_engine([10.0] * 20)
    eng.cfg.strategies.boost.skip_mayhem = False
    eng.boost_api = FakeScanApi([may])
    assert await eng.boost_once() == 1   # switched off: bought like any other coin


def test_variant_table_leaves_out_triggers_a_variant_had_no_data_for():
    cfg = old_levels(Config()).strategies.boost
    cfg.shadow_variants = {"model": ShadowVariant(feature_min={"grad_rank": 0.67})}
    book = ShadowBook(cfg)
    for i in range(60):
        st = book.record(trig(f"N{i}", ts=NOW - 3600), traded=False)
        st.exit_ts, st.ret_pct, st.reason = NOW - 60, 10.0, "test"
        st.variants = {"model": {"ret": None, "reason": "no data"} if i < 50 else {"ret": 10.0, "reason": "x"}}
    line = next(x for x in book.variant_lines(NOW) if "model" in x)
    assert "10 trades" in line and "+0.0 points a trigger" in line and "on 10 triggers" in line


async def test_triggers_are_watched_at_60_percent_and_bought_once_they_reach_the_buy_level():
    cfg = Config()
    cfg.strategies.migration.enabled = False
    cfg.paper.fail_rate, cfg.paper.extra_slippage_bps = 0.0, 0
    clock = SimClock(start=NOW)
    eng = Engine(cfg, FakeMarket(clock), PaperExecutor(cfg.paper, cfg.execution, clock=clock, sleep_for_latency=False),
                 Store(":memory:"), clock=clock)
    cfg.strategies.boost.buy_check_s = 0.0      # the older wait at the buy level instead of the second look
    cfg.strategies.boost.buy_confirm_s = 30.0
    eng.boost_scanner = BoostScanner(cfg.strategies.boost)
    eng.shadow = healthy_book(NOW)
    eng.shadow.cfg = cfg.strategies.boost
    eng.boost_api = FakeScanApi([coin("W", frac=0.62, now=NOW), coin("FAST", frac=0.90, now=NOW)])
    # FAST was first seen past the buy level: bought once it has held there 30 s; W is watched
    assert await eng.boost_once() == 0
    w = next(t for t in eng.shadow.trades if t.mint == "W")
    assert w.decision == "waiting for 85%" and "W" in eng._boost_pending and "FAST" in eng._boost_pending
    clock.advance(30)
    eng.boost_api = FakeScanApi([coin("W", frac=0.80, now=NOW), coin("FAST", frac=0.92, now=NOW)])
    assert await eng.boost_once() == 1                              # FAST held 85% for 30 s; W not there yet
    assert [p.mint for p in eng.portfolio.open_positions()] == ["FAST"]
    fast = next(t for t in eng.shadow.trades if t.mint == "FAST")
    assert fast.decision == "bought" and fast.features["held_buy_level_s"] == 30.0
    assert fast.features["pace_live_g"] == 0 and fast.features["pace_live_gap_s"] == 3600.0   # #157: no feed here
    clock.advance(30)
    eng.boost_api = FakeScanApi([coin("W", frac=0.86, now=NOW)])
    assert await eng.boost_once() == 0                              # reached 85%: the wait starts
    clock.advance(30)
    assert await eng.boost_once() == 1                              # held it: bought
    assert w.decision == "bought" and "W" not in eng._boost_pending
    # a watched coin that graduates, or that jumps past 97% between scans, is dropped
    eng.boost_api = FakeScanApi([coin("G", frac=0.7, now=NOW), coin("J", frac=0.7, now=NOW)])
    await eng.boost_once()
    eng.boost_api = FakeScanApi([coin("G", frac=0.9, complete=True, now=NOW), coin("J", frac=0.99, now=NOW)])
    await eng.boost_once()
    decisions = {t.mint: t.decision for t in eng.shadow.trades}
    assert decisions["G"] == "graduated before 85%" and decisions["J"] == "waiting for 85%"   # J: past 97%, waits
    # pushed through graduation during the wait: skipped (these lost 5-28% a trade in the forward test)
    eng.boost_api = FakeScanApi([coin("P", frac=0.7, now=NOW)])
    await eng.boost_once()
    eng.boost_api = FakeScanApi([coin("P", frac=0.88, now=NOW)])
    await eng.boost_once()
    clock.advance(10)
    eng.boost_api = FakeScanApi([coin("P", frac=1.0, complete=True, now=NOW)])
    assert await eng.boost_once() == 0
    p_ = next(t for t in eng.shadow.trades if t.mint == "P")
    assert p_.decision == "graduated during the 30s wait at 85%" and p_.features["grad_after_buy_level_s"] == 10.0
    # with the wait off, a coin first seen past the buy level is bought at once (the old behaviour)
    eng.cfg.strategies.boost.buy_confirm_s = 0
    eng.cfg.strategies.boost.max_positions = 5   # FAST and W are still held
    eng.boost_api = FakeScanApi([coin("NOW1", frac=0.9, now=NOW)])
    assert await eng.boost_once() == 1
    # and one that never gets there is dropped after buy_wait_minutes; one the bot stopped seeing (no scan, no chain
    # read for its last minutes) isn't said to have never got there (sixth outside review, finding 5)
    eng.boost_api = FakeScanApi([coin("SLOW", frac=0.65, now=NOW), coin("GONE", frac=0.65, now=NOW)])
    await eng.boost_once()
    clock.advance(120 * 60 - 30)
    eng.boost_api = FakeScanApi([coin("SLOW", frac=0.65, now=NOW)])
    await eng.boost_once()
    clock.advance(90)
    eng.boost_api = FakeScanApi([])
    await eng.boost_once()
    assert next(t for t in eng.shadow.trades if t.mint == "SLOW").decision == "never reached 85%"
    assert next(t for t in eng.shadow.trades if t.mint == "GONE").decision == "wait ran out unobserved"


async def test_a_second_look_skips_a_spike_that_fell_back_and_looks_again_each_minute():
    cfg = Config()
    cfg.strategies.migration.enabled = False
    cfg.paper.fail_rate, cfg.paper.extra_slippage_bps = 0.0, 0
    clock = SimClock(start=NOW)
    eng = Engine(cfg, FakeMarket(clock), PaperExecutor(cfg.paper, cfg.execution, clock=clock, sleep_for_latency=False),
                 Store(":memory:"), clock=clock)
    cfg.strategies.boost.buy_check_s = 15.0
    eng.boost_scanner = BoostScanner(cfg.strategies.boost)
    eng.shadow = healthy_book(NOW)
    eng.shadow.cfg = cfg.strategies.boost
    eng.boost_api = FakeScanApi([coin("SPIKE", frac=0.88, now=NOW), coin("REAL", frac=0.87, now=NOW)])
    assert await eng.boost_once() == 0                               # first sight: nothing bought yet
    clock.advance(10)
    eng.boost_api = FakeScanApi([coin("SPIKE", frac=0.62, now=NOW), coin("REAL", frac=0.89, now=NOW)])
    assert await eng.boost_once() == 0                               # the look is at +15 s
    clock.advance(6)
    eng.boost_api = FakeScanApi([coin("SPIKE", frac=0.60, now=NOW), coin("REAL", frac=0.90, now=NOW)])
    assert await eng.boost_once() == 1                               # REAL is still at 85%+: bought
    assert [p.mint for p in eng.portfolio.open_positions()] == ["REAL"]
    assert "SPIKE" in eng._boost_pending                             # SPIKE fell back: not bought, looked at again later
    clock.advance(30)
    eng.boost_api = FakeScanApi([coin("SPIKE", frac=0.86, now=NOW)])
    assert await eng.boost_once() == 0                               # back up between looks: still not bought
    clock.advance(40)
    assert await eng.boost_once() == 1                               # at 85%+ at the next look (+75 s): bought
    assert next(t for t in eng.shadow.trades if t.mint == "SPIKE").decision == "bought"


async def test_a_coin_that_finds_the_slots_full_is_bought_when_one_frees_up_while_still_in_range():
    cfg = Config()
    cfg.strategies.migration.enabled = False
    cfg.paper.fail_rate, cfg.paper.extra_slippage_bps = 0.0, 0
    cfg.strategies.boost.max_positions = 1
    clock = SimClock(start=NOW)
    eng = Engine(cfg, FakeMarket(clock), PaperExecutor(cfg.paper, cfg.execution, clock=clock, sleep_for_latency=False),
                 Store(":memory:"), clock=clock)
    eng.boost_scanner = BoostScanner(cfg.strategies.boost)
    eng.shadow = healthy_book(NOW)
    eng.shadow.cfg = cfg.strategies.boost
    recorded = []

    async def nothing():
        pass

    class Alarm:
        watches: dict = {}

    eng.insider_alarm = Alarm()
    eng._arm_insider_alarm = lambda mint, symbol, st, now: recorded.append(("alarm", mint)) or nothing()
    eng.shadow.crowd_at_buy = lambda st, now: recorded.append(("crowd", st.mint)) or nothing()
    eng.boost_api = FakeScanApi([coin("HELD", frac=0.88, now=NOW), coin("WAIT", frac=0.88, now=NOW),
                                 coin("NEVER", frac=0.88, now=NOW)])
    assert await eng.boost_once() == 0
    clock.advance(16)
    assert await eng.boost_once() == 1                               # HELD takes the only slot
    wait, never = (next(t for t in eng.shadow.trades if t.mint == m) for m in ("WAIT", "NEVER"))
    assert wait.decision == never.decision == "slots full" and "WAIT" in eng._boost_pending
    clock.advance(5)
    assert await eng.boost_once() == 0                               # still full: nothing tried
    held = eng.portfolio.open_positions()[0]
    await eng._sell(held, 1.0, "test", False, clock.now(), held.entry_price_usd)
    clock.advance(5)
    eng.boost_api = FakeScanApi([coin("WAIT", frac=0.90, now=NOW), coin("NEVER", frac=0.99, complete=True, now=NOW)])
    assert await eng.boost_once() == 1                               # a slot is free and WAIT is still at 85-97%
    assert [p.mint for p in eng.portfolio.open_positions()] == ["WAIT"]
    assert wait.decision == "bought" and wait.features["waited_for_slot_s"] == 10.0
    assert never.decision == "slots full" and "NEVER" not in eng._boost_pending   # graduated without a slot
    assert sorted(recorded) == sorted([(k, m) for m in ("HELD", "WAIT", "NEVER") for k in ("alarm", "crowd")])


async def test_watched_coins_get_their_look_from_the_chain_while_pump_fun_refuses_scans():
    from memebot.data.pool_price import CurvePrice

    class Chain:
        async def curve_prices(self, mints):
            return {m: CurvePrice(0.89 * PUMP_GRADUATION_MCAP_SOL / 1e9, 80.0, False) for m in mints}

    class Refused:
        async def scan_coins(self):
            raise httpx.HTTPStatusError("429", request=httpx.Request("GET", "https://x"), response=httpx.Response(429))

    cfg = Config()
    cfg.strategies.migration.enabled = False
    cfg.paper.fail_rate, cfg.paper.extra_slippage_bps = 0.0, 0
    clock = SimClock(start=NOW)
    eng = Engine(cfg, FakeMarket(clock), PaperExecutor(cfg.paper, cfg.execution, clock=clock, sleep_for_latency=False),
                 Store(":memory:"), clock=clock)
    eng.boost_scanner = BoostScanner(cfg.strategies.boost)
    eng.shadow = healthy_book(NOW)
    eng.shadow.cfg = cfg.strategies.boost
    eng.pool_prices = Chain()
    eng.boost_api = FakeScanApi([coin("A", frac=0.87, now=NOW)])
    assert await eng.boost_once() == 0                               # first sight of A...
    clock.advance(5)
    eng.boost_api = FakeScanApi([coin("A", frac=0.87, now=NOW), coin("B", frac=0.87, now=NOW)])
    assert await eng.boost_once() == 0                               # ...and of B
    eng.boost_api = Refused()
    clock.advance(11)
    assert await eng.boost_once() == 1                               # the scan failed; A's look read the chain
    eng._boost_resume_at = clock.now() + 120                         # and during the back-off after 5 failures
    clock.advance(10)
    assert await eng.boost_once() == 1                               # B's
    assert sorted(p.mint for p in eng.portfolio.open_positions()) == ["A", "B"]


def test_the_shadow_scores_the_second_look_on_candle_closes():
    from memebot.strategy.boost import GRAD_PRICE_SOL

    gp = GRAD_PRICE_SOL
    # a wick to 90% that closes at 70%, then a real close at 88%
    cs = candles([(0.6 * gp, 0.9 * gp, 0.6 * gp, 0.7 * gp), (0.7 * gp, 0.88 * gp, 0.7 * gp, 0.88 * gp),
                  (0.89 * gp, 0.95 * gp, 0.88 * gp, 0.95 * gp)] + [(1.1 * gp, 1.2 * gp, 1.0 * gp, 1.1 * gp)] * 6)
    v = ShadowVariant(stop_pct=100, exit_after_s=180)
    touch = replay_variant(NOW, 0.6 * gp, 0.6, {}, v, cs, NOW + 250, NOW + 7200, COSTS, 30.0, 180.0, 1800.0,
                           with_exit=True, default_entry_frac=0.85)
    look = replay_variant(NOW, 0.6 * gp, 0.6, {}, v, cs, NOW + 250, NOW + 7200, COSTS, 30.0, 180.0, 1800.0,
                          with_exit=True, default_entry_frac=0.85, entry_on_close=True)
    assert touch["entry_ts"] == NOW + 90 and touch["entry_px"] == pytest.approx(0.85 * 1.03 * gp)   # the wick
    assert look["entry_ts"] == NOW + 180 and look["entry_px"] == pytest.approx(0.89 * gp)           # after the close


async def test_the_shadow_book_scores_the_buy_rule_and_counts_triggers_it_never_bought():
    from memebot.strategy.boost import GRAD_PRICE_SOL

    gp = GRAD_PRICE_SOL
    cfg = Config().strategies.boost
    cfg.shadow_variants = {"buy at the trigger (60%+)": ShadowVariant(entry_frac=0.6)}
    t = BoostScanner(old_levels(Config()).strategies.boost).scan([coin("R", frac=0.62, now=NOW)], NOW)[0]
    reach = [(NOW + 60, 0.62 * gp, 0.8 * gp, 0.62 * gp, 0.8 * gp), (NOW + 120, 0.8 * gp, 0.9 * gp, 0.8 * gp, 0.88 * gp),
             (NOW + 180, 0.9 * gp, 0.95 * gp, 0.9 * gp, 0.95 * gp)] + [(NOW + 60 * i, 1.2 * gp, 1.3 * gp, 1.1 * gp, 1.2 * gp)
                                                                   for i in range(4, 14)]
    api = FakeSwapApi(grad=NOW + 200, rows=reach)
    book = ShadowBook(cfg, Store(":memory:"), api, CostModel(Config().execution), stop_pct=100.0, exit_after_s=300.0,
                      curve_time_stop_s=7200.0)
    st = book.record(t, traded=False)
    assert await book.resolve_once(NOW + 3000) == 1
    # the bot looks again before buying (buy_check_s): the shadow buys after the +120 s candle closes at 88%
    assert st.entry_ts == NOW + 180 and st.entry_price == pytest.approx(0.9 * gp) and st.reason == "sold into BOOST"
    assert st.variants["buy at the trigger (60%+)"]["ret"] > st.ret_pct            # bought earlier, gained more
    # the entry rules' reference (#191): the same trigger bought at first touch of 85%, mid +120 s candle
    assert st.touch["entry_ts"] == NOW + 150 and st.touch["entry_px"] == pytest.approx(0.85 * 1.03 * gp)
    assert st.touch["ret"] > st.ret_pct and st.reference() is st.touch
    # a coin that graduates straight from 60%: the buy rule never buys it, the 60% variant does
    t2 = BoostScanner(old_levels(Config()).strategies.boost).scan([coin("S", frac=0.62, now=NOW)], NOW)[0]
    api.grad, api.rows = NOW + 70, [(NOW + 60, 0.62 * gp, 1.0 * gp, 0.62 * gp, 1.0 * gp)] + reach[3:]
    st2 = book.record(t2, traded=False)
    await book.resolve_once(NOW + 3000)
    assert st2.no_entry and st2.ret_pct is None and st2.done and not st2.closed
    assert st2.touch["ret"] is None and st2.reference() is None                      # never at 85% on the curve
    assert st2.variants["buy at the trigger (60%+)"]["ret"] is not None
    assert book.stats(NOW + 3000, 24).closed == 1                                    # the switch only sees buys
    assert "the current rules bought 1" in "\n".join(book.variant_lines(NOW + 3000))


async def test_a_finished_or_missing_buyback_sells_at_once():
    from memebot.models import MarketSnapshot

    ex = Config().exits_for("boost")
    pos = Position(mint="M", symbol="M", strategy="boost", stage=Stage.MIGRATED, opened_at=NOW, entry_price_usd=1.0,
                   entry_sol=0.07, tokens=100.0, remaining_tokens=100.0, high_price_usd=1.0)
    pos.migrated_at = NOW
    assert decide_exit(pos, 1.3, ex, NOW + 60) is None                    # buyback running: hold for 300 s
    pos.boost_mode = "NONE"
    assert decide_exit(pos, 1.3, ex, NOW + 10) is None                     # too soon to trust a NONE
    assert decide_exit(pos, 1.3, ex, NOW + 25) is None                     # a stale pre-graduation NONE (Oct 6)
    assert "not coming" in decide_exit(pos, 1.3, ex, NOW + 65).reason
    pos.boost_mode = "COMPLETED"
    d = decide_exit(pos, 1.3, ex, NOW + 200)
    assert d.boost and "finished" in d.reason

    eng = boost_engine([10.0] * 20)
    eng.cfg.exit_overrides.boost.update(sell_when_boost_done=True)
    await eng.boost_once()
    [p] = eng.portfolio.open_positions()
    p.stage, p.migrated_at = Stage.MIGRATED, eng.clock.now()

    class Api(FakeScanApi):
        async def coin(self, mint):
            return {"mint": mint, "boost_mode": "COMPLETED", "complete": True}

    eng.boost_api = Api([])
    eng.clock.advance(120)
    assert await eng.boost_mode_once() == 1 and p.boost_mode == "COMPLETED"
    assert any("buyback COMPLETED" in r["message"] for r in eng.store.query("SELECT message FROM events"))
    assert eng.shadow.trades[-1].features["boost_mode_seen"] == {"COMPLETED": 120.0}
    snap = MarketSnapshot(mint=p.mint, ts=eng.clock.now(), price_usd=p.entry_price_usd * 1.2, sol_price_usd=117.0,
                          sources=["dexscreener"])
    await eng._manage_position(p, snap, eng.clock.now())
    assert not p.is_open and "buyback finished" in p.exit_reason


async def test_buys_record_where_they_were_decided_and_filled():
    eng = boost_engine([10.0] * 20)
    await eng.boost_once()
    f = eng.shadow.trades[-1].features
    assert 0.55 < f["buy_decided_frac"] < 0.7 and f["buy_fill_frac"] >= f["buy_decided_frac"] * 0.99
    assert f["buy_delay_s"] == 0.0
    st = eng.shadow.trades[-1]
    st.entry_price = 0.62 * PUMP_GRADUATION_MCAP_SOL / 1e9
    line = eng.shadow.slippage_line(NOW)
    assert "1 BOOST buys: decided at" in line and "the shadow replay bought the same coins at 62.0%" in line
    # the curve read a few seconds after the buy (Ideas #192): a spike that had crashed by then
    f["price_5s_after_buy_frac"] = f["buy_fill_frac"] * 0.7
    line = eng.shadow.slippage_line(NOW)
    assert "5 s later the curve was -30.0% from the fill on average (1 of 1 had already dropped 10%+" in line


async def test_the_price_a_few_seconds_after_a_buy_is_recorded():
    from memebot.data.pool_price import CurvePrice

    eng = boost_engine([10.0] * 20)

    class Curves:
        async def curve_prices(self, mints):
            return {m: CurvePrice(0.5 * GRAD / 1e9, 60.0, False) for m in mints}

    eng.pool_prices = Curves()
    st = eng.shadow.record(trig("X", ts=NOW), traded=True)
    await eng._price_after_buy(st, "X", delay_s=0.0)
    assert st.features["price_5s_after_buy_frac"] == pytest.approx(0.5, abs=1e-3)


async def test_the_weekly_research_summary_comes_every_7_days():
    eng = boost_engine([10.0] * 20)
    sent = []

    class N:
        async def send(self, kind, text):
            sent.append((kind, text))

    eng.notifier = N()
    now = eng.clock.now()
    assert not await eng._maybe_weekly(now)                        # first call starts the clock
    assert not await eng._maybe_weekly(now + 3 * 86400)
    assert await eng._maybe_weekly(now + 7 * 86400)
    kind, text = sent[-1]
    assert kind == "weekly" and text.startswith("BOOST research, week to") and "this week:" in text
    assert "Ready for real money" in text and "Graduation model" in text or "graduation model" in text.lower()
    assert not await eng._maybe_weekly(now + 8 * 86400)


async def test_the_weekly_research_summary_reads_a_real_journal_from_its_worker_thread(tmp_path):
    cfg = old_levels(Config())
    cfg.strategies.migration.enabled = False
    clock = SimClock(start=NOW)
    store = Store(str(tmp_path / "j.db"))
    eng = Engine(cfg, FakeMarket(clock), PaperExecutor(cfg.paper, cfg.execution, clock=clock, sleep_for_latency=False),
                 store, clock=clock)
    eng.shadow = ShadowBook(cfg.strategies.boost, store, costs=CostModel(cfg.execution))
    for i in range(3):
        st = eng.shadow.record(trig(f"W{i}", ts=NOW + 6 * 86400), traded=True)
        st.exit_ts, st.ret_pct, st.reason = NOW + 6 * 86400 + 600, 10.0 * i, "test"
        eng.shadow.set_decision(st, "bought")
    sent = []

    class N:
        async def send(self, kind, text):
            sent.append((kind, text))

    eng.notifier = N()
    assert not await eng._maybe_weekly(NOW)                           # starts the clock
    assert await eng._maybe_weekly(NOW + 7 * 86400)                   # sqlite3 used to refuse the thread here
    kind, text = sent[-1]
    assert kind == "weekly" and "this week: 3 triggers watched, 3 bought by the rule; avg +10.0%" in text
    assert store.kv_get("weekly_research_at") == NOW + 7 * 86400     # the bot's own connection still works


def test_after_graduation_baseline_flags_a_market_that_starts_to_pay():
    from memebot.analysis.grad_baseline import baseline_line, baseline_trades
    from memebot.analysis.migration_curve import MigrationCurveRecorder

    store = Store(":memory:")
    MigrationCurveRecorder(store)
    rows = []
    for i in range(120):
        up = i % 4 != 0
        for m in range(0, 121):
            price = 1.0 if m <= 10 else (1.3 if up else (0.7 if m >= 30 else 1.0))
            rows.append((f"G{i}", NOW - 86400 + i * 60, m, NOW, price, 1.0))
    store.conn.executemany("INSERT INTO migration_curves VALUES (?,?,?,?,?,?)", rows)
    trades = baseline_trades(store, NOW - 7 * 86400)
    assert len(trades) == 120
    rets = sorted({round(r, 1) for _, r in trades})
    assert rets[0] < -30 and rets[-1] > 15            # a stop at the first minute below -25%, winners held 2 h
    line = baseline_line(store, NOW)
    assert "120 graduations" in line and "CHANGED" in line


class FakeAlarmRpc:
    """Largest accounts of one coin, with balances that the test changes."""

    def __init__(self, mint, holders):
        from solders.keypair import Keypair

        from memebot.data.solana_rpc import pump_bonding_curve

        self.owner = {"ACC_CURVE": pump_bonding_curve("So11111111111111111111111111111111111111112")}  # a PDA
        self.bal = {"ACC_CURVE": 300_000_000 * 10**6}
        for i, amt in enumerate(holders):
            self.owner[f"ACC{i}"] = str(Keypair().pubkey())
            self.bal[f"ACC{i}"] = amt * 10**6

    async def get_largest_accounts(self, mint):
        return [{"address": a} for a in sorted(self.bal, key=lambda a: -self.bal[a])]

    async def get_multiple_accounts_parsed(self, addrs):
        return [None if self.bal.get(a) is None else
                {"data": {"parsed": {"info": {"owner": self.owner[a], "tokenAmount": {"amount": str(self.bal[a])}}}}}
                for a in addrs]


async def test_insider_alarm_fires_once_the_biggest_holders_sell_a_tenth():
    from memebot.strategy.insider_alarm import InsiderAlarm

    rpc = FakeAlarmRpc("So11111111111111111111111111111111111111112", [60_000_000, 30_000_000, 10_000_000])
    alarm = InsiderAlarm(rpc, share=0.10)
    w = await alarm.arm("So11111111111111111111111111111111111111112", NOW)
    assert w is not None and "ACC_CURVE" not in w.accounts and w.total == 100_000_000 * 10**6   # curve left out
    assert not (await alarm.check(w.mint)).fired
    rpc.bal["ACC1"] = 25_000_000 * 10**6          # 5% of their bag
    assert not (await alarm.check(w.mint)).fired
    rpc.bal["ACC2"] = None                         # an account closed: everything left it (another 10%)
    w = await alarm.check(w.mint)
    assert w.fired and w.sold_share == pytest.approx(0.15)
    small = InsiderAlarm(FakeAlarmRpc("So11111111111111111111111111111111111111112", [1_000_000]), min_supply_pct=5.0)
    assert await small.arm("So11111111111111111111111111111111111111112", NOW) is None   # too small to mean anything


async def test_engine_sells_a_boost_coin_on_the_curve_when_its_insiders_sell():
    import asyncio

    from memebot.data.pool_price import CurvePrice
    from memebot.strategy.boost import GRAD_PRICE_SOL
    from memebot.strategy.insider_alarm import InsiderAlarm

    class Prices:
        px = 0.8 * GRAD_PRICE_SOL

        async def curve_prices(self, mints):
            return {m: CurvePrice(self.px, 100.0, False) for m in mints}

        def forget(self, mint):
            pass

    eng = boost_engine([10.0] * 20)
    rpc = FakeAlarmRpc("NEW", [80_000_000, 40_000_000])
    eng.insider_alarm = InsiderAlarm(rpc)
    eng.pool_prices = Prices()
    assert await eng.boost_once() == 1
    while eng._bg_tasks:
        await asyncio.gather(*list(eng._bg_tasks))
    st = eng.shadow.trades[-1]
    assert "NEW" in eng.insider_alarm.watches and st.features["insider_watch_pct"] == 12.0
    assert await eng.insider_alarm_once() == 0 and eng.portfolio.open_positions()
    rpc.bal["ACC0"] = 60_000_000 * 10**6           # the top holder sold a quarter: 17% of the group's bag
    # watch mode (the default): recorded, not sold
    assert await eng.insider_alarm_once() == 0 and eng.portfolio.open_positions()
    assert st.features["alarm_at_s"] == 0.0 and st.features["alarm_px_frac"] == 0.8 and "alarm120_at_s" not in st.features
    eng.clock.advance(130)
    assert await eng.insider_alarm_once() == 0
    assert st.features["alarm120_at_s"] == 130.0 and "NEW" not in eng.insider_alarm.watches   # both recorded: done
    # sell mode
    eng.cfg.strategies.boost.insider_alarm = True
    await eng._arm_insider_alarm("NEW", "NEW", st, eng.clock.now())
    rpc.bal["ACC1"] = 20_000_000 * 10**6
    assert await eng.insider_alarm_once() == 1
    assert not eng.portfolio.open_positions() and "NEW" not in eng.insider_alarm.watches
    closed = eng.portfolio.closed[-1]
    assert "insiders sold 20%" in closed.exit_reason and st.features["insider_alarm_share"] == 0.2   # re-armed at 100M
    st.exit_ts, st.ret_pct, st.reason = NOW + 600, -88.0, "2 h on the curve"   # what holding would have made
    st.entry_price = 0.85 * GRAD_PRICE_SOL
    eng.shadow.costs = SideCosts.from_model(CostModel(Config().execution), 0.07)
    line = eng.shadow.alarm_line(eng.store.closed_positions())
    assert "sold 1 paper trades" in line and "holding: -88.0%" in line and "saved" in line
    assert "at once: would have fired on 1 of 1 watched trades" in line


async def test_the_boost_farmer_crowd_is_recorded_at_the_buy_point():
    class Api:
        def __init__(self, rows):
            self.rows = rows

        async def trades_before(self, mint, before, pages):
            return self.rows, True

    store = Store(":memory:")
    book = ShadowBook(old_levels(Config()).strategies.boost, store)
    # a farmer bot that bought late on three earlier coins
    for i, m in enumerate(("A", "B", "C")):
        store.late_buyers_put(m, NOW - 3600 + i, ["FARMER", f"retail{i}"])
    rows = [[NOW - 60, "FARMER", True, 3.0, 1.0], [NOW - 30, "NEWBIE", True, 1.0, 1.0],
            [NOW - 20, "SELLER", False, 5.0, 1.0], [NOW - 400, "OLD", True, 9.0, 1.0]]   # too early: left out
    book._record_api = Api(rows)
    st = book.record(trig("NEWCOIN"), traded=False)
    assert await book.crowd_at_buy(st, NOW)
    assert st.features["crowd_buyers"] == 2 and st.features["crowd_known"] == 1 and st.features["farm_share"] == 75.0
    assert store.late_buyer_counts(["FARMER", "NEWBIE"], NOW + 1, "OTHER") == {"FARMER": 4, "NEWBIE": 1}
    assert not await book.crowd_at_buy(st, NOW + 5)   # once per trigger


def _global_config(boost_enabled: bool, buyback_bps: int = 5000) -> bytes:
    import struct

    from memebot.data.pumpswap_config import DISCRIMINATOR

    raw = bytearray(949)
    raw[:8] = DISCRIMINATOR
    struct.pack_into("<Q", raw, 40, 20)       # lp fee
    struct.pack_into("<Q", raw, 48, 5)        # protocol fee
    struct.pack_into("<Q", raw, 313, 5)       # coin creator fee
    struct.pack_into("<Q", raw, 899, buyback_bps)
    raw[939] = int(boost_enabled)
    return bytes(raw)


def test_pumpswap_config_decodes_the_boost_switch():
    from memebot.data.pumpswap_config import decode_config, global_config_address

    conf = decode_config(_global_config(True))
    assert conf == {"lp_fee_bps": 20, "protocol_fee_bps": 5, "coin_creator_fee_bps": 5, "buyback_bps": 5000,
                    "boost_enabled": True}
    assert decode_config(b"\x00" * 949) is None and decode_config(_global_config(True)[:100]) is None
    assert global_config_address() == "ADyA8hdefvWN2dbGGWFotbzWxrAvLW83WG6QCVXvJKqw"   # the live account


async def test_the_boost_watchdog_alerts_and_stops_buying_when_the_buyback_is_switched_off():
    import base64

    eng = boost_engine([10.0] * 20)
    sent = []

    class Notifier:
        async def send(self, kind, text):
            sent.append((kind, text))

    class Rpc:
        raw = _global_config(True)

        async def call(self, method, params):
            return {"value": {"data": [base64.b64encode(self.raw).decode(), "base64"]}}

    class Pools:
        rpc = Rpc()

    eng.notifier, eng.pool_prices = Notifier(), Pools()
    assert await eng.boost_watch_once() is False and not sent          # first read: remembered, no alert
    assert await eng.boost_watch_once() is False                        # unchanged
    Pools.rpc.raw = _global_config(False)
    assert await eng.boost_watch_once() is True
    assert sent and "boost_enabled True -> False" in sent[0][1] and "BOOST stops buying" in sent[0][1]
    ok, why = eng._boost_can_buy(NOW)
    assert not ok and "switched off on-chain" in why                    # even in paper
    Pools.rpc.raw = _global_config(True)
    assert await eng.boost_watch_once() is True and eng._boost_can_buy(NOW)[0]


def _gp():
    from memebot.strategy.boost import GRAD_PRICE_SOL

    return GRAD_PRICE_SOL


def _curve_trade(ts, wallet, buy, sol, frac):
    from memebot.strategy.boost import GRAD_PRICE_SOL

    return [ts, wallet, buy, sol, sol / (frac * GRAD_PRICE_SOL), frac * GRAD_PRICE_SOL]


def test_climb_features_name_how_a_coin_reached_85_percent():
    from memebot.strategy.boost import climb_features

    start = [_curve_trade(NOW - 300, "EARLY", True, 2.0, 0.70)]
    # one wallet does most of the buying from 75% to 85%, in big buys, two wallets in the same second
    pushed = start + [_curve_trade(NOW - 60, "WHALE", True, 3.0, 0.78), _curve_trade(NOW - 40, "WHALE", True, 3.0, 0.82),
                      _curve_trade(NOW - 40, "RETAIL", True, 1.0, 0.83), _curve_trade(NOW - 30, "RETAIL", False, 0.5, 0.82),
                      _curve_trade(NOW - 20, "WHALE", True, 2.0, 0.86)]
    f = climb_features(pushed)
    assert f["climb_type"] == "one wallet" and f["climb_seen"] and f["climb_s"] == 280.0
    assert f["climb_buyers"] == 2 and f["climb_top1_pct"] == round(8 / 9 * 100, 1) and f["climb_bundle"] == 2
    assert f["climb_avg_buy"] == 2.25 and f["climb_sell_pct"] == round(0.5 / 9.5 * 100, 1)
    small = start + [_curve_trade(NOW - 60 + i, f"W{i}", True, 0.2, 0.76 + i * 0.01) for i in range(10)]
    assert climb_features(small)["climb_type"] == "small buys"
    crowd = start + [_curve_trade(NOW - 60 + i, f"W{i}", True, 1.0, 0.76 + i * 0.01) for i in range(10)]
    assert climb_features(crowd)["climb_type"] == "the rest"
    assert climb_features(start) == {}                                  # never at 85% in these trades
    launch = [[NOW - 5, "DEV", True, 79.0, 79.0 / (0.25 * _gp())], _curve_trade(NOW - 5, "X", True, 0.44, 0.90)]
    lf = climb_features(launch)
    assert lf["climb_type"] == "one-buy launch" and lf["climb_start_sol"] == 79.0 and lf["climb_avg_buy"] == 0.44
    no_start = climb_features(crowd[1:])                               # the page starts above 75%
    assert not no_start["climb_seen"] and "climb_s" not in no_start


async def test_the_climb_is_recorded_once_and_the_report_groups_trades_by_it():
    class Api:
        def __init__(self):
            self.calls = []

        async def trades_before(self, mint, before, pages):
            self.calls.append(before)
            return [_curve_trade(NOW - 100, "A", True, 1.0, 0.70),
                    _curve_trade(NOW - 50, "B", True, 0.1, 0.80), _curve_trade(NOW - 40, "C", True, 0.1, 0.86)], True

    book = closed_book([])
    book._record_api = api = Api()
    st = book.record(trig("CLIMB"), traded=True)
    assert await book.climb_at_buy(st, NOW - 30)
    assert api.calls == [NOW - 29] and st.features["climb_type"] == "small buys"
    assert not await book.climb_at_buy(st, NOW - 30)                    # once per trigger
    busy = book.record(trig("BUSY"), traded=True)

    class BusyApi:                                    # the first page is all post-crossing trades
        def __init__(self):
            self.pages = []

        async def trades_before(self, mint, before, pages):
            self.pages.append(pages)
            after = [_curve_trade(NOW - 20 + i * 0.1, f"X{i}", True, 0.5, 0.86) for i in range(100)]
            start = [_curve_trade(NOW - 100, "A", True, 1.0, 0.70), _curve_trade(NOW - 50, "B", True, 1.0, 0.80),
                     _curve_trade(NOW - 40, "C", True, 1.0, 0.86)]
            return (after, False) if pages == 1 else (start + after, False)

    book._record_api = busy_api = BusyApi()
    assert await book.climb_at_buy(busy, NOW)
    assert busy_api.pages == [1, 3] and busy.features["climb_seen"] and busy.features["climb_avg_buy"] == 1.0
    st.exit_ts, st.ret_pct, st.reason, st.graduated_at = NOW + 600, -90.0, "time stop", None
    other = book.record(trig("OTHER"), traded=True)
    other.exit_ts, other.ret_pct, other.reason, other.graduated_at = NOW + 600, 30.0, "sold into BOOST", NOW + 60
    other.features["climb_type"] = "the rest"
    text = "\n".join(book.breakdown(NOW + 700))
    assert "by how it climbed to 85% (#198): small buys -90% (1, 0% graduated), the rest +30% (1, 100% graduated)" in text


def test_entry_rules_replay_on_our_own_price_paths():
    from memebot.strategy.boost import GRAD_PRICE_SOL, entry_rules_on_path

    gp = GRAD_PRICE_SOL
    # a spike to 90% that crashes at once, then a real climb that holds 86-88% until graduation at +300 s
    spike = [[s, 0.80 * gp] for s in range(0, 20)] + [[20, 0.90 * gp], [22, 0.60 * gp]] \
        + [[s, 0.60 * gp] for s in range(23, 100)] + [[s, 0.87 * gp] for s in range(100, 300)]
    # the shadow bought at 87% at +100 and made +20%
    res = entry_rules_on_path(spike, NOW, NOW + 300, NOW + 100, 0.87 * gp, 20.0)
    assert res["first sight"] == pytest.approx((1.20 * 0.87 / 0.60 - 1) * 100)   # filled in the crash at 60%
    assert res["look again at +15 s"] == pytest.approx(20.0)     # at +35 s it was at 60%, at +95 s too, +155 s 87%
    assert res["minute close"] == pytest.approx(20.0)            # the minute ending at +120 closed at 87%
    # graduating before any look: the look and the minute close never buy
    fast = [[0, 0.80 * gp], [5, 0.86 * gp], [8, 0.95 * gp], [19, 0.99 * gp]]
    res = entry_rules_on_path(fast, NOW, NOW + 20, NOW + 5, 0.86 * gp, 50.0)
    assert res["first sight"] is not None and res["look again at +15 s"] is None and res["minute close"] is None
    assert entry_rules_on_path([[0, 0.9 * gp]], NOW, None, NOW, 0.9 * gp, 5.0) is None   # already above at the start
    # a jackpot that graduates 5 s after the touch (#219): only a real-time feed's 1 s buy gets in
    res = entry_rules_on_path(fast, NOW, NOW + 10, NOW + 5, 0.86 * gp, 200.0)
    assert res["first sight"] is None and res["first sight in 1 s"] == pytest.approx(200.0)   # filled at 86% at +6 s


def test_the_report_compares_entry_rules_on_stored_paths():
    from memebot.strategy.boost import GRAD_PRICE_SOL

    gp = GRAD_PRICE_SOL
    book = ShadowBook(old_levels(Config()).strategies.boost, Store(":memory:"))
    for i in range(6):
        st = book.record(trig(f"P{i}", ts=NOW), traded=True)
        st.exit_ts, st.ret_pct, st.reason, st.graduated_at = NOW + 400, 10.0, "sold into BOOST", NOW + 300
        st.entry_ts, st.entry_price = NOW + 100, 0.87 * gp
        book.store.path_put(st.mint, NOW, {"t0": NOW, "path": [[s, 0.80 * gp] for s in range(0, 100)]
                                           + [[s, 0.87 * gp] for s in range(100, 300)]})
    lines = book.entry_rule_lines(NOW + 500)
    assert "entry rules on 6 of our own shadow trades" in lines[0]
    assert any(x.strip().startswith("look again at +15 s") and "bought 6" in x and "jackpots (3x+) 0" in x
               for x in lines)
    assert any(x.strip().startswith("first sight in 1 s") for x in lines)


async def test_triggers_only_the_first_touch_bought_get_an_early_path_for_the_entry_rules():
    from memebot.strategy.boost import GRAD_PRICE_SOL

    gp = GRAD_PRICE_SOL
    store = Store(":memory:")
    cfg = Config().strategies.boost
    t = trig("SPIKE")
    # a spike to 90% at +20 s that crashes and never comes back: the look (and the shadow) never buy it
    rows = [[NOW + s, "A", True, 1.0, 1.0, 0.80 * gp] for s in range(0, 20)] + [[NOW + 20, "B", True, 1.0, 1.0, 0.90 * gp]] \
        + [[NOW + s, "C", False, 1.0, 1.0, 0.30 * gp] for s in range(22, 400)]
    api = FakePathApi(rows)
    book = ShadowBook(cfg, store, api, CostModel(Config().execution))
    st = book.record(t, traded=False)
    st.no_entry, st.graduated_at = True, None
    st.touch = {"ret": -65.0, "entry_ts": NOW + 30, "entry_px": 0.85 * 1.03 * gp, "exit_ts": NOW + 7230}
    assert await book.paths_once(NOW + 7400) == 0                                # no tick replay: never bought
    assert api.path_calls == [("SPIKE", NOW + 30 - 180, NOW + 30 + 900)]
    assert st.tick_reason == "first 15 minutes only (for the entry rules)"
    assert await book.paths_once(NOW + 7500) == 0 and len(api.path_calls) == 1   # once
    for i in range(4):                                                           # and a few ordinary ones
        o = book.record(trig(f"OK{i}"), traded=True)
        o.exit_ts, o.ret_pct, o.reason, o.graduated_at = NOW + 400, 10.0, "sold into BOOST", NOW + 300
        o.entry_ts, o.entry_price = NOW + 100, 0.87 * gp
        store.path_put(o.mint, NOW, {"t0": NOW, "path": [[s, 0.80 * gp] for s in range(0, 100)]
                                     + [[s, 0.87 * gp] for s in range(100, 300)]})
    lines = book.entry_rule_lines(NOW + 7500)
    first = next(x for x in lines if x.strip().startswith("first sight"))
    look = next(x for x in lines if x.strip().startswith("look again"))
    assert "bought 5" in first and "bought 4" in look                          # the spike is first sight's alone


async def test_a_climb_made_of_small_buys_is_not_bought():
    class ClimbApi:
        async def trades_before(self, mint, before, pages):
            size = 0.1 if mint == "SMALL" else 1.0
            return [_curve_trade(before - 100, "A", True, 2.0, 0.70)] + [
                _curve_trade(before - 60 + i, f"W{i}", True, size, 0.76 + i * 0.01) for i in range(10)], True

    cfg = Config()
    cfg.strategies.boost.min_climb_avg_buy_sol = 0.3   # the skip, off by default since Oct 13 (#203)
    cfg.strategies.migration.enabled = False
    cfg.paper.fail_rate, cfg.paper.extra_slippage_bps = 0.0, 0
    clock = SimClock(start=NOW)
    eng = Engine(cfg, FakeMarket(clock), PaperExecutor(cfg.paper, cfg.execution, clock=clock, sleep_for_latency=False),
                 Store(":memory:"), clock=clock)
    assert cfg.strategies.boost.record_trigger_context
    eng.boost_scanner = BoostScanner(cfg.strategies.boost)
    eng.shadow = healthy_book(NOW)
    eng.shadow.cfg = cfg.strategies.boost
    eng.shadow._record_api = ClimbApi()
    eng.boost_api = FakeScanApi([coin("SMALL", frac=0.88, now=NOW), coin("REAL", frac=0.87, now=NOW)])
    assert await eng.boost_once() == 0
    clock.advance(16)
    eng.boost_api = FakeScanApi([coin("SMALL", frac=0.89, now=NOW), coin("REAL", frac=0.89, now=NOW)])
    assert await eng.boost_once() == 1
    assert [p.mint for p in eng.portfolio.open_positions()] == ["REAL"]
    small = next(t for t in eng.shadow.trades if t.mint == "SMALL")
    assert small.decision == "small-buy climb" and small.features["climb_avg_buy"] == 0.1
    real = next(t for t in eng.shadow.trades if t.mint == "REAL")
    assert real.decision == "bought" and real.features["climb_type"] == "the rest"


async def test_the_climb_read_uses_the_fast_client_and_a_slow_one_never_blocks_the_buy(monkeypatch):
    import asyncio

    import memebot.engine as engine_mod

    class Api:
        def __init__(self, delay=0.0, size=0.1):
            self.calls, self.delay, self.size = 0, delay, size

        async def trades_before(self, mint, before, pages):
            self.calls += 1
            await asyncio.sleep(self.delay)
            return [_curve_trade(before - 100, "A", True, 2.0, 0.70)] + [
                _curve_trade(before - 60 + i, f"W{i}", True, self.size, 0.76 + i * 0.01) for i in range(10)], True

    book = closed_book([])
    book.api, book._record_api = fast, slow = Api(), Api()
    assert await book.climb_at_buy(book.record(trig("F1"), traded=True), NOW)
    assert fast.calls == 1 and slow.calls == 0
    # an answer slower than the timeout: the bot buys without it
    monkeypatch.setattr(engine_mod, "CLIMB_READ_TIMEOUT_S", 0.05)
    cfg = Config()
    cfg.strategies.boost.min_climb_avg_buy_sol = 0.3   # the skip on (off by default since Oct 13)
    cfg.strategies.migration.enabled = False
    cfg.paper.fail_rate, cfg.paper.extra_slippage_bps = 0.0, 0
    clock = SimClock(start=NOW)
    eng = Engine(cfg, FakeMarket(clock), PaperExecutor(cfg.paper, cfg.execution, clock=clock, sleep_for_latency=False),
                 Store(":memory:"), clock=clock)
    eng.boost_scanner = BoostScanner(cfg.strategies.boost)
    eng.shadow = healthy_book(NOW)
    eng.shadow.cfg = cfg.strategies.boost
    eng.shadow._record_api = Api(delay=1.0)                    # would say "small buys", but too late
    eng.boost_api = FakeScanApi([coin("SLOW", frac=0.88, now=NOW)])
    assert await eng.boost_once() == 0
    clock.advance(16)
    assert await eng.boost_once() == 1
    assert eng.shadow.trades[-1].features["climb_read"] == "timeout"   # bought blind, and the data says so


async def test_a_failed_climb_read_is_recorded_and_counted_in_the_scorecard():
    class BrokenApi:
        async def trades_before(self, mint, before, pages):
            raise RuntimeError("HTTP 429")

    cfg = Config()
    cfg.strategies.boost.min_climb_avg_buy_sol = 0.3   # the skip on (off by default since Oct 13)
    cfg.strategies.migration.enabled = False
    cfg.paper.fail_rate, cfg.paper.extra_slippage_bps = 0.0, 0
    clock = SimClock(start=NOW)
    eng = Engine(cfg, FakeMarket(clock), PaperExecutor(cfg.paper, cfg.execution, clock=clock, sleep_for_latency=False),
                 Store(":memory:"), clock=clock)
    eng.boost_scanner = BoostScanner(cfg.strategies.boost)
    eng.shadow = healthy_book(NOW)
    eng.shadow.cfg = cfg.strategies.boost
    eng.shadow._record_api = BrokenApi()
    eng.boost_api = FakeScanApi([coin("BLIND", frac=0.88, now=NOW), coin("SEEN", frac=0.88, now=NOW)])
    assert await eng.boost_once() == 0
    clock.advance(16)
    eng.shadow.trades[-1].features["climb_type"] = "the rest"         # SEEN's climb is in already
    assert await eng.boost_once() == 2
    blind, seen = eng.shadow.trades[-2:]
    assert blind.features["climb_read"] == "failed" and "climb_read" not in seen.features
    for st in (blind, seen):
        st.exit_ts, st.ret_pct, st.reason = NOW + 600, 10.0, "test"
    text = "\n".join(eng.shadow.scorecard(NOW + 700))
    assert "bought without the climb read (no small-buy check): 1 of 2 buys (0 timed out, 1 failed)" in text


async def test_the_scorecard_puts_the_fast_numbers_next_to_the_history():
    from memebot.notify.telegram_bot import TelegramCommander

    book = ShadowBook(Config().strategies.boost.model_copy(update={"min_climb_avg_buy_sol": 0.3}), Store(":memory:"))
    assert "no shadow trades closed" in book.scorecard(NOW)[0]
    for i, (ret, grad, small) in enumerate([(20.0, True, False), (-10.0, True, False), (250.0, True, False),
                                            (-88.0, False, False), (-60.0, False, True)]):
        st = book.record(trig(f"S{i}", ts=NOW - 3600), traded=True)
        st.exit_ts, st.ret_pct, st.reason = NOW - 60, ret, "test"
        st.graduated_at = NOW - 600 if grad else None
        if small:
            st.decision = "small-buy climb"
    text = "\n".join(book.scorecard(NOW))
    assert "4 trades: average +43.0%, typical +5.0%, without the best one -26.0%" in text
    assert "graduated after the buy: 75%" in text and "jackpots (3x or more): 1 (25.0 per 100)" in text
    assert "small-buy climbs skipped: 1, graduated 0%, they averaged -60% (typical -60%)" in text
    assert "1 so far" in text and "Verdict: too early" in text
    eng = boost_engine([10.0] * 20)
    tg = TelegramCommander("TOKEN", "42", eng)
    assert (await tg.handle("/scorecard")).startswith("BOOST scorecard")
    await tg.close()


async def test_boost_size_ignores_the_market_regime_unless_asked():
    eng = boost_engine([10.0] * 20)
    eng.regime.state.multiplier = 0.25                                # a "cold" market
    assert await eng.boost_once() == 1
    full = eng.portfolio.open_positions()[0].entry_sol
    eng2 = boost_engine([10.0] * 20)
    eng2.cfg.strategies.boost.regime_sizing = True
    eng2.regime.state.multiplier = 0.25
    assert await eng2.boost_once() == 1
    assert eng2.portfolio.open_positions()[0].entry_sol == pytest.approx(full * 0.25, rel=0.05)


def test_the_report_says_whether_our_coins_got_the_boost_in_their_pool():
    book = closed_book([])
    for i, v in enumerate((17.585, 17.585, 0.0)):
        st = book.record(trig(f"V{i}", ts=NOW - 3600), traded=True)
        st.exit_ts, st.ret_pct, st.reason, st.graduated_at = NOW - 60, 5.0, "sold into BOOST", NOW - 400
        st.features["pool_virtual_sol"] = v
    text = "\n".join(book.breakdown(NOW))
    assert "BOOST in the pool after graduation: 2 of 3 held coins had virtual SOL (avg 17.6 SOL)" in text
    assert "coins without it had no BOOST" in text


def test_exit_timing_compares_other_sale_times_on_stored_paths():
    from memebot.strategy.boost import GRAD_PRICE_SOL

    gp = GRAD_PRICE_SOL
    book = ShadowBook(old_levels(Config()).strategies.boost, Store(":memory:"), exit_after_s=300.0)
    for i in range(6):
        st = book.record(trig(f"X{i}", ts=NOW), traded=True)
        st.graduated_at, st.exit_ts, st.ret_pct, st.reason = NOW + 100, NOW + 400, 10.0, "sold into BOOST"
        # the price climbs with the buyback to +300 s after graduation, then drops 10% as the farmers sell
        path = [[s, gp * (1.0 + 0.002 * max(0, s - 100))] for s in range(0, 406)]   # sale at +302 s = second 402
        path += [[s, gp * 1.61 * 0.9] for s in range(406, 520)]
        book.store.path_put(st.mint, NOW, {"t0": NOW, "path": path})
    line = book.exit_timing_line(NOW + 1000)
    assert line and "on 6 of our own coins" in line
    assert "360 s -" in line and "240 s -" in line         # both earlier (lower) and later (after the drop) lose
    assert "30 s -" in line                                 # the early sales (#261) are in the line too
    assert "30 s unless 1.1x+" in line and "15 s unless 1.1x+" in line   # the hybrid (#265), judged at 30 s and 15 s


def test_steady_line_splits_our_buys_by_how_far_they_were_under_their_high_at_the_buy():
    from memebot.strategy.boost import GRAD_PRICE_SOL, off_high_pct

    gp = GRAD_PRICE_SOL
    book = ShadowBook(old_levels(Config()).strategies.boost, Store(":memory:"), exit_after_s=300.0)
    for i in range(12):
        steady = i < 6
        st = book.record(trig(f"S{i}", ts=NOW), traded=True)
        st.entry_ts, st.exit_ts, st.reason = NOW + 600, NOW + 1200, "sold into BOOST"
        st.ret_pct = 20.0 if steady else -10.0
        st.graduated_at = NOW + 900 if steady or i < 10 else None   # two choppy coins never graduate
        # steady: a climb to 0.9 at the buy; choppy: up to 0.95 twenty minutes earlier, back to 0.88 at the buy
        # (7% under its 30-minute high): 1-minute candles (t, o, h, l, c), as the resolver reads them
        closes = [gp * (0.6 + 0.3 * m / 30) for m in range(31)] if steady else \
            [gp * (0.95 if 8 <= m < 12 else 0.88) for m in range(31)]
        candles = [(NOW + 600 - 1800 + 60 * m, c, c, c, c) for m, c in enumerate(closes)]
        off = off_high_pct(candles, NOW + 600)
        assert (off == 0.0) if steady else (off == pytest.approx(7.37, abs=0.01))
        # the minute that starts at the buy closes after it: a jump there must not change the reading (lookahead)
        late = candles + [(NOW + 600, gp, gp * 1.5, gp, gp * 1.5)]
        assert off_high_pct(late, NOW + 600) == off
        assert off_high_pct(candles, NOW + 600, entry_px=closes[-2] * 0.9) == pytest.approx(
            (1 - closes[-2] * 0.9 / max(closes[:-1])) * 100, abs=0.01)                # the price at the buy itself
        st.features["off_high_pre_pct"] = off
    line = book.steady_line(NOW + 2000)
    assert line and "steady 6: +20.0% a trade" in line and "100% graduated" in line
    assert "choppy 6: -10.0% a trade" in line and "67% graduated" in line
    # a 3-minute price path alone (what the first version measured) no longer counts: no feature, no line
    book.trades[0].features.pop("off_high_pre_pct")
    assert "steady 5" in book.steady_line(NOW + 2000)
    assert off_high_pct(candles[-3:], NOW + 600) is None


def test_scorecard_verdict_flags_a_broken_run_and_reads_graduation_against_break_even():
    from memebot.strategy.boost import failfast_cuts, middle_mean

    assert failfast_cuts(49) is None and failfast_cuts(50) == (-37.4, 0.64)
    assert failfast_cuts(1000) == (-26.0, 0.72) and -33.8 < failfast_cuts(90)[0] < -32.6
    assert middle_mean([1000.0] + [0.0] * 8 + [-1000.0]) == 0.0

    def verdict(n_grad, n_lost, grad_ret=5.0):
        book = ShadowBook(Config().strategies.boost, Store(":memory:"))
        for i in range(n_grad + n_lost):
            st = book.record(trig(f"V{i}", ts=NOW - 3600), traded=True)
            st.exit_ts, st.reason = NOW - 60, "test"
            st.ret_pct, st.graduated_at = (grad_ret, NOW - 600) if i < n_grad else (-90.0, None)
        return book.scorecard(NOW)[-1]

    assert "too early" in verdict(40, 5)
    # the bar comes from the trades' own winners and losers: s x graduates + (1 - s) x (-90%) = 0
    assert "nothing looks broken, and 92% graduating is above the ~75%" in verdict(110, 10, grad_ret=30.0)
    assert "too close to call" in verdict(110, 10)                     # 92% vs the ~95% that +5% winners need
    assert "too close to call" in verdict(48, 12, grad_ret=22.5)       # 80% vs ~80%
    assert "below the ~82%" in verdict(140, 60, grad_ret=20.0)         # 70%, not broken, but losing
    v = verdict(30, 30)                                                 # 50% graduate
    assert "something looks broken: only 50% graduated (under 65%)" in v
    # with costs, the graduation line also gives the bar at audited costs (#268): lower, since the book reads low
    book = ShadowBook(Config().strategies.boost, Store(":memory:"), costs=CostModel(Config().execution))
    for i in range(60):
        st = book.record(trig(f"A{i}", ts=NOW - 3600), traded=True)
        st.exit_ts, st.reason = NOW - 60, "test"
        st.ret_pct, st.graduated_at = (20.0, NOW - 600) if i < 50 else (-80.0, None)
    line = next(x for x in book.scorecard(NOW) if x.startswith("  graduated after the buy"))
    book_bar = int(line.split("about ")[1].split("%")[0])
    audited = int(line.split("~")[1].split("% at audited costs")[0])
    assert book_bar == 80 and 74 <= audited < book_bar                # 80 / (80 + 20) vs a few points lower


def test_dead_coin_sale_waits_out_a_dip_but_sells_a_crash_that_stays_down():
    from memebot.strategy.boost import dead_coin_sale

    entry = 1.0
    dip = [[s, 1.0] for s in range(0, 10)] + [[10, 0.65], [11, 0.66], [12, 0.68], [13, 0.9]] + [[s, 1.1] for s in range(14, 40)]
    assert dead_coin_sale(dip, 0.0, 0.0, entry, until=40.0) is None              # 3 s below the line, then back
    crash = [[s, 1.0] for s in range(0, 10)] + [[s, 0.2] for s in range(10, 30)]
    t, px = dead_coin_sale(crash, 0.0, 0.0, entry, until=30.0)
    assert t == 10 + 5 + 2 and px == 0.2                                         # 5 s below, sold 2 s later
    dead = [[s, 1.0] for s in range(0, 10)] + [[10, 0.1]]                         # one dump, then nobody trades
    assert dead_coin_sale(dead, 0.0, 0.0, entry, until=7200.0) == (17.0, 0.1)
    assert dead_coin_sale(dead, 0.0, 0.0, entry, until=12.0) is None              # graduated (or ended) before 5 s
    assert dead_coin_sale(crash, 0.0, 25.0, entry, until=30.0) is None            # only after our entry


def test_dead_coin_line_measures_the_exit_on_our_own_paths():
    store = Store(":memory:")
    book = ShadowBook(Config().strategies.boost, store, costs=CostModel(Config().execution))
    for i in range(6):
        st = book.record(trig(f"G{i}", ts=NOW - 3600), traded=True)
        st.entry_ts, st.entry_price, st.exit_ts, st.ret_pct, st.reason = NOW - 3590, 1e-7, NOW - 3000, 10.0, "sold into BOOST"
        st.graduated_at = NOW - 3300
        if i < 3:   # a graduate's path that dips 10% and recovers: never sold
            store.path_put(st.mint, st.ts, {"t0": st.ts, "path": [[s, 1e-7 * (0.9 if 20 < s < 40 else 1.0)]
                                                                  for s in range(0, 300)]})
    st = book.record(trig("DEAD", ts=NOW - 3600), traded=True)
    st.entry_ts, st.entry_price, st.exit_ts, st.ret_pct, st.reason = NOW - 3590, 1e-7, NOW - 60, -90.0, "time stop"
    store.path_put("DEAD", st.ts, {"t0": st.ts, "path": [[s, 1e-7] for s in range(0, 20)] + [[s, 0.4e-7] for s in range(20, 900)]})
    st2 = book.record(trig("NOPATH", ts=NOW - 3600), traded=True)
    st2.entry_ts, st2.entry_price, st2.exit_ts, st2.ret_pct, st2.reason = NOW - 3590, 1e-7, NOW - 60, -90.0, "time stop"
    line = book.dead_coin_line(NOW)
    assert "on 7 of our own trades" in line and "it would have sold 1, 0 of which graduated anyway" in line
    assert "1 coins that never graduated have no price path yet" in line
    gain = float(line.split("days): ")[1].split(" points")[0])
    assert gain > 0      # the dead coin sold near -60% instead of ending at -90%
    fast, slow = line.split("\n")
    assert "#217" in fast and "slot-minutes" not in fast
    # the slot rule (50% for 300 s): sold at 20 + 300 + 2 s, 3,278 s before the time stop's sale -> 54.6 min / 7 trades
    assert "sell once 50% below our entry for 300 s" in slow and "it would have sold 1, 0 of which" in slow
    assert "it frees 8 slot-minutes a trade" in slow


async def test_boost_buys_send_a_tight_slippage_limit_against_sandwiches():
    eng = boost_engine([10.0] * 20)
    seen = []
    real_buy = eng.executor.buy

    async def buy(req):
        seen.append(req.slippage_bps)
        return await real_buy(req)

    eng.executor.buy = buy
    assert await eng.boost_once() == 1
    assert seen == [eng.cfg.strategies.boost.buy_slippage_bps] == [800]   # not execution.curve_slippage_bps (1500)


def test_realistic_costs_rescore_shadow_trades_without_touching_the_book():
    from memebot.strategy.boost import SideCosts

    cm = CostModel(ExecutionConfig(router="auto", priority_fee_sol=0.0005))   # the book's costs before Oct 5
    book_costs = SideCosts.from_model(cm, 0.07, 150.0, 0.0002)
    real = SideCosts.realistic(cm, 0.07, 150.0)
    # #268: the fees as charged, no slippage padding (the replays' 2 s-late prices already carry the drift)
    assert 2.5 < real.round_trip_pct < 3.5 < 7.0 < book_costs.round_trip_pct < 8.5
    assert cm.exe.router == "auto"                                    # the bot's own settings are untouched
    assert abs(book_costs.renet(book_costs, 12.3, True) - 12.3) < 1e-9
    assert real.renet(book_costs, 0.0, True) > 4.0                    # a break-even trade in the book makes ~+5%
    book = ShadowBook(Config().strategies.boost, Store(":memory:"), costs=cm)
    for i, r in enumerate([0.0, 10.0, -5.0, 300.0, -88.0, 2.0]):
        st = book.record(trig(f"R{i}", ts=NOW - 3600), traded=True)
        st.exit_ts, st.ret_pct, st.reason = NOW - 60, r, "test"
        st.graduated_at = None if r == -88.0 else NOW - 600
    line = book.realistic_cost_line(NOW)
    assert "6 trades (0 second by second) average" in line and "round trip vs 7.6% in the book" in line
    book.trades[1].tick_ret_pct = 20.0                                 # the second-by-second result is preferred
    assert book.realistic_cost_line(NOW).split("average ")[1] != line.split("average ")[1]
    assert "(1 second by second)" in book.realistic_cost_line(NOW)


async def test_one_email_when_graduation_falls_under_break_even_and_one_when_it_recovers():
    eng = boost_engine([5.0] * 50)
    sent = []

    async def send(kind, msg):
        sent.append(msg)

    eng.notifier.send = send
    for i, st in enumerate(eng.shadow.trades):                       # 70% graduated: under the ~80% break-even
        st.graduated_at = st.exit_ts - 300 if i % 10 < 7 else None
    await eng._grad_watch(NOW)
    await eng._grad_watch(NOW + 60)                                  # once, not every check
    assert len(sent) == 1 and "only 70% of the last 50" in sent[0]
    for st in eng.shadow.trades:
        st.graduated_at = st.exit_ts - 300
    await eng._grad_watch(NOW + 120)
    assert len(sent) == 2 and "back to 100%" in sent[1]


async def test_one_email_when_the_pools_boost_changes_size_and_one_when_it_is_back():
    eng = boost_engine([5.0] * 10)
    sent = []

    async def send(kind, msg):
        sent.append(msg)

    eng.notifier.send = send
    trades = sorted(eng.shadow.trades, key=lambda t: t.ts)[-5:]
    for st, v in zip(trades, [17.585, 17.585, 12.0, 12.0, 0.0]):     # 3 of the last 5 pools off by 10%+
        st.features["pool_virtual_sol"] = v
    await eng._pool_boost_watch(NOW)
    await eng._pool_boost_watch(NOW + 60)
    assert len(sent) == 1 and "3 of the last 5" in sent[0] and "12.00, 12.00, 0.00" in sent[0]
    for st in trades:
        st.features["pool_virtual_sol"] = 17.585
    await eng._pool_boost_watch(NOW + 120)
    assert len(sent) == 2 and "back to 17.585" in sent[1]


async def test_audit_fixes_graduation_time_timed_sale_and_slippage():
    """Oct 6 audit: the 300 s clock starts at the pool's own graduation time; a BOOST coin past its sale with no
    price is sold anyway; only slippage failures widen slippage."""
    from datetime import datetime, timezone

    from memebot.engine import _slippage_failure

    eng = boost_engine([10.0] * 20)
    await eng.boost_once()
    [p] = eng.portfolio.open_positions()
    now = eng.clock.now()
    p.stage, p.migrated_at = Stage.MIGRATED, now          # noticed late, e.g. after a restart

    class Pools:
        async def pool(self, mint):
            return {"address": "POOL", "timestamp": datetime.fromtimestamp(now - 200, timezone.utc).isoformat()}
    eng.pumpswap = Pools()
    await eng._find_pool(p)
    assert p.migrated_at == pytest.approx(now - 200) and p.pair_address == "POOL"
    eng.clock.advance(110)                                  # 310 s after the real graduation, no price at all
    await eng._manage_position(p, None, eng.clock.now())
    assert not p.is_open and "without a fresh price" in p.exit_reason

    assert _slippage_failure("simulated transaction fails: {'InstructionError': [3, {'Custom': 6001}]}")
    assert _slippage_failure("price impact 9.1% too high")
    assert not _slippage_failure("confirmation timeout") and not _slippage_failure("unknown outcome: rpc down")
    assert not _slippage_failure("jupiter build: HTTP 429")


async def test_one_blocked_site_pauses_trading_but_not_the_on_chain_exits():
    from memebot.utils.net import NetHealth

    eng = boost_engine([10.0] * 20)
    net = NetHealth(clock=eng.clock.now)
    eng.net = net
    net.ok("rpc")
    for _ in range(2):
        net.fail("handshake operation timed out", "frontend-api-v3.pump.fun")
    eng.offline_since = eng.clock.now()
    assert not eng._sell_path_down()                         # pump.fun's API is slow; the RPC answers
    import httpx
    rpc_host = httpx.URL(eng.cfg.api.rpc_url).host
    for _ in range(2):
        net.fail("handshake failure", rpc_host)
    assert eng._sell_path_down()                             # the RPC itself is blocked
    eng.offline_since = None
    assert not eng._sell_path_down()


async def test_a_buy_with_an_unknown_outcome_blocks_the_coin_and_alerts():
    from memebot.models import Fill, Side

    eng = boost_engine([10.0] * 20)
    sent = []

    async def send(kind, msg):
        sent.append((kind, msg))
    eng.notifier.send = send

    async def unknown_buy(req):
        return Fill(False, Side.BUY, req.mint, signature="SIG", error="unknown outcome: rpc down")
    eng.executor.buy = unknown_buy
    assert await eng.boost_once() == 0
    assert "NEW" in eng.risk.state.blacklist and not eng.portfolio.open_positions()
    assert any(k == "error" and "outcome is unknown" in m and "SIG" in m for k, m in sent)


def test_paper_vs_shadow_splits_the_gap_by_exit_so_a_new_exit_shows_what_it_adds():
    book = ShadowBook(Config().strategies.boost, Store(":memory:"))
    rows = []
    for i, (paper, twin, why) in enumerate([(-30.0, -85.0, "dead coin: 30%+ below our buy for 6s on the curve (-31%)"),
                                            (-40.0, -90.0, "dead coin: 30%+ below our buy for 5s on the curve (-41%)"),
                                            (10.0, 10.0, "sell into BOOST buyback (301s after graduation, +10%)")]):
        st = book.record(trig(f"P{i}", ts=NOW - 3600), traded=True)
        st.exit_ts, st.ret_pct, st.reason = NOW - 60, twin, "test"
        rows.append({"strategy": "boost", "mint": st.mint, "entry_sol": 0.05, "pnl_sol": paper / 100 * 0.05,
                     "exit_reason": why})
    line = book.paper_vs_shadow(rows)
    assert "by exit: dead coin 2 +52.5, 300 s sale 1 +0.0" in line


async def test_the_boost_sale_has_its_own_slippage_limit_and_still_widens_after_a_slippage_failure():
    """Ideas #268: at execution.default_slippage_bps (3%) the sale into the 300 s dump fails on ~13-26% of trades and
    sells 10 s later; the BOOST sale gets 10%. Off (None), it keeps the execution default."""
    from memebot.models import Fill, MarketSnapshot, Side

    async def sale_limits(boost_limit):
        eng = boost_engine([10.0] * 20)
        old_exits(eng.cfg)
        eng.cfg.strategies.boost.sell_slippage_bps = boost_limit
        await eng.boost_once()
        [p] = eng.portfolio.open_positions()
        p.stage, p.migrated_at = Stage.MIGRATED, eng.clock.now()
        real_sell, limits = eng.executor.sell, []

        async def flaky(req):
            limits.append(req.slippage_bps)
            if len(limits) == 1:
                return Fill(False, Side.SELL, req.mint, error="simulated transaction fails: {'Custom': 6004}")
            return await real_sell(req)

        eng.executor.sell = flaky

        def snap():
            return MarketSnapshot(mint=p.mint, ts=eng.clock.now(), price_usd=p.entry_price_usd * 1.5,
                                  sol_price_usd=117.0, sources=["dexscreener"])

        eng.clock.advance(185)
        await eng._manage_position(p, snap(), eng.clock.now())
        eng.clock.advance(11)
        await eng._manage_position(p, snap(), eng.clock.now())
        assert not p.is_open
        return limits

    assert Config().strategies.boost.sell_slippage_bps == 1000 and Config().execution.default_slippage_bps == 300
    assert await sale_limits(1000) == [1000, 1200]     # 10%, then x1.6 capped at max_normal_slippage_bps (12%)
    assert await sale_limits(None) == [300, 480]       # off: the execution default, widening as before


def test_spike_exit_line_measures_a_5x_take_profit_and_the_3x_trail_on_stored_paths():
    """Ideas #281: a coin that spikes to 6x and crashes before the sale gains from both rules; one that runs to 3.5x and
    holds there (falling under 40% from its high never) is untouched; a quiet coin counts 0."""
    from memebot.strategy.boost import GRAD_PRICE_SOL

    gp = GRAD_PRICE_SOL
    book = ShadowBook(old_levels(Config()).strategies.boost, Store(":memory:"), exit_after_s=300.0)
    entry = 0.9 * gp
    shapes = {
        # graduation at +100 s, the sale at +400 s (+402 with the delay)
        "SPIKE": lambda s: entry * (6.0 if 150 <= s < 170 else 0.5 if s >= 170 else 1.0),
        "RUN": lambda s: entry * (3.5 if s >= 150 else 1.0),
        # 3.2x, then -53% (the trail sells here), sliding on to 0.6x by the sale
        "TURN": lambda s: entry * (3.2 if 150 <= s < 200 else 1.5 if 200 <= s < 300 else 0.6 if s >= 300 else 1.0),
        "QUIET": lambda s: entry * 1.1,
    }
    for i in range(2):
        for name, f in shapes.items():
            st = book.record(trig(f"{name}{i}", ts=NOW), traded=True)
            st.entry_ts, st.entry_price, st.graduated_at = NOW + 10, entry, NOW + 100
            st.exit_ts, st.reason = NOW + 402, "sold into BOOST"
            st.ret_pct = (f(402) / entry - 1) * 100
            book.store.path_put(st.mint, NOW, {"t0": NOW, "path": [[s, f(s)] for s in range(0, 520)]})
    line = book.spike_exit_line(NOW + 1000)
    assert line and "on 8 of our own coins" in line
    tp = line.split("take profit at 5x ")[1]
    trail = line.split("drop or at 5x ")[1]
    assert "sold 2;" in tp            # only the spikes reached 5x
    assert trail.split("sold ")[1].startswith("4")   # the spikes, and the 3.2x coins that turned over
    assert float(tp.split(" ")[0]) > 0 and float(trail.split(" ")[0]) > float(tp.split(" ")[0])


def test_the_scorecard_says_whether_the_small_buy_skip_is_costing_money():
    """Ideas #203: in the Oct 6-8 live watches all 13 skipped coins graduated; the paper week's line has to show
    the skipped coins' graduation share next to the bought ones', and say which way it points."""
    from memebot.strategy.boost import SKIP_VERDICT_N

    def book_with(skipped_ret, skipped_grad, cut=0.3):
        cfg = Config().strategies.boost
        cfg.min_climb_avg_buy_sol = cut
        book = ShadowBook(cfg, Store(":memory:"))
        rows = ([(10.0, True, False)] * 16 + [(-80.0, False, False)] * 4
                + [(skipped_ret, skipped_grad, True)] * SKIP_VERDICT_N)
        for i, (ret, grad, small) in enumerate(rows):
            st = book.record(trig(f"S{i}", ts=NOW - 3600), traded=True)
            st.exit_ts, st.ret_pct, st.reason = NOW - 60, ret, "test"
            st.graduated_at = NOW - 600 if grad else None
            if small:
                st.features.update(climb_seen=True, climb_avg_buy=0.1)
                if cut > 0:
                    st.decision = "small-buy climb"
        return "\n".join(book.scorecard(NOW))

    text = book_with(40.0, True)
    assert f"small-buy climbs skipped: {SKIP_VERDICT_N}, graduated 100%, they averaged +40%" in text
    assert "the skip is costing money" in text and "min_climb_avg_buy_sol=0" in text
    assert "the skip is doing its job" in book_with(-60.0, False)
    assert "mixed" in book_with(-60.0, True)
    # with the skip off the line keeps following the same coins, and the headline counts every bought coin
    off = book_with(40.0, True, cut=0)
    assert f"the skip is off, so these were bought): {SKIP_VERDICT_N}, graduated 100%" in off
    assert f"{20 + SKIP_VERDICT_N} trades:" in off and "leaving the skip off is right" in off
    assert "min_climb_avg_buy_sol=0.3" in book_with(-60.0, False, cut=0)


async def test_the_program_watch_alerts_once_when_pump_fun_redeploys_a_program():
    """Ideas #310: pump.fun upgraded its fee program on Oct 12 without notice; the settings check couldn't see it."""
    import base64
    import struct

    from solders.keypair import Keypair

    from memebot.data.pumpswap_config import PUMP_PROGRAMS

    eng = boost_engine([10.0] * 20)
    sent = []

    class Notifier:
        async def send(self, kind, text):
            sent.append((kind, text))

    pdas = {name: Keypair().pubkey() for name in PUMP_PROGRAMS}
    slots = {name: 454_596_000 for name in PUMP_PROGRAMS}

    class Rpc:
        async def call(self, method, params):
            addrs = params[0]
            out = []
            for a in addrs:
                prog = next((n for n, addr in PUMP_PROGRAMS.items() if addr == a), None)
                if prog is not None:
                    raw = struct.pack("<I", 2) + bytes(pdas[prog])
                else:
                    prog = next(n for n, pk in pdas.items() if str(pk) == a)
                    raw = struct.pack("<IQ", 3, slots[prog])
                out.append({"data": [base64.b64encode(raw).decode(), "base64"]})
            return {"value": out}

    class Pools:
        rpc = Rpc()

    eng.notifier, eng.pool_prices = Notifier(), Pools()
    assert await eng.program_watch_once() is False and not sent     # first read: remembered
    assert await eng.program_watch_once() is False                   # unchanged
    slots["pump.fun fees"] = 456_132_171
    assert await eng.program_watch_once() is True
    assert len(sent) == 1 and "pump.fun fees (slot 454596000 -> 456132171)" in sent[0][1]
    assert await eng.program_watch_once() is False and len(sent) == 1


async def test_every_trigger_records_sols_move_over_the_last_hour():
    """Ideas #290: a market-wide risk-off hour (SOL -5%) mustn't pass for a change in BOOST, so each trigger keeps
    SOL's 1-hour move; the feature report then splits results by it like any other recorded number."""
    eng = boost_engine([10.0] * 20)
    eng.sol_price = 100.0
    assert eng._sol_move_1h(NOW - 3600) is None                    # nothing an hour before that yet
    eng.sol_price = 102.0
    assert eng._sol_move_1h(NOW - 1800) is None                    # 30 min back: too recent to count

    async def sol_price():
        return 95.0
    eng.market.sol_price = sol_price
    await eng.boost_once()
    assert eng.shadow.trades[-1].features["sol_1h_pct"] == -5.0    # 100 -> 95, the reading an hour back
    assert all(now >= NOW - 2 * 3600 for now, _ in eng._sol_seen)
