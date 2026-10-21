"""The opportunity ledger (fifth outside review, Part B, Oct 20): every BOOST trigger's stages as "opp" events, kept
forever and never overwritten, plus the scanner's hourly uptime. Recording only: no decision changes."""

import json

from memebot.config import Config
from memebot.engine import OPP_VERSION, Engine
from memebot.execution.paper import PaperExecutor
from memebot.portfolio.store import Store
from memebot.strategy.boost import BoostScanner
from memebot.utils.clock import SimClock

from .test_boost import NOW, FakeScanApi, coin, healthy_book
from .test_engine import FakeMarket


def ledger(eng):
    rows = eng.store.conn.execute("SELECT ts, mint, message, data FROM events WHERE kind = 'opp' ORDER BY id").fetchall()
    return [(m, msg, json.loads(d)) for _, m, msg, d in rows]


def engine(max_positions=1):
    cfg = Config()
    cfg.strategies.migration.enabled = False
    cfg.paper.fail_rate, cfg.paper.extra_slippage_bps = 0.0, 0
    cfg.strategies.boost.max_positions = max_positions
    clock = SimClock(start=NOW)
    eng = Engine(cfg, FakeMarket(clock), PaperExecutor(cfg.paper, cfg.execution, clock=clock, sleep_for_latency=False),
                 Store(":memory:"), clock=clock)
    eng.boost_scanner = BoostScanner(cfg.strategies.boost)
    eng.shadow = healthy_book(NOW)
    eng.shadow.cfg = cfg.strategies.boost

    async def nothing():
        pass

    class Alarm:
        watches: dict = {}

    eng.insider_alarm = Alarm()
    eng._arm_insider_alarm = lambda mint, symbol, st, now: nothing()
    eng.shadow.crowd_at_buy = lambda st, now: nothing()
    return eng, clock


async def test_each_stage_is_kept_where_the_shadow_book_keeps_only_the_last_decision():
    eng, clock = engine()
    eng.boost_api = FakeScanApi([coin("HELD", frac=0.88, now=NOW), coin("WAIT", frac=0.88, now=NOW),
                                 coin("NEVER", frac=0.88, now=NOW)])
    await eng.boost_once()
    clock.advance(16)
    assert await eng.boost_once() == 1                        # HELD takes the only slot; WAIT and NEVER find none
    clock.advance(5)
    await eng.boost_once()                                    # still full: nothing tried, nothing written
    held = eng.portfolio.open_positions()[0]
    await eng._sell(held, 1.0, "test", False, clock.now(), held.entry_price_usd)
    clock.advance(5)
    eng.boost_api = FakeScanApi([coin("WAIT", frac=0.90, now=NOW), coin("NEVER", frac=0.99, complete=True, now=NOW)])
    assert await eng.boost_once() == 1

    rows = ledger(eng)
    assert all(d["v"] == OPP_VERSION and d["stage"] == msg for _, msg, d in rows)
    stages = {m: [msg for mm, msg, _ in rows if mm == m] for m in ("HELD", "WAIT", "NEVER")}
    assert stages == {"HELD": ["watch", "look", "decide", "end"],
                      "WAIT": ["watch", "look", "decide", "decide", "end"],     # its second try needs no new look
                      "NEVER": ["watch", "look", "decide", "end"]}
    first = {m: d for m, msg, d in rows if msg == "look"}
    assert first["WAIT"]["held_s"] == 16.0 and first["WAIT"]["frac"] == 0.88
    wait = [d for m, msg, d in rows if m == "WAIT" and msg == "decide"]
    assert [(d["bought"], d["again"], d["decision"]) for d in wait] == [(False, False, "slots full"),
                                                                       (True, True, "bought")]
    assert wait[1]["fill_frac"] is not None and wait[1]["price_src"] == "pumpfun"
    # the shadow book reads NEVER's end as "slots full"; the ledger also keeps what really ended its watch
    never = next(t for t in eng.shadow.trades if t.mint == "NEVER")
    [end] = [d for m, msg, d in rows if m == "NEVER" and msg == "end"]
    assert never.decision == "slots full"
    assert end["why"].startswith("graduated during") and end["slot_wait_since"] == NOW + 16
    eng.shadow.store = eng.store
    assert eng.shadow.opportunity_line(clock.now() + 1) == ("  opportunity ledger, last 7 days: watched 3, look passed "
                                                            "3, bought 2; not bought after the look: slots full 1")


