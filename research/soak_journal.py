"""Soak test (Oct 26, round 4): will the 24/7 bot still be fast and small after six months of data?

A synthetic journal at today's rates, written through the bot's own Store methods (and its ReputationDB,
OutcomeTracker, migration-curve and Attempt code), so the schema and every JSON shape are the real ones; then the
wall time of what the bot does periodically and what the owner runs, on 30, 90 and 180 days of it.

    python research/soak_journal.py make --days 180 --out <scratch>/soak180.db
    python research/soak_journal.py bench <scratch>/soak180.db [--json out.json] [--skip backup,simulate]

RATES (a day; --scale multiplies the BOOST ones): 70 BOOST triggers (their features sampled from the real export
research/shadow_oct16.csv, all 18 variants, the touch replay, the policy score; candles for the settled ones, the
curve tape before the trigger, the 1-second path, a decision path and its raw trades for the rule's passes, the late
buyers of the bought ones), 80 paper round trips (a buy and 1-2 sales, an order attempt each, a price tick a second
while held), 600 graduations (the event, the graduates row and its 24 h summary, the migration curve's minutes 0-120
as MigrationCurveRecorder writes them, ~92% found), 47 buyback probes (1,400 a month), the opportunity ledger (watch,
look, price, decide, end; the scanner's "up" every 600 s), 3,000 evaluations and 540 observations (the watchlist's
rates in `memebot simulate`; BOOST-only defaults write none), an equity row a minute, 24,000 pump.fun launches
(research/shadow_oct16.csv: ~1,000 an hour) with their creators. Each day ends as the bot's does: Store.prune
(retain_days 45), prune_raw (120), ticks_prune (7 days) and ReputationDB.prune (30). Two shortcuts, both inside what
the pruning would delete anyway: price ticks are written for the last 8 days only and evaluations for the last 46.

The bench times each step in-process (the median of --repeat runs where cheap) and reports the journal's size with its
-wal file and the biggest tables (SQLite's dbstat). Generated journals belong in a scratch folder: a 180-day one is
several GB.
"""

from __future__ import annotations

import argparse
import ast
import asyncio
import contextlib
import csv
import io
import json
import math
import random
import shutil
import sqlite3
import statistics
import sys
import tempfile
import time
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from memebot.analysis.migration_curve import SCHEMA as CURVE_SCHEMA  # noqa: E402
from memebot.analysis.migration_curve import MigrationCurveRecorder  # noqa: E402
from memebot.analysis.outcomes import OutcomeTracker  # noqa: E402
from memebot.analysis.reputation import ReputationDB  # noqa: E402
from memebot.config import Config  # noqa: E402
from memebot.execution.attempts import Attempt  # noqa: E402
from memebot.ml.features import extract_features  # noqa: E402
from memebot.models import (  # noqa: E402
    Candidate,
    Fill,
    MarketSnapshot,
    Position,
    PositionStatus,
    SafetyReport,
    ScoreCard,
    Side,
    Stage,
)
from memebot.portfolio.store import Store  # noqa: E402
from memebot.strategy.boost import (  # noqa: E402
    DECISION_PATH_VERSION,
    FILL_MODEL,
    GRAD_PRICE_SOL,
    LEVELS_KEY,
    LEVELS_VERSION,
    PACE_VERSION,
    ShadowTrade,
    pace_features,
)
from memebot.utils.clock import SimClock  # noqa: E402

HERE = Path(__file__).resolve().parent
EXPORT = HERE / "shadow_oct16.csv"
B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
DAY = 86400.0
SOL_USD = 180.0
RATES = {"triggers": 70, "round_trips": 80, "graduations": 600, "probes": 47, "evaluations": 3000,
         "observations": 540, "launches": 24000, "equity": 1440}
BASE_COLS = {"mint", "symbol", "time_utc", "frac", "traded", "closed", "ret_pct", "reason", "graduated",
             "minutes_to_graduation", "tick_ret_pct", "tick_reason", "bought_by_rule", "minutes_to_buy", "decision",
             "policy_ret_pct", "policy_key", "buy_time_utc", "policy_src"}


