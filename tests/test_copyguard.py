"""Copy trading guards (strategy/copyguard.py, engine fast path) and the insider scan (analysis/insiders.py)."""

import asyncio

import httpx
import pytest
import respx

from memebot.analysis.insiders import CoinTrades, base_rate, ranked, score_wallets
from memebot.config import Config
from memebot.constants import PUMP_CURVE_K
from memebot.data.pool_price import CurvePrice
from memebot.data.pumpportal import PumpTrade
from memebot.engine import Engine
from memebot.execution.paper import PaperExecutor
from memebot.portfolio.store import Store
from memebot.strategy.copyguard import LeaderBook
from memebot.utils.clock import SimClock

from .test_engine import FakeMarket

NOW = 1_790_000_000.0


def cfg_copy(**kw):
    cfg = Config()
    cfg.strategies.migration.enabled = False
    cfg.strategies.boost.enabled = False
    ct = cfg.strategies.copytrade
    ct.enabled, ct.wallets, ct.min_distinct_wallets = True, ["LEAD", "LEAD2"], 1
    for k, v in kw.items():
        setattr(ct, k, v)
    cfg.paper.fail_rate, cfg.paper.extra_slippage_bps = 0.0, 0
    return cfg


def test_leader_book_tracks_holds_and_drops_bad_leaders():
    ct = cfg_copy().strategies.copytrade
    book = LeaderBook()
    for i in range(5):  # buys and sells within 10 s every time
        book.on_trade("FLIP", f"M{i}", True, NOW + i * 100, 1.0)
        book.on_trade("FLIP", f"M{i}", False, NOW + i * 100 + 10, 1.2)
    ok, why = book.allows("FLIP", ct)
    assert not ok and "flips fast" in why
    assert book.allows("NEW", ct) == (True, "")
    assert book.is_first_buy("NEW", "X")
    book.on_trade("NEW", "X", True, NOW, 1.0)
    assert not book.is_first_buy("NEW", "X")
    for r in (-20, -10, 5, -30, -15):
        dropped = book.record_copy("NEW", r, ct)
    assert dropped and "averaged" in dropped and not book.allows("NEW", ct)[0]
    again = LeaderBook.from_dict(book.to_dict())
    assert again.dropped == book.dropped and list(again.holds["FLIP"]) == list(book.holds["FLIP"])


def trade(trader, is_buy, price, mint="MINT1", ts=NOW, pool="pump"):
    v_sol = (PUMP_CURVE_K * price) ** 0.5
    return PumpTrade(mint=mint, trader=trader, is_buy=is_buy, token_amount=1e6, sol_amount=1.0,
                     new_token_balance=None, v_sol=v_sol, v_tokens=v_sol / price, market_cap_sol=price * 1e9,
                     pool=pool, signature="S", ts=ts)


class Curve:
    def __init__(self, price):
        self.price = price

    async def curve_prices(self, mints):
        return {m: CurvePrice(self.price, 60.0, False) for m in mints}

    async def prices(self, items):
        return {}

    def forget(self, mint):
        pass


def engine(cfg, price):
    clock = SimClock(start=NOW)
    eng = Engine(cfg, FakeMarket(clock), PaperExecutor(cfg.paper, cfg.execution, clock=clock, sleep_for_latency=False),
                 Store(":memory:"), clock=clock)
    eng.pool_prices = Curve(price)
    return eng


async def settle(eng):
    while eng._bg_tasks:
        await asyncio.gather(*list(eng._bg_tasks))


async def test_copy_happens_at_once_and_mirrors_the_leaders_sell():
    eng = engine(cfg_copy(), price=1.05e-7)
    await eng.on_pump_event(trade("LEAD", True, 1.0e-7))
    await settle(eng)
    [p] = eng.portfolio.open_positions()
    assert p.strategy == "copytrade" and eng.leaders.positions[p.mint] == "LEAD"
    await eng.on_pump_event(trade("LEAD", False, 1.1e-7, ts=NOW + 120))
    await settle(eng)
    assert not p.is_open and "copied wallet LEAD sold" in p.exit_reason


async def test_copy_is_skipped_when_the_price_already_ran_or_the_leader_flips():
    eng = engine(cfg_copy(), price=1.5e-7)                      # +50% past the leader's buy
    await eng.on_pump_event(trade("LEAD", True, 1.0e-7))
    await settle(eng)
    assert not eng.portfolio.open_positions()
    assert any("past the leader" in r["message"] for r in eng.store.query("SELECT message FROM events"))

    eng = engine(cfg_copy(), price=1.0e-7)
    for i in range(5):
        eng.leaders.on_trade("LEAD", f"OLD{i}", True, NOW - 1000 + i * 50, 1.0)
        eng.leaders.on_trade("LEAD", f"OLD{i}", False, NOW - 1000 + i * 50 + 5, 1.0)
    await eng.on_pump_event(trade("LEAD", True, 1.0e-7))
    await settle(eng)
    assert not eng.portfolio.open_positions()


