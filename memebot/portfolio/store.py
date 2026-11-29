"""SQLite journal. Everything the bot sees and does is recorded here.

The journal is for reviewing trades, computing stats (`memebot report`), and
later training a model on our own labeled data.
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
import time
from dataclasses import asdict, is_dataclass
from pathlib import Path
from typing import Any

# The nightly backup reads the bot's own connection from a worker thread (Store.backup_to), which needs SQLite
# built "serialized" (Python's usual build). Without it, the backup runs on the event loop as before.
THREADED_BACKUP = sqlite3.threadsafety == 3
BACKUP_STEP_PAGES = 1024   # ~4 MB a step: the bot's writes wait for one step at most, not the whole copy
BUSY_TIMEOUT_S = 2.0       # a write waits this long for another writer (sqlite3's own 5 s held up the event loop)

SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL NOT NULL, kind TEXT NOT NULL, mint TEXT, message TEXT, data TEXT
);
CREATE TABLE IF NOT EXISTS evaluations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL NOT NULL, mint TEXT NOT NULL, symbol TEXT, stage TEXT, source TEXT,
    safety_passed INTEGER, hard_fails TEXT, warnings TEXT,
    score REAL, components TEXT, reasons TEXT, decision TEXT, snapshot TEXT
);
CREATE TABLE IF NOT EXISTS trades (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL NOT NULL, position_id TEXT, mint TEXT, symbol TEXT, strategy TEXT, side TEXT,
    sol_amount REAL, token_amount REAL, price_usd REAL, fees_sol REAL,
    signature TEXT, simulated INTEGER, success INTEGER, reason TEXT, error TEXT
);
CREATE TABLE IF NOT EXISTS positions (
    id TEXT PRIMARY KEY, mint TEXT, symbol TEXT, strategy TEXT, stage TEXT,
    opened_at REAL, closed_at REAL, entry_price_usd REAL, entry_sol REAL,
    realized_sol REAL, fees_sol REAL, pnl_sol REAL, exit_reason TEXT, score REAL,
    status TEXT, high_price_usd REAL, data TEXT
);
CREATE TABLE IF NOT EXISTS equity (
    ts REAL NOT NULL, equity_sol REAL, cash_sol REAL, open_positions INTEGER, regime TEXT
);
CREATE TABLE IF NOT EXISTS kv (key TEXT PRIMARY KEY, value TEXT);
-- Outcome tracking: every token the bot evaluated, what it looked like, and what happened next.
CREATE TABLE IF NOT EXISTS observations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    mint TEXT NOT NULL, kind TEXT NOT NULL, ts REAL NOT NULL, stage TEXT, source TEXT, creator TEXT,
    decision TEXT, traded INTEGER DEFAULT 0, price0 REAL, liq0 REAL, mcap0 REAL, features TEXT,
    max_price REAL, min_price REAL, ts_up50 REAL, ts_down30 REAL,
    price_15m REAL, price_1h REAL, price_4h REAL, liq_1h REAL, liq_4h REAL, last_check REAL,
    next_check REAL, done INTEGER DEFAULT 0, label_rug INTEGER, label_pump INTEGER,
    ret_1h REAL, ret_4h REAL, max_ret REAL, min_ret REAL,
    UNIQUE(mint, kind)
);
CREATE INDEX IF NOT EXISTS idx_obs_due ON observations(done, next_check);
-- Dev wallet reputation (long-term memory across restarts).
CREATE TABLE IF NOT EXISTS creators (
    creator TEXT PRIMARY KEY, launches INTEGER DEFAULT 0, first_seen REAL, last_seen REAL,
    graduated INTEGER DEFAULT 0, rugged INTEGER DEFAULT 0, dumped INTEGER DEFAULT 0,
    funder TEXT, funder_checked REAL
);
CREATE TABLE IF NOT EXISTS launches (
    mint TEXT PRIMARY KEY, creator TEXT, ts REAL, symbol TEXT, graduated_at REAL, rugged INTEGER DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_launch_creator ON launches(creator, ts);
CREATE TABLE IF NOT EXISTS funders (
    funder TEXT PRIMARY KEY, creators_funded INTEGER DEFAULT 0, rugger_creators INTEGER DEFAULT 0
);
-- Profit sweeps into the stablecoin vault.
CREATE TABLE IF NOT EXISTS vault_sweeps (
    ts REAL NOT NULL, sol_amount REAL, usd_amount REAL, signature TEXT, simulated INTEGER
);
-- BOOST shadow trades (strategy/boost.py): every trigger, traded or not, and how it ended.
CREATE TABLE IF NOT EXISTS shadow_trades (mint TEXT PRIMARY KEY, ts REAL NOT NULL, data TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_shadow_ts ON shadow_trades(ts);
-- The curve trades before each BOOST trigger (Ideas #137), for later studies.
CREATE TABLE IF NOT EXISTS trigger_tapes (mint TEXT PRIMARY KEY, ts REAL NOT NULL, data TEXT NOT NULL);
-- Each closed shadow trade's price, one a second from the trigger to the exit (Ideas #136).
CREATE TABLE IF NOT EXISTS price_paths (mint TEXT PRIMARY KEY, ts REAL NOT NULL, data TEXT NOT NULL);
-- Each settled shadow trade's 1-minute candles and graduation time, for `memebot backtest-boost` (#138).
CREATE TABLE IF NOT EXISTS shadow_candles (mint TEXT PRIMARY KEY, ts REAL NOT NULL, data TEXT NOT NULL);
-- Each coin the bot's own rule passed, bought or not (sixth outside review, Part B, 1b): its own trades' prices around
-- the decision, the graduation and the time stop, and the buyback agent's buys. Kept forever (never pruned): what a
-- scorer anchored at the bot's decision reads.
CREATE TABLE IF NOT EXISTS decision_paths (mint TEXT PRIMARY KEY, ts REAL NOT NULL, data TEXT NOT NULL);
-- ...and the raw trades around its exit moments (each with its slot, place in the slot and transaction): pruned with
-- the other raw tables after storage.raw_retain_days (seventh outside review, finding 6).
CREATE TABLE IF NOT EXISTS decision_raw (mint TEXT PRIMARY KEY, ts REAL NOT NULL, data TEXT NOT NULL);
-- Wallets that bought each BOOST coin in the minutes before its buy point (Ideas #180): how often a wallet
-- turns up there is how much of a BOOST farmer it is.
CREATE TABLE IF NOT EXISTS late_buyers (mint TEXT NOT NULL, wallet TEXT NOT NULL, ts REAL NOT NULL,
                                        PRIMARY KEY (mint, wallet));
CREATE INDEX IF NOT EXISTS idx_late_buyers_wallet ON late_buyers(wallet);
-- Every graduation the stream reported, kept forever (the owner, Oct 22: "track the data in every way we can"):
-- its pool, and from 24 h after it a summary of its price path (memebot/strategy/followup.py); done once it has one
-- or its reads ran out.
CREATE TABLE IF NOT EXISTS graduates (mint TEXT PRIMARY KEY, ts REAL NOT NULL, done INTEGER NOT NULL DEFAULT 0,
                                      next_try REAL NOT NULL DEFAULT 0, data TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_graduates_due ON graduates(done, ts);
-- buyback_due's window, every minute on the event loop: without it a scan of every graduation kept (Oct 26, round 4)
CREATE INDEX IF NOT EXISTS idx_graduates_ts ON graduates(ts);
-- pump.fun's BOOST buyback as read from the chain for a sample of graduations (strategy/buyback_watch.py, Oct 26): ts
-- is the graduation, data its buys, their times, the SOL spent and who signed. Mechanism only, no prices. Kept forever.
CREATE TABLE IF NOT EXISTS buyback_probes (mint TEXT PRIMARY KEY, ts REAL NOT NULL, probed_at REAL NOT NULL,
                                           data TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_buyback_ts ON buyback_probes(ts);
-- The two registered paper tests of Nov 15 (strategy/paper_tests.py; research/PAPER_TESTS_NOV15.md): one row a coin a
-- test judged (its decision, its paper fill or failed fill, its sale and the timings). Their own books: no position,
-- order or wallet row is ever written for them. Kept forever (never pruned): each test's one read reads them.
CREATE TABLE IF NOT EXISTS paper_tests (test TEXT NOT NULL, mint TEXT NOT NULL, ts REAL NOT NULL, data TEXT NOT NULL,
                                        PRIMARY KEY (test, mint));
CREATE INDEX IF NOT EXISTS idx_paper_tests_ts ON paper_tests(test, ts);
-- Paper test SD300's wallet record (Nov 21, strategy/sd300.py; research/PAPER_TEST_SD300_NOV21.md): one row a look the
-- test fetched (its last 300 curve trades summed by wallet, and the look's outcome time R once public). Pruned after
-- 8 days: only the last 7 days are ever looked up. The test's decisions are rows of paper_tests.
CREATE TABLE IF NOT EXISTS sd300_record (look TEXT PRIMARY KEY, ts REAL NOT NULL, data TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_sd300_record_ts ON sd300_record(ts);
-- The report-only recorders (Nov 21, strategy/recorders.py; research/quant/RECORDERS_NOV21.md, Part 1): one row a look,
-- shadow flag, agent's last buy, fill, changepoint watch or insider series (item), for a later registered study. done
-- is 0 while a row waits for a later part (a fill's decision path). Pruned after recorders.retain_days.
CREATE TABLE IF NOT EXISTS recorder_rows (item TEXT NOT NULL, key TEXT NOT NULL, ts REAL NOT NULL,
                                          done INTEGER NOT NULL DEFAULT 1, data TEXT NOT NULL, PRIMARY KEY (item, key));
CREATE INDEX IF NOT EXISTS idx_recorder_rows_ts ON recorder_rows(item, ts);
-- Every order attempt, step by step (execution/attempts.py; research/STATUS.md section 3, the eleventh review's
-- timings): each try of each buy and sale, refusals before sending included, live and paper (simulated=1). Kept
-- forever (never pruned): the first live stage's pause rules read it. <step>_at is the wall clock, <step>_mono
-- time.monotonic() (comparable only within one run of the bot). try_no: 1 + the tries of the same position and side
-- since its last fill.
CREATE TABLE IF NOT EXISTS order_attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL NOT NULL,
    position_id TEXT, strategy TEXT, side TEXT NOT NULL, mint TEXT NOT NULL, try_no INTEGER, simulated INTEGER,
    router TEXT, urgent INTEGER, order_reason TEXT,
    size_sol REAL, size_tokens REAL, in_raw INTEGER, slippage_bps INTEGER, priority_fee_sol REAL,
    compute_units INTEGER, builds INTEGER,
    decided_at REAL, decided_mono REAL, started_at REAL, started_mono REAL,
    quote_asked_at REAL, quote_asked_mono REAL, quoted_at REAL, quoted_mono REAL, built_at REAL, built_mono REAL,
    sim_at REAL, sim_mono REAL, sim_result TEXT, sim_units INTEGER,
    sent_at REAL, sent_mono REAL, signature TEXT,
    confirmed_at REAL, confirmed_mono REAL, landed_slot INTEGER, block_time REAL,
    done_at REAL, done_mono REAL, outcome TEXT, error TEXT, error_key TEXT,
    reference_price_usd REAL, sol_price_usd REAL,
    expected_out INTEGER, quoted_out INTEGER, min_out INTEGER, floor_out INTEGER, paid_out INTEGER,
    sol_change_lamports INTEGER, fee_lamports INTEGER, priority_fee_lamports INTEGER, rent_lamports INTEGER,
    cu_consumed INTEGER, data TEXT
);
CREATE INDEX IF NOT EXISTS idx_attempts_ts ON order_attempts(ts);
CREATE INDEX IF NOT EXISTS idx_attempts_pos ON order_attempts(position_id, side);
-- Each held coin's price, about once a second, for `memebot dashboard`'s charts (Ideas #305; kept 7 days).
CREATE TABLE IF NOT EXISTS price_ticks (mint TEXT NOT NULL, ts REAL NOT NULL, price_sol REAL, price_usd REAL,
                                        src TEXT);
CREATE INDEX IF NOT EXISTS idx_ticks_mint_ts ON price_ticks(mint, ts);
CREATE INDEX IF NOT EXISTS idx_eval_mint ON evaluations(mint);
-- the daily prune and the nightly review's last day, both on the event loop: each scanned the whole table, the
-- observations' kept forever (Oct 26, round 4)
CREATE INDEX IF NOT EXISTS idx_eval_ts ON evaluations(ts);
CREATE INDEX IF NOT EXISTS idx_obs_kind_ts ON observations(kind, ts);
-- the newest equity row (the dashboard, every 2 s) and a day's rows (the watched hours): a row a minute, kept forever
CREATE INDEX IF NOT EXISTS idx_equity_ts ON equity(ts);
CREATE INDEX IF NOT EXISTS idx_trades_mint ON trades(mint);
-- the market's pace before each BOOST buy (Ideas #157, Store.market_pace)
CREATE INDEX IF NOT EXISTS idx_events_kind_ts ON events(kind, ts);
CREATE INDEX IF NOT EXISTS idx_launch_ts ON launches(ts);
"""


