"""The report-only recorders (Nov 21, Ideas #406; research/quant/RECORDERS_NOV21.md, Part 1; strategy/recorders.py):
one test or more an item on synthetic data, the blinding (no outcome-like text in doctor, /today, Telegram or the log),
the hot path's safety (a recorder that fails never touches a trade, and its hooks touch no journal), the pruning, the
flag and the fingerprint. Synthetic data only."""

import inspect
import logging
import math
import random

import pytest
from solders.keypair import Keypair

from memebot.config import Config
from memebot.constants import PUMP_CURVE_K, PUMP_GRADUATION_MCAP_SOL
from memebot.data.curve_feed import CurveFeed, Launch
from memebot.data.pool_price import CurvePrice, bonding_curve_address
from memebot.engine import Engine
from memebot.execution.paper import PaperExecutor
from memebot.models import Stage
from memebot.portfolio.store import Store
from memebot.risk.costs import CostModel
from memebot.strategy import boost
from memebot.strategy import recorders as R
from memebot.strategy.boost import GRAD_PRICE_SOL, ShadowTrade, SideCosts, replay_variant
from memebot.strategy.certify import policy_fingerprint
from memebot.strategy.insider_alarm import InsiderAlarm, InsiderWatch
from memebot.utils.clock import SimClock

from .test_boost import NOW, FakeScanApi, coin, healthy_book
from .test_engine import FakeMarket

DAY = 86400.0


def mint() -> str:
    return str(Keypair().pubkey())


def curve_data(x, complete=False):
    """A standard bonding-curve account at x of the graduation price (tests/test_l99_paper_nov15.py's)."""
    import base64
    import struct

    v_sol = (PUMP_CURVE_K * x * GRAD_PRICE_SOL) ** 0.5
    raw = bytearray(123)
    struct.pack_into("<5Q", raw, 8, int(PUMP_CURVE_K / v_sol * 1e6), int(v_sol * 1e9), 1, 1, 10**15)
    raw[48] = int(complete)
    return base64.b64encode(bytes(raw)).decode()


def v_of(x):
    return (PUMP_CURVE_K * x * GRAD_PRICE_SOL) ** 0.5


class _Obj:
    def __init__(self, **kw):
        self.__dict__.update(kw)


def _order(m, side_price=1.0):
    """An order as the engine hands it over (OrderRequest's fields the recorders read)."""
    return _Obj(mint=m, stage=Stage.CURVE, sol_price_usd=150.0, reference_price_usd=side_price, decided_at=NOW,
                position_id="p", strategy="boost", reason="r")


class Rig:
    """An engine as tests/test_opportunity_ledger_oct20.py builds it (paper, the shadow book healthy), with a real
    on-chain curve feed the recorders listen to, driven write by write."""

    def __init__(self, cfg=None):
        cfg = cfg or Config()
        cfg.strategies.migration.enabled = False
        cfg.paper.fail_rate, cfg.paper.extra_slippage_bps = 0.0, 0
        cfg.strategies.boost.max_positions = 3
        self.cfg = cfg
        self.clock = SimClock(start=NOW)
        self.store = Store(":memory:")
        self.sent = []
        rig = self

        class Capture:
            def wants(self, kind):
                return True

            async def send(self, kind, text):
                rig.sent.append((kind, text))

        self.eng = Engine(cfg, FakeMarket(self.clock), PaperExecutor(cfg.paper, cfg.execution, clock=self.clock,
                                                                     sleep_for_latency=False),
                          self.store, clock=self.clock, notifier=Capture())
        self.eng.boost_scanner = boost.BoostScanner(cfg.strategies.boost)
        self.eng.shadow = healthy_book(NOW)
        self.eng.shadow.cfg = cfg.strategies.boost
        self.eng.sol_price = 150.0

        async def nothing():
            pass

        class Alarm:
            watches: dict = {}

        self.eng.insider_alarm = Alarm()
        self.eng._arm_insider_alarm = lambda mint, symbol, st, now: nothing()
        self.eng.shadow.crowd_at_buy = lambda st, now: nothing()
        self.feed = CurveFeed("ws://none", clock=self.clock.now)
        self.feed.connected_at = self.clock.now() - 60
        self.slot = 1000
        if self.eng.recorders is not None:
            self.eng.recorders.attach(feed=self.feed, shadow=self.eng.shadow)

    @property
    def rec(self) -> R.Recorders:
        return self.eng.recorders

    def follow(self, m):
        self.feed._add_launch(bonding_curve_address(m), Launch(m, NOW - 3600, m[:4]))

    def write(self, m, x, complete=False):
        self.slot += 1
        self.feed.on_write(bonding_curve_address(m), curve_data(x, complete), self.slot, self.clock.now())

    def trigger(self, m, frac=0.88):
        t = boost.BoostTrigger(m, m[:4], self.clock.now(), frac * PUMP_GRADUATION_MCAP_SOL, frac, 0.0, NOW - 3600,
                               50.0)
        return t, self.eng.shadow.record(t, traded=False)

    def rows(self, item):
        return self.store.recorder_rows(item)


# ---------------------------------------------------------------- item 1: the curve after each look


async def test_item1_every_look_keeps_the_curve_at_each_scan_for_two_minutes_and_the_second_it_completed():
    rig = Rig()
    up, down = mint(), mint()
    for m in (up, down):
        rig.follow(m)
        rig.write(m, 0.88)
    look = rig.clock.now()
    t, st = rig.trigger(up)
    assert await rig.eng._boost_buy(t, st, True, "", look) == 1                     # bought
    t, st = rig.trigger(down)
    assert await rig.eng._boost_buy(t, st, False, "entries paused", look) == 0      # refused: a look all the same
    for i in range(1, 27):
        rig.clock._t = look + 5.3 * i                                               # 5 s and the scan's own time
        rig.write(up, 0.88 + 0.004 * i)
        if i < 9:
            rig.write(down, 0.88 - 0.01 * i)
        scan = [coin(up, frac=0.88 + 0.004 * i, now=NOW)] + ([coin(down, frac=0.88 - 0.01 * i, now=NOW)]
                                                             if i < 9 else [])
        rig.eng._rec("on_scan", [] if i == 4 else scan, rig.clock.now())            # scan 4 failed
        if i == 9:
            rig.clock.advance(1.5)
            rig.write(down, 1.0, complete=True)                                     # the curve completes
            done_at = rig.clock.now()
    rig.clock._t = look + 140
    await rig.eng.recorders_once()
    looks = {r["mint"]: r for r in rig.rows("look")}
    assert set(looks) == {up, down}
    a, b = looks[up], looks[down]
    assert a["bought"] is True and a["decision"] == "bought" and b["bought"] is False and b["decision"] == "paused"
    assert a["look_at"] == round(look, 1) and a["slots"] == 24 and a["frac0"] == pytest.approx(0.88)
    assert [p[0] for p in a["path"]] == [round(5.3 * i, 1) for i in range(1, 25)]  # all 24 scans: the last at 127 s
    assert a["scans"] == 23 and a["priced"] == 24                                   # the failed scan: the feed's word
    assert a["again"] is False and a["bought_s"] == 0.0 and b["bought_s"] is None
    assert a["path"][3][1] is None and a["path"][3][2] == pytest.approx(0.896, abs=1e-6)
    assert a["path"][9][1] == pytest.approx(0.92, abs=1e-6) == a["path"][9][2]
    assert b["path"][7][1:] == [pytest.approx(0.80), pytest.approx(0.80)]
    assert b["path"][8][1:] == [None, pytest.approx(0.80)]                          # off the board: the feed's word
    assert b["path"][9][1:] == [None, 1.0] and b["completed_src"] == "feed"         # complete: 1.0, the feed's second
    assert b["completed_s"] == round(done_at - look, 1) and a["completed_s"] is None
    assert a["clocks"]["scan_at"] == round(look, 1) and "outcome_at" in a["clocks"]


