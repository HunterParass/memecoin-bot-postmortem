"""BOOST strategy: scanner, shadow-trade replay, on/off switch, curve pricing and engine wiring."""

import base64
import struct

import httpx
import pytest
import respx

from memebot.config import Config
from memebot.constants import PUMP_CURVE_K, PUMP_GRADUATION_MCAP_SOL
from memebot.data.pool_price import decode_curve
from memebot.engine import Engine
from memebot.execution.paper import PaperExecutor
from memebot.models import Position, Stage
from memebot.portfolio.exits import decide_exit
from memebot.portfolio.store import Store
from memebot.risk.costs import CostModel
from memebot.strategy.boost import BoostScanner, ShadowBook, SideCosts, simulate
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
    sc = BoostScanner(Config().strategies.boost)
    assert sc.scan([coin(frac=0.55)], NOW) == []
    [t] = sc.scan([coin(frac=0.63)], NOW + 5)
    assert t.mint == "M1" and t.frac == pytest.approx(0.63) and t.price_sol == pytest.approx(0.63 * GRAD / 1e9)
    assert sc.scan([coin(frac=0.70)], NOW + 10) == []        # judged once


def test_scanner_skips_late_old_rejected_odd_and_graduated_coins():
    sc = BoostScanner(Config().strategies.boost)
    coins = [coin("LATE", frac=0.85), coin("OLD", age_min=13 * 60), coin("REJ", ath_ratio=1.3),
             coin("ODD", standard=False), coin("DONE", complete=True), coin("OK")]
    assert [t.mint for t in sc.scan(coins, NOW)] == ["OK"]
    # a coin first seen past max_frac is never bought later either
    assert sc.scan([coin("LATE", frac=0.65)], NOW + 5) == []


COSTS = SideCosts(buy_pct=0.0, sell_amm_pct=0.0, sell_curve_pct=0.0, fixed_pct=0.0)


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
    assert simulate(NOW, 1.0, cs, None, NOW + 3600, COSTS)[1] == pytest.approx(-30.0)


def test_simulate_waits_while_the_trade_is_open_and_times_out_after_6_hours():
    cs = candles([(1.0, 1.1, 0.9, 1.0)] * 3)
    assert simulate(NOW, 1.0, cs, None, NOW + 300, COSTS) is None
    t, ret, why = simulate(NOW, 1.0, cs, None, NOW + 7 * 3600, COSTS)
    assert why == "6 h" and ret == pytest.approx(0.0)


def test_simulate_charges_both_sides_and_network_fees():
    costs = SideCosts.from_model(CostModel(Config().execution), 0.07)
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
    sc = BoostScanner(Config().strategies.boost)
    [t] = sc.scan([coin(mint, frac=frac, now=ts)], ts)
    return t


async def test_shadow_book_resolves_trades_and_persists_them():
    store = Store(":memory:")
    cfg = Config().strategies.boost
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


def closed_book(rets, now=NOW):
    cfg = Config().strategies.boost
    book = ShadowBook(cfg)
    for i, r in enumerate(rets):
        st = book.record(trig(f"M{i}", ts=now - 3600), traded=False)
        st.exit_ts, st.ret_pct, st.reason = now - 60, r, "test"
    return book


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


def test_boost_exit_overrides_and_the_post_graduation_fallback():
    ex = Config().exits_for("boost")
    assert ex.stop_loss_pct == 30 and ex.take_profits == [] and ex.sell_into_boost_pct == 100
    assert ex.boost_sell_after_s == 180 and ex.exit_after_graduation_s == 300 and ex.max_hold_hours == 6
    pos = Position(mint="M", symbol="M", strategy="boost", stage=Stage.MIGRATED, opened_at=NOW, entry_price_usd=1.0,
                   entry_sol=0.07, tokens=100.0, remaining_tokens=100.0, high_price_usd=1.0)
    pos.migrated_at = NOW
    d = decide_exit(pos, 1.5, ex, NOW + 200)
    assert d.boost and d.sell_fraction == 1.0
    pos.boost_sold = True                                                   # the BOOST sell failed
    assert decide_exit(pos, 1.5, ex, NOW + 250) is None
    assert "graduated" in decide_exit(pos, 1.5, ex, NOW + 310).reason


class FakeScanApi:
    def __init__(self, coins):
        self.coins = coins

    async def recently_traded(self, limit=100):
        return self.coins


def boost_engine(gate_rets):
    cfg = Config()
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
    assert await eng.boost_once() == 0
    assert not eng.portfolio.open_positions()
    assert eng.shadow.trades[-1].mint == "NEW" and not eng.shadow.trades[-1].traded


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
    sc = BoostScanner(Config().strategies.boost, already_seen=book.seen())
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


