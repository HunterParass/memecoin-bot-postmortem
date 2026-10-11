"""Laptop mode: staying awake, and noticing when the computer slept anyway."""

import argparse
import asyncio
import sys

from memebot.engine import Engine
from memebot.portfolio.store import Store, asleep_s
from memebot.utils.keep_awake import keep_awake

from .test_audit_fixes import open_position
from .test_engine import make_engine


async def test_a_sleep_marks_open_positions_and_pauses_new_trades():
    eng, market, clock = make_engine()
    p = await open_position(eng, clock)
    await eng.check_wake_once()
    clock.advance(5)
    await eng.check_wake_once()
    assert p.asleep_s == 0 and eng.sleeps_today == 0         # the normal 5 s rhythm is not a sleep
    p.failed_sells = 4
    clock.advance(40 * 60)                                   # the lid was closed for 40 minutes
    await eng.check_wake_once()
    assert p.asleep_s == 40 * 60 and eng.sleeps_today == 1
    assert p.failed_sells == 0 and p.last_update == clock.now()
    assert eng.entries_blocked_until == clock.now() + eng.cfg.resilience.resume_grace_s
    [row] = eng.store.open_positions()
    assert asleep_s(row) == 40 * 60                          # saved, so a restart keeps it
    assert eng.store.query("SELECT COUNT(*) AS n FROM events WHERE kind='sleep'")[0]["n"] == 1
    assert "asleep 1 time(s), 40 min" in eng.daily_report("1970-01-01")


async def test_positions_restored_after_the_bot_was_off_count_as_unwatched():
    eng, market, clock = make_engine()
    p = await open_position(eng, clock)
    await eng.record_equity_once()
    eng.persist_state()
    clock.advance(3 * 3600)                                  # the laptop was shut for 3 hours
    eng2 = Engine(eng.cfg, market, eng.executor, eng.store, clock=clock)
    eng2.restore_state()
    assert eng2.portfolio.positions[p.mint].asleep_s >= 3 * 3600
    eng2.persist_state()                                     # a clean stop...
    clock.advance(100)                                       # ...and a slow restart is not "off"
    eng3 = Engine(eng.cfg, market, eng.executor, eng.store, clock=clock)
    eng3.restore_state()
    assert eng3.portfolio.positions[p.mint].asleep_s == eng2.portfolio.positions[p.mint].asleep_s


def test_watched_hours_counts_the_minutes_the_bot_ran():
    s = Store(":memory:")
    for i in range(90):                                       # 90 minutes of equity rows
        s.equity(1000.0 + 60 * i, 1.0, 1.0, 0, "x")
    assert s.watched_hours(0.0, 86400.0) == 1.5
    assert s.watched_hours(1000.0, 1000.0 + 1800) == 0.5      # never more than the window


def test_report_leaves_out_trades_the_computer_slept_through(tmp_path, capsys):
    from memebot.cli import cmd_report
    from memebot.models import Position, PositionStatus, Stage

    db = tmp_path / "j.db"
    s = Store(str(db))
    for i, (pnl, slept, why) in enumerate([(0.01, 0.0, "sell into BOOST buyback (301s after graduation, +20%)"),
                                           (0.02, 0.0, "graduated 380s ago (+40%)"),
                                           (-0.04, 1800.0, "time stop"),
                                           (-0.0495, 0.0, "graduated 21560s ago (-99%)")]):   # before Oct 1's marking
        p = Position(mint=f"M{i}", symbol=f"S{i}", strategy="boost", stage=Stage.CURVE, entry_price_usd=1.0,
                     entry_sol=0.05, tokens=1.0, opened_at=100.0 + i, asleep_s=slept)
        p.realized_sol, p.status, p.closed_at, p.exit_reason = 0.05 + pnl, PositionStatus.CLOSED, 200.0 + i, why
        s.upsert_position(p)
    s.close()
    cmd_report(argparse.Namespace(config="does-not-exist.yaml", db=str(db), since=None))
    out = capsys.readouterr().out
    assert "Trades: 2" in out or "2 trades" in out
    assert "Kept apart (not in the numbers above): 2 unwatched trade(s)" in out and "-0.0895 SOL" in out
    assert "sold 359 min after graduation" in out and "open while the computer slept" in out


def test_keep_awake_is_harmless_where_it_does_nothing():
    if sys.platform not in ("win32", "darwin"):
        assert keep_awake() is None