async def test_item1_the_scan_hook_is_wired_into_boost_once_and_a_slot_waits_looks_join_its_window():
    rig = Rig()
    rig.cfg.strategies.boost.max_positions = 1
    m1, m2 = mint(), mint()
    rig.eng.boost_api = FakeScanApi([coin(m1, frac=0.88, now=NOW), coin(m2, frac=0.88, now=NOW)])
    await rig.eng.boost_once()
    rig.clock.advance(16)
    assert await rig.eng.boost_once() == 1                     # one slot: the first is bought, the second waits
    for _ in range(3):
        rig.clock.advance(5)
        await rig.eng.boost_once()
    rig.clock.advance(140)
    await rig.eng.recorders_once()
    looks = {r["mint"]: r for r in rig.rows("look")}
    assert len(looks) == 2 and all(r["path"][0][1] == pytest.approx(0.88) for r in looks.values())
    waited = next(r for r in looks.values() if not r["bought"])
    assert waited["decision"] == "slots full" and waited["decisions"] == []      # its later tries found no slot either
    assert waited["path"][0][0] == 5.0 and waited["scans"] == len(waited["path"])


async def test_item1_a_buy_after_a_slot_wait_opens_its_own_window_marked_again():
    """Outside review, S1: refused at T, bought on its `again` look 200 s later, after the first window closed."""
    rig = Rig()
    m = mint()
    rig.follow(m)
    rig.write(m, 0.88)
    t, st = rig.trigger(m)
    first = rig.clock.now()
    assert await rig.eng._boost_buy(t, st, False, "entries paused", first) == 0
    for i in range(1, 30):
        rig.clock._t = first + 5 * i
        rig.eng._rec("on_scan", [coin(m, frac=0.88, now=NOW)], rig.clock.now())
    await rig.eng.recorders_once()                                    # the first window is written at 130 s
    rig.clock._t = first + 200
    rig.write(m, 0.90)
    assert await rig.eng._boost_buy(t, st, True, "", rig.clock.now(), again=True) == 1
    for i in range(1, 4):
        rig.clock._t = first + 200 + 5 * i
        rig.eng._rec("on_scan", [coin(m, frac=0.90 + 0.01 * i, now=NOW)], rig.clock.now())
    rig.clock._t = first + 400
    await rig.eng.recorders_once()
    one, two = sorted(rig.rows("look"), key=lambda r: r["look_at"])
    assert (one["bought"], one["again"], one["decision"]) == (False, False, "paused")
    assert (two["bought"], two["again"], two["decision"]) == (True, True, "bought")
    assert two["look_at"] == round(first + 200, 1) and [p[1] for p in two["path"]] == [0.91, 0.92, 0.93]
    # a slot that frees inside the window: the same row, bought 30 s after its look
    m2 = mint()
    t, st = rig.trigger(m2)
    at = rig.clock.now()
    assert await rig.eng._boost_buy(t, st, False, "entries paused", at) == 0
    rig.clock.advance(30)
    assert await rig.eng._boost_buy(t, st, True, "", rig.clock.now(), again=True) == 1
    rig.clock.advance(200)
    await rig.eng.recorders_once()
    [three] = [r for r in rig.rows("look") if r["mint"] == m2]
    assert (three["bought"], three["bought_s"], three["decisions"]) == (False, 30.0, [[30.0, "bought", True]])


# ---------------------------------------------------------------- item 2: why the shadow book didn't trade it


def _costs():
    return SideCosts.from_model(CostModel(Config().execution), 0.1)


def _settled(ts, candles, g, now):
    """A look-buy's shadow trade settled by the shadow book's own replay (boost.replay_variant), as resolve_once
    does."""
    cfg = Config().strategies.boost
    t = ShadowTrade(mint(), "C", ts, 0.70 * GRAD_PRICE_SOL, 0.70, ts - 3600, True, decision="bought",
                    features={"rule_check": "pass", "rule_passes": [ts + 30.0]})
    r = replay_variant(ts, t.price_sol, t.frac, t.features, boost.ShadowVariant(), candles, g, now, _costs(), 30.0,
                       300.0, 7200.0, with_exit=True, default_entry_frac=cfg.buy_frac,
                       entry_on_close=cfg.buy_check_s > 0)
    assert r is not None
    if r["ret"] is None:
        t.no_entry, t.reason = True, r["reason"]
    else:
        t.ret_pct, t.reason, t.entry_ts, t.entry_price, t.exit_ts = r["ret"], r["reason"], r["entry_ts"], \
            r["entry_px"], r["exit_ts"]
    return t


def _minutes(ts, closes, highs=None, start=-60):
    """1-minute candles (t, open, high, low, close) from `ts + start`, closes as x the graduation price."""
    out = []
    for i, c in enumerate(closes):
        hi = (highs or closes)[i]
        out.append((ts + start + 60 * i, c * GRAD_PRICE_SOL, hi * GRAD_PRICE_SOL, min(c, 0.5) * GRAD_PRICE_SOL,
                    c * GRAD_PRICE_SOL))
    return out


def test_item2_the_race_cut_no_candle_entry_and_a_trade_follow_the_replays_own_entry_rule():
    ts = NOW
    cfg = Config().strategies.boost
    # a minute closes at the level, the coin graduates 40 s into the next: the replay can't enter (the race cut)
    race = _settled(ts, _minutes(ts, [0.70, 0.75, 0.90, 1.2, 1.3, 1.1]), ts + 100, ts + 4000)
    # the highs reach the level, no close does, and it never graduates: no candle entry
    flat = [0.70, 0.75, 0.80, 0.82] + [0.3] * 200
    spike = _settled(ts, _minutes(ts, flat, [0.70, 0.95, 0.96, 0.84] + [0.3] * 200), None, ts + boost.HOLD_S + 600)
    # it closes at the level two minutes before graduating: the replay enters
    fine = _settled(ts, _minutes(ts, [0.70, 0.86, 0.90, 0.95, 1.2] + [1.1] * 12), ts + 230, ts + 4000)
    assert race.no_entry and spike.no_entry and fine.ret_pct is not None
    assert race.reason == spike.reason == "never reached the entry level on the curve"
    for t, candles, g, want in ((race, _minutes(ts, [0.70, 0.75, 0.90, 1.2, 1.3, 1.1]), ts + 100, "race cut"),
                                (spike, _minutes(ts, flat, [0.70, 0.95, 0.96, 0.84] + [0.3] * 200), None,
                                 "no candle entry")):
        flag, ev = R.miss_reason(t, {"g": g, "candles": [list(c) for c in candles]}, cfg.buy_frac,
                                 cfg.buy_check_s > 0)
        assert flag == want, ev
    flag, ev = R.miss_reason(race, {"g": ts + 100, "candles": _minutes(ts, [0.70, 0.75, 0.90, 1.2])}, cfg.buy_frac,
                             cfg.buy_check_s > 0)
    assert flag == "race cut" and ev["at_level"] == ev["cut"] >= 1