LATE_SALE_S = 900.0   # a BOOST coin sells ~300-400 s after graduation; a sale 15+ min after it wasn't watched
# A watched BOOST trade is over within ~2 h: the curve time stop (120 min, no minimum gain) or the sale at most 360 s
# after graduation. One held far longer sat through a shutdown, a sleep or an outage. Before Oct 1 nothing marked
# those, and only a "graduated Ns ago" sale was recognised: the +1,220% coin ("time stop" ~24 h after the buy) counted.
BOOST_WATCHED_HOLD_S = 3 * 3600.0
MARKED_SINCE = 1_790_816_103.0   # Oct 1 2026, 00:55 UTC (6046d01): from then on asleep_s marks them, so a longer
                                 # time stop set later can't make a watched trade look unwatched


def why_unwatched(asleep: float, exit_reason: str | None, strategy: str | None = None,
                  held_s: float | None = None, closed_at: float | None = None) -> str | None:
    """Why a closed trade's result doesn't measure the strategy (the bot wasn't watching when it should have sold),
    or None. Marked trades (asleep) since Oct 1; older ones show it as a sale long after graduation, or as a BOOST
    trade held far past the 2-hour time stop."""
    if asleep and asleep > 0:
        return f"open while the computer slept or the bot was off ({asleep / 60:.0f} min)"
    m = re.search(r"graduated (\d+)s ago", exit_reason or "")
    if m and float(m.group(1)) >= LATE_SALE_S:
        return f"sold {float(m.group(1)) / 60:.0f} min after graduation (the bot wasn't running)"
    if strategy == "boost" and held_s is not None and held_s > BOOST_WATCHED_HOLD_S \
            and closed_at is not None and closed_at < MARKED_SINCE:
        return f"held {held_s / 3600:.1f} h (a watched BOOST trade ends within ~2 h: the bot wasn't running)"
    return None


