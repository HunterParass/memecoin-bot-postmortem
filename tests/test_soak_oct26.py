"""The soak test's fixes (Oct 26, round 4; research/SOAK_OCT26.md): indexes, a reader's cached parse of the shadow book,
the settling pass's window and a position's sleep read without parsing its record, each giving the same results as
before, only reading less of a big journal."""

import json
import random
import sqlite3
import time
from dataclasses import asdict, replace

from memebot.analysis.grad_baseline import baseline_trades
from memebot.analysis.migration_curve import MigrationCurveRecorder
from memebot.config import Config
from memebot.portfolio.store import Store
from memebot.strategy.boost import ShadowBook, ShadowTrade

NOW = time.time()
BOOK_NOW = 1_790_000_000.0 + 86400   # the shadow book's clock in the tests (conftest._shadow_book_clock)


def plan(store, sql: str, args: tuple) -> str:
    """The query's plan, from a connection of its own (the store's keeps an EXPLAIN's plan across a schema change)."""
    conn = sqlite3.connect(store.path)
    try:
        return " | ".join(r[3] for r in conn.execute("EXPLAIN QUERY PLAN " + sql, args))
    finally:
        conn.close()


class OldQueries:
    """The store, with the queries as they were before the fixes."""

    def __init__(self, store):
        self.store, self.sql = store, []

    def query(self, sql: str, params: tuple = ()):
        self.sql.append(sql)
        return self.store.query(sql.replace("ORDER BY +mint", "ORDER BY mint"), params)


def test_the_baseline_reads_its_week_through_the_time_index_with_the_same_trades(tmp_path):
    store = Store(tmp_path / "j.db")
    MigrationCurveRecorder(store)
    rng = random.Random(5)
    rows = []
    for i in range(300):   # 30 days of graduations, their mints in no order, some minutes missing
        mint = "".join(rng.choice("ABCDEFabcdef0123456789") for _ in range(16))
        g = NOW - 30 * 86400 + i * 8640
        for m in range(121):
            if rng.random() < 0.9:
                rows.append((mint, g, m, g + m * 60, rng.uniform(0.4, 2.0), 1.0))
    store.conn.executemany("INSERT INTO migration_curves VALUES (?,?,?,?,?,?)", rows)
    store.conn.commit()
    since = NOW - 7 * 86400
    old = OldQueries(store)
    before = baseline_trades(old, since)
    assert before and baseline_trades(store, since) == before   # the same trades, in the same order
    new_sql = old.sql[0]
    assert "idx_migration_curves_at" in plan(store, new_sql, (since,))
    assert [tuple(r) for r in store.query(new_sql, (since,))] == [tuple(r) for r in store.query(
        new_sql.replace("ORDER BY +mint", "ORDER BY mint"), (since,))]
    # a journal the recorder hasn't opened since (no index yet) still gets the same answer
    store.conn.execute("DROP INDEX idx_migration_curves_at")
    assert baseline_trades(store, since) == before


def test_buyback_due_finds_its_window_by_the_graduation_time(tmp_path):
    store = Store(tmp_path / "j.db")
    for i in range(400):
        store.graduate_put(f"M{i:04d}", NOW - 40 * 86400 + i * 8640.5, {"pool": "P"})
        if i % 3 == 0:
            store.buyback_put(f"M{i:04d}", NOW - 40 * 86400 + i * 8640.5, NOW, {"state": "boosted"})
    args = (NOW - 5 * 86400, NOW - 600)
    sql = ("SELECT g.mint, g.ts FROM graduates g LEFT JOIN buyback_probes b ON b.mint = g.mint "
           "WHERE b.mint IS NULL AND g.ts >= ? AND g.ts <= ? ORDER BY g.ts DESC")
    assert "idx_graduates_ts" in plan(store, sql, args)
    with_index = store.buyback_due(*args)
    store.conn.execute("DROP INDEX idx_graduates_ts")
    assert "SCAN g" in plan(store, sql, args)
    assert with_index and store.buyback_due(*args) == with_index
    assert all(int(m[1:]) % 3 for m, _ in with_index)   # the ones not read yet, newest first
    assert [ts for _, ts in with_index] == sorted((ts for _, ts in with_index), reverse=True)