async def test_indexer_prices_dont_drive_fresh_curve_positions_or_fake_crashes():
    from memebot.models import MarketSnapshot

    eng = boost_engine([10.0] * 20)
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

        async def recently_traded(self, limit=100):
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
    cfg = Config()
    size = row["sol_amount"] - (0.000005 + 0.0002 + cfg.execution.jito_tip_sol) - CostModel(cfg.execution).account_cost_sol()
    venue = size * (1.25 + cfg.execution.aggregator_fee_bps / 100) / 100
    assert row["fees_sol"] == pytest.approx(venue + 0.000005 + 0.0002 + 0.00001, rel=1e-3)
    cm = CostModel(cfg.execution)
    assert cm.fixed_cost_sol(Stage.CURVE, 0.0002) < cm.fixed_cost_sol(Stage.CURVE)
    lo = SideCosts.from_model(cm, 0.07, buy_priority_fee_sol=0.0002).fixed_pct
    hi = SideCosts.from_model(cm, 0.07).fixed_pct
    assert hi - lo == pytest.approx(0.0003 / 0.07 * 100)


def test_boost_time_stop_frees_the_slot_of_a_coin_stuck_on_the_curve():
    ex = Config().exits_for("boost")
    pos = Position(mint="M", symbol="M", strategy="boost", stage=Stage.CURVE, opened_at=NOW, entry_price_usd=1.0,
                   entry_sol=0.07, tokens=100.0, remaining_tokens=100.0, high_price_usd=1.0)
    assert decide_exit(pos, 1.1, ex, NOW + 29 * 60) is None
    assert "time stop" in decide_exit(pos, 1.1, ex, NOW + 31 * 60).reason
    pos.migrated_at = NOW + 30 * 60                       # graduated at minute 30: the BOOST exit decides
    assert decide_exit(pos, 1.1, ex, NOW + 31 * 60) is None
    cs = candles([(1.0, 1.1, 0.9, 1.0)] * 40)
    assert simulate(NOW, 1.0, cs[:19], None, NOW + 20 * 60, COSTS, curve_time_stop_s=1800) is None
    t, ret, why = simulate(NOW, 1.0, cs, None, NOW + 40 * 60, COSTS, curve_time_stop_s=1800)
    assert why == "time stop" and t == NOW + 1800 and ret == pytest.approx(0.0)


def test_shadow_trades_keep_trigger_features_and_export_to_csv(tmp_path):
    import csv

    c = coin("M1", frac=0.62)
    c.update(reply_count=7, is_currently_live=True, twitter="https://x.com/a", creator="CRE")
    [t] = BoostScanner(Config().strategies.boost).scan([c], NOW)
    assert t.features["replies"] == 7 and t.features["live"] and t.features["age_min"] == pytest.approx(20.0)
    book = ShadowBook(Config().strategies.boost, Store(":memory:"))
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
    assert eng.risk.state.consecutive_losses == 0 and eng.risk.can_trade(NOW)[0]
    for i in range(4):                                            # other strategies still count
        p = Position(mint=f"M{i}", symbol="M", strategy="migration", stage=Stage.MIGRATED, opened_at=NOW,
                     entry_price_usd=1.0, entry_sol=0.05, tokens=1.0, remaining_tokens=0.0, high_price_usd=1.0,
                     realized_sol=0.03)
        await eng._on_closed(p, "stop", NOW, emergency=False)
    assert "migration" in eng.paused_strategies and not eng.risk.can_trade(NOW)[0]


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
    assert eng.risk.can_trade(eng.clock.now())[0]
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

    ex = PaperExecutor(Config().paper, Config().execution, sleep_for_latency=False)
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
    store = Store(":memory:")
    old = closed_book([10.0])
    store.kv_set("boost_shadow", [asdict_(t) for t in old.trades])        # the old key-value format
    book = ShadowBook(Config().strategies.boost, store)
    assert len(book.trades) == 1 and store.kv_get("boost_shadow") is None
    assert len(store.shadow_load()) == 1


def asdict_(t):
    from dataclasses import asdict

    return asdict(t)


def test_live_readiness_needs_enough_shadow_trades_days_and_profit():
    cfg = Config().strategies.boost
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
    assert "2 h+: -10% (1)" in text and "70%+: -36% (1)" in text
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
    st = eng.shadow.record(trig("OLD", ts=now - 2 * 3600), traded=False)   # overdue and never resolved
    eng._health_started = now - 2 * 3600
    await eng._boost_health(now + 180)
    assert any("unresolved" in r["message"] for r in eng.store.query("SELECT message FROM events"))
    n = len(eng.store.query("SELECT 1 FROM events WHERE kind='error'"))
    await eng._boost_health(now + 240)                               # no repeat within the hour
    assert len(eng.store.query("SELECT 1 FROM events WHERE kind='error'")) == n


async def test_a_failed_boost_sell_is_retried_every_10_seconds():
    from memebot.models import Fill, Side

    eng = boost_engine([10.0] * 20)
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