def unwatched(row) -> str | None:
    """why_unwatched() for a stored position row."""
    try:
        reason = row["exit_reason"]
    except (KeyError, IndexError):
        reason = None
    try:
        strategy, opened, closed = row["strategy"], row["opened_at"], row["closed_at"]
    except (KeyError, IndexError):
        strategy, opened, closed = None, None, None
    held = closed - opened if opened is not None and closed is not None else None
    return why_unwatched(asleep_s(row), reason, strategy, held, closed)


def asleep_s(row) -> float:
    """Seconds a stored position was open while the computer slept or the bot was off (0 if never). Such a
    trade wasn't watched, so its sale wasn't on time: reports leave it out."""
    try:
        data = row["data"]
        # nearly all were never asleep, and their record says so in one place: no need to parse the rest (Oct 26,
        # round 4: the report and the daily summary parsed every position ever closed, five times over in the report).
        # The same answer as the parse (a key followed by ':', unescaped, once; tests/test_soak_oct26.py)
        if data and data[:1] == "{" and '"asleep_s":0.0,' in data and data.count('"asleep_s"') == 1:
            return 0.0
        return float(json.loads(data or "{}").get("asleep_s") or 0.0)
    except (ValueError, TypeError, KeyError, IndexError):
        return 0.0


def _json(obj: Any) -> str:
    def default(o: Any) -> Any:
        if is_dataclass(o):
            return asdict(o)
        if isinstance(o, set):
            return sorted(o)
        if hasattr(o, "value"):
            return o.value
        return str(o)

    return json.dumps(obj, default=default, separators=(",", ":"))


# A live order's row while its transaction is out (trade_in_flight): it begins like every unknown outcome, so the
# reconciliation's look-ups (engine._close_missing, _adopt_buys) find the ones a stopped bot never settled.
IN_FLIGHT = "unknown outcome: in flight (journaled before sending; the bot stopped before it settled)"
ENTRY_MARK = "[entry corrected from its record]"   # an estimated buy's row, once its record has replaced the estimate