def _book(store, cache: bool) -> ShadowBook:
    book = ShadowBook(Config().strategies.boost, store)
    book.history_cache = cache
    return book


def test_a_readers_all_trades_parses_the_book_once_and_sees_every_write(tmp_path):
    path = tmp_path / "j.db"
    store = Store(path)
    store.shadow_upsert([asdict(ShadowTrade(f"M{i:03d}", "S", BOOK_NOW - 60 * 86400 + i * 86400, 1e-7, 0.7, None,
                                            ret_pct=float(i), exit_ts=BOOK_NOW - 60 * 86400 + i * 86400 + 600))
                         for i in range(50)])   # older than the book's 30 days in memory, and newer ones
    loads, fetched = [], []
    real, real_get = store.shadow_load, store.shadow_get
    store.shadow_load = lambda since=0.0: loads.append(since) or real(since)
    store.shadow_get = lambda mints: fetched.append(len(mints)) or real_get(mints)
    cached, plain = _book(store, True), _book(store, False)
    loads.clear()
    first = [asdict(t) for t in cached.all_trades()]
    assert first == [asdict(t) for t in cached.all_trades()] == [asdict(t) for t in plain.all_trades()]
    # the cached book once; the bot's (history_cache off) every time, but (Nov 29) only the rows its memory lacks
    assert len(loads) == 1 and fetched == [len(first) - len(plain.trades)]
    plain.all_trades()
    assert len(loads) == 1 and len(fetched) == 2

    # a write on the same connection: read again
    store.shadow_upsert([{**first[0], "ret_pct": -99.0}])
    assert cached.all_trades()[0].ret_pct == -99.0 and len(loads) == 2
    # ...and one by another connection (the running bot, while the report reads)
    other = sqlite3.connect(path)
    other.execute("UPDATE shadow_trades SET data = replace(data, '\"ret_pct\":1.0', '\"ret_pct\":7.5') "
                  "WHERE mint = 'M001'")
    other.commit()
    other.close()
    assert cached.all_trades()[1].ret_pct == 7.5 and len(loads) == 3
    assert [asdict(t) for t in cached.all_trades()] == [asdict(t) for t in plain.all_trades()]
    # memory still wins over the store (a trade the bot holds newer in memory)
    cached.trades[-1].ret_pct = 123.0
    assert cached.all_trades()[-1].ret_pct == 123.0


def test_only_the_journals_readers_keep_the_parse(tmp_path):
    from memebot.cli import boost_book

    store = Store(tmp_path / "j.db")
    assert boost_book(Config(), store).history_cache                    # the report, live-check, the dashboard
    assert not boost_book(Config(), store, api=object()).history_cache  # the bot's own book


def test_the_equity_reads_give_the_same_rows_through_the_time_index(tmp_path):
    from memebot.dashboard.data import latest_equity, live

    store = Store(tmp_path / "j.db")
    for i in range(5000):   # a row a minute
        store.equity(NOW - 5000 * 60 + i * 60, 1.0 + i / 1e4, 0.5, i % 3, "neutral")
    sqls = [("SELECT ts, equity_sol, cash_sol, open_positions FROM equity ORDER BY ts DESC LIMIT 1", ()),
            ("SELECT ts, equity_sol FROM equity WHERE ts >= ? ORDER BY ts", (NOW - 86400,)),
            ("SELECT ts, equity_sol FROM equity ORDER BY ts", ())]
    assert "idx_equity_ts" in plan(store, sqls[0][0], ())
    got = [[tuple(r) for r in store.query(q, a)] for q, a in sqls]
    reads = (store.watched_hours(NOW - 86400, NOW), store.last_equity_ts(), latest_equity(store),
             live(store, Config(), NOW)["equity_sol"])
    store.conn.execute("DROP INDEX idx_equity_ts")
    assert "SCAN equity" in plan(store, sqls[0][0], ())
    assert got == [[tuple(r) for r in store.query(q, a)] for q, a in sqls]
    assert reads == (store.watched_hours(NOW - 86400, NOW), store.last_equity_ts(), latest_equity(store),
                     live(store, Config(), NOW)["equity_sol"])
    assert reads[0] == 24.0 and reads[2] == 1.4999