class _Batched:
    """The journal's connection with commit() deferred to the end of each generated day (a commit a row made a
    180-day journal take hours); everything else goes straight through."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.real = conn

    def commit(self) -> None:
        pass

    def __getattr__(self, name):
        return getattr(self.real, name)


def _addr(rng: random.Random, suffix: str = "") -> str:
    return "".join(rng.choice(B58) for _ in range(44 - len(suffix))) + suffix


def _value(s: str):
    if s in ("True", "False"):
        return s == "True"
    if s[:1] in "[{":
        try:
            return ast.literal_eval(s)
        except (ValueError, SyntaxError):
            return s
    try:
        x = float(s)
    except ValueError:
        return s
    return int(x) if x.is_integer() and "." not in s and "e" not in s.lower() else x


def load_samples(path: Path = EXPORT) -> list[dict]:
    """The real export's rows: each row's base columns, its features (decoded) and its variant results."""
    out = []
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            feats = {k: _value(v) for k, v in r.items()
                     if v != "" and k not in BASE_COLS and not k.startswith("variant")}
            var = {k[len("variant: "):]: v for k, v in r.items() if k.startswith("variant: ") and v != ""}
            out.append({"row": r, "features": feats, "variants": var})
    return out


def _num(s: str | None) -> float | None:
    try:
        return float(s) if s not in (None, "") else None
    except ValueError:
        return None


class Generator:
    def __init__(self, store: Store, cfg: Config, end: float, days: int, seed: int = 7, scale: float = 1.0) -> None:
        self.store, self.cfg, self.end, self.days = store, cfg, end, days
        self.start = end - days * DAY
        self.rng = random.Random(seed)
        self.scale = scale
        self.samples = load_samples()
        from memebot.cli import boost_book
        self.policy_key = boost_book(cfg, None).policy_key
        self.variants = cfg.strategies.boost.shadow_variants
        self.rep = ReputationDB(store)
        self.outcomes = OutcomeTracker(store)
        store.conn.executescript(CURVE_SCHEMA)
        self.serial = [_addr(self.rng) for _ in range(4000)]   # creators that launch again and again
        self.grads: list[tuple[str, float]] = []               # (mint, ts) of graduations waiting for their 24 h
        self.cash = 2.0

    # ---------------------------------------------------------------- the day
    def run(self, log=print) -> None:
        t0 = time.time()
        for d in range(self.days):
            a = self.start + d * DAY
            self.day(a, a + DAY)
            self.store.conn.real.commit()
            if d % 10 == 9 or d == self.days - 1:
                log(f"  day {d + 1}/{self.days}: {time.time() - t0:.0f} s, {self.store.size_mb():,.0f} MB")

    def day(self, a: float, z: float) -> None:
        rng = self.rng
        self.launches(a, z)
        self.graduations(a, z)
        self.triggers(a, z)
        self.round_trips(a, z)
        for i in range(RATES["equity"]):
            ts = a + i * 60.0
            self.store.equity(ts, self.cash, self.cash, rng.randint(0, 2), "neutral")
        for i in range(int(DAY / 600)):   # the scanner's uptime records (engine.OPP_UPTIME_S)
            ts = a + (i + 1) * 600.0
            self.store.event("opp", "up", None, data={"v": 3, "stage": "up", "from": ts - 600, "to": ts,
                                                       "scans": 118, "ok_s": 596.2, "failed": 0, "curve_failed": 1},
                             ts=ts)
        for _ in range(12):   # the rest of the event log: networking, sleeps, statuses
            self.store.event(rng.choice(["net", "status", "error", "sleep"]), "a line the bot logged " * 3,
                             ts=rng.uniform(a, z))
        if z > self.end - (self.cfg.storage.retain_days + 1) * DAY:
            self.watchlist(a, z, RATES["evaluations"])
        self.observations(a, z)
        # the bot's daily housekeeping (engine.record_equity_once at the day change)
        self.store.prune(z - self.cfg.storage.retain_days * DAY)
        self.store.prune_raw(z - self.cfg.storage.raw_retain_days * DAY)
        self.store.ticks_prune(z - 7 * DAY)
        self.rep.prune(z, self.cfg.reputation.prune_days)

    def launches(self, a: float, z: float) -> None:
        rng, n = self.rng, RATES["launches"]
        self.today_launches = []
        for i in range(n):
            ts = a + (i + rng.random()) * DAY / n
            mint = _addr(rng, "pump")
            creator = rng.choice(self.serial) if rng.random() < 0.3 else _addr(rng)
            self.rep.record_launch(mint, creator, ts, "SYM" + mint[:3])
            if i % 40 == 0:
                self.today_launches.append((mint, ts))
        self.rep.flush()

    def graduations(self, a: float, z: float) -> None:
        rng, st = self.rng, self.store
        n = RATES["graduations"]
        pool = self.today_launches
        rows = []
        for i in range(n):
            ts = a + (i + rng.random()) * DAY / n
            mint = pool[i % len(pool)][0] if i < len(pool) else _addr(rng, "pump")
            st.event("graduation", mint=mint, ts=ts)
            st.graduate_put(mint, ts, {"pool": _addr(rng)})
            self.rep.record_graduation(mint, ts)
            self.grads.append((mint, ts))
            price = rng.uniform(2e-5, 6e-5)
            for minute in range(121):   # MigrationCurveRecorder: a price a minute for 2 h, when DexScreener has one
                if rng.random() < 0.92:
                    price *= math.exp(rng.gauss(-0.002, 0.04))
                    rows.append((mint, ts, minute, ts + minute * 60 + 5, price, 30000.0 * price / 4e-5))
            if i % 13 == 0:   # 1,400 buyback probes a month (strategy/buyback_watch.py)
                st.buyback_put(mint, ts, ts + 700, self._probe(ts))
        st.conn.executemany("INSERT OR REPLACE INTO migration_curves(mint, migrated_at, minute, ts, price, liq) "
                            "VALUES (?,?,?,?,?,?)", rows)
        # the 24 h follow-ups that came due today (strategy/followup.py)
        due = [x for x in self.grads if x[1] + DAY + 600 < z]
        self.grads = [x for x in self.grads if x[1] + DAY + 600 >= z]
        for mint, g in due:
            st.graduate_update(mint, {"pool": "x" * 44, "after24": self._after24()}, done=True)

    def _after24(self) -> dict:
        rng = self.rng
        x = lambda: float(f"{rng.lognormvariate(-0.5, 0.8):.4g}")  # noqa: E731
        return {"v": 2, "x5m": x(), "x30m": x(), "x1h": x(), "x6h": x(), "x24h": x(), "max_x": x(),
                "max_at_min": round(rng.uniform(0, 1440), 1), "min_x": x(), "last_min": round(rng.uniform(0, 1440), 1),
                "minutes": rng.randint(10, 1440), "c15": [x() for _ in range(96)]}

    def _probe(self, g: float) -> dict:
        rng = self.rng
        return {"v": 2, "quote_sol": True, "mayhem": False, "cashback": False, "boost_sol": 17.585, "failed": 0,
                "left_sol": 0.0, "funded_sol": 17.585, "spent_sol": 17.58, "state": "boosted", "t0": g - 2,
                "buys": 24, "other_txs": 3, "first_s": 4.1, "last_s": 351.0, "gap_s": 12.0, "running": False,
                "authority": _addr(rng), "own": rng.random() < 0.3, "tries": 1, "expected_authority": _addr(rng),
                "seen_lag_s": round(rng.uniform(0, 3), 1)}

    # ---------------------------------------------------------------- BOOST
    def triggers(self, a: float, z: float) -> None:
        rng, st = self.rng, self.store
        n = int(RATES["triggers"] * self.scale)
        self.today_bought: list[tuple[str, str, float]] = []
        trades = []
        for i in range(n):
            ts = a + (i + rng.random()) * DAY / n
            t = self._shadow(rng.choice(self.samples), ts)
            trades.append(t)
            mint = t.mint
            st.event("boost_trigger", f"{t.symbol} reached {t.frac:.0%} of the graduation market cap: watching",
                     mint, ts=ts)
            opp = lambda stage, at, **d: st.event("opp", stage, mint, data={"v": 3, "stage": stage, **d},  # noqa: E731
                                                  ts=at)
            opp("watch", ts, symbol=t.symbol, frac=round(t.frac, 4), below_peak_pct=1.2, waits=True, gate=True,
                gate_why="shadow trades averaged +4.1%")
            passes = t.features.get("rule_passes") or []
            end = ts + 900
            if passes:
                look = passes[0]
                opp("look", look, frac=0.86, mcap_sol=73.2, held_s=15.2, watched_s=31.0)
                opp("price", look + 6, look_at=round(look, 1), frac={"0": 0.861, "5": 0.874})
                opp("decide", look + 1.5, bought=t.decision.startswith("bought"), again=False, gate=True,
                    gate_why="", decision=t.decision, rule="pass", scan_at=look - 0.4, validated_at=look,
                    submitted_at=look + 0.3, outcome_at=look + 1.5, decided_frac=0.86, fill_frac=0.87,
                    price_src="chain")
                end = look + 1.6
            if not t.decision.startswith(("bought", "waiting")):
                st.event("skip", f"BOOST: {t.decision}", mint, ts=end)
            if not t.decision.startswith("waiting"):
                opp("end", end, why="decided" if passes else t.decision)
            if t.done:
                self._candles(t)
            if rng.random() < 0.9:
                st.tape_put(mint, ts, {"complete": True, "trades": self._tape(ts, rng.randint(150, 300))})
            if t.closed and rng.random() < 0.85:
                n_s = int(min(3600.0, (t.exit_ts or ts) - ts) + 300) if (t.exit_ts or ts) - ts < 3600 else 1080
                st.path_put(mint, ts, {"t0": ts, "path": self._path(n_s, 0.7)})
            if passes and t.done:
                self._decision_path(t, passes)
            if t.decision.startswith("bought"):
                st.late_buyers_put(mint, ts + 20, [_addr(rng) for _ in range(rng.randint(20, 60))])
                self.today_bought.append((mint, t.symbol, t.entry_ts or ts))
        st.shadow_upsert([asdict(t) for t in trades])

    def _shadow(self, sample: dict, ts: float) -> ShadowTrade:
        rng, r = self.rng, sample["row"]
        frac = _num(r["frac"]) or 0.62
        mint = _addr(rng, "pump")
        f = dict(sample["features"])
        f["code_version"] = "34d26cd"
        f[LEVELS_KEY] = LEVELS_VERSION
        decision = r["decision"] or "never reached 85%"
        recent = ts > self.end - 3 * 3600
        if recent and rng.random() < 0.5:
            decision = "waiting for 85%"
        elif decision.startswith("waiting") and not recent:   # open at the export; the bot ends it at its wait
            decision = "never reached 85%"
        t = ShadowTrade(mint, r["symbol"] or "COIN", ts, frac * GRAD_PRICE_SOL, frac,
                        ts - (_num(f.get("age_min")) or 5.0) * 60, traded=decision.startswith("bought"))
        t.decision = decision
        t.features = f
        bought_by_rule = r["bought_by_rule"] == "True"
        g_min = _num(r["minutes_to_graduation"])
        buy_min = _num(r["minutes_to_buy"]) or 0.5
        if decision.startswith(("bought", "slots full", "order failed")):
            look = ts + buy_min * 60
            f.update(rule_check="pass", rule_passes=[round(look, 1)], scan_at=round(look - 0.4, 1),
                     validated_at=round(look, 1), decided_at=round(look, 1),
                     decision_clocks={"scan_at": round(look - 0.4, 1), "validated_at": round(look, 1),
                                      "submitted_at": round(look + 0.3, 1), "outcome_at": round(look + 1.5, 1)})
            if decision.startswith("bought"):
                f.update(buy_submitted_at=round(look + 0.3, 1), buy_decided_at=round(look, 1), buy_fill_frac=0.87)
        if recent:
            return t
        t.fill_model, t.checks = FILL_MODEL, rng.randint(2, 9)
        if not bought_by_rule or _num(r["ret_pct"]) is None:
            t.no_entry, t.reason = True, "never reached the entry level on the curve"
        else:
            t.entry_ts = ts + buy_min * 60
            t.entry_price = 0.86 * GRAD_PRICE_SOL
            t.graduated_at = ts + g_min * 60 if g_min is not None else None
            t.exit_ts = (t.graduated_at + 300) if t.graduated_at else t.entry_ts + 7200
            t.ret_pct = _num(r["ret_pct"])
            t.reason = r["reason"] or "sold 300 s after graduation"
            t.tick_ret_pct = _num(r["tick_ret_pct"])
            t.tick_reason = r["tick_reason"] or None
            t.path_tries = 1
            t.touch = {"ret": round(t.ret_pct + rng.gauss(0, 2), 3), "entry_ts": round(t.entry_ts - 20, 1),
                       "entry_px": t.entry_price, "exit_ts": t.exit_ts}
            pol = _num(r["policy_ret_pct"])
            t.policy_ret_pct = round(pol if pol is not None else t.ret_pct, 3)
            t.policy_reason, t.policy_key = t.reason, self.policy_key
            t.policy_src = "ticks" if t.tick_ret_pct is not None else "candles"
            f.update(pace_features({"g": rng.randint(20, 60), "launches": rng.randint(800, 1300),
                                    "gap_s": rng.uniform(5, 40)}), pace_v=PACE_VERSION)
        for name, v in self.variants.items():
            got = sample["variants"].get(name)
            ret = None if got in (None, "no trade") else _num(got)
            if got is None and t.ret_pct is not None:
                ret = round(t.ret_pct + rng.gauss(0, 8), 3)
            if ret is None:
                t.variants[name] = {"ret": None, "reason": "filtered out"}
            elif v.entry_frac is not None:
                t.variants[name] = {"ret": ret, "reason": t.reason, "grad": t.graduated_at is not None,
                                    "entry_frac": v.entry_frac + 0.004,
                                    "to_grad_s": round(t.graduated_at - t.ts, 1) if t.graduated_at else None}
            else:
                t.variants[name] = {"ret": ret, "reason": t.reason, "grad": t.graduated_at is not None}
        return t

    def _candles(self, t: ShadowTrade) -> None:
        rng, px, out = self.rng, t.price_sol, []
        for k in range(122):
            o = px
            px *= math.exp(rng.gauss(0.001, 0.03))
            out.append([t.ts - 120 + k * 60] + [float(f"{x:.6g}") for x in (o, max(o, px) * 1.01, min(o, px) * 0.99,
                                                                           px)])
        self.store.candles_put(t.mint, t.ts, {"g": t.graduated_at, "candles": out})

    def _tape(self, ts: float, n: int) -> list[list]:
        rng = self.rng
        wallets = [_addr(rng) for _ in range(max(5, n // 3))]
        out, at, px = [], ts - n * 4.0, 2e-8
        for _ in range(n):
            at += rng.expovariate(0.25)
            px *= math.exp(rng.gauss(0.002, 0.01))
            out.append([round(at, 3), rng.choice(wallets), rng.random() < 0.6, round(rng.uniform(0.01, 2), 6),
                        round(rng.uniform(1e5, 5e7), 2), float(f"{px:.8g}")])
        return out

    def _path(self, seconds: int, density: float, frac: bool = False) -> list[list]:
        rng, out, px = self.rng, [], (0.86 if frac else 3.6e-7)
        for s in range(seconds):
            if rng.random() < density:
                px *= math.exp(rng.gauss(0, 0.004))
                out.append([s, float(f"{px:.5g}" if frac else f"{px:.6g}")])
        return out

    def _decision_path(self, t: ShadowTrade, passes: list[float]) -> None:
        rng, d = self.rng, passes[0]
        windows = {"entry": {"from": round(d - 60, 1), "to": round(d + 900, 1), "covered": True, "trades": 640,
                             "open": [-61.2, 0.84], "path": self._path(960, 0.55, frac=True)}}
        g = t.graduated_at
        if g is not None:
            windows["graduation"] = {"from": round(g - 60, 1), "to": round(g + 420, 1), "covered": True, "trades": 310,
                                     "open": [-0.5, 0.99], "path": self._path(480, 0.5, frac=True),
                                     "agent_buys_causal": [round(g + 4 + 12 * k, 1) for k in range(28)],
                                     "agent_buys": [round(g + 4 + 12 * k, 1) for k in range(30)]}
        else:
            windows["stop"] = {"from": round(d + 7080, 1), "to": round(d + 7380, 1), "covered": True, "trades": 40,
                               "open": [7079.0, 0.31], "path": self._path(300, 0.1, frac=True)}
        self.store.decision_path_put(t.mint, d, {"v": DECISION_PATH_VERSION, "anchor": "validated_at", "decided_at": d,
                                                 "passes": passes, "bot_entry_at": t.features.get("buy_submitted_at"),
                                                 "replay_entry_ts": t.entry_ts, "graduated_at": g, "windows": windows,
                                                 "complete": True})
        raw = {}
        for name, n in (("entry", 50), ("hybrid", 25), ("sale", 45)) if g is not None else (("entry", 50),
                                                                                             ("stop", 20)):
            rows = [[312_000_000 + k, k % 7, round(d + k * 1.3, 3), rng.random() < 0.6, round(rng.uniform(0.01, 2), 6),
                     round(rng.uniform(1e5, 5e7), 2), 4.1e-7, 4.12e-7, "pump", _addr(rng), _addr(rng) + _addr(rng)]
                    for k in range(n)]
            raw[name] = {"from": d, "to": d + 60, "covered": True, "skipped": 0, "trades": rows}
        self.store.decision_raw_put(t.mint, d, {"v": DECISION_PATH_VERSION, "decided_at": d, "windows": raw})

    # ---------------------------------------------------------------- paper trading
    def round_trips(self, a: float, z: float) -> None:
        rng, st = self.rng, self.store
        n = int(RATES["round_trips"] * self.scale)
        picks = list(self.today_bought)
        ticks_from = self.end - 8 * DAY
        for i in range(n):
            if i < len(picks):
                mint, symbol, t_open = picks[i]
            else:
                mint, symbol, t_open = _addr(rng, "pump"), "COIN", a + (i + rng.random()) * DAY / n
            # 89% of the rule's buys graduated (the Oct 16 export): sold at g+30 (the hybrid) or g+300; the rest at
            # the 2 h curve time stop, a few earlier
            graduates = rng.random() < 0.89
            hold = (rng.uniform(60, 600) + rng.choice([30.0, 300.0]) if graduates
                    else 7200.0 if rng.random() < 0.9 else rng.uniform(300, 3600))
            entry_px = 0.87 * GRAD_PRICE_SOL * SOL_USD
            pos = Position(mint, symbol, "boost", Stage.CURVE, entry_px, 0.05, 0.05 / entry_px * SOL_USD,
                           t_open, remaining_tokens=0.05 / entry_px * SOL_USD, high_price_usd=entry_px,
                           creator=_addr(rng), migrated_at=t_open + hold - 300 if graduates else None)
            buy = Fill(True, Side.BUY, mint, 0.05, pos.tokens, entry_px, 0.0012, "paper-" + _addr(rng)[:20],
                       ts=t_open, simulated=True)
            self._attempt(pos, buy, t_open, "BOOST: 86% of graduation")
            st.trade(t_open, pos.id, symbol, "boost", buy, "BOOST: 86% of graduation", latency_ms=420.0,
                     sol_usd=SOL_USD, position=pos)
            ret = rng.choice([rng.uniform(-0.5, 0.4), rng.uniform(-0.95, -0.6), rng.uniform(0.5, 3.0)])
            legs = [1.0] if rng.random() < 0.8 else [0.5, 0.5]
            t = t_open
            for k, share in enumerate(legs):
                t = t_open + hold * (k + 1) / len(legs)
                out = 0.05 * share * (1 + ret)
                sell = Fill(True, Side.SELL, mint, out, pos.tokens * share, entry_px * (1 + ret), 0.001,
                            "paper-" + _addr(rng)[:20], ts=t, simulated=True)
                pos.realized_sol += out
                pos.fees_sol += 0.001
                pos.remaining_tokens -= pos.tokens * share
                if k == len(legs) - 1:
                    pos.status, pos.closed_at = PositionStatus.CLOSED, t
                    pos.exit_reason = "sold 300 s after graduation" if graduates else "time stop (120 min)"
                self._attempt(pos, sell, t, pos.exit_reason or "hybrid: under 1.1x at g+30")
                st.trade(t, pos.id, symbol, "boost", sell, pos.exit_reason or "partial", latency_ms=380.0,
                         sol_usd=SOL_USD, position=pos)
            if t_open >= ticks_from:   # a price a second while held (engine._note_tick), kept 7 days
                px = entry_px
                rows = []
                for s in range(int(hold)):
                    px *= math.exp(rng.gauss(0, 0.003))
                    rows.append((mint, t_open + s, px / SOL_USD, px, "pool"))
                st.ticks_put(rows)
            self.cash += pos.realized_sol - pos.entry_sol

    def _attempt(self, pos: Position, fill: Fill, ts: float, reason: str) -> None:
        rng = self.rng
        att = Attempt(side=fill.side.value, mint=pos.mint, clock=SimClock(ts), simulated=True, position_id=pos.id,
                      strategy="boost", order_reason=reason, router="build", size_sol=fill.sol_amount,
                      slippage_bps=800, priority_fee_sol=0.0001, reference_price_usd=fill.price_usd,
                      sol_price_usd=SOL_USD, builds=1, sim_result="ok", sim_units=61234, compute_units=120000,
                      expected_out=10**9, quoted_out=10**9, min_out=9 * 10**8, floor_out=9 * 10**8, paid_out=10**9)
        at = ts - 0.8
        for step in ("decided", "started", "quote_asked", "quoted", "built", "sim", "sent", "confirmed"):
            att.stamps[step] = (round(at, 3), rng.uniform(1e5, 2e5))
            at += 0.1
        att.finish(fill)
        self.store.attempt(att.row(), ts)

    # ---------------------------------------------------------------- the watchlist
    def watchlist(self, a: float, z: float, n: int) -> None:
        rng = self.rng
        for i in range(n):
            ts = a + (i + rng.random()) * DAY / n
            cand, snap, safety, score = self._candidate(ts)
            decision = "reject: " + safety.hard_fails[0] if not safety.passed else rng.choice(
                ["watch", "watch", "signal: migration", "score 41 < 55"])
            self.store.evaluation(ts, cand, safety, score, decision, snap)

    def observations(self, a: float, z: float) -> None:
        rng, n = self.rng, RATES["observations"]
        for i in range(n):
            ts = a + (i + rng.random()) * DAY / n
            cand, snap, safety, score = self._candidate(ts)
            feats = extract_features(cand, snap, ts, safety, score)
            self.outcomes.record("first", cand, snap, ts, feats, "watch")
            o = self.outcomes.open.pop((cand.mint, "first"), None)
            if o is not None and ts + 4 * 3600 < self.end:   # labelled 4 h later (OutcomeTracker._finalize)
                o.price_at.update({0: snap.price_usd, 1: snap.price_usd * 1.1, 2: snap.price_usd * 0.7})
                o.liq_at.update({1: snap.liquidity_usd, 2: snap.liquidity_usd})
                o.next_idx = 3
                self.outcomes._write(o, ts + 4 * 3600, done=True, rug=int(rng.random() < 0.3),
                                     pump=int(rng.random() < 0.2))

    def _candidate(self, ts: float):
        rng = self.rng
        mint = _addr(rng, "pump")
        cand = Candidate(mint, "pumpportal:migration", "SYM", "Some Coin", Stage.MIGRATED, creator=_addr(rng),
                         created_at=ts - 3600, migrated_at=ts - 60, first_seen=ts,
                         socials={"twitter": "https://x.com/somecoin"})
        snap = MarketSnapshot(mint, ts, 4e-5, 2.2e-7, 31000.0, 40000.0, 40000.0, 5200.0, 21000.0, 21000.0, 21000.0, 41,
                              17, 120, 66, 12.5, 40.1, 40.1, 40.1, _addr(rng), "pumpswap", ts - 60, 230, 61.0, 44, 12,
                              90, 90, 1.0, 230.0, SOL_USD, {"twitter": "https://x.com/somecoin"}, ["dexscreener"])
        passed = rng.random() < 0.6
        safety = SafetyReport(mint, passed, [] if passed else [rng.choice(["top holder 31% > 25%",
                                                                          "mint authority set",
                                                                          "liquidity $9,800 < $15,000"])],
                              ["no website"], {"top1": 0.12, "holders": 230}, 4.0, ts)
        score = ScoreCard(rng.uniform(20, 80), {"momentum": 0.4, "liquidity": 0.7, "flow": 0.5, "age": 0.3,
                                                "socials": 0.5, "holders": 0.6},
                          ["fresh migration", "buyers > sellers"])
        return cand, snap, safety, score


def make(path: Path, days: int, seed: int = 7, scale: float = 1.0, end: float | None = None) -> Path:
    """A fresh synthetic journal of `days` days ending at `end` (default: now)."""
    for suffix in ("", "-wal", "-shm"):
        Path(str(path) + suffix).unlink(missing_ok=True)
    store = Store(path)
    store.conn.execute("PRAGMA synchronous=OFF")   # generation only: the bot's own settings come back on reopen
    store.conn = _Batched(store.conn)
    cfg = Config()
    gen = Generator(store, cfg, end or time.time(), days, seed, scale)
    print(f"writing {days} days to {path}")
    gen.run()
    store.conn.real.commit()
    store.conn = store.conn.real
    from memebot.strategy.certify import KV_KEY, LEDGER_KEY, day_name, next_midnight, policy_fingerprint
    # a running certification test (start up to 80 days back) whose ledger is written up to the day before yesterday:
    # the next settling pass has a day to write, as the bot's first pass after midnight does
    start = next_midnight(max(gen.start, gen.end - 80 * DAY))
    test = {"j": 3, "start": start, "policy": policy_fingerprint(cfg, FILL_MODEL)}
    last = gen.end - gen.end % DAY - 2 * DAY
    days_ = [{"day": day_name(s), "n": 30, "s": 0.4, "capped": 0, "unresolved": 0, "violations": 0}
             for s in [start + k * DAY for k in range(int((last - start) // DAY))]]
    store.kv_set(KV_KEY, test)
    store.kv_set(LEDGER_KEY, {"j": 3, "start": start, "policy": test["policy"], "days": days_})
    risk = {"day": day_name(gen.end), "day_start_equity": gen.cash, "peak_equity": gen.cash}
    for k, v in {"cash_sol": gen.cash, "start_equity": 2.0, "last_alive": gen.end, "paused_strategies": {},
                 "risk_state": risk}.items():
        store.kv_set(k, v)
    store.close()
    return path


# ---------------------------------------------------------------------------------------------------------- bench
def _size(path: Path) -> dict:
    files = {s or "db": Path(str(path) + s).stat().st_size for s in ("", "-wal", "-shm")
             if Path(str(path) + s).exists()}
    return {"total_mb": round(sum(files.values()) / 1e6, 1), **{k: round(v / 1e6, 1) for k, v in files.items()}}


def table_sizes(path: Path, top: int = 30) -> list[tuple[str, float, int | None]]:
    """(table or index, MB, rows) from SQLite's dbstat, biggest first."""
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        rows = conn.execute("SELECT name, SUM(pgsize) FROM dbstat GROUP BY name ORDER BY 2 DESC").fetchall()
    except sqlite3.OperationalError:   # built without dbstat
        rows = []
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    out = []
    for name, size in rows[:top]:
        n = conn.execute(f"SELECT COUNT(*) FROM \"{name}\"").fetchone()[0] if name in tables else None
        out.append((name, round(size / 1e6, 1), n))
    conn.close()
    return out