async def test_watched_boost_coins_wait_out_the_pause_after_a_wake_instead_of_being_dropped():
    from memebot.config import Config
    from memebot.execution.paper import PaperExecutor
    from memebot.strategy.boost import BoostScanner
    from memebot.utils.clock import SimClock

    from .test_boost import NOW, FakeMarket, FakeScanApi, coin, healthy_book

    cfg = Config()
    cfg.strategies.migration.enabled = False
    cfg.paper.fail_rate, cfg.paper.extra_slippage_bps = 0.0, 0
    clock = SimClock(start=NOW)
    eng = Engine(cfg, FakeMarket(clock), PaperExecutor(cfg.paper, cfg.execution, clock=clock, sleep_for_latency=False),
                 Store(":memory:"), clock=clock)
    eng.boost_scanner = BoostScanner(cfg.strategies.boost)
    eng.shadow = healthy_book(NOW)
    eng.shadow.cfg = cfg.strategies.boost
    eng.boost_api = FakeScanApi([coin("REAL", frac=0.87, now=NOW)])
    assert await eng.boost_once() == 0                               # first sight
    eng.entries_blocked_until = NOW + 120                             # the laptop just woke up
    clock.advance(16)
    assert await eng.boost_once() == 0 and "REAL" in eng._boost_pending   # waits, still watched
    clock.advance(120)
    assert await eng.boost_once() == 1                               # bought once fresh prices are in


HANDSHAKE = "[SSL: SSLV3_ALERT_HANDSHAKE_FAILURE] sslv3 alert handshake failure (_ssl.c:1000)"


def test_a_filter_blocking_some_sites_counts_as_offline_even_if_others_answer():
    from memebot.utils.net import NetHealth

    t = [0.0]
    net = NetHealth(offline_after_s=45, clock=lambda: t[0])
    net.fail(HANDSHAKE, "frontend-api-v3.pump.fun")
    net.ok("mainnet.helius-rpc.com")                     # an unfiltered site still answers
    assert not net.filtered                              # one failure can be a glitch
    net.fail(HANDSHAKE, "frontend-api-v3.pump.fun")
    net.ok("mainnet.helius-rpc.com")
    t[0] = 50.0
    assert net.filtered and net.is_offline() and net.blocked_hosts() == ["frontend-api-v3.pump.fun"]
    net.ok("frontend-api-v3.pump.fun")                   # the VPN is back
    assert not net.filtered and not net.is_offline()


async def test_vpn_drop_pauses_says_reconnect_probes_and_marks_open_trades(monkeypatch):
    import memebot.engine as engine_mod
    from memebot.utils.net import NetHealth

    eng, market, clock = make_engine()
    p = await open_position(eng, clock)
    eng.net = NetHealth(offline_after_s=45, clock=clock.now)
    shown, sent = [], []
    monkeypatch.setattr(engine_mod, "popup", lambda title, text: shown.append(text))

    async def send(kind, msg):
        sent.append(msg)

    eng.notifier.send = send
    answers = {"frontend-api-v3.pump.fun": HANDSHAKE}

    async def probe(host):
        return answers.get(host)

    eng.probe_host = probe
    for _ in range(3):
        eng.net.fail(HANDSHAKE, "frontend-api-v3.pump.fun")
        eng.net.ok("mainnet.helius-rpc.com")
    clock.advance(60)
    await eng.check_network_once()
    assert eng.offline_since is not None
    assert "frontend-api-v3.pump.fun" in sent[-1] and "VPN" in sent[-1] and len(shown) == 1
    clock.advance(20 * 60)
    await eng.check_network_once()                      # still blocked: the probe says so
    assert eng.offline_since is not None and len(shown) == 1
    answers.clear()                                     # reconnected
    clock.advance(30)
    await eng.check_network_once()
    assert eng.offline_since is None and "Back online" in sent[-1]
    assert p.asleep_s >= 20 * 60 and "leaves them out" in sent[-1]