def test_item2_a_coin_that_graduates_inside_its_closing_minute_is_a_race_cut_with_or_without_a_pool_candle():
    """Outside review, S3: the replay drops its list's last candle, so without a pool candle after it the closing
    minute was invisible ("no candle entry"); with one it was a race cut. Both are the race cut now."""
    ts, cfg = NOW, Config().strategies.boost
    with_pool = _minutes(ts, [0.70, 0.75, 0.90, 0.80])   # closes at the level at ts+60, g at ts+100, a pool minute
    alone = with_pool[:3]                                 # the same coin, no candle after its closing minute
    for candles in (with_pool, alone):
        t = _settled(ts, candles, ts + 100, ts + 4000)
        assert t.no_entry and t.reason == "never reached the entry level on the curve"
        flag, ev = R.miss_reason(t, {"g": ts + 100, "candles": [list(c) for c in candles]}, cfg.buy_frac,
                                 cfg.buy_check_s > 0)
        assert flag == "race cut", ev
        assert ev["g_after_trigger_s"] == 100.0 and ev["last_at_level"] is (candles is alone)
    t = _settled(ts, alone, None, ts + boost.HOLD_S + 600)       # the same last minute, never graduated: no race
    flag, ev = R.miss_reason(t, {"g": None, "candles": [list(c) for c in alone]}, cfg.buy_frac, cfg.buy_check_s > 0)
    assert flag == "no candle entry" and ev["last_at_level"] is True and ev["g_after_trigger_s"] is None


def test_item2_the_flags_are_kept_once_for_each_look_buy_from_the_candles_the_shadow_book_kept():
    store, ts = Store(":memory:"), NOW
    rec = R.Recorders(Config().recorders, Config().strategies.boost, store)
    race_c = _minutes(ts, [0.70, 0.75, 0.90, 1.2, 1.3, 1.1])
    race = _settled(ts, race_c, ts + 100, ts + 4000)
    fine = _settled(ts + 1, _minutes(ts + 1, [0.70, 0.86, 0.90, 0.95, 1.2] + [1.1] * 12), ts + 231, ts + 4000)
    odd = ShadowTrade(mint(), "D", ts + 2, 0.7 * GRAD_PRICE_SOL, 0.7, None, True, decision="bought", no_entry=True,
                      reason="Mayhem coin: not bought", features={"rule_check": "pass", "rule_passes": [ts + 30]})
    waiting = ShadowTrade(mint(), "E", ts + 3, 0.7 * GRAD_PRICE_SOL, 0.7, None, True, decision="bought",
                          features={"rule_check": "pass", "rule_passes": [ts + 30]})
    refused = ShadowTrade(mint(), "F", ts + 4, 0.7 * GRAD_PRICE_SOL, 0.7, None, True, decision="past 97% at the buy",
                          no_entry=True, reason="never reached the entry level on the curve",
                          features={"rule_check": "refused"})
    store.candles_put(race.mint, race.ts, {"g": ts + 100, "candles": [list(c) for c in race_c]})
    trades = [race, fine, odd, waiting, refused]
    rec.once(ts + 5000, trades=trades)
    flags = {r["mint"]: r for r in store.recorder_rows("shadow")}
    assert set(flags) == {race.mint, fine.mint, odd.mint}             # not the open one, not a look the rule refused
    assert flags[race.mint]["flag"] == "race cut" and flags[odd.mint]["flag"] == "other"
    assert flags[fine.mint]["flag"] == "traded" and flags[fine.mint]["entry_after_look_s"] == round(
        fine.entry_ts - (ts + 31), 1)
    assert rec._shadow_waiting == 1
    rec._pass_at = -1e18
    rec.once(ts + 5000 + R.FLAG_GIVE_UP_S, trades=trades)             # never settled: "other", once
    flags = {r["mint"]: r for r in store.recorder_rows("shadow")}
    assert flags[waiting.mint]["flag"] == "other" and flags[waiting.mint]["why"] == "never settled"
    assert len(store.recorder_rows("shadow")) == 4
    rec2 = R.Recorders(Config().recorders, Config().strategies.boost, store)   # after a restart: none flagged twice
    rec2.once(ts + 5000 + R.FLAG_GIVE_UP_S, trades=trades)
    assert len(store.recorder_rows("shadow")) == 4 and rec2.written == 0


# ---------------------------------------------------------------- item 3: the agent's last buy


async def test_item3_the_agents_last_buy_comes_from_the_decision_paths_own_reads_at_no_extra_request():
    from .test_chain_paths_nov21 import D0, Coin, Node, book_with, due, trade_for

    counts = {}
    for listen in (False, True):
        node, store = Node(), Store(":memory:")
        d, g = D0, int(D0) + 200
        c = Coin(node, d, g)
        t = trade_for(c, passes=[d, d + 30], buy_submitted_at=d + 31)
        book = book_with(node, store, due(d + 31), [t])
        rec = R.Recorders(Config().recorders, Config().strategies.boost, store)
        if listen:
            rec.attach(shadow=book)
        assert await book.decision_paths_once(due(d + 31)) == 1
        counts[listen] = (len(node.calls), store.decision_path_get(c.mint))
        rec.flush(due(d + 31))
    assert counts[True][0] == counts[False][0]                         # the same reads, not one more
    assert {k: v for k, v in counts[True][1].items() if k != "credits"} == \
        {k: v for k, v in counts[False][1].items() if k != "credits"}  # and the same decision path
    [row] = store.recorder_rows("agent")
    assert row["src"] == "chain" and row["bought"] is True and row["g"] == g and row["agent_covered"] is True
    assert row["n_buys"] == 29 and row["last_s"] == float(c.agent_at[-1] - g) and row["first_s"] == 3.0
    assert row["spend_sol"] == pytest.approx(29 * 0.6, abs=1e-6)
    assert row["x_at"] == pytest.approx(c.standing(c.agent_at[-1]), rel=1e-4)    # from the agent's own event
    assert row["not_read"] == [15, 30, 60] and row["after"] == {"15": None, "30": None, "60": None}
    assert row["windows"] == [[28.0, 44.0, True], [292.0, 322.0, True]]