def _timed(fn, repeat: int = 1) -> tuple[float, object]:
    times, out = [], None
    for _ in range(repeat):
        t0 = time.perf_counter()
        out = fn()
        times.append(time.perf_counter() - t0)
    return statistics.median(times), out


def _quiet(fn):
    def run():
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return fn()
    return run


def bench(path: Path, repeat: int = 3, skip: set[str] = frozenset(), scratch: Path | None = None) -> dict:
    """Wall time (s) of each periodic job and owner command on the journal at `path`. Nothing here writes to it except
    certify.settle (its kv rows, restored after) and the simulate profile (on a copy)."""
    from memebot import cli
    from memebot.cli import boost_book
    from memebot.dashboard import data as dash
    from memebot.engine import Engine
    from memebot.review import build_context
    from memebot.strategy import certify
    from memebot.strategy.boost import ShadowBook
    from memebot.strategy.buyback_watch import report_lines as buyback_lines

    scratch = scratch or path.parent
    cfg = Config()
    cfg.storage.db_path = str(path)
    cfg_file = scratch / "soak_config.yaml"
    cfg_file.write_text(f"storage:\n  db_path: {json.dumps(str(path))}\n", encoding="utf-8")
    res: dict = {"size": _size(path)}
    now = time.time()
    store = Store(path)

    def t(name: str, fn, rep: int = repeat):
        if name in skip:
            return None
        sec, out = _timed(fn, rep)
        res[name] = round(sec, 3)
        print(f"  {name:<34} {sec:8.3f} s", flush=True)
        return out

    # the bot's start-up schema, as it runs once on a journal from before a new index (the migration curves' own
    # schema comes with the engine): every later open finds them made
    t("first start: schema (new indexes)", lambda: MigrationCurveRecorder(Store(path)).store.close(), 1)
    t("open (Store())", lambda: Store(path).close())
    t("shadow load (ShadowBook, 30 days)", lambda: ShadowBook(cfg.strategies.boost, store))
    book = boost_book(cfg, store)
    t("boost_book (report's reader)", lambda: boost_book(cfg, store))
    t("all_trades", book.all_trades)
    test = store.kv_get(certify.KV_KEY)
    kv_saved = {k: store.kv_get(k) for k in (certify.KV_KEY, certify.LEDGER_KEY)}

    bot_book = boost_book(cfg, store, api=object())   # the bot's own book: no reader's cache

    def settle_once():
        out = certify.settle(store, bot_book, now, dict(test))
        for k, v in kv_saved.items():
            store.kv_set(k, v)
        return out
    t("certify.settle (a day due)", settle_once)
    led = store.kv_get(certify.LEDGER_KEY)
    nxt = certify.day_start(led["days"][-1]["day"]) + DAY
    store.kv_set(certify.LEDGER_KEY, {**led, "days": led["days"] + [{**led["days"][-1], "day": certify.day_name(
        nxt + k * DAY)} for k in range(2)]})   # through yesterday: nothing due until tomorrow's pass
    t("certify.settle (nothing due)", lambda: certify.settle(store, bot_book, now, dict(test)))
    store.kv_set(certify.LEDGER_KEY, kv_saved[certify.LEDGER_KEY])
    fp = certify.policy_fingerprint(cfg, FILL_MODEL)
    t("certify.lines", lambda: certify.lines(book, store, now, fp))
    t("certify.operator_lines", lambda: certify.operator_lines(book, store, now))
    t("report: scorecard", lambda: book.scorecard(now))
    t("report: jackpot_lines", lambda: book.jackpot_lines(now))
    t("report: capture_line", lambda: book.capture_line(now))
    t("report: buyback_watch lines", lambda: buyback_lines(store, now))
    from memebot.analysis.grad_baseline import baseline_line
    t("baseline_line (report + daily)", lambda: baseline_line(store, now))
    from memebot.execution.attempts import attempt_lines
    t("attempt_lines (7 days)", lambda: attempt_lines(store, now))
    cli_ = lambda *a: _quiet(lambda: cli.main(["--config", str(cfg_file), *a]))  # noqa: E731
    t("memebot report", cli_("report"), 1)
    t("review build_context", lambda: build_context(store, cfg, now), 1)
    dash_store = dash.open_journal(path)
    t("dashboard live", lambda: dash.live(dash_store, cfg, now))
    t("dashboard summary", lambda: dash.summary(dash_store, cfg, now))
    t("dashboard trades", lambda: dash.trades(dash_store))
    t("dashboard insights", lambda: dash.insights(dash_store, cfg, now))
    pid = store.query("SELECT id FROM positions WHERE status='closed' ORDER BY closed_at DESC LIMIT 1")
    if pid:
        t("dashboard trade (one)", lambda: dash.trade(dash_store, cfg, pid[0]["id"], now))
    dash_store.close()
    out = scratch / "soak_export.csv"
    t("export-shadow", cli_("export-shadow", str(out)), 1)
    t("export-graduates", cli_("export-graduates", str(out)), 1)
    t("tax-export (paper, offline)", cli_("tax-export", "--include-paper", "--offline", "--tz", "UTC", "--out",
                                          str(scratch / "soak_tax")), 1)
    out.unlink(missing_ok=True)
    shutil.rmtree(scratch / "soak_tax", ignore_errors=True)
    import memebot.utils.version as version
    behind, version.commits_behind = version.commits_behind, lambda *a, **k: None   # no network here
    try:
        t("memebot doctor (no network)", cli_("doctor"), 1)
    finally:
        version.commits_behind = behind

    # the engine: a restart (its shadow book's load, the state restore, the ledger's reconciliation) and the
    # journal reads it makes periodically on its event loop
    from memebot.risk.costs import CostModel

    def restart():
        e = Engine(cfg, _NoMarket(), _paper(cfg), store)
        e.shadow = boost_book(cfg, store, api=object(), costs=CostModel(cfg.execution))
        e.restore_state()
        return e
    engine = t("restart (Engine, shadow book, restore_state)", restart, 1)
    t("daily_report (event loop, daily)", lambda: engine.daily_report(time.strftime("%Y-%m-%d", time.gmtime(now))), 1)
    t("market_pace (per buy)", lambda: store.market_pace(now))
    t("buyback_due (every 60 s)", lambda: store.buyback_due(now - 6 * 3600, now - 600))
    t("graduates_due (every 30 s)", lambda: store.graduates_due(now - DAY - 600, now, 2))
    t("graduates_count (doctor)", store.graduates_count)
    t("policy_once (every 30 s)", lambda: engine.shadow.policy_once(now, persist=False))
    t("pace_once (every 30 s)", lambda: engine.shadow.pace_once(now))
    t("reconcile_ends (restart)", lambda: engine._reconcile_ends(now), 1)
    t("ledger_end (each watch end)", lambda: engine._ledger_end("x" * 44, now - 3600))
    t("opportunity_line (report)", lambda: engine.shadow.opportunity_line(now))
    t("_certify_once (every 30 s)", lambda: engine._certify_once(now, write=False))

    def retrain():
        engine.shadow.model, engine.shadow._model_retry_at = None, 0.0
        return engine.shadow.retrain(now)
    t("retrain (weekly, event loop)", retrain, 1)
    t("equity watched_hours", lambda: store.watched_hours(now - DAY, now))
    t("last_equity_ts (restart)", store.last_equity_ts)
    t("prune (daily, event loop)", lambda: store.prune(now - cfg.storage.retain_days * DAY), 1)
    t("prune_raw (daily, event loop)", lambda: store.prune_raw(now - cfg.storage.raw_retain_days * DAY), 1)
    t("ticks_prune (daily, event loop)", lambda: store.ticks_prune(now - 7 * DAY), 1)
    t("reputation prune (daily)", lambda: ReputationDB(store).prune(now, cfg.reputation.prune_days), 1)
    store.close()
    if "backup" not in skip:
        with tempfile.TemporaryDirectory(dir=scratch) as tmp:
            s = Store(path)
            sec, _ = _timed(lambda: s.backup_to(Path(tmp) / "copy.db"), 1)
            s.close()
            res["nightly backup (backup_to)"] = round(sec, 3)
            print(f"  {'nightly backup (backup_to)':<34} {sec:8.3f} s", flush=True)
    res["tables"] = table_sizes(path)
    return res