async def test_adds_are_not_copied_and_fade_mode_never_buys():
    eng = engine(cfg_copy(), price=1.0e-7)
    eng.leaders.on_trade("LEAD", "MINT1", True, NOW - 60, 1.0e-7)   # it already bought this coin
    await eng.on_pump_event(trade("LEAD", True, 1.0e-7))
    await settle(eng)
    assert not eng.portfolio.open_positions()
    eng = engine(cfg_copy(mode="fade"), price=1.0e-7)
    await eng.on_pump_event(trade("LEAD", True, 1.0e-7))
    await settle(eng)
    assert not eng.portfolio.open_positions() and "MINT1" in eng.copy_buys


async def test_a_losing_leader_is_dropped_after_its_copies_close():
    eng = engine(cfg_copy(drop_after_copies=1, drop_below_avg_pct=-5.0), price=1.0e-7)
    await eng.on_pump_event(trade("LEAD", True, 1.0e-7))
    await settle(eng)
    [p] = eng.portfolio.open_positions()
    eng.pool_prices.price = 0.5e-7   # the curve after the dump (paper's fill reads it again after its latency, Oct 15)
    await eng.on_pump_event(trade("LEAD", False, 0.5e-7, ts=NOW + 120))  # it dumps; our mirror sell loses
    await settle(eng)
    assert "LEAD" in eng.leaders.dropped
    await eng.on_pump_event(trade("LEAD", True, 1.0e-7, mint="MINT2"))
    await settle(eng)
    assert not eng.portfolio.open_positions()


def coin(mint, opener, grad, extra):
    tr = [[0.0, opener, True, 1.0, 1e6, 0.5]] + extra
    return CoinTrades(mint, 0.0, grad, sorted(tr, key=lambda x: x[0]))


def test_insider_scan_labels_dumpers_creators_and_candidates():
    coins = []
    for i in range(3):
        extra = [
            [1.0, "DUMP", True, 2.0, 1e6, 1.0],
            *[[2.0 + k, f"F{i}{k}", True, 0.2, 1e5, 1.2] for k in range(4)],   # followers right behind DUMP
            [15.0, "DUMP", False, 2.0, 1e6, 1.1],
            [5.0, "GOOD", True, 1.0, 1e6, 1.0],
            [200.0, "GOOD", False, 3.0, 1e6, 3.0],
            [60.0, "X", False, 0.1, 1e4, 0.5],                                  # price 60 s after the followers
            [150.0, "Y", True, 0.1, 1e4, 2.5],
        ]
        coins.append(coin(f"C{i}", "DEV", True, extra))
    for i in range(3):  # coins that died; GOOD wasn't early on them
        coins.append(coin(f"D{i}", "DEV2", False, [[1.0, f"Z{i}", True, 0.5, 1e5, 1.0]]))
    scores = score_wallets(coins)
    groups = ranked(scores, base=base_rate(coins))
    # the creator's launch buy was followed by losing buyers too: the warning beats the "creator" label
    assert {s.wallet for s in groups["dumps on followers"]} == {"DUMP", "DEV"} and scores["DEV"].launched == 3
    assert [s.wallet for s in groups["copy candidate"]] == ["GOOD"]
    good = scores["GOOD"]
    assert good.early_coins == 3 and good.graduated_share == 1.0 and good.median_hold == 195.0
    # the same wallets scanned on a graduated-only list (outcome unknown): nobody is a candidate
    unknown = [CoinTrades(c.mint, c.created, None, c.trades) for c in coins]
    assert "copy candidate" not in ranked(score_wallets(unknown), base=base_rate(unknown))


@respx.mock
async def test_pumpswap_trades_come_back_oldest_first():
    from memebot.data.pumpfun import PumpSwapApi

    respx.get("https://swap-api.pump.fun/v2/coins/M/trades").mock(return_value=httpx.Response(200, json={
        "trades": [
            {"timestamp": "2026-09-25T10:00:05.000Z", "userAddress": "B", "type": "sell", "amountSol": "1",
             "baseAmount": "10", "priceSol": "0.1"},
            {"timestamp": "2026-09-25T10:00:01.000Z", "userAddress": "A", "type": "buy", "amountSol": "2",
             "baseAmount": "20", "priceSol": "0.1"}],
        "pagination": {"hasMore": False}}))
    api = PumpSwapApi(rate_per_s=100)
    rows = await api.trades("M", NOW)
    assert [r[1] for r in rows] == ["A", "B"] and rows[0][2] is True and rows[1][3] == pytest.approx(1.0)
    await api.close()