def test_item3_the_prices_after_the_last_buy_are_kept_only_where_a_covered_read_reaches():
    g = 1000.0
    buys = [(g + 3 + 12 * i, 0.6, 1.0 * GRAD_PRICE_SOL) for i in range(25)]   # the last at g + 291
    pool = [(g + 292, g + 322, True, 1.02 * GRAD_PRICE_SOL, [(g + 300, 1.03 * GRAD_PRICE_SOL),
                                                             (g + 310, 0.98 * GRAD_PRICE_SOL)])]
    out = R.agent_summary(g, buys, True, pool)
    assert out["last_s"] == 291.0 and out["spend_sol"] == 15.0 and out["x_at"] == 1.0
    assert out["after"] == {"15": 1.03, "30": 0.98, "60": None} and out["not_read"] == [60]   # g+351: past g+322
    pool[0] = (g + 292, g + 322, False, 1.02 * GRAD_PRICE_SOL, pool[0][4])        # not covered: nothing read
    assert R.agent_summary(g, buys, True, pool)["not_read"] == [15, 30, 60]
    assert R.agent_summary(g, [], False, pool) == {"agent_covered": False, "n_buys": 0,
                                                   "windows": [[292.0, 322.0, False]]}
    # pump.fun's list: the agent's wallet found as boost._agent_buys finds it, the window to g + 420 read whole
    rows = [[g - 10, "w", True, 1.0, 1.0, 0.99 * GRAD_PRICE_SOL]]
    rows += [[g + 5 + 12 * i, "agent", True, 0.5, 1.0, 1.0 * GRAD_PRICE_SOL] for i in range(20)]   # last g + 233
    rows += [[g + 240 + i, "w2", False, 0.2, 1.0, (0.97 - 0.001 * i) * GRAD_PRICE_SOL] for i in range(100)]
    rows.sort(key=lambda r: r[0])
    buys, covered, pool = R.pumpfun_evidence({"graduation": (g - 60, g + 420, rows, True)}, g)
    out = R.agent_summary(g, buys, covered, pool)
    assert out["n_buys"] == 20 and out["spend_sol"] == 10.0 and out["last_s"] == 233.0 and out["not_read"] == []
    assert out["after"]["15"] == pytest.approx(0.962) and out["after"]["60"] == pytest.approx(0.917)


# ---------------------------------------------------------------- item 4: the fills


async def test_item4_each_paper_fill_keeps_its_decided_price_fill_and_the_trades_inside_its_two_seconds():
    rig = Rig()
    m = mint()
    rig.follow(m)
    rig.write(m, 0.880)
    rig.clock.advance(0.5)
    t, st = rig.trigger(m)
    decided = rig.clock.now()
    assert await rig.eng._boost_buy(t, st, True, "", decided) == 1
    for x in (0.884, 0.893, 0.876):                                      # the 2 s after the decision, on the feed
        rig.clock.advance(0.5)
        rig.write(m, x)
    rig.clock.advance(1.5)
    rig.write(m, 0.95)                                                  # after the window: not in it
    rig.clock.advance(2.5)
    await rig.eng.recorders_once()
    [buy] = [r for r in rig.rows("fill") if r["side"] == "buy"]
    pos = rig.eng.portfolio.open_positions()[0]
    assert buy["position_id"] == pos.id and buy["strategy"] == "boost" and buy["stage"] == "curve"
    assert buy["decided_at"] == pytest.approx(decided) and buy["decided_x"] == pytest.approx(0.88, rel=1e-4)
    assert buy["fill_x"] == pytest.approx(pos.entry_price_usd / 150.0 / GRAD_PRICE_SOL, rel=1e-4)
    assert buy["feed"] == {"n": 3, "open_x": pytest.approx(0.88), "live": True, "max_x": pytest.approx(0.893),
                           "min_x": pytest.approx(0.876)}
    assert buy["path"] is None and rig.store.recorder_counts(0, waiting=True) == {"fill": 1}
    # hours later its decision path holds its raw trades around the buy: the trades inside [decided, +2 s]
    a = math.floor(decided)
    trades = [[1, 0, a - 1, True, 1, 1, 0.870 * GRAD_PRICE_SOL, 0.871 * GRAD_PRICE_SOL],
              [2, 0, a + 1, True, 1, 1, 0.884 * GRAD_PRICE_SOL, 0.889 * GRAD_PRICE_SOL],
              [2, 1, a + 2, False, 1, 1, 0.876 * GRAD_PRICE_SOL, 0.872 * GRAD_PRICE_SOL],
              [3, 0, a + 9, True, 1, 1, 0.95 * GRAD_PRICE_SOL, 0.96 * GRAD_PRICE_SOL]]
    trades = [r + ["pump", "w", "sig"] for r in trades]
    rig.store.decision_raw_put(m, decided, {"v": 4, "decided_at": decided, "windows": {
        "entry": {"from": decided - 10, "to": decided + 60, "covered": True, "trades": trades}}})
    rig.rec._pass_at = -1e18
    rig.rec.once(decided + R.JOIN_AFTER_S + 1)
    [buy] = [r for r in rig.rows("fill") if r["side"] == "buy"]
    assert buy["path"] == {"window": "entry", "covered": True, "n": 2, "px_max": 0.884, "px_min": 0.876,
                           "fill_max": 0.889, "fill_min": 0.872, "block_time_s": 1}
    assert rig.store.recorder_counts(0, waiting=True) == {}


async def test_item4_a_sale_is_kept_too_and_one_outside_its_paths_reads_says_so():
    rig = Rig()
    m = mint()
    t, st = rig.trigger(m)
    assert await rig.eng._boost_buy(t, st, True, "", rig.clock.now()) == 1
    pos = rig.eng.portfolio.open_positions()[0]
    rig.clock.advance(30)
    await rig.eng._sell(pos, 1.0, "time stop", False, rig.clock.now(), pos.entry_price_usd * 0.9)
    rig.clock.advance(5)
    await rig.eng.recorders_once()
    sale = next(r for r in rig.rows("fill") if r["side"] == "sell")
    assert sale["reason"] == "time stop"
    assert sale["decided_x"] == pytest.approx(pos.entry_price_usd * 0.9 / 150.0 / GRAD_PRICE_SOL, rel=1e-4)
    assert sale["feed"] == {"n": 0, "why": "not followed by the feed"}    # the feed never followed this coin
    rig.store.decision_raw_put(m, t.ts, {"v": 4, "decided_at": t.ts, "windows": {
        "entry": {"from": t.ts - 10, "to": t.ts + 20, "covered": True, "trades": []}}})
    rig.rec._pass_at = -1e18
    rig.rec.once(rig.clock.now() + R.JOIN_AFTER_S)
    sale = next(r for r in rig.rows("fill") if r["side"] == "sell")
    assert sale["path"] == {"why": "outside the decision path's reads"}


# ---------------------------------------------------------------- item 5: the changepoint watch, the insider series


def bocpd_reference(y, lam=30.0, sigma=3.0, sigma0=5.0, R_=120, recent=6):
    """research/quant/round2/x-hazard/xh_rules.py's bocpd for one buy, as written there (numpy)."""
    np = pytest.importorskip("numpy")
    H = 1.0 / lam
    n = len(y)
    pr, mu_now = np.empty(n), np.empty(n)
    w = np.zeros(R_ + 1)
    w[0] = 1.0
    sx, cnt = np.zeros(R_ + 1), np.zeros(R_ + 1)
    for i in range(n):
        prec = 1.0 / sigma0 ** 2 + cnt / sigma ** 2
        mu = (sx / sigma ** 2) / prec
        var = sigma ** 2 + 1.0 / prec
        lik = np.exp(-0.5 * (y[i] - mu) ** 2 / var) / np.sqrt(var)
        pw = w * lik
        grow = pw * (1 - H)
        cp = pw.sum() * H
        nw = np.empty(R_ + 1)
        nw[0] = cp
        nw[1:] = grow[:-1]
        nw[R_] += grow[R_]
        tot = nw.sum()
        w = nw / tot if tot > 0 else np.eye(1, R_ + 1)[0]
        nsx, ncnt = np.empty(R_ + 1), np.empty(R_ + 1)
        nsx[0], ncnt[0] = y[i], 1.0
        nsx[1:], ncnt[1:] = sx[:-1] + y[i], cnt[:-1] + 1
        nsx[R_], ncnt[R_] = sx[R_] + y[i], cnt[R_] + 1
        sx, cnt = nsx, ncnt
        prec = 1.0 / sigma0 ** 2 + cnt / sigma ** 2
        mu = (sx / sigma ** 2) / prec
        pr[i] = w[:recent].sum()
        mu_now[i] = float((w * mu).sum())
    return pr, mu_now