async def test_watched_coins_missing_from_the_scan_are_read_on_chain():
    from memebot.config import Config
    from memebot.constants import PUMP_GRADUATION_MCAP_SOL
    from memebot.data.pool_price import CurvePrice
    from memebot.execution.paper import PaperExecutor
    from memebot.strategy.boost import BoostScanner
    from memebot.utils.clock import SimClock

    from .test_boost import NOW, FakeMarket, FakeScanApi, coin, healthy_book

    class Chain:
        def __init__(self):
            self.curves, self.asked = {}, []

        async def curve_prices(self, mints):
            self.asked.append(list(mints))
            return {m: self.curves[m] for m in mints if m in self.curves}

    def curve(frac, complete=False):
        return CurvePrice(frac * PUMP_GRADUATION_MCAP_SOL / 1e9, 60.0, complete)

    cfg = Config()
    cfg.strategies.migration.enabled = False
    cfg.paper.fail_rate, cfg.paper.extra_slippage_bps = 0.0, 0
    clock = SimClock(start=NOW)
    eng = Engine(cfg, FakeMarket(clock), PaperExecutor(cfg.paper, cfg.execution, clock=clock, sleep_for_latency=False),
                 Store(":memory:"), clock=clock)
    eng.boost_scanner = BoostScanner(cfg.strategies.boost)
    eng.shadow = healthy_book(NOW)
    eng.shadow.cfg = cfg.strategies.boost
    eng.pool_prices = chain = Chain()
    eng.boost_api = FakeScanApi([coin("REAL", frac=0.87, now=NOW), coin("GONE", frac=0.88, now=NOW)])
    assert await eng.boost_once() == 0                               # first sight of both
    eng.boost_api = FakeScanApi([])                                  # both drop out of the recently-traded list
    chain.curves = {"REAL": curve(0.89), "GONE": curve(0.0, complete=True)}
    clock.advance(16)
    assert await eng.boost_once() == 1                               # REAL bought from its on-chain curve
    assert sorted(chain.asked[0]) == ["GONE", "REAL"]                # one request for every missing coin
    assert [p.mint for p in eng.portfolio.open_positions()] == ["REAL"]
    gone = next(t for t in eng.shadow.trades if t.mint == "GONE")
    assert "graduated" in gone.decision and "GONE" not in eng._boost_pending   # not "never reached 85%"
    eng._boost_pending["X"] = eng._boost_pending.get("X", (None, None, clock.now()))
    asked = len(chain.asked)
    clock.advance(5)
    assert await eng._boost_pending_onchain({}, clock.now()) == {} and len(chain.asked) == asked   # 10 s apart
    clock.advance(6)
    await eng._boost_pending_onchain({}, clock.now())
    assert chain.asked[-1] == ["X"]


def test_nightly_backup_copies_the_journal_and_keeps_the_newest(tmp_path):
    from memebot.portfolio.store import backup_journal, latest_backup

    db = tmp_path / "boost.db"
    s = Store(str(db))
    s.equity(1000.0, 1.0, 1.0, 0, "x")
    day = 86400.0
    made = [backup_journal(s, db, keep=3, now=1_790_000_000 + i * day) for i in range(5)]
    assert all(m is not None for m in made)
    assert backup_journal(s, db, keep=3, now=1_790_000_000 + 4 * day + 60) is None      # one a day
    copies = sorted((tmp_path / "backups").glob("boost-*.db"))
    assert [c.name for c in copies] == [m.name for m in made[-3:]]
    assert Store(str(copies[-1])).query("SELECT COUNT(*) AS n FROM equity")[0]["n"] == 1   # a working journal
    assert latest_backup(db)[0] == copies[-1]
    assert backup_journal(s, db, keep=0) is None and backup_journal(s, ":memory:", keep=3) is None


async def test_the_nightly_backup_runs_off_the_loop_and_still_makes_a_working_copy(tmp_path, monkeypatch):
    import asyncio
    import sqlite3

    import memebot.portfolio.store as store_mod
    from memebot.portfolio.store import backup_journal

    db = tmp_path / "boost.db"
    s = Store(str(db))
    s.conn.executemany("INSERT INTO events(ts, kind, message) VALUES (?, 'test', ?)",
                       [(float(i), "x" * 500) for i in range(3000)])
    s.conn.commit()
    monkeypatch.setattr(store_mod, "BACKUP_STEP_PAGES", 16)            # many small steps
    copy = asyncio.create_task(asyncio.to_thread(backup_journal, s, db, 3, 1_790_000_000))
    written = 0
    while not copy.done():                                             # the bot keeps writing meanwhile
        s.event("during", "y", ts=1e9 + written)
        written += 1
        await asyncio.sleep(0.001)
    saved = await copy
    c = sqlite3.connect(str(saved))
    assert c.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    assert c.execute("SELECT COUNT(*) FROM events WHERE kind='test'").fetchone()[0] == 3000
    assert c.execute("SELECT COUNT(*) FROM events WHERE kind='during'").fetchone()[0] <= written
    c.close()
    # the engine's midnight run makes it through a worker thread too
    eng, market, clock = make_engine()
    eng = Engine(eng.cfg, market, eng.executor, Store(str(tmp_path / "bot.db")), clock=clock)
    eng.cfg.storage.db_path = str(tmp_path / "bot.db")
    eng._summary_day = "1970-01-01"
    await eng.record_equity_once()
    [backup] = (tmp_path / "backups").glob("bot-*.db")
    assert Store(str(backup)).query("SELECT COUNT(*) AS n FROM equity")[0]["n"] == 1