class Store:
    def __init__(self, path: str | Path) -> None:
        self.path = str(path)
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        # everything else uses it from the event loop's thread; only backup_to reads it from another
        self.conn = sqlite3.connect(str(path), timeout=BUSY_TIMEOUT_S, check_same_thread=not THREADED_BACKUP)
        self.conn.row_factory = sqlite3.Row
        # the write-ahead log: a reader (the dashboard, a report in another window, DB Browser) no longer holds up
        # every write for the busy timeout and then has it refused as "database is locked" (the Oct 26 chaos test).
        # The newest writes sit in <journal>-wal until a checkpoint: a copy of the journal is backup_to's (or the
        # .db and -wal files together, with the bot stopped), never the .db file alone
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.executescript(SCHEMA)
        have = {r[1] for r in self.conn.execute("PRAGMA table_info(trades)")}
        for col in ("latency_ms REAL",   # added after the first release: how long each order took, decision -> fill
                    "sol_usd REAL"):     # SOL/USD at the fill (Oct 8): `memebot tax-export` values trades in CAD
            # only what's missing; any other error (a database locked by a reader) must stop the start-up rather
            # than leave a journal every trade write then fails on (audit, Oct 8)
            if col.split()[0] not in have:
                self.conn.execute(f"ALTER TABLE trades ADD COLUMN {col}")
        self.conn.commit()

    @classmethod
    def reader(cls, path: str | Path) -> "Store":
        """A second connection to an existing journal, for reading in a worker thread (a sqlite3 connection only
        works in the thread that made it). No schema setup: that writes."""
        store = cls.__new__(cls)
        store.path = str(path)
        store.conn = sqlite3.connect(str(path))
        store.conn.row_factory = sqlite3.Row
        return store

    def close(self) -> None:
        self.conn.close()

    def event(self, kind: str, message: str = "", mint: str | None = None, data: Any = None, ts: float | None = None) -> None:
        self.conn.execute(
            "INSERT INTO events(ts, kind, mint, message, data) VALUES (?,?,?,?,?)",
            (ts or time.time(), kind, mint, message, _json(data) if data is not None else None),
        )
        self.conn.commit()

    def market_pace(self, ts: float, window_s: float = 3600.0) -> dict:
        """Ideas #157 (research/pace_week_study.py's G and L): the coins that graduated (distinct mints in the
        "graduation" events, PumpPortal's migration feed) and the launches in the `window_s` before `ts`, and the
        longest gap between launches in it, the window's edges included (pump.fun launches every few seconds, so a
        long gap means the feeds were down and the count reads too low)."""
        a = ts - window_s
        g = self.conn.execute("SELECT COUNT(DISTINCT mint) FROM events WHERE kind = 'graduation' AND ts >= ? AND ts < ?",
                              (a, ts)).fetchone()[0]
        times = [r[0] for r in self.conn.execute("SELECT ts FROM launches WHERE ts >= ? AND ts < ? ORDER BY ts", (a, ts))]
        edges = [a, *times, ts]
        return {"g": g, "launches": len(times), "gap_s": max(y - x for x, y in zip(edges, edges[1:]))}

    def evaluation(self, ts: float, cand: Any, safety: Any, score: Any, decision: str, snapshot: Any) -> None:
        self.conn.execute(
            "INSERT INTO evaluations(ts, mint, symbol, stage, source, safety_passed, hard_fails, warnings,"
            " score, components, reasons, decision, snapshot) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                ts,
                cand.mint,
                cand.symbol,
                getattr(cand.stage, "value", str(cand.stage)),
                cand.source,
                None if safety is None else int(safety.passed),
                None if safety is None else _json(safety.hard_fails),
                None if safety is None else _json(safety.warnings),
                None if score is None else score.total,
                None if score is None else _json(score.components),
                None if score is None else _json(score.reasons),
                decision,
                None if snapshot is None else _json(snapshot),
            ),
        )
        self.conn.commit()

    def trade_in_flight(self, ts: float, pos_id: str | None, mint: str, symbol: str, strategy: str, side: str,
                        signature: str, sol_amount: float | None, token_amount: float | None, reason: str) -> None:
        """A live transaction about to be sent, written before it goes out (live-path audit Oct 15, finding 2): a
        bot that dies while it settles finds it at the restart as a trade of unknown outcome, which the
        reconciliation looks up by its signature. trade() then replaces it with the outcome."""
        try:
            self.conn.execute(
                "INSERT INTO trades(ts, position_id, mint, symbol, strategy, side, sol_amount, token_amount, signature,"
                " simulated, success, reason, error) VALUES (?,?,?,?,?,?,?,?,?,0,0,?,?)",
                (ts, pos_id, mint, symbol, strategy, side, sol_amount, token_amount, signature, reason, IN_FLIGHT))
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise

    def attempt(self, row: dict, ts: float | None = None) -> int:
        """One order attempt (execution/attempts.Attempt.row()), numbered as a try: 1 + the tries of the same
        position and side since its last fill (a sale retried after a failure is try 2; the next take-profit sale is
        try 1 again). Without a position (a sweep, an orphan's sale), the same coin and side. Returns its id."""
        cols = [c for c in row if c in self._attempt_columns()]
        if row.get("position_id"):
            where, key = "position_id = ? AND side = ?", (row["position_id"], row["side"])
        else:
            where, key = "position_id IS NULL AND mint = ? AND side = ?", (row.get("mint"), row["side"])
        try:
            try_no = 1 + self.conn.execute(
                f"SELECT COUNT(*) FROM order_attempts WHERE {where} AND id > COALESCE((SELECT MAX(id) FROM "
                f"order_attempts WHERE {where} AND outcome = 'filled'), 0)", key + key).fetchone()[0]
            cur = self.conn.execute(
                f"INSERT INTO order_attempts(ts, try_no, {', '.join(cols)}) VALUES (?, ?{', ?' * len(cols)})",
                (ts if ts is not None else row.get("done_at") or time.time(), try_no, *(row[c] for c in cols)))
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise
        return int(cur.lastrowid)

    def _attempt_columns(self) -> set[str]:
        if getattr(self, "_attempt_cols", None) is None:
            self._attempt_cols = {r[1] for r in self.conn.execute("PRAGMA table_info(order_attempts)")} - {"id", "ts",
                                                                                                         "try_no"}
        return self._attempt_cols

    def _kv_write(self, kv: dict | None) -> None:
        for key, value in (kv or {}).items():
            if value is None:
                self.conn.execute("DELETE FROM kv WHERE key=?", (key,))
            else:
                self.conn.execute("INSERT OR REPLACE INTO kv(key, value) VALUES (?,?)", (key, _json(value)))

    def save(self, position: Any = None, kv: dict | None = None) -> None:
        """A position and journal records (kv) in one commit."""
        try:
            if position is not None:
                self._upsert_position(position)
            self._kv_write(kv)
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise

    def trade(self, ts: float, pos_id: str | None, symbol: str, strategy: str, fill: Any, reason: str,
              latency_ms: float | None = None, sol_usd: float | None = None, position: Any = None,
              kv: dict | None = None) -> None:
        """One order's outcome. It replaces the order's in-flight row (same signature) when there is one. With
        `position`, the position is saved in the same commit: a sale's proceeds and the position they closed can't
        be split by a crash between two writes (live-path audit Oct 15, finding 2). `kv`: journal records (a buy's
        recovery record cleared, a correction registered) written in that same commit too (fix review, round 3)."""
        values = (ts, pos_id, fill.mint, symbol, strategy, getattr(fill.side, "value", str(fill.side)),
                  fill.sol_amount, fill.token_amount, fill.price_usd, fill.fees_sol, fill.signature,
                  int(fill.simulated), int(fill.success), reason, fill.error, latency_ms, sol_usd)
        cols = ("ts, position_id, mint, symbol, strategy, side, sol_amount, token_amount, price_usd, fees_sol, "
                "signature, simulated, success, reason, error, latency_ms, sol_usd")
        try:
            cur = None
            if fill.signature:
                cur = self.conn.execute(
                    f"UPDATE trades SET ({cols}) = ({','.join('?' * len(values))}) WHERE id = (SELECT id FROM trades "
                    f"WHERE signature = ? AND error = ? ORDER BY id DESC LIMIT 1)", (*values, fill.signature, IN_FLIGHT))
            if cur is None or cur.rowcount == 0:
                self.conn.execute(f"INSERT INTO trades({cols}) VALUES ({','.join('?' * len(values))})", values)
            if position is not None:
                self._upsert_position(position)
            self._kv_write(kv)
            self.conn.commit()
        except Exception:
            # all or nothing: a half-written settlement left pending would ride along with the next commit
            self.conn.rollback()
            raise

    def apply_correction(self, pos_id: str, kind: str, fill: Any, note: str, sol_usd: float | None = None,
                         position: Any = None, kv: dict | None = None, recorded: float | None = None,
                         recorded_fees: float | None = None) -> str:
        """A correction from a transaction record, once, in one commit (fix review, rounds 3-4):
          "sale": a sale of unknown outcome found after its position was written off. Its row becomes the landed
                  sale; the position gets its proceeds, its fees and the signature among its booked sales. Skipped
                  when that signature's proceeds are already in the position (a landed row, or its booked sales,
                  whichever write saved them), so nothing is credited twice.
          "entry": a buy whose cost was taken from the order (`recorded`, `recorded_fees`). Its row gets the
                  record's SOL and fees and a mark; the position its entry and the fee difference. A buy row that
                  was never written (its settlement failed) is written now from the record.
        `position`, when the caller holds it in memory, already carries the corrected amounts and is saved as is;
        otherwise the saved row is adjusted here. Returns "applied", "already" (nothing to do), or "unresolved"
        (no position to correct yet). `kv` is written with the first two only."""
        try:
            status, d_entry, d_realized, d_fees = "unresolved", 0.0, 0.0, 0.0
            saved = self._position_data(pos_id)
            if kind == "sale":
                done = self.conn.execute("SELECT 1 FROM trades WHERE signature=? AND position_id=? AND success=1",
                                         (fill.signature, pos_id)).fetchone()
                # booked by another write: the caller checks its in-memory position (whose copy here already
                # carries the new signature); a saved-only position is checked here
                booked = (saved or {}).get("booked_sigs") or [] if position is None else []
                if done or fill.signature in booked:
                    status = "already"
                elif saved is not None or position is not None:
                    cur = self.conn.execute(
                        "UPDATE trades SET success=1, error=NULL, sol_amount=?, token_amount=?, fees_sol=?, reason=?,"
                        " sol_usd=? WHERE id = (SELECT id FROM trades WHERE signature=? AND position_id=? AND success=0"
                        " ORDER BY id DESC LIMIT 1)",
                        (fill.sol_amount, fill.token_amount, fill.fees_sol, note, sol_usd, fill.signature, pos_id))
                    if cur.rowcount == 0:
                        self._insert_correction_row(pos_id, "sell", fill, note, sol_usd)
                    status, d_realized, d_fees = "applied", fill.sol_amount, fill.fees_sol
            else:
                row = self.conn.execute("SELECT id, sol_amount, fees_sol, reason FROM trades WHERE signature=? AND "
                                        "side='buy' AND success=1 ORDER BY id DESC LIMIT 1",
                                        (fill.signature,)).fetchone()
                if row is not None and ENTRY_MARK in (row["reason"] or ""):
                    status = "already"
                elif row is not None:
                    self.conn.execute("UPDATE trades SET sol_amount=?, fees_sol=?, position_id=?, "
                                      "reason=COALESCE(reason, '') || ? WHERE id=?",
                                      (fill.sol_amount, fill.fees_sol, pos_id, f" {ENTRY_MARK}", row["id"]))
                    d_entry = fill.sol_amount - float(row["sol_amount"] or 0.0)
                    d_fees = fill.fees_sol - float(row["fees_sol"] or 0.0)
                    status = "applied"
                elif (saved is not None or position is not None) and recorded is not None:
                    # its settlement never reached the journal: the buy's row from the record, the entry corrected
                    self._insert_correction_row(pos_id, "buy", fill, f"{note} {ENTRY_MARK}", sol_usd)
                    d_entry = fill.sol_amount - recorded
                    d_fees = fill.fees_sol - (recorded_fees or 0.0)
                    status = "applied"
            if status == "applied":
                if position is not None:
                    self._upsert_position(position)
                else:
                    self._adjust_position(pos_id, d_entry, d_realized, d_fees, note,
                                          booked=fill.signature if kind == "sale" else None)
            if status != "unresolved":
                self._kv_write(kv)
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise
        return status

    def _position_data(self, pos_id: str) -> dict | None:
        row = self.conn.execute("SELECT data FROM positions WHERE id=?", (pos_id,)).fetchone()
        return json.loads(row["data"] or "{}") if row is not None else None

    def _insert_correction_row(self, pos_id: str, side: str, fill: Any, reason: str, sol_usd: float | None) -> None:
        self.conn.execute(
            "INSERT INTO trades(ts, position_id, mint, side, sol_amount, token_amount, fees_sol, signature, simulated,"
            " success, reason, sol_usd) VALUES (?,?,?,?,?,?,?,?,0,1,?,?)",
            (time.time(), pos_id, fill.mint, side, fill.sol_amount, fill.token_amount, fill.fees_sol,
             fill.signature, reason, sol_usd))

    def _adjust_position(self, pos_id: str, d_entry: float, d_realized: float, d_fees: float, note: str,
                         booked: str | None = None) -> bool:
        """A saved position's entry, proceeds and fees moved by these amounts (and `booked`, a sale's signature,
        added to its booked sales): its columns and its saved state together (no commit). False if there's no such
        position."""
        row = self.conn.execute("SELECT data, status FROM positions WHERE id=?", (pos_id,)).fetchone()
        if row is None:
            return False
        d = json.loads(row["data"] or "{}")
        d["entry_sol"] = float(d.get("entry_sol") or 0.0) + d_entry
        d["realized_sol"] = float(d.get("realized_sol") or 0.0) + d_realized
        d["fees_sol"] = float(d.get("fees_sol") or 0.0) + d_fees
        if booked:
            d["booked_sigs"] = [*(d.get("booked_sigs") or []), booked]
        if note and d.get("exit_reason"):
            d["exit_reason"] = f"{d['exit_reason']}; {note}"
        pnl = d["realized_sol"] - d["entry_sol"] if row["status"] != "open" else None
        self.conn.execute("UPDATE positions SET entry_sol=?, realized_sol=?, fees_sol=?, pnl_sol=?, exit_reason=?, "
                          "data=? WHERE id=?", (d["entry_sol"], d["realized_sol"], d["fees_sol"], pnl,
                                               d.get("exit_reason"), json.dumps(d, separators=(",", ":")), pos_id))
        return True

    def upsert_position(self, p: Any) -> None:
        self._upsert_position(p)
        self.conn.commit()

    def _upsert_position(self, p: Any) -> None:
        pnl = p.realized_sol - p.entry_sol if not p.is_open else None
        self.conn.execute(
            "INSERT OR REPLACE INTO positions(id, mint, symbol, strategy, stage, opened_at, closed_at, entry_price_usd,"
            " entry_sol, realized_sol, fees_sol, pnl_sol, exit_reason, score, status, high_price_usd, data)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                p.id,
                p.mint,
                p.symbol,
                p.strategy,
                getattr(p.stage, "value", str(p.stage)),
                p.opened_at,
                p.closed_at,
                p.entry_price_usd,
                p.entry_sol,
                p.realized_sol,
                p.fees_sol,
                pnl,
                p.exit_reason,
                p.score,
                getattr(p.status, "value", str(p.status)),
                p.high_price_usd,
                _json({k: v for k, v in asdict(p).items() if k != "price_samples"}),
            ),
        )

    def equity(self, ts: float, equity_sol: float, cash_sol: float, open_positions: int, regime: str) -> None:
        self.conn.execute(
            "INSERT INTO equity(ts, equity_sol, cash_sol, open_positions, regime) VALUES (?,?,?,?,?)",
            (ts, equity_sol, cash_sol, open_positions, regime),
        )
        self.conn.commit()

    def prune(self, before_ts: float) -> int:
        """Delete old noise (skips, failed orders, evaluation snapshots). Trades, positions,
        equity, halts and ML observations are kept forever."""
        cur = self.conn.execute(
            "DELETE FROM events WHERE ts < ? AND kind IN ('skip', 'order_failed', 'error', 'net', 'narrative', "
            "'boost_trigger', 'graduation')", (before_ts,))
        n = cur.rowcount
        n += self.conn.execute("DELETE FROM evaluations WHERE ts < ?", (before_ts,)).rowcount
        self.conn.commit()
        return n

    def backup_to(self, dest: str | Path) -> None:
        """A consistent copy of the journal, taken while the bot keeps running (SQLite's online backup; it includes
        what the -wal file holds, which a file copy misses). Safe from a worker thread: it copies BACKUP_STEP_PAGES
        at a time from the bot's own connection, so writes made meanwhile wait for one step and go into the copy. A
        second connection would hold its read lock for the whole copy (seconds on a big journal), and every write
        the bot tried in that time would wait for it."""
        out = sqlite3.connect(str(dest))
        try:
            out.execute("PRAGMA synchronous=OFF")   # synced once below, not inside the last step
            # the pause between steps lets the bot's thread take the connection
            self.conn.backup(out, pages=BACKUP_STEP_PAGES, sleep=0.01, progress=lambda *_: time.sleep(0.001))
        finally:
            out.close()
        with open(dest, "rb+") as f:
            os.fsync(f.fileno())

    def prune_raw(self, before_ts: float) -> int:
        """Delete the raw curve trades and price paths saved at BOOST triggers before `before_ts`."""
        n = self.conn.execute("DELETE FROM trigger_tapes WHERE ts < ?", (before_ts,)).rowcount
        n += self.conn.execute("DELETE FROM price_paths WHERE ts < ?", (before_ts,)).rowcount
        n += self.conn.execute("DELETE FROM decision_raw WHERE ts < ?", (before_ts,)).rowcount
        self.conn.commit()
        return n

    def size_mb(self) -> float:
        """The journal's size on disk, including SQLite's write-ahead files."""
        if self.path == ":memory:":
            return 0.0
        return sum(Path(self.path + suffix).stat().st_size for suffix in ("", "-wal", "-shm")
                   if Path(self.path + suffix).exists()) / 1e6

    def last_equity_ts(self) -> float | None:
        row = self.conn.execute("SELECT MAX(ts) FROM equity").fetchone()
        return row[0] if row and row[0] is not None else None

    def watched_hours(self, start: float, end: float) -> float:
        """Hours between start and end the bot was running: it writes an equity row once a minute."""
        row = self.conn.execute("SELECT COUNT(*) FROM equity WHERE ts >= ? AND ts < ?", (start, end)).fetchone()
        return min((end - start) / 3600, (row[0] or 0) / 60)

    def sell_speed(self, limit: int = 500) -> tuple[int, float, float] | None:
        """(sells, median seconds, 90th percentile seconds) from the sale going to the executor to its answer (the
        order attempts record the decision and the landing apart: execution/attempts.py)."""
        rows = self.query("SELECT latency_ms FROM trades WHERE side='sell' AND success=1 AND latency_ms IS NOT NULL "
                          "ORDER BY ts DESC LIMIT ?", (limit,))
        xs = sorted(r["latency_ms"] / 1000 for r in rows)
        if not xs:
            return None
        return len(xs), xs[len(xs) // 2], xs[min(len(xs) - 1, int(len(xs) * 0.9))]

    def kv_get(self, key: str) -> Any:
        row = self.conn.execute("SELECT value FROM kv WHERE key=?", (key,)).fetchone()
        return json.loads(row["value"]) if row else None

    def kv_set(self, key: str, value: Any) -> None:
        self.conn.execute("INSERT OR REPLACE INTO kv(key, value) VALUES (?,?)", (key, _json(value)))
        self.conn.commit()

    def open_positions(self) -> list[sqlite3.Row]:
        return self.conn.execute("SELECT * FROM positions WHERE status='open'").fetchall()

    def closed_positions(self) -> list[sqlite3.Row]:
        return self.conn.execute("SELECT * FROM positions WHERE status='closed' ORDER BY closed_at").fetchall()

    def shadow_upsert(self, rows: list[dict]) -> None:
        self.conn.executemany("INSERT OR REPLACE INTO shadow_trades(mint, ts, data) VALUES (?,?,?)",
                              [(r["mint"], r["ts"], _json(r)) for r in rows])
        self.conn.commit()

    def shadow_load(self, since: float = 0.0) -> list[dict]:
        rows = self.conn.execute("SELECT data FROM shadow_trades WHERE ts >= ? ORDER BY ts", (since,)).fetchall()
        return [json.loads(r["data"]) for r in rows]

    def shadow_mints(self, since: float = 0.0) -> list[str]:
        """Nov 29: the mints of the shadow trades from `since` on, in shadow_load's order, without their data (the
        record's first columns: SQLite reads none of the data's overflow pages)."""
        return [r[0] for r in self.conn.execute("SELECT mint FROM shadow_trades WHERE ts >= ? ORDER BY ts", (since,))]

    def shadow_get(self, mints: list[str]) -> list[dict]:
        """Nov 29: these mints' shadow trades (any order; a mint not kept is left out)."""
        out = []
        for i in range(0, len(mints), 500):
            chunk = mints[i:i + 500]
            rows = self.conn.execute(f"SELECT data FROM shadow_trades WHERE mint IN ({','.join('?' * len(chunk))})",
                                     chunk).fetchall()
            out += [json.loads(r["data"]) for r in rows]
        return out

    def late_buyers_put(self, mint: str, ts: float, wallets: list[str]) -> None:
        self.conn.executemany("INSERT OR IGNORE INTO late_buyers(mint, wallet, ts) VALUES (?,?,?)",
                              [(mint, w, ts) for w in wallets])
        self.conn.commit()

    def late_buyer_counts(self, wallets: list[str], before_ts: float, mint: str) -> dict[str, int]:
        """How many other coins each wallet was a late buyer of, before `before_ts`."""
        out: dict[str, int] = {}
        for i in range(0, len(wallets), 500):
            chunk = wallets[i:i + 500]
            rows = self.conn.execute(
                f"SELECT wallet, COUNT(*) n FROM late_buyers WHERE wallet IN ({','.join('?' * len(chunk))}) "
                "AND ts < ? AND mint != ? GROUP BY wallet", (*chunk, before_ts, mint)).fetchall()
            out.update({r["wallet"]: r["n"] for r in rows})
        return out

    def tape_put(self, mint: str, ts: float, data: dict) -> None:
        self.conn.execute("INSERT OR REPLACE INTO trigger_tapes(mint, ts, data) VALUES (?,?,?)", (mint, ts, _json(data)))
        self.conn.commit()

    def tape_get(self, mint: str) -> dict | None:
        row = self.conn.execute("SELECT data FROM trigger_tapes WHERE mint=?", (mint,)).fetchone()
        return json.loads(row["data"]) if row else None

    def path_put(self, mint: str, ts: float, data: dict) -> None:
        self.conn.execute("INSERT OR REPLACE INTO price_paths(mint, ts, data) VALUES (?,?,?)", (mint, ts, _json(data)))
        self.conn.commit()

    def path_get(self, mint: str) -> dict | None:
        row = self.conn.execute("SELECT data FROM price_paths WHERE mint=?", (mint,)).fetchone()
        return json.loads(row["data"]) if row else None

    def decision_path_put(self, mint: str, ts: float, data: dict) -> None:
        self.conn.execute("INSERT OR REPLACE INTO decision_paths(mint, ts, data) VALUES (?,?,?)",
                          (mint, ts, _json(data)))
        self.conn.commit()

    def decision_raw_put(self, mint: str, ts: float, data: dict) -> None:
        self.conn.execute("INSERT OR REPLACE INTO decision_raw(mint, ts, data) VALUES (?,?,?)", (mint, ts, _json(data)))
        self.conn.commit()

    def decision_raw_get(self, mint: str) -> dict | None:
        row = self.conn.execute("SELECT data FROM decision_raw WHERE mint=?", (mint,)).fetchone()
        return json.loads(row["data"]) if row else None

    def decision_path_get(self, mint: str) -> dict | None:
        row = self.conn.execute("SELECT data FROM decision_paths WHERE mint=?", (mint,)).fetchone()
        return json.loads(row["data"]) if row else None

    def graduate_put(self, mint: str, ts: float, data: dict) -> None:
        """A graduation, once (the stream can repeat one; the first stays)."""
        self.conn.execute("INSERT OR IGNORE INTO graduates(mint, ts, done, data) VALUES (?,?,0,?)", (mint, ts, _json(data)))
        self.conn.commit()

    def graduates_due(self, before_ts: float, now: float, limit: int) -> list[tuple[str, float, dict]]:
        """The oldest graduations up to `before_ts` without their follow-up yet, whose next try has come."""
        rows = self.conn.execute("SELECT mint, ts, data FROM graduates WHERE done = 0 AND ts <= ? AND next_try <= ? "
                                 "ORDER BY ts LIMIT ?", (before_ts, now, limit)).fetchall()
        return [(r["mint"], r["ts"], json.loads(r["data"])) for r in rows]

    def graduate_update(self, mint: str, data: dict, done: bool, next_try: float = 0.0) -> None:
        self.conn.execute("UPDATE graduates SET data = ?, done = ?, next_try = ? WHERE mint = ?",
                          (_json(data), int(done), next_try, mint))
        self.conn.commit()

    def graduates_count(self) -> tuple[int, int, int]:
        """(graduations kept, with their 24 h follow-up, whose follow-up gave up)."""
        row = self.conn.execute("SELECT COUNT(*) n, COALESCE(SUM(done), 0) d, COALESCE(SUM(CASE WHEN done = 1 AND "
                                "data NOT LIKE '%\"after24\"%' THEN 1 ELSE 0 END), 0) f FROM graduates").fetchone()
        return int(row["n"]), int(row["d"]) - int(row["f"]), int(row["f"])

    def buyback_due(self, after_ts: float, before_ts: float) -> list[tuple[str, float]]:
        """Graduations from `after_ts` to `before_ts` whose buyback hasn't been read, newest first."""
        rows = self.conn.execute("SELECT g.mint, g.ts FROM graduates g LEFT JOIN buyback_probes b ON b.mint = g.mint "
                                 "WHERE b.mint IS NULL AND g.ts >= ? AND g.ts <= ? ORDER BY g.ts DESC",
                                 (after_ts, before_ts)).fetchall()
        return [(r["mint"], r["ts"]) for r in rows]

    def buyback_put(self, mint: str, ts: float, probed_at: float, data: dict) -> None:
        self.conn.execute("INSERT OR REPLACE INTO buyback_probes(mint, ts, probed_at, data) VALUES (?,?,?,?)",
                          (mint, ts, probed_at, _json(data)))
        self.conn.commit()

    def buyback_rows(self, since_ts: float) -> list[dict]:
        """The buyback reads of graduations since `since_ts`, oldest first, each with its mint, ts and probed_at."""
        rows = self.conn.execute("SELECT mint, ts, probed_at, data FROM buyback_probes WHERE ts >= ? ORDER BY ts",
                                 (since_ts,)).fetchall()
        return [{**json.loads(r["data"]), "mint": r["mint"], "ts": r["ts"], "probed_at": r["probed_at"]} for r in rows]

    def paper_test_put(self, test: str, mint: str, ts: float, data: dict) -> None:
        self.conn.execute("INSERT OR REPLACE INTO paper_tests(test, mint, ts, data) VALUES (?,?,?,?)",
                          (test, mint, ts, _json(data)))
        self.conn.commit()

    def paper_test_has(self, test: str, mint: str) -> bool:
        return self.conn.execute("SELECT 1 FROM paper_tests WHERE test = ? AND mint = ?",
                                 (test, mint)).fetchone() is not None

    def paper_test_rows(self, test: str, since: float = 0.0) -> list[dict]:
        rows = self.conn.execute("SELECT data FROM paper_tests WHERE test = ? AND ts >= ? ORDER BY ts",
                                 (test, since)).fetchall()
        return [json.loads(r["data"]) for r in rows]

    def sd300_record_put(self, look: str, ts: float, data: dict) -> None:
        self.conn.execute("INSERT OR REPLACE INTO sd300_record(look, ts, data) VALUES (?,?,?)", (look, ts, _json(data)))
        self.conn.commit()

    def sd300_record_rows(self, since: float = 0.0) -> list[dict]:
        rows = self.conn.execute("SELECT data FROM sd300_record WHERE ts >= ? ORDER BY ts", (since,)).fetchall()
        return [json.loads(r["data"]) for r in rows]

    def sd300_record_prune(self, before: float) -> int:
        n = self.conn.execute("DELETE FROM sd300_record WHERE ts < ?", (before,)).rowcount
        self.conn.commit()
        return n

    def recorder_put(self, rows: list[tuple]) -> None:
        """(item, key, ts, done, data as JSON text) rows of the report-only recorders, one commit."""
        if rows:
            self.conn.executemany("INSERT OR REPLACE INTO recorder_rows(item, key, ts, done, data) VALUES (?,?,?,?,?)",
                                  rows)
            self.conn.commit()

    def recorder_rows(self, item: str, since: float = 0.0) -> list[dict]:
        rows = self.conn.execute("SELECT data FROM recorder_rows WHERE item = ? AND ts >= ? ORDER BY ts",
                                 (item, since)).fetchall()
        return [json.loads(r["data"]) for r in rows]

    def recorder_pending(self, item: str, before_ts: float, limit: int) -> list[tuple[str, float, dict]]:
        """The oldest rows of `item` up to `before_ts` still waiting for a later part (done = 0)."""
        rows = self.conn.execute("SELECT key, ts, data FROM recorder_rows WHERE item = ? AND done = 0 AND ts <= ? "
                                 "ORDER BY ts LIMIT ?", (item, before_ts, limit)).fetchall()
        return [(r["key"], r["ts"], json.loads(r["data"])) for r in rows]

    def recorder_keys(self, item: str, since: float) -> set[str]:
        return {r["key"] for r in self.conn.execute("SELECT key FROM recorder_rows WHERE item = ? AND ts >= ?",
                                                    (item, since))}

    def recorder_counts(self, since: float, waiting: bool = False) -> dict[str, int]:
        """item -> rows from `since` on (`waiting`: only those still waiting for a later part)."""
        rows = self.conn.execute("SELECT item, COUNT(*) n FROM recorder_rows WHERE ts >= ?"
                                 + (" AND done = 0" if waiting else "") + " GROUP BY item", (since,)).fetchall()
        return {r["item"]: int(r["n"]) for r in rows}

    def recorder_size(self) -> tuple[int, float]:
        """(rows, MB of their data)."""
        row = self.conn.execute("SELECT COUNT(*) n, COALESCE(SUM(LENGTH(data) + LENGTH(key)), 0) b "
                                "FROM recorder_rows").fetchone()
        return int(row["n"]), float(row["b"]) / 1e6

    def recorder_prune(self, before: float) -> int:
        n = self.conn.execute("DELETE FROM recorder_rows WHERE ts < ?", (before,)).rowcount
        self.conn.commit()
        return n

    def candles_put(self, mint: str, ts: float, data: dict) -> None:
        self.conn.execute("INSERT OR REPLACE INTO shadow_candles(mint, ts, data) VALUES (?,?,?)",
                          (mint, ts, _json(data)))
        self.conn.commit()

    def candles_get(self, mint: str) -> dict | None:
        row = self.conn.execute("SELECT data FROM shadow_candles WHERE mint=?", (mint,)).fetchone()
        return json.loads(row["data"]) if row else None

    def candles_all(self) -> dict[str, dict]:
        return {r["mint"]: json.loads(r["data"]) for r in self.conn.execute("SELECT mint, data FROM shadow_candles")}

    def ticks_put(self, rows: list[tuple]) -> None:
        """(mint, ts, price_sol, price_usd, src) rows: held coins' prices for the dashboard's charts."""
        if rows:
            self.conn.executemany("INSERT INTO price_ticks(mint, ts, price_sol, price_usd, src) VALUES (?,?,?,?,?)",
                                  rows)
            self.conn.commit()

    def ticks_prune(self, before: float) -> None:
        self.conn.execute("DELETE FROM price_ticks WHERE ts < ?", (before,))
        self.conn.commit()

    def query(self, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
        return self.conn.execute(sql, params).fetchall()


def backup_journal(store: Store, db_path: str | Path, keep: int, now: float | None = None) -> Path | None:
    """Ideas #229: once a day, copy the journal to <its folder>/backups/<name>-<UTC date>.db and keep the newest
    `keep` copies. Returns the new copy's path, or None if today's exists already (or the journal is in memory)."""
    db = Path(db_path)
    if keep <= 0 or str(db_path) == ":memory:":
        return None
    folder = db.parent / "backups"
    folder.mkdir(parents=True, exist_ok=True)
    day = time.strftime("%Y-%m-%d", time.gmtime(now if now is not None else time.time()))
    dest = folder / f"{db.stem}-{day}.db"
    if dest.exists():
        return None
    tmp = dest.with_suffix(".db.part")
    store.backup_to(tmp)
    tmp.replace(dest)
    for old in sorted(folder.glob(f"{db.stem}-*.db"))[:-keep]:
        old.unlink(missing_ok=True)
    return dest


def latest_backup(db_path: str | Path) -> tuple[Path, float] | None:
    """(newest backup of this journal, its age in hours), or None."""
    db = Path(db_path)
    copies = sorted((db.parent / "backups").glob(f"{db.stem}-*.db"))
    if not copies:
        return None
    return copies[-1], (time.time() - copies[-1].stat().st_mtime) / 3600