class Unordered:
    """The store, with the review's queries as they were (no ORDER BY: the order of the table scan)."""

    def __init__(self, store):
        self.store = store

    def __getattr__(self, name):
        return getattr(self.store, name)

    def query(self, sql: str, params: tuple = ()):
        return self.store.query(sql.replace(" ORDER BY +id", ""), params)


def test_the_nightly_reviews_window_reads_the_same_rows_in_the_same_order(tmp_path):
    from memebot.models import SafetyReport
    from memebot.review import build_context
    from tests.conftest import make_candidate, make_snapshot

    store = Store(tmp_path / "j.db")
    rng = random.Random(9)
    now = NOW
    for i in range(300):   # written in journal order, their times not (a clock stepped back now and then)
        ts = now - 50 * 3600 + i * 600 + rng.uniform(-1800, 1800)
        reason = rng.choice(["top holder 31% > 25%", "mint authority set", "liquidity $9,800 < $15,000", "x", "y"])
        store.evaluation(ts, make_candidate(f"E{i}"), SafetyReport(f"E{i}", False, [reason]), None, "reject: x",
                         make_snapshot(f"E{i}", ts))
        store.conn.execute("INSERT INTO observations(mint, kind, ts, decision, traded, done, label_pump, label_rug, "
                           "max_ret, next_check) VALUES (?,?,?,?,0,1,?,0,?,NULL)",
                           (f"O{i}", rng.choice(["first", "signal"]), ts, f"reject: {reason}", int(rng.random() < 0.5),
                            rng.uniform(0, 300)))
    store.conn.commit()
    cfg = Config()
    with_index = build_context(store, cfg, now)
    for sql in ("SELECT hard_fails FROM evaluations WHERE safety_passed=0 AND ts>=? ORDER BY +id",
                "SELECT mint FROM observations WHERE done=1 AND kind='first' AND ts>=? ORDER BY +id"):
        assert "_ts" in plan(store, sql, (now - 86400,))
    store.conn.execute("DROP INDEX idx_eval_ts")
    store.conn.execute("DROP INDEX idx_obs_kind_ts")
    before = build_context(Unordered(store), cfg, now)   # the queries and the plans as they were
    assert with_index["rejected_tokens_that_pumped"] and with_index["safety_rejections_top"]
    assert {**with_index, "generated_at": None} == {**before, "generated_at": None}


class WholeBook:
    """The book as the settling pass read it before: every trade ever (all_trades without a window)."""

    def __init__(self, book):
        self.book = book

    def __getattr__(self, name):
        return getattr(self.book, name)

    def all_trades(self):
        return self.book.all_trades()