def test_a_paper_journal_cant_start_real_money():
    from memebot.cli import paper_journal_reason
    from memebot.models import Fill, Side
    from memebot.portfolio.store import Store

    store = Store(":memory:")
    assert paper_journal_reason(store) is None                      # a fresh journal is fine
    store.trade(1.0, "p", "COIN", "boost", Fill(True, Side.BUY, "M", sol_amount=0.05, simulated=True), "entry")
    assert "1 paper trades" in paper_journal_reason(store)
    store2 = Store(":memory:")
    store2.kv_set("mode", "paper")
    assert "paper mode" in paper_journal_reason(store2)
    store2.kv_set("mode", "live")
    assert paper_journal_reason(store2) is None


def test_boost_trades_held_far_past_the_time_stop_before_the_marking_are_kept_apart(tmp_path, capsys):
    """The +1,220% coin closed before Oct 1, when nothing marked a shutdown: its exit read "time stop (~1430m)", so the
    report, the review, paper-vs-shadow and the dashboard counted it as a watched trade (ROUND3 22: "+0.51 SOL, all
    from one +1,220% coin"). A watched BOOST trade ends within ~2 h."""
    from memebot.cli import cmd_report
    from memebot.dashboard.data import insights
    from memebot.config import Config
    from memebot.models import Position, PositionStatus, Stage
    from memebot.portfolio.store import unwatched

    db = tmp_path / "j.db"
    s = Store(str(db))
    for i, (pnl, why, held_min, strat) in enumerate([
            (0.61, "time stop (1430m, +1220.0%)", 1430, "boost"),                        # PC off, no mark
            (-0.04, "time stop (120m, -80.0%)", 120, "boost"),                           # watched
            (0.01, "sell into BOOST buyback (301s after graduation, +20%)", 125, "boost"),  # graduated at 120 min
            (0.01, "time stop (300m, +2.0%)", 300, "momentum")]):                        # other strategies: unchanged
        p = Position(mint=f"M{i}", symbol=f"S{i}", strategy=strat, stage=Stage.CURVE, entry_price_usd=1.0,
                     entry_sol=0.05, tokens=1.0, opened_at=1_790_000_000.0)
        p.realized_sol, p.status, p.exit_reason = 0.05 + pnl, PositionStatus.CLOSED, why
        p.closed_at = p.opened_at + held_min * 60
        s.upsert_position(p)
    rows = {r["mint"]: r for r in s.closed_positions()}
    assert "held 23.8 h" in unwatched(rows["M0"])
    assert not any(unwatched(rows[m]) for m in ("M1", "M2", "M3"))
    from memebot.portfolio.store import MARKED_SINCE, why_unwatched
    # after Oct 1 the marking (asleep_s) decides: a long watched hold under a longer time stop isn't flagged
    assert why_unwatched(0.0, "time stop (300m, -50%)", "boost", 5 * 3600, MARKED_SINCE + 86400) is None
    kinds = {e["kind"]: e["pnl_sol"] for e in insights(s, Config(), 1_790_000_000.0 + 86400)["exits"]}
    assert round(kinds["time stop"], 4) == -0.03             # the Insights tab's time stops no longer hold the +0.61
    s.close()
    cmd_report(argparse.Namespace(config="does-not-exist.yaml", db=str(db), since=None))
    out = capsys.readouterr().out
    assert "Trades: 3" in out and "1 unwatched trade(s)" in out