def xhazard_bocpd(steps):
    """x-hazard's caller (research/quant/round2/x-hazard/xh_run.py bocpd_gen): each 5-s step's net flow clipped to
    +-15 SOL, then xh_rules.bocpd at lambda 30, sd 3, prior sd 5."""
    np = pytest.importorskip("numpy")
    return bocpd_reference(np.clip(np.asarray(steps, float), -15, 15), lam=30.0, sigma=3.0, sigma0=5.0)


def test_item5_the_changepoint_detector_is_x_hazards_to_the_last_digit():
    rng = random.Random(7)
    y = [rng.gauss(1.0, 3.0) for _ in range(80)] + [rng.gauss(-9.0, 3.0) for _ in range(12)] \
        + [rng.gauss(0.0, 2.0) for _ in range(200)]
    want_pr, want_mu = bocpd_reference(y)
    det = R.Bocpd()
    got = [det.update(v) for v in y]
    assert max(abs(p - w) for (p, _), w in zip(got, want_pr)) < 1e-9
    assert max(abs(m - w) for (_, m), w in zip(got, want_mu)) < 1e-9
    det2 = R.Bocpd()
    for v in y[:50]:
        det2.update(v)
    peeked = det2.peek(y[50])
    assert det2.update(y[50]) == peeked                                  # peek keeps nothing
    assert (R.LAM, R.SIGMA, R.SIGMA0, R.R, R.RECENT, R.P_ALARM, R.MU_ALARM, R.STEP_S, R.CLIP_SOL) == \
        (30.0, 3.0, 5.0, 120, 6, 0.5, -4.0, 5.0, 15.0)                    # x-hazard's settings, frozen here
    assert (R.clip(-20.0), R.clip(25.0), R.clip(-3.5)) == (-15.0, 15.0, -3.5)


def test_item5_a_dump_on_the_curve_gives_the_would_be_sale_on_the_grid_and_at_the_trade_with_the_price_2s_later():
    e0, v = 10_000.0, v_of(0.88)
    w = R.CurveWatch("M", "P1", e0, v, "feed")
    states, flows = [(e0, v)], []
    for i in range(1, 121):                                     # a minute of light buying, 0.2 SOL every half second
        v += 0.2 + (25.0 if i == 41 else 0.0)                   # and one 25-SOL buy at 20.5 s: a step over +15
        states.append((e0 + 0.5 * i, v))
    for j in range(1, 13):                                      # then a dump: 4 SOL out every second for 12 s
        v -= 4.0                                                # (-20 SOL a step: over -15 too)
        states.append((e0 + 60.0 + 1.0 * j, v))
    for t, x in states[1:]:
        w.add(t, x, False, "feed")
    w.add(e0 + 80.0, v, False, "read")                         # a read with nothing new: the grid moves on
    w.advance()
    # the grid's own net flows, as x-hazard's panel takes them (the state standing at each 5-s step)
    for k in range(1, 17):
        T = e0 + 5 * k
        flows.append(max(s for s in states if s[0] <= T)[1] - max(s for s in states if s[0] <= T - 5)[1])
    assert max(flows) > 15 and min(flows) < -15                 # both sides of the clip are used
    want_pr, want_mu = xhazard_bocpd(flows)
    assert w.k == 16 and w.pr == [round(p, 3) for p in want_pr] and w.mu == [round(m, 2) for m in want_mu]
    raw_pr, raw_mu = bocpd_reference(flows)                     # unclipped, the detector would read other numbers
    assert w.mu != [round(m, 2) for m in raw_mu] and w.row()["params"]["clip_sol"] == 15.0
    k = next(i for i in range(16) if want_pr[i] >= 0.5 and want_mu[i] <= -4)
    grid, trade = w.first["grid"], w.first["trade"]
    assert grid["t"] == 5.0 * (k + 1) and grid["mode"] == "grid"
    assert trade["t"] < grid["t"] and trade["t"] > 60.0             # on a trade: within the step, before its end
    v_at = max(s for s in states if s[0] <= e0 + grid["t"])[1]
    assert grid["x"] == pytest.approx(v_at ** 2 / PUMP_CURVE_K / GRAD_PRICE_SOL, rel=1e-4)
    v_2s = max(s for s in states if s[0] <= e0 + grid["t"] + 2)[1]
    assert grid["x2"] == pytest.approx(v_2s ** 2 / PUMP_CURVE_K / GRAD_PRICE_SOL, rel=1e-4)
    assert w.obs[0] == [0.5, round(v_of(0.88) + 0.2, 4)] and len(w.obs) == 132
    w.add(e0 + 90.0, v, True, "feed")                          # completed: the watch ends there
    w.advance()
    assert w.end == "completed" and w.row()["ended_s"] == 90.0 and w.row()["params"]["lam"] == 30.0


async def test_item5_each_held_curve_position_is_watched_from_its_fill_until_it_leaves_the_curve():
    rig = Rig()
    m = mint()
    rig.follow(m)
    rig.write(m, 0.88)
    t, st = rig.trigger(m)
    assert await rig.eng._boost_buy(t, st, True, "", rig.clock.now()) == 1
    pos = rig.eng.portfolio.open_positions()[0]
    w = rig.rec._watches[m]
    assert w.v0_src == "feed" and w.v0 == pytest.approx(v_of(0.88)) and w.position_id == pos.id
    for i in range(1, 7):
        rig.clock.advance(2)
        rig.write(m, 0.88 + 0.002 * i)
    rig.eng.pool_prices = Chain(0.9)
    await _reads(rig, pos)                                               # the engine's own read of the held coin
    await rig.eng.recorders_once()
    assert rig.rec._watches[m].src == {"feed": 6, "read": 1} and rig.rows("bocpd") == []
    await rig.eng._sell(pos, 1.0, "test", False, rig.clock.now(), pos.entry_price_usd)
    rig.clock.advance(5)
    await rig.eng.recorders_once()
    [row] = rig.rows("bocpd")
    assert row["end"] == "left the curve" and row["position_id"] == pos.id and row["steps"] == 2
    assert m not in rig.rec._watches and not rig.rec._watch_curve


async def test_item5_the_insider_watch_keeps_its_whole_balance_series_not_only_its_first_alarm():
    rig = Rig()
    m = mint()
    balances = [{"a1": 6e13, "a2": 4e13}, {"a1": 6e13, "a2": 4e13}, {"a1": 5e13, "a2": 4e13},
                {"a1": 3e13, "a2": 4e13}, {"a1": 3e13, "a2": 1e13}]
    calls = []

    class Rpc:
        async def get_multiple_accounts_parsed(self, addrs):
            calls.append(addrs)
            b = balances[min(len(calls) - 1, len(balances) - 1)]
            return [{"data": {"parsed": {"info": {"tokenAmount": {"amount": str(int(b[a]))}}}}} for a in addrs]

    alarm = InsiderAlarm(Rpc())
    alarm.watches[m] = InsiderWatch(m, {"a1": 6e13, "a2": 4e13}, 1e14, rig.clock.now())
    rig.eng.insider_alarm = alarm
    for _ in range(14):
        rig.clock.advance(10)
        await rig.eng.insider_alarm_once()
    assert len(calls) == 12                                          # the watch's own reads, nothing more
    assert m not in alarm.watches                                    # watch mode: dropped once both alarms are kept
    await rig.eng.recorders_once()
    [row] = rig.rows("insider")
    assert row["accounts"] == 2 and row["held"] is False and row["end"] == "the watch ended"
    assert [p[:3] for p in row["polls"]][:5] == [[10.0, 1.0, 0.0], [20.0, 1.0, 0.0], [30.0, 0.9, 0.1],
                                                 [40.0, 0.7, 0.3], [50.0, 0.4, 0.6]]
    assert len(row["polls"]) == 12 and row["polls"][-1][:3] == [120.0, 0.4, 0.6]   # past its first alarm, at 30 s