async def test_the_scanners_hours_go_into_the_ledger_and_a_sleep_isnt_counted_up():
    eng, clock = engine()

    class Refused:
        async def scan_coins(self):
            raise RuntimeError("429")

    eng.boost_api = FakeScanApi([])
    await eng.boost_once()
    eng.boost_api = Refused()
    for _ in range(6):                                        # the fifth failure starts a back-off
        clock.advance(2)
        await eng.boost_once()
    eng.offline_since = clock.now()
    clock.advance(2)
    await eng.boost_once()
    assert ledger(eng) == []                                  # written once the hour is over, or the scans stop
    eng.offline_since = None
    eng.boost_api = FakeScanApi([])
    clock.advance(3 * 3600)                                   # the PC slept three hours
    await eng.boost_once()
    [(_, msg, up)] = ledger(eng)
    assert msg == "up" and (up["from"], up["to"]) == (NOW, NOW + 14)
    assert (up["scans"], up["failed"], up["backoff"], up["offline"]) == (1, 5, 1, 1)
    assert up["ok_s"] == 0.0           # sixth review, finding 6: failing, backing off and offline aren't seeing coins
    s0 = NOW + 14 + 3 * 3600
    for _ in range(60):                                       # then an hour of scans a minute apart
        clock.advance(60)
        await eng.boost_once()
    ups = [d for _, m, d in ledger(eng) if m == "up"]
    # written every 10 minutes now (a crash loses less), back to back: each goes on from the last one's end, and with
    # every scan working, the whole of each counts as seeing coins
    assert ups[1]["from"] == s0 and len(ups) == 7
    assert all(b["from"] == a["to"] for a, b in zip(ups[1:], ups[2:]))
    assert all(d["ok_s"] == d["to"] - d["from"] for d in ups[1:])

    book = eng.shadow
    book.store = eng.store
    line = book.opportunity_line(clock.now() + 1, days=1)
    # 14 + 6 x 540 s running of 86400, 3240 of them seeing coins; 7 of 63 scans failed
    assert line.endswith("scanner running 4% of the window, seeing coins 4%, 11% of its scans failed")


async def test_the_look_records_its_own_on_chain_prices(monkeypatch):
    """A decision-anchored scorer (research/EDGE_TEST.md item 2) needs an entry price for every coin the look passed,
    bought or not: the curve on-chain at the look and when a fill would land."""
    import memebot.engine as engine_mod
    from memebot.constants import PUMP_GRADUATION_MCAP_SOL, PUMP_TOTAL_SUPPLY_TOKENS
    from memebot.data.pool_price import CurvePrice

    monkeypatch.setattr(engine_mod, "OPP_PRICE_AFTER_S", (0.0, 0.01))
    eng, clock = engine()
    reads = iter([0.88, 0.91])

    class Chain:
        async def curve_prices(self, mints):
            return {m: CurvePrice(next(reads) * PUMP_GRADUATION_MCAP_SOL / PUMP_TOTAL_SUPPLY_TOKENS, 100.0, False)
                    for m in mints}
    eng.pool_prices = Chain()
    await eng._opp_prices("WAIT", clock.now())
    [(mint, msg, d)] = [x for x in ledger(eng) if x[1] == "price"]
    assert mint == "WAIT" and d["frac"] == {"0": 0.88, "0.01": 0.91} and d["look_at"] == NOW