class _NoMarket:
    """The engine's market, never asked anything here."""

    async def snapshots(self, *a, **k):
        return {}

    async def close(self):
        return None


def _paper(cfg: Config):
    from memebot.execution.paper import PaperExecutor
    return PaperExecutor(cfg.paper, cfg.execution, sleep_for_latency=False)


def profile_sim(path: Path, minutes: float, out: Path) -> str:
    """cProfile of `memebot simulate` (its engine loops, synthetic market) for `minutes` of simulated time on a COPY of
    the journal at `path`. Returns the top of the profile by cumulative time."""
    import cProfile
    import pstats

    from memebot.backtest.runner import run_simulation

    copy = out.with_suffix(".simcopy.db")
    s = Store(path)
    s.backup_to(copy)
    s.close()
    pr = cProfile.Profile()
    cfg = Config()
    t0 = time.perf_counter()
    pr.enable()
    asyncio.run(run_simulation(cfg, hours=minutes / 60, seed=7, db_path=str(copy)))
    pr.disable()
    wall = time.perf_counter() - t0
    buf = io.StringIO()
    pstats.Stats(pr, stream=buf).sort_stats("cumulative").print_stats(40)
    for suffix in ("", "-wal", "-shm"):
        Path(str(copy) + suffix).unlink(missing_ok=True)
    return f"wall {wall:.1f} s for {minutes:g} simulated minutes\n" + buf.getvalue()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    mk = sub.add_parser("make", help="write a synthetic journal")
    mk.add_argument("--days", type=int, required=True)
    mk.add_argument("--out", required=True)
    mk.add_argument("--seed", type=int, default=7)
    mk.add_argument("--scale", type=float, default=1.0, help="multiply the BOOST triggers and round trips")
    bn = sub.add_parser("bench", help="time the periodic jobs and owner commands on a journal")
    bn.add_argument("db")
    bn.add_argument("--repeat", type=int, default=3)
    bn.add_argument("--skip", default="", help="comma-separated step names to leave out")
    bn.add_argument("--json", help="also write the numbers here")
    pf = sub.add_parser("profile-sim", help="cProfile `memebot simulate` on a copy of a journal")
    pf.add_argument("db")
    pf.add_argument("--minutes", type=float, default=180.0)
    args = ap.parse_args(argv)
    if args.cmd == "make":
        make(Path(args.out), args.days, args.seed, args.scale)
        print(_size(Path(args.out)))
        return 0
    if args.cmd == "bench":
        res = bench(Path(args.db), args.repeat, {s.strip() for s in args.skip.split(",") if s.strip()})
        for name, mb, n in res["tables"]:
            print(f"  {name:<28} {mb:9.1f} MB  {'' if n is None else f'{n:,} rows'}")
        print(res["size"])
        if args.json:
            Path(args.json).write_text(json.dumps(res, indent=1), encoding="utf-8")
        return 0
    print(profile_sim(Path(args.db), args.minutes, Path(args.db)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