# ---------------------------------------------------------------- the hot path


class Broken:
    """Every hook raises."""

    def __getattr__(self, name):
        def boom(*a, **k):
            raise ValueError("broken recorder 0.123456 SOL")
        return boom


class NoJournal:
    """A journal that refuses everything (and counts that it was asked)."""

    asked = 0

    def __getattr__(self, name):
        NoJournal.asked += 1
        raise OSError("database is locked")


class Chain:
    """The chain's curves, every coin at x of the graduation price."""

    def __init__(self, x):
        self.x = x

    async def curve_prices(self, ms):
        return {m: CurvePrice(self.x * GRAD_PRICE_SOL, v_of(self.x), False) for m in ms}

    def forget(self, m):
        pass


async def _reads(rig, pos):
    """The engine's own read of a held curve coin (its exit jobs closed unrun: this is about the read)."""
    for job in await rig.eng._curve_price_jobs([pos], rig.clock.now()):
        job.close()


async def _trade_day(rig):
    """A scan, a buy, its held reads, an insider poll, and its sale: what the hooks see in a trade's life."""
    rig.eng.boost_api = FakeScanApi([coin(mint(), frac=0.62, now=NOW)])
    await rig.eng.boost_once()
    m = mint()
    rig.follow(m)
    rig.write(m, 0.88)
    t, st = rig.trigger(m)
    bought = await rig.eng._boost_buy(t, st, True, "", rig.clock.now())
    pos = rig.eng.portfolio.open_positions()[0]
    rig.clock.advance(2)
    rig.write(m, 0.9)
    rig.eng.pool_prices = Chain(0.9)
    await _reads(rig, pos)
    rig.eng._rec("on_insider_poll", m, rig.clock.now(), None, None, True)
    rig.clock.advance(2)
    await rig.eng._sell(pos, 1.0, "test", False, rig.clock.now(), 0.9 * GRAD_PRICE_SOL * rig.eng.sol_price)
    return bought, pos, st


async def test_a_recorder_that_fails_never_touches_a_trade_and_its_hooks_never_touch_the_journal(caplog):
    caplog.set_level(logging.DEBUG)
    off = Config()
    off.recorders.part1 = False
    base = Rig(off)
    assert base.eng.recorders is None
    want = await _trade_day(base)

    broken = Rig()
    broken.eng.recorders = Broken()
    got = await _trade_day(broken)
    assert got[0] == want[0] == 1 and got[2].decision == want[2].decision == "bought"
    assert broken.eng.portfolio.cash_sol == pytest.approx(base.eng.portfolio.cash_sol)
    assert got[1].realized_sol == pytest.approx(want[1].realized_sol) and not broken.eng.portfolio.open_positions()
    assert broken.eng._rec_failed >= 6                               # every hook failed, and nothing else did

    quiet = Rig()
    real_store = quiet.rec.store
    quiet.rec.store = NoJournal()
    NoJournal.asked = 0
    got = await _trade_day(quiet)
    assert NoJournal.asked == 0 and quiet.eng._rec_failed == 0       # the hooks wrote nothing, read nothing
    assert got[0] == 1 and quiet.eng.portfolio.cash_sol == pytest.approx(base.eng.portfolio.cash_sol)
    quiet.clock.advance(10)
    await quiet.eng.recorders_once()                                 # its own pass: refused, kept, counted
    assert quiet.rec.write_failed == 1 and quiet.rec._out and quiet.rec.errors["write"] == 1
    quiet.rec.store = real_store
    quiet.rec._kv_at = -1e18
    assert await quiet.eng.recorders_once() == 0                      # backing off a minute after the refusal
    quiet.clock.advance(R.WRITE_BACKOFF_S)
    assert await quiet.eng.recorders_once() == 3                      # written once the journal takes them again
    assert quiet.store.recorder_counts(0) == {"fill": 2, "bocpd": 1}  # the buy, the sale, the curve watch
    assert "0.123456" not in caplog.text                              # a failure is logged by its kind only


# ---------------------------------------------------------------- blinding


async def test_nothing_outcome_like_reaches_doctor_today_telegram_or_the_log(tmp_path, caplog):
    import argparse

    from memebot.cli import doctor_checks
    from memebot.today import today_text

    caplog.set_level(logging.DEBUG)
    rig = Rig()
    rig.store = rig.eng.store = Store(tmp_path / "j.db")
    rig.rec.store = rig.store
    await _trade_day(rig)
    rig.rec.failed("look", ValueError("0.876543"), rig.clock.now())   # a failure whose text holds a value
    m = mint()
    rig.follow(m)
    w = rig.rec._watches.setdefault(m, R.CurveWatch(m, "P9", rig.clock.now(), v_of(0.876543), "feed"))
    for i in range(1, 40):
        w.add(rig.clock.now() + i, v_of(0.876543) - 2.5 * i, False, "feed")   # a dump: alarms with prices
    rig.clock.advance(200)
    await rig.eng.recorders_once()
    rig.rec.stop(rig.clock.now())
    rows = {item: rig.store.recorder_rows(item) for item in R.ITEMS}
    assert rows["look"] and rows["fill"] and rows["bocpd"]
    assert any(r["first"] for r in rows["bocpd"])
    values = set()
    for r in rows["bocpd"] + rows["fill"] + rows["look"]:
        for a in r.get("alarms") or []:
            values |= {str(a["x"]), str(a["x2"])}
        values |= {str(r.get("fill_x")), str(r.get("decided_x"))}
        values |= {str(p[2]) for p in r.get("path") or [] if p[2]}
    values -= {"None"}
    assert values
    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text(f"storage:\n  db_path: {tmp_path / 'j.db'}\n", encoding="utf-8")
    checks = doctor_checks(argparse.Namespace(config=str(cfg_path), db=str(tmp_path / "j.db"), net=False))
    [line] = [t for _, _, t in checks if t.startswith("report-only recorders")]
    screen = today_text(str(cfg_path), str(tmp_path / "j.db"))
    bad = ("price", "return", "profit", "loss", "gain", " win", "graduat", "sold", "sale", "alarm", "pnl", "result",
           "race", "candle", "traded", "complet", "jackpot", "SOL")
    # the recorders' own log lines (the engine's trade lines, prices and all, are its own and unchanged)
    logged = [r.getMessage() for r in caplog.records if r.name == R.__name__ or "recorder" in r.getMessage()]
    assert any("failure" in t for t in logged)
    for text in (line, screen, *logged, *(t for _, t in rig.sent if "recorder" in t.lower())):
        for v in values | {"0.876543"}:
            assert v not in text, v
    assert not any(word in line.lower() for word in bad if word != "SOL") and "SOL" not in line
    assert "recorders" not in screen                                 # a NOTE, not a FIX: /today doesn't carry it
    assert all("recorder" not in t.lower() for _, t in rig.sent)      # nothing goes to Telegram
    src = inspect.getsource(R)
    assert ".send(" not in src and "notify" not in src and "log.info" not in src   # it sends nothing, says nothing
    assert line.startswith("report-only recorders (Part 1; counts only, nothing shown before a registered read): "
                           "last 24 h: looks ")


