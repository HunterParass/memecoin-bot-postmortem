"""Every graduation's next 24 h (the owner, Oct 22: "track the data in every way we can"): kept, followed up once,
in two windows that each fit one candle request; and the market's pace in the scanner's uptime records."""

from memebot.portfolio.store import Store
from memebot.strategy.boost import GRAD_PRICE_SOL
from memebot.strategy.followup import (
    DUE_AFTER_S,
    GIVE_UP_S,
    MAX_RETRY_S,
    RETRY_S,
    TRIES,
    WINDOW_S,
    followups_once,
    summarize,
)
from memebot.strategy.ledger_check import graduates

G = 1_792_000_000.0


def candle(t, x, hi=None, lo=None):
    p = x * GRAD_PRICE_SOL
    return (t, p, (hi or x) * GRAD_PRICE_SOL, (lo or x) * GRAD_PRICE_SOL, p)


def test_the_summary_of_a_graduates_day():
    cs = [candle(G - 30, 1.0), candle(G + 60, 1.2, hi=1.5), candle(G + 600, 0.8, lo=0.5), candle(G + 7200, 3.0, hi=4.0),
          candle(G + 50_000, 2.0)]
    s = summarize(cs, G)
    assert (s["x5m"], s["x30m"], s["x1h"], s["x6h"], s["x24h"]) == (1.2, 0.8, 0.8, 3.0, 2.0)   # the last close so far
    assert s["max_x"] == 4.0 and s["max_at_min"] == 120.0 and s["min_x"] == 0.5
    assert s["last_min"] == round(50_000 / 60, 1) and s["minutes"] == 4 and len(s["c15"]) == 96
    assert summarize([candle(G - 30, 1.0)], G) is None                     # nothing after the graduation


class Api:
    def __init__(self, fail=0, empty=False):
        self.asked, self.fail, self.empty = [], fail, empty

    async def candles(self, mint, created_ms, before_s):
        self.asked.append((created_ms / 1000, before_s))
        if self.fail:
            self.fail -= 1
            raise RuntimeError("HTTP 403")
        if self.empty:
            return []
        start = created_ms / 1000
        return [candle(start + 60 * k, 1.0 + k / 1000) for k in range(int((before_s - start) // 60))]


async def test_each_graduation_is_kept_once_and_followed_up_24_h_later_in_two_windows():
    store = Store(":memory:")
    store.graduate_put("A", G, {"pool": "P"})
    store.graduate_put("A", G + 5, {"pool": "other"})                     # the stream repeated it: the first stays
    api = Api()
    assert await followups_once(store, api, G + DUE_AFTER_S - 1) == 0 and not api.asked   # not due yet
    assert await followups_once(store, api, G + DUE_AFTER_S + 1) == 1
    (a0, a1), (b0, b1) = api.asked
    assert (a0, a1 - a0, b0) == (G, WINDOW_S, G + WINDOW_S) and (a1 - a0) / 60 <= 1000 and (b1 - b0) / 60 <= 1000
    assert store.graduates_due(G + 10**6, G + 10**6, 10) == [] and store.graduates_count() == (1, 1, 0)
    [row] = store.conn.execute("SELECT data FROM graduates").fetchall()
    assert '"pool":"P"' in row["data"] and '"after24"' in row["data"]


async def test_a_site_block_backs_off_and_is_given_up_a_week_after_the_graduation():
    """A failed request (a site block) waits an hour, doubling to MAX_RETRY_S, and isn't given up until GIVE_UP_S
    after the graduation (the twelfth review, Oct 26: six hourly tries lost every graduate due in a 6 h+ block)."""
    store = Store(":memory:")
    store.graduate_put("B", G, {})
    api = Api(fail=10**6)
    now = G + DUE_AFTER_S + 1
    assert await followups_once(store, api, now) == 0 and len(api.asked) == 1
    assert await followups_once(store, api, now + 60) == 0 and len(api.asked) == 1   # a site block: wait an hour
    t, waits = now, []
    while store.graduates_due(G + 10**7, G + 10**7, 10):
        nxt = min(r["next_try"] for r in store.conn.execute("SELECT next_try FROM graduates"))
        waits.append(nxt - t)
        t = nxt
        await followups_once(store, api, t)
    assert waits[:5] == [RETRY_S, 2 * RETRY_S, 4 * RETRY_S, MAX_RETRY_S, MAX_RETRY_S]
    assert G + GIVE_UP_S <= t < G + GIVE_UP_S + MAX_RETRY_S and store.graduates_count() == (1, 0, 1)
    assert "1 kept, 0 with their follow-up, 1 whose candles never came" in graduates(store)[1]


async def test_answers_without_candles_are_given_up_after_their_tries():
    store = Store(":memory:")
    store.graduate_put("E", G, {})
    api = Api(empty=True)
    now = G + DUE_AFTER_S + 1
    for k in range(TRIES):
        assert await followups_once(store, api, now + k * RETRY_S) == 0
    assert len(api.asked) == 2 * TRIES and store.graduates_count() == (1, 0, 1)


async def test_the_engine_keeps_every_graduation_and_the_market_pace_in_its_uptime_records():
    import json

    from memebot.data.pumpportal import PumpMigration

    from .test_boost import boost_engine

    eng = boost_engine([10.0] * 20)
    await eng.on_pump_event(PumpMigration(mint="GRAD1", pool="POOL1", signature="s", ts=eng.clock.now()))
    assert store_rows(eng.store) == ["GRAD1"]
    eng.sol_price = 150.0
    eng._opp_scan(eng.clock.now(), "scans")
    eng._opp_flush(eng.clock.now() + 1)
    [r] = eng.store.query("SELECT data FROM events WHERE kind = 'opp' AND message = 'up'", ())
    d = json.loads(r["data"])
    assert d["grads_1h"] == 1 and "launches_1h" in d and d["sol_usd"] == 150.0


def store_rows(store):
    return [r["mint"] for r in store.conn.execute("SELECT mint FROM graduates")]


async def test_export_graduates_writes_every_graduation_with_its_day(tmp_path):
    import csv

    from memebot.cli import main

    db = tmp_path / "memebot.db"
    store = Store(str(db))
    store.graduate_put("A", G, {"pool": "P"})
    store.graduate_put("B", G + 60, {"pool": "Q"})
    await followups_once(store, Api(), G + DUE_AFTER_S + 1, max_n=1)
    store.conn.close()
    out = tmp_path / "g.csv"
    assert main(["export-graduates", str(out), "--db", str(db)]) == 0
    rows = list(csv.DictReader(open(out)))
    assert [r["mint"] for r in rows] == ["A", "B"] and rows[0]["followed"] == "True" and rows[1]["followed"] == "False"
    assert rows[0]["rule_watched"] == "False" and float(rows[0]["x24h"]) > 1 and len(rows[0]["c15"].split()) == 96