def test_settling_reads_from_the_first_day_due_and_writes_the_same_ledger(tmp_path):
    from memebot.cli import boost_book
    from memebot.strategy.certify import KV_KEY, LEDGER_AT_S, LEDGER_KEY, SETTLE_LOOKBACK_S, ledger, settle

    from .test_report_audit_oct11 import shadow

    cfg = Config()
    cfg.strategies.boost.skip_hours_utc = []
    base = BOOK_NOW - BOOK_NOW % 86400 - 50 * 86400
    books = []
    for name in ("a", "b"):
        store = Store(tmp_path / f"{name}.db")
        book = boost_book(cfg, store, api=object())   # the bot's own book
        rng = random.Random(11)
        trades = []
        for d in range(50):
            for k in range(6):   # the evening's triggers buy after midnight: they count on the next day
                ts = base + d * 86400 + k * 4 * 3600 + 1800
                t = shadow(d * 10 + k, ts, rng.uniform(-90, 200), grad=rng.random() < 0.8)
                t.entry_ts = ts + (5 * 3600.0 if k == 5 else rng.choice([0.0, 600.0]))   # 20:30 -> 01:30
                t.exit_ts = t.entry_ts + 400
                if rng.random() < 0.7:   # the rest wait for their score under the bot's exits
                    t.policy_key, t.policy_ret_pct, t.policy_src = book.policy_key, t.ret_pct, "ticks"
                trades.append(t)
        book._persist(trades)
        books.append((store, boost_book(cfg, store, api=object())))   # memory: the last 30 days
    test = {"j": 1, "start": base, "policy": "p"}
    reads = []
    store_a = books[0][0]
    real = store_a.shadow_mints   # Nov 29: the bot's book lists the rows from `since` and reads only those memory lacks
    store_a.shadow_mints = lambda since=0.0: reads.append(since) or real(since)
    written = []
    for now in (base + 20 * 86400 + LEDGER_AT_S, base + 53 * 86400 + LEDGER_AT_S):
        for (store, book), whole in zip(books, (False, True)):
            store.kv_set(KV_KEY, test)
            settle(store, WholeBook(book) if whole else book, now, test)
        written.append(len(ledger(store_a, test)))
    assert ledger(store_a, test) == ledger(books[1][0], test) and len(ledger(store_a, test)) == 53
    assert store_a.kv_get(LEDGER_KEY) == books[1][0].kv_get(LEDGER_KEY)
    # each pass read from its first day due (the days still waiting for scores stay due), not the whole book
    assert 10 < written[0] < 20 and reads == [base - SETTLE_LOOKBACK_S, base + written[0] * 86400 - SETTLE_LOOKBACK_S]


def _asleep_by_parse(row) -> float:
    """store.asleep_s as it was: the record parsed whole."""
    try:
        return float(json.loads(row["data"] or "{}").get("asleep_s") or 0.0)
    except (ValueError, TypeError, KeyError, IndexError):
        return 0.0


def test_a_positions_sleep_reads_the_same_without_parsing_its_record():
    from memebot.models import Position, Stage
    from memebot.portfolio.store import _json, asleep_s

    p = Position("MINT", "SYM", "boost", Stage.CURVE, 1e-5, 0.05, 1000.0, NOW, exit_reason='sold "asleep_s":0.0, x')
    data = _json({k: v for k, v in asdict(p).items() if k != "price_samples"})
    assert '"asleep_s":0.0,' in data and data.count('"asleep_s"') == 1   # the reason's copy is escaped: \"asleep_s\"
    awake = data.replace('sold \\"asleep_s\\":0.0, x', "sold")
    rows = [awake, data, awake.replace('"asleep_s":0.0', '"asleep_s":725.5'),
            _json({k: v for k, v in asdict(replace(p, asleep_s=60.0)).items() if k != "price_samples"}),
            awake.replace('"code_version"', '"asleep_s":9.0,"code_version"'),     # a second key: the last one counts
            '{"x":{"asleep_s":0.0,"y":1},"asleep_s":4.0}', '{"x":{"asleep_s":0.0,"y":1}}', '{"asleep_s":0.0,',
            ' {"asleep_s":0.0,"a":1}', '{"asleep_s":0,"a":1}', '{"asleep_s":null,"a":1}', "", None, "{}", "not json"]
    for d in rows:
        assert asleep_s({"data": d}) == _asleep_by_parse({"data": d}), d
    assert [asleep_s({"data": d}) for d in rows[:4]] == [0.0, 0.0, 725.5, 60.0]
    assert asleep_s({}) == _asleep_by_parse({}) == 0.0                     # a row without the column