def test_the_doctor_line_counts_rows_coverage_and_errors_only():
    store, now = Store(":memory:"), NOW
    cfg = Config()
    rows = [("look", f"m{i}:1", now - 60 * i, 1, '{"slots":24,"scans":%d,"path":[[5,0.9,0.9]]}' % (24 - i))
            for i in range(4)]
    rows += [("fill", "p:buy:1", now - 30, 0, '{"x":0.8}'), ("shadow", "s:1", now - 2 * DAY, 1, "{}")]
    store.recorder_put(rows)
    store.kv_set(R.KV_KEY, {"at": now - 120, "errors": {}, "write_failed": 0, "shadow_waiting": 3})
    ok, text = R.doctor_line(store, cfg, now)
    assert ok is True
    assert "looks 4 (scans seen 94%)" in text and "shadow flags 0 (3 waiting)" in text
    assert "fills 1 (1 waiting for their decision path)" in text and "recorder errors 0, last pass 2 min ago" in text
    assert "6 rows" in text and "kept 120 days" in text and "0.8" not in text
    store.kv_set(R.KV_KEY, {"at": now - 120, "errors": {"write": 2, "agent": 1}, "write_failed": 2, "dropped": 4})
    assert R.doctor_line(store, cfg, now)[0] is None and "recorder errors 7" in R.doctor_line(store, cfg, now)[1]
    cfg.recorders.part1 = False
    assert "[OFF]" in R.doctor_line(store, cfg, now)[1]
    assert R.doctor_line(Store(":memory:"), cfg, now) is None          # off and nothing kept: no line


# ---------------------------------------------------------------- pruning, size, the flag, the fingerprint


def test_the_rows_are_pruned_after_retain_days_once_a_day_and_kept_forever_at_zero():
    store, now = Store(":memory:"), NOW
    cfg = Config()
    store.recorder_put([("look", "old", now - 121 * DAY, 1, "{}"), ("bocpd", "old", now - 130 * DAY, 1, "{}"),
                        ("look", "new", now - 119 * DAY, 1, "{}"), ("fill", "new", now - DAY, 0, "{}")])
    rec = R.Recorders(cfg.recorders, cfg.strategies.boost, store)
    rec.once(now)
    assert sorted(r[0] + ":" + r[1] for r in store.query("SELECT item, key FROM recorder_rows")) == \
        ["fill:new", "look:new"]
    store.recorder_put([("look", "old", now - 121 * DAY, 1, "{}")])
    rec.once(now + 60)                                               # the same UTC day: no second prune
    assert store.recorder_counts(0)["look"] == 2
    cfg.recorders.retain_days = 0
    keep = R.Recorders(cfg.recorders, cfg.strategies.boost, store)
    keep.once(now + DAY)
    assert store.recorder_counts(0)["look"] == 2


def test_a_busy_day_stays_small():
    """An upper bound on a day's rows (research/quant/RECORDERS_NOV21.md, How it's built): 80 looks, 80 shadow flags,
    80 decision paths, 30 fills, 15 held coins (3 of them never graduating, watched the whole 2 h at a trade a second)
    and 80 insider series (10 of them polled every 10 s for 2 h)."""
    store, now = Store(":memory:"), NOW
    cfg = Config()
    rec = R.Recorders(cfg.recorders, cfg.strategies.boost, store)
    rng = random.Random(3)
    for i in range(80):
        rec._looks[f"L{i}"] = {"mint": mint(), "look_at": now, "clocks": {"scan_at": now, "validated_at": now + 0.4,
                                                                         "outcome_at": now + 1.2},
                               "bought": i % 3 == 0, "decision": "bought", "rule": "pass", "again": False,
                               "frac0": 0.88123,
                               "decided_x": 0.88456, "path": [[5.0 * k, 0.88123 + k / 999, 0.88456 + k / 999]
                                                              for k in range(1, 25)],
                               "scans": 24, "priced": 24, "completed_at": now + 77.7, "completed_src": "feed",
                               "migration_at": now + 80.1, "decisions": []}
        rec._put("shadow", f"S{i}", now, {"v": 1, "mint": mint(), "trigger_ts": now, "look_at": now + 30,
                                          "decision": "bought", "flag": "race cut", "reason": "never reached the "
                                          "entry level on the curve", "at_level": 2, "cut": 2, "candles": 40})
        rec._put("agent", f"A{i}", now, {"v": 1, "mint": mint(), "d": now, "g": now + 200, "src": "chain",
                                         "bought": True, **R.agent_summary(now, [(now + 3 + 12 * k, 0.6, 1.1e-7)
                                                                                for k in range(29)], True, [])})
        polls = 720 if i < 10 else 18
        rec._put("insider", f"I{i}", now, {"v": 1, "mint": mint(), "armed_at": now, "accounts": 19,
                                           "supply_pct": 31.123, "held": True, "end": "the watch ended",
                                           "polls": [[10.0 * k, round(1 - k / 9999, 5), round(k / 9999, 5),
                                                      round(0.3 + rng.random() / 3, 5)] for k in range(polls)]})
    for i in range(30):
        rec._fills.append({"side": "buy", "mint": mint(), "position_id": f"p{i}", "strategy": "boost",
                           "stage": "curve", "decided_at": now, "filled_at": now + 0.9, "latency_ms": 912.3,
                           "reason": "BOOST: 88% of graduation", "sol_usd": 150.1234, "decided_x": 0.88123,
                           "fill_x": 0.89456})
    for i in range(15):
        w = R.CurveWatch(mint(), f"p{i}", now, v_of(0.88), "feed")
        n = 7200 if i < 3 else 120
        v = v_of(0.88)
        for k in range(1, n + 1):
            v = max(40.0, v + rng.gauss(-0.05, 1.0))
            w.add(now + k, v, False, "feed")
        w.advance()
        rec._watches[w.mint] = w
    rec.stop(now + 7300)
    rows, mb = store.recorder_size()
    assert rows == 80 * 4 + 30 + 15
    assert mb < 1.0, mb                                              # ~0.7 MB on this busy day


def test_the_flag_switches_each_item_and_the_fingerprint_stays_put():
    cfg = Config()
    assert cfg.recorders.part1 and cfg.recorders.retain_days == 120.0
    assert policy_fingerprint(cfg, boost.FILL_MODEL) == "1eef0f8e"
    for k in ("part1", "looks", "shadow_flags", "agent", "fills", "watch"):
        c = Config()
        setattr(c.recorders, k, False)
        assert policy_fingerprint(c, boost.FILL_MODEL) == "1eef0f8e"
    c = Config()
    c.recorders.looks = c.recorders.watch = False
    rec = R.Recorders(c.recorders, c.strategies.boost, Store(":memory:"))
    rec.on_look(_Obj(mint="M", frac=0.88), NOW, {}, True, "bought", "pass", False)
    rec.on_fill("buy", _order("M"), _Obj(price_usd=1.0, simulated=True), NOW + 1)
    assert not rec._looks and not rec._watches and len(rec._fills) == 1
    import yaml

    example = yaml.safe_load(open("config.example.yaml", encoding="utf-8"))
    assert set(example["recorders"]) == set(Config().recorders.model_dump())
    assert Config.model_validate(example).recorders == Config().recorders