async def test_a_coin_that_graduated_while_the_bot_was_off_is_not_time_stopped_on_an_indexer_quote():
    """PC off 23 h with a BOOST coin on the curve; it graduated meanwhile. At start-up the positions loop runs before the
    on-chain loop has a SOL price, and the indexer answered through Jupiter (no dex id): the coin stayed "on the curve"
    and the 120-minute time stop sold it, so the graduation was never recorded."""
    from datetime import datetime, timezone

    from memebot.data.pool_price import CurvePrice, PoolPrice
    from memebot.models import MarketSnapshot, Position, Stage
    from memebot.strategy.boost import GRAD_PRICE_SOL

    eng, market, clock = make_engine()
    t0, entry = clock.now(), GRAD_PRICE_SOL * 0.85
    p = Position(mint="WIN", symbol="WIN", strategy="boost", stage=Stage.CURVE, entry_price_usd=entry * 117.0,
                 entry_sol=0.05, tokens=0.05 / entry, opened_at=t0)
    eng.portfolio.positions[p.mint] = p
    eng.store.upsert_position(p)
    clock.advance(600)
    await eng.record_equity_once()
    clock.advance(23 * 3600)                                          # shut down, no clean stop

    class Chain:
        async def curve_prices(self, mints):
            return {m: CurvePrice(0.0, 0.0, True) for m in mints}     # the curve completed

        async def prices(self, items):
            return {m: PoolPrice(entry * 13.2, 100.0, 1.0) for m, _ in items}

        def forget(self, mint):
            pass

    class PumpSwap:
        async def pool(self, mint):
            return {"address": "POOL", "timestamp": datetime.fromtimestamp(t0 + 1200, tz=timezone.utc).isoformat()}

    async def jupiter_quote(mints, enrich=True):
        return {m: MarketSnapshot(mint=m, ts=clock.now(), price_usd=entry * 13.2 * 117.0, liquidity_usd=150_000,
                                  pair_address="BondingCurve", sol_price_usd=117.0, sources=["jupiter"]) for m in mints}

    market.snapshots = jupiter_quote
    eng2 = Engine(eng.cfg, market, eng.executor, eng.store, clock=clock)
    eng2.pool_prices, eng2.pumpswap = Chain(), PumpSwap()
    eng2.restore_state()
    q = eng2.portfolio.positions["WIN"]
    await eng2.manage_positions_once()                                # first pass, as run() starts
    assert q.is_open, q.exit_reason
    await eng2.fast_exits_once()                                      # the curve read: graduated
    for _ in range(3):
        await asyncio.sleep(0)                                        # the pool lookup moves the clock back
    clock.advance(2)
    await eng2.fast_exits_once()
    await asyncio.sleep(0)
    assert not q.is_open and q.exit_reason.startswith("graduated ") and q.migrated_at == t0 + 1200
    assert q.asleep_s >= 23 * 3600


async def test_paper_does_not_sell_a_restored_graduate_on_the_price_saved_before_a_shutdown():
    """The PC died between a coin's graduation and finding its pool. At the next start the fast loop's "past the sale,
    no pool to price from" rule sold it on pos.last_price_usd, the price saved before the shutdown (23 h old)."""
    from memebot.models import MarketSnapshot, Position, Stage
    from memebot.strategy.boost import GRAD_PRICE_SOL

    eng, market, clock = make_engine()
    t0, entry = clock.now(), GRAD_PRICE_SOL * 0.85
    p = Position(mint="G", symbol="G", strategy="boost", stage=Stage.MIGRATED, entry_price_usd=entry * 117.0,
                 entry_sol=0.05, tokens=0.05 / entry, opened_at=t0, migrated_at=t0 + 1200)
    p.last_price_usd = entry * 1.05 * 117.0
    eng.portfolio.positions[p.mint] = p
    eng.store.upsert_position(p)
    clock.advance(1300)
    await eng.record_equity_once()
    clock.advance(23 * 3600)

    class Chain:
        async def curve_prices(self, mints):
            return {}

        async def prices(self, items):
            return {}

        def forget(self, mint):
            pass

    eng2 = Engine(eng.cfg, market, eng.executor, eng.store, clock=clock)
    eng2.pool_prices = Chain()
    eng2.restore_state()
    eng2.sol_price = 117.0
    q = eng2.portfolio.positions["G"]
    await eng2.fast_exits_once()
    await asyncio.sleep(0)
    assert q.is_open                                                  # not on the 23-hour-old price

    async def pool_quote(mints, enrich=True):
        return {m: MarketSnapshot(mint=m, ts=clock.now(), price_usd=entry * 3.0 * 117.0, liquidity_usd=150_000,
                                  dex_id="pumpswap", pair_address="POOL", sol_price_usd=117.0,
                                  sources=["dexscreener"]) for m in mints}

    market.snapshots = pool_quote
    clock.advance(10)
    await eng2.manage_positions_once()
    assert not q.is_open and q.exit_reason.startswith("graduated ") and q.realized_sol > 0.12   # today's price