# ---------------------------------------------------------------- the outside review's fixes (S4-S7, notes)


def test_a_refused_write_backs_off_a_minute_and_the_rows_wait_in_memory_capped():
    """S4: each refused commit holds the loop for the journal's busy timeout, so a refusal isn't tried again for
    WRITE_BACKOFF_S."""
    import sqlite3

    store = Store(":memory:")
    rec = R.Recorders(Config().recorders, Config().strategies.boost, store)
    asked, real = [], store.recorder_put

    def locked(rows):
        asked.append(len(rows))
        raise sqlite3.OperationalError("database is locked")

    store.recorder_put = locked
    for s in range(12):                                                # a minute of passes, 5 s apart
        rec._put("look", f"k{s}", NOW, {})
        assert rec.once(NOW + 5 * s) == 0
    assert asked == [1] and len(rec._out) == 12 and rec.errors == {"write": 1}
    assert store.kv_get(R.KV_KEY) is None                              # the status waits too
    store.recorder_put = real
    assert rec.once(NOW + R.WRITE_BACKOFF_S + 1) == 12 and store.kv_get(R.KV_KEY)["write_failed"] == 1
    rec._out = [("look", str(i), NOW, 1, "{}") for i in range(R.MAX_UNWRITTEN + 10)]
    rec._write_after = NOW + 1e6
    assert rec.flush(NOW + 100) == 0 and len(rec._out) == R.MAX_UNWRITTEN
    assert rec.flush(NOW + 100, final=True) == R.MAX_UNWRITTEN         # the bot stops: one try whatever the back-off


def test_a_decision_path_the_agent_recorder_cant_read_is_counted_and_rows_are_dated_at_the_decision():
    """S5 and a note: a failure is counted where doctor sees it; a row's time is its decision, graduated or not."""
    store = Store(":memory:")
    rec = R.Recorders(Config().recorders, Config().strategies.boost, store)
    t = ShadowTrade(mint(), "C", NOW, 0.7 * GRAD_PRICE_SOL, 0.7, None, True, features={"buy_submitted_at": NOW + 1})
    rec.on_decision_path("chain", t, NOW, NOW + 200, {"spans": {"agent": object()}, "windows": {}})
    assert rec.errors == {"agent": 1} and rec._out == []
    rec.on_decision_path("chain", t, NOW, NOW + 200, {"spans": {}, "windows": {}})
    t2 = ShadowTrade(mint(), "D", NOW, 0.7 * GRAD_PRICE_SOL, 0.7, None, True)
    rec.on_decision_path("chain", t2, NOW + 5, None, {})
    rec.flush(NOW)
    assert sorted(r["ts"] for r in store.query("SELECT ts FROM recorder_rows")) == [NOW, NOW + 5]


async def test_a_first_insider_poll_whose_read_failed_isnt_kept_as_nothing_sold():
    """S6: the series starts from the arming's 0 checks, and a poll without a balance read is skipped."""
    m = mint()
    tries = []

    class Rpc:
        async def get_multiple_accounts_parsed(self, addrs):
            tries.append(1)
            if len(tries) in (1, 3):
                raise RuntimeError("429")
            return [{"data": {"parsed": {"info": {"tokenAmount": {"amount": str(int(9e13))}}}}} for _ in addrs]

    alarm = InsiderAlarm(Rpc())
    alarm.watches[m] = w = InsiderWatch(m, {"a1": 1e14}, 1e14, NOW)
    rec = R.Recorders(Config().recorders, Config().strategies.boost, Store(":memory:"))
    for i in range(1, 4):
        await alarm.check(m)
        rec.on_insider_poll(m, NOW + 10 * i, w, None, False)
    assert rec._insider[m]["polls"] == [[20.0, 0.9, 0.1, None]]        # the failed first and third reads: not kept


def test_the_hooks_read_their_objects_fields_inside_the_guard():
    """S7: the engine hands its objects over (the order, the fill, the curve read, the event, the trigger); a field
    that can't be read fails inside the recorders' guard, never on the trading path."""
    rig = Rig()

    class Bad:
        def __getattr__(self, name):
            raise RuntimeError("no such field")

    rig.rec._looks["M"] = {"look_at": NOW}
    for hook, args in (("on_fill", ("buy", Bad(), Bad(), NOW)), ("on_curve_read", ("M", NOW, Bad())),
                       ("on_migration", (Bad(),)), ("on_look", (Bad(), NOW, {}, True, "bought", None, False)),
                       ("on_insider_poll", ("M", NOW, Bad(), None, True))):
        rig.eng._rec(hook, *args)
    assert rig.eng._rec_failed == 5
    src = inspect.getsource(Engine)
    for call in ('_rec("on_fill", "buy", req, fill,', '_rec("on_fill", "sell", req, fill,',
                 '_rec("on_curve_read", p.mint, now, cp)', '_rec("on_migration", ev)', '_rec("on_look", t, now,'):
        assert call in src, call


async def test_the_backtest_runner_leaves_the_recorders_off_and_memory_is_capped_without_the_loop():
    """A note: the simulation never runs the recorders' loop, so it doesn't build them; and an engine without the
    loop keeps at most MAX_PENDING looks and fills."""
    from memebot.backtest.runner import run_simulation

    cfg = Config()
    res = await run_simulation(cfg, hours=0.05, step_s=30.0)
    assert res.engine.recorders is None and cfg.recorders.part1 is True   # the caller's config is untouched
    rec = R.Recorders(cfg.recorders, cfg.strategies.boost, Store(":memory:"))
    for i in range(R.MAX_PENDING + 5):
        rec.on_fill("sell", _order(f"m{i}"), _Obj(price_usd=1.0, simulated=True), NOW)
        rec.on_look(_Obj(mint=f"m{i}", frac=0.88), NOW, {}, False, "paused", None, False)
    assert len(rec._fills) == len(rec._looks) == R.MAX_PENDING and rec.dropped == 10


def test_the_engine_attaches_the_feed_and_the_decision_paths_once():
    from memebot.data.curve_feed import ScanSources

    rig = Rig()
    feed = CurveFeed("ws://none", clock=rig.clock.now)
    rig.eng.boost_api = ScanSources(FakeScanApi([]), feed, "fallback")
    rig.eng.recorders.feed = None
    rig.eng._recorders_attach()
    rig.eng._recorders_attach()                                       # a second start adds nothing
    assert feed.listeners == [rig.rec.on_feed_write] and rig.rec.feed is feed
    assert rig.eng.shadow.path_listener == rig.rec.on_decision_path
    rig.eng.boost_api = FakeScanApi([])                               # the board alone: no feed, still the paths
    rig.eng._recorders_attach()
    assert rig.rec.feed is feed


def test_the_recorders_ask_no_rpc_of_their_own():
    src = inspect.getsource(R)
    for word in ("rpc", "call(", "httpx", "getTransactions", "getMultipleAccounts", "await "):
        assert word not in src.replace("RPC request of their own", "").replace("no RPC", ""), word
    assert Stage.CURVE.value == "curve"
