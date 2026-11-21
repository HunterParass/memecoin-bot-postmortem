"""Nov 21 (the owner's "1"; research/PAPER_TEST_SD300_NOV21.md): paper test SD300, the free-plan sudden-death filter as
a flag on today's buys.

- the frozen model (its SHA-256, its score against numpy's), the rolling cut (numpy's quantile);
- the record and the features against the research's own lookup (ng_x2.lookup) on synthetic records, always, and on
  the old history when QLAB_DATA is set (research/sd300_parity.py: the audit's x_e_fixed table);
- the record's rules: R from each look's own trigger, the 7-day window, never the coin itself, keyed by the look;
- the live driver on a fake chain: the read at D - 1 s, the RPC budget guard, failed reads, restarts;
- the engine tells it of the looks the rule passed, and the buy never waits on it;
- the read: warm-up, 1,500 or 45 days, INSUFFICIENT, GO, read once; before it, mechanism only.
"""

import json
import math
import os
import random
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from memebot import today
from memebot.config import Config
from memebot.data.chain_tape import ChainTape
from memebot.portfolio.store import Store
from memebot.strategy import sd300 as S
from memebot.strategy.paper_tests import DAY, Book, G

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "research"))
sys.path.insert(0, str(ROOT / "research" / "quant"))
sys.path.insert(0, str(ROOT / "research" / "quant" / "round2"))
sys.path.insert(0, str(ROOT / "research" / "quant" / "round2" / "nevergrad"))
import sd300_read  # noqa: E402

T0 = 1_795_000_000.0          # 2026-11-18 ~03:46 UTC


def wallet(i: int) -> str:
    return f"W{i:05d}"


def tr(ts, w, buy, sol, tok):
    return [float(ts), w, bool(buy), float(sol), float(tok), sol / tok if tok else 0.0]


# ---------------------------------------------------------------------------------------------- the model


def test_the_model_file_is_the_registered_one_and_scores_like_numpy(tmp_path):
    m = S.Model()
    assert m.sha256 == S.MODEL_SHA256 and len(m.names) == 29 and all(n.startswith("x_") for n in m.names)
    assert not any(n.startswith(("x_cr_", "x_serialcr")) for n in m.names)    # no creator in a list of last trades
    raw = json.loads(S.MODEL_FILE.read_text())
    bad = tmp_path / "m.json"
    bad.write_text(json.dumps(dict(raw, intercept=0.0)))
    with pytest.raises(ValueError):
        S.Model(bad)
    med = np.array([f["median"] for f in raw["features"]])
    iqr = np.array([f["iqr"] for f in raw["features"]])
    coef = np.array([f["coef"] for f in raw["features"]])
    rng = np.random.default_rng(3)
    X = med + iqr * rng.normal(0, 3, (2000, len(med)))
    X[rng.random(X.shape) < 0.15] = np.nan
    ref = np.clip((np.where(np.isnan(X), med, X) - med) / iqr, -3, 3) @ coef
    mine = [m.score({n: (None if v != v else v) for n, v in zip(m.names, row)}) for row in X]
    assert np.abs(np.array(mine) - ref).max() < 1e-9
    assert m.score({}) == 0.0                  # every feature missing: every one at its median


def test_the_cut_is_numpys_70th_percentile_of_the_previous_7_days():
    rng = random.Random(1)
    for n in (1, 2, 3, 10, 57, 400):
        xs = [rng.gauss(0, 1) for _ in range(n)]
        for q in (0.0, 0.3, 0.7, 0.95, 1.0):
            assert abs(S.quantile(xs, q) - float(np.quantile(xs, q))) < 1e-12
    assert S.quantile([], 0.7) is None
    recent = [(T0 - 8 * DAY, 100.0), (T0 - 6 * DAY, 1.0), (T0 - DAY, 2.0), (T0 - 1, 3.0), (T0, 50.0), (T0 + 5, 9.0)]
    cut, n = S.cut_of(recent, T0)
    assert n == 3 and cut == pytest.approx(np.quantile([1.0, 2.0, 3.0], 0.7))   # [D - 7 d, D): not D, not later


# ---------------------------------------------------------------------------------------------- the features


def synthetic(seed: int, n_looks: int = 60, n_wallets: int = 400):
    """Looks (key, mint, look_ts, trigger_ts, R, grad, trades) on a pool of wallets, a few mints looked at twice."""
    rng = random.Random(seed)
    looks = []
    for i in range(n_looks):
        mint = f"M{i % (n_looks - 6):03d}"           # 6 mints are looked at twice
        trig = T0 + i * 5400.0
        lt = trig + rng.uniform(60, 3000)
        grad = rng.random() < 0.7
        R = trig + rng.uniform(100, 3 * 3600) if grad else trig + S.NOGRAD_S
        trades = []
        for k in range(rng.randint(5, 300)):
            w = wallet(int(rng.paretovariate(0.6)) % n_wallets)
            buy = rng.random() < 0.65
            trades.append(tr(lt - 2000 + k, w, buy, rng.uniform(0.01, 3.0), rng.uniform(1e4, 5e7)))
        looks.append((f"{mint}@{lt:.1f}", mint, lt, trig, R, grad, trades))
    return looks


def research_lookup():
    """ng_x2.lookup itself, taken from its file without running the module (it sets QLAB_HOLDOUT_FROM and imports
    qlab, which other tests need at its defaults)."""
    import ast

    src = (ROOT / "research/quant/round2/nevergrad/ng_x2.py").read_text()
    fn = next(n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == "lookup")
    ns = {"np": np, "LOOKBACK": 7 * 86400.0}
    assert "LOOKBACK = 7 * 86400.0" in src
    exec(compile(ast.Module([fn], []), "ng_x2.py", "exec"), ns)
    return ns["lookup"]


def numpy_reg(looks):
    """The registry the audit's fix_tape.py way, in numpy (one row a wallet and coin, the first look's), for the
    research's own lookup."""
    rows = []
    for order, (key, mint, lt, trig, R, grad, trades) in enumerate(looks):
        for w, s in S.wallet_sums(trades).items():
            rows.append({"wallet": w, "mint": mint, "order": order, "buy_sol": s[1], "sell_sol": s[2],
                         "buy_tok": s[3], "sell_tok": s[4], "R": R, "grad": grad})
    r = pd.DataFrame(rows).sort_values("order", kind="stable").drop_duplicates(["wallet", "mint"])
    grad = r["grad"].to_numpy(bool)
    left = (r["buy_tok"] - r["sell_tok"]).clip(lower=0)
    val = r["sell_sol"] + np.where(grad, left * G, 0.0)
    df = pd.DataFrame({
        "wh": pd.util.hash_array(r["wallet"].to_numpy(dtype=object)).view(np.int64), "mint": r["mint"].to_numpy(),
        "R": r["R"].to_numpy(float), "grad": grad.astype(np.int8),
        "pnl": np.where(r["buy_sol"] > 0, val / r["buy_sol"].clip(lower=1e-9), np.nan).astype(np.float32),
        "sold": np.where(r["buy_tok"] > 0, (r["sell_tok"] / r["buy_tok"].clip(lower=1e-9)).clip(upper=1),
                         np.nan).astype(np.float32), "is_creator": False}).sort_values("wh", kind="stable")
    mcode = {m: i for i, m in enumerate(pd.unique(df["mint"]))}

    class Reg:
        pass
    reg = Reg()
    reg.wh, reg.mc = df["wh"].to_numpy(np.int64), np.array([mcode[m] for m in df["mint"]], np.int32)
    reg.R, reg.grad = df["R"].to_numpy(float), df["grad"].to_numpy(np.int8)
    pnl = df["pnl"].to_numpy(np.float32)
    reg.lp = np.log(np.clip(np.nan_to_num(pnl, nan=1.0), 0.05, 20.0))
    reg.haspnl = ~np.isnan(pnl)
    reg.sold = np.nan_to_num(df["sold"].to_numpy(np.float32), nan=0.0)
    reg.cr = np.zeros(len(df), bool)
    return reg, mcode


def test_the_features_are_the_research_lookups_on_synthetic_records():
    for seed in (1, 2):
        looks = synthetic(seed)
        rec = S.Record()
        for key, mint, lt, trig, R, grad, trades in looks:
            rec.add(key, mint, lt, trig, S.wallet_sums(trades), R, grad)
        reg, mcode = numpy_reg(looks)
        research = research_lookup()
        rng = random.Random(seed + 10)
        checked = 0
        for key, mint, lt, trig, R, grad, trades in looks[20:]:
            sums = S.wallet_sums(trades)
            ws, net, buyer = S.own_list(sums)
            if sum(net) <= 0:
                continue
            cut = lt + rng.uniform(0, 3 * DAY)          # later decisions see more of the record
            mine = S.lookup(rec, sums, mint, cut)
            whs = pd.util.hash_array(np.asarray(ws, dtype=object)).view(np.int64)
            ref = research(reg, whs, np.array(net), float(sum(net)), np.array(buyer), 0, mcode.get(mint, -1), cut)
            for k in ("x_cr_n", "x_cr_grad", "x_cr_seen", "x_cr_pnl", "x_serialcr_held", "x_serialcr_n"):
                ref.pop(k)
            assert set(mine) == set(ref)
            for k, v in ref.items():
                if k == "x_overlap_top5_dead":
                    continue                            # numpy's tie order (the audit's A16): checked on data
                a = mine[k]
                assert (a != a and v != v) or abs(a - v) <= 1e-6 * max(1.0, abs(v)), (seed, key, k, a, v)
            checked += 1
        assert checked >= 30


def test_a_row_is_marked_at_the_graduation_price_or_at_zero():
    s = [3, 2.0, 0.5, 1e6, 2.5e5]                       # bought 2 SOL, sold 0.5 SOL; 750k tokens left
    lp, has, sold = S.row_values(s, True)
    assert has and lp == pytest.approx(math.log((0.5 + 7.5e5 * G) / 2.0), abs=1e-6)
    assert sold == pytest.approx(0.25, abs=1e-7)
    lp0, _, _ = S.row_values(s, False)
    assert lp0 == pytest.approx(math.log(0.25), abs=1e-6)            # a non-graduate's bag is worth 0
    assert S.row_values([1, 0.0, 1.0, 0.0, 5.0], False) == (0.0, False, 0.0)   # sold only: no pnl, no sold share
    assert S.row_values([1, 1.0, 0.0, 1.0, 0.0], False)[0] == pytest.approx(math.log(0.05), abs=1e-6)   # clipped


# ---------------------------------------------------------------------------------------------- the record's rules


def one_look(rec, mint, lt, trig, wallets, R=None, grad=None):
    trades = [tr(lt - 100 + i, w, True, 1.0, 1e6) for i, w in enumerate(wallets)]
    key = f"{mint}@{lt:.1f}"
    rec.add(key, mint, lt, trig, S.wallet_sums(trades), R, grad)
    return key


def test_the_7_day_window_and_r_before_the_cut():
    rec = S.Record()
    one_look(rec, "A", T0, T0 - 600, ["w1"], R=T0 + 100, grad=True)
    cut = T0 + 100
    assert rec.rows("w1", cut) == []                                   # R < cut, strictly
    assert len(rec.rows("w1", cut + 1e-6)) == 1
    assert len(rec.rows("w1", T0 + 100 + 7 * DAY)) == 1                # R >= cut - 7 d
    assert rec.rows("w1", T0 + 100 + 7 * DAY + 1e-3) == []


def test_never_the_coin_itself_and_keyed_by_the_look_not_the_mint():
    rec = S.Record()
    # coin M looked at on two days; R from each look's own trigger (A15), never the first's
    k1 = one_look(rec, "M", T0, T0 - 600, ["both", "first"], R=T0 - 600 + S.NOGRAD_S, grad=False)
    k2 = one_look(rec, "M", T0 + 3 * DAY, T0 + 3 * DAY - 300, ["both", "second"], R=T0 + 3 * DAY + 50, grad=True)
    assert rec.looks[k1]["R"] != rec.looks[k2]["R"] and rec.looks[k2]["grad"] and not rec.looks[k1]["grad"]
    late = T0 + 3 * DAY + 60
    assert [r[6] for r in rec.rows("second", late)] == [k2]          # only in the second list: the second's row
    assert [r[6] for r in rec.rows("both", late)] == [k1]            # in both: the earliest look's (fix_tape)
    assert rec.rows("second", T0 + 3 * DAY + 49) == []               # not public before its own R
    assert rec.rows("both", late, exclude="M") == []                  # never the coin being judged
    # a second coin's own list doesn't see M's look until its R
    one_look(rec, "N", T0 + 4 * DAY, T0 + 4 * DAY - 100, ["second"])
    x = S.lookup(rec, S.wallet_sums([tr(T0 + 4 * DAY, "second", True, 1.0, 1e6)]), "N", T0 + 4 * DAY - 1)
    assert x["x_known_b"] == 1.0 and x["x_overlap_n"] == 1
    assert S.lookup(rec, S.wallet_sums([tr(T0 + 4 * DAY, "second", True, 1.0, 1e6)]), "M",
                    T0 + 4 * DAY - 1)["x_known_b"] == 0.0               # judging M itself: its looks don't count
    assert rec.prune(T0 + 1) == 1 and k1 not in rec.looks and rec.rows("first", late) == []


async def test_r_is_the_graduation_within_4_h_else_the_trigger_plus_4_h():
    store = Store(":memory:")
    g = {}
    tape = FakeTape({})
    sd = S.SD300(Book(store, "sd300"), tape, clock=lambda: T0, grad_of=g.get, tight=lambda: False)
    sd._restored = True
    for mint, trig in (("G", T0 - 1000), ("LATE", T0 - 1000), ("DEAD", T0 - 1000)):
        one_look(sd.record, mint, T0, trig, [f"w{mint}"])
    g["G"] = T0 - 900                            # graduated 100 s after its trigger
    g["LATE"] = T0 - 1000 + S.NOGRAD_S + 10      # heard of graduating after the 4 h: dead for the record
    end = T0 - 1000 + S.NOGRAD_S
    assert await sd.settle(T0) == 1 and tape.chain == []
    assert sd.record.looks["G@%.1f" % T0]["R"] == T0 - 900 and sd.record.looks["G@%.1f" % T0]["grad"]
    assert await sd.settle(end + 1) == 1 and tape.chain == []         # LATE: its own late time decides, no read
    assert sd.record.pending == {"DEAD@%.1f" % T0}                    # silence isn't death: within the grace
    assert await sd.settle(end + S.RESOLVE_GRACE_S) == 1 and tape.chain == [("complete", "DEAD")]
    for m in ("LATE", "DEAD"):
        look = sd.record.looks["%s@%.1f" % (m, T0)]
        assert look["R"] == end and look["grad"] is False
    saved = {r["look"]: r for r in store.sd300_record_rows()}
    assert saved["G@%.1f" % T0]["R"] == T0 - 900 and saved["DEAD@%.1f" % T0]["grad"] is False


async def test_after_the_bot_was_off_the_chain_says_whether_a_quiet_coin_graduated(tmp_path):
    """B1: a pending look whose coin graduated while the bot was off is a graduate (its time from the chain), one
    that really died is dead, and a failed read or the RPC budget leaves the look pending, never dead."""
    db = tmp_path / "j.db"
    store = Store(db)
    off = Rig(FakeTape({}), store=store)
    off.sd._restored = True
    off.sd.book.start(T0)
    trig = T0 - 600
    g_true = trig + 1800.0                     # graduated half an hour after its trigger, while the bot was off
    for mint in ("GRAD", "DIED", "LATEG", "FAILS", "BUDGET"):
        one_look(off.sd.record, mint, T0, trig, [f"w{mint}"])
        off.sd._save_look(f"{mint}@{T0:.1f}")
    store.conn.close()
    store = Store(db)
    tape = FakeTape({"GRAD": [tr(g_true - 5, "x", True, 1, 1e6), tr(g_true, "y", True, 1, 1e6)],
                     "LATEG": [tr(trig + S.NOGRAD_S + 60, "z", True, 1, 1e6)]},
                    complete={"GRAD", "LATEG"}, broken={"FAILS"})
    tight = {"on": False}
    sd = S.SD300(Book(store, "sd300"), tape, clock=lambda: T0 + DAY, grad_of=lambda m: None,
                 tight=lambda: tight["on"])
    await sd.once()                            # the restart's first pass, at second 0 (engine._loop)
    looks = {k.split("@")[0]: v for k, v in sd.record.looks.items()}
    assert looks["GRAD"]["grad"] is True and looks["GRAD"]["R"] == g_true     # never earlier than the true time
    assert looks["DIED"]["grad"] is False and looks["DIED"]["R"] == trig + S.NOGRAD_S
    assert looks["LATEG"]["grad"] is False and looks["LATEG"]["R"] == trig + S.NOGRAD_S   # after the 4 h: none
    assert looks["FAILS"]["R"] is None and f"FAILS@{T0:.1f}" in sd.record.pending        # asked again next pass
    assert ("time", "GRAD") in tape.chain and ("time", "DIED") not in tape.chain
    assert sd.book.notes()["outcome_reads_failed"] == 1
    tape.broken.clear()
    tight["on"] = True                          # over the RPC budget: no chain read, still pending
    sd.record.add(f"BUDGET2@{T0:.1f}", "BUDGET2", T0, trig, {"wq": [1, 1.0, 0.0, 1e6, 0.0]})
    n_before = len(tape.chain)
    await sd.settle(T0 + DAY)
    assert len(tape.chain) == n_before and f"BUDGET2@{T0:.1f}" in sd.record.pending
    tight["on"] = False
    await sd.settle(T0 + DAY)
    assert not sd.record.pending


def test_the_graduation_comes_from_what_the_bot_already_learns():
    store = Store(":memory:")
    store.graduate_put("STREAM", T0 + 5, {"pool": "p"})

    class St:
        complete, completed_at, updated_at = True, T0 + 2, T0 + 3

    class Feed:
        by_mint = {"FEED": "c1"}
        curves = {"c1": St()}

    class Shadow:
        _grad = {"BOOK": T0 + 7}
    gof = S.grad_source(store, Shadow(), Feed())
    assert (gof("FEED"), gof("STREAM"), gof("BOOK"), gof("NONE")) == (T0 + 2, T0 + 5, T0 + 7, None)


# ---------------------------------------------------------------------------------------------- the live driver


class FakeTape:
    def __init__(self, trades: dict, fail: int = 0, exc: Exception | None = None, complete=(), broken=()):
        self.trades, self.fail, self.exc, self.calls = trades, fail, exc, []
        self.complete, self.broken, self.chain = set(complete), set(broken), []

    async def curve_complete(self, mint):
        self.chain.append(("complete", mint))
        if mint in self.broken:
            raise RuntimeError("rpc down")
        return mint in self.complete

    async def completion_ts(self, mint, now):
        self.chain.append(("time", mint))
        rows = [t for t in self.trades.get(mint, []) if t[0] <= now]
        return rows[-1][0] if rows else None

    async def last_trades(self, mint, until, n, max_pages):
        self.calls.append((mint, until, n, max_pages))
        if self.fail:
            self.fail -= 1
            raise self.exc or RuntimeError("rpc down")
        rows = [t for t in self.trades.get(mint, []) if t[0] <= until][-n:]
        return {"rows": rows, "complete": True, "capped": False, "pages": 3, "txs": 300, "credits": 30}


class Rig:
    def __init__(self, tape=None, tight=False, store=None):
        self.now = T0
        self.store = store or Store(":memory:")
        self.jobs = []
        self.tape = tape or FakeTape({})
        self.grads: dict = {}
        self.sd = S.SD300(Book(self.store, "sd300"), self.tape, clock=lambda: self.now, spawn=self.jobs.append,
                          tight=lambda: tight, grad_of=self.grads.get, sleep=self._sleep)

    async def _sleep(self, s):
        self.now += s

    async def run(self):
        while self.jobs:
            await self.jobs.pop(0)

    def rows(self):
        return {r["mint"]: r for r in self.store.paper_test_rows("sd300")}


def coin_trades(mint, d, n=320, seed=0):
    rng = random.Random(seed)
    return [tr(d - n + i, wallet(rng.randrange(60)), rng.random() < 0.7, rng.uniform(0.1, 2), rng.uniform(1e5, 9e6))
            for i in range(n + 5)]


async def test_a_look_is_read_at_d_minus_1_s_scored_and_recorded():
    d = T0 + 10.4
    tape = FakeTape({"A": coin_trades("A", d)})
    rig = Rig(tape)
    rig.now = d + 0.5
    assert rig.sd.on_look("A", d, T0 - 900, symbol="AAA", look_at=T0 + 10, rule_check="pass", decision="buying")
    assert rig.store.paper_test_rows("sd300") == [] and rig.sd.inflight == 1   # nothing written before the task
    assert not rig.sd.on_look("A", d + 60, T0 - 900)                            # the same coin and trigger: once
    await rig.run()
    assert tape.calls == [("A", d - 1.0, 300, S.MAX_PAGES)]
    r = rig.rows()["A"]
    assert r["status"] == S.SCORED and r["key"] == f"A@{d:.1f}" and r["n_trades"] == 300
    assert max(t[0] for t in tape.trades["A"] if t[0] <= d - 1) <= d - 1
    assert r["cut"] is None and r["flag"] is None and r["cut_n"] == 0          # no earlier score: no cut yet
    assert r["pages"] == 3 and r["credits"] == 30 and r["latency_s"] == pytest.approx(0.5)
    newest = max(t[0] for t in tape.trades["A"] if t[0] <= d - 1)
    assert r["newest_trade_ts"] == newest and r["staleness_s"] == pytest.approx(d - 1 - newest, abs=0.01)
    assert r["score"] == pytest.approx(S.Model().score(r["features"]))
    assert rig.sd.record.pending == {r["key"]} and rig.store.sd300_record_rows()[0]["R"] is None
    # a second buy a day later: its cut is the first one's score; the first look isn't public yet (no R)
    tape.trades["B"] = coin_trades("B", T0 + DAY, seed=1)
    rig.now = T0 + DAY
    rig.sd.on_look("B", T0 + DAY, T0 + DAY - 600)
    await rig.run()
    b = rig.rows()["B"]
    assert b["cut"] == pytest.approx(r["score"]) and b["cut_n"] == 1 and b["flag"] == (b["score"] > r["score"])
    assert rig.sd.record.looks[r["key"]]["R"] == T0 - 900 + S.NOGRAD_S   # resolved before B's lookup
    assert b["features"]["x_known_b"] > 0                                 # A's wallets are on record by then


async def test_no_read_while_the_rpc_budget_is_over_and_a_failed_read_is_a_gap():
    rig = Rig(FakeTape({"A": coin_trades("A", T0)}), tight=True)
    rig.sd.on_look("A", T0, T0 - 600)
    await rig.run()
    assert rig.tape.calls == [] and rig.rows()["A"]["status"] == S.SKIP_BUDGET
    err = RuntimeError("HTTP 429")
    err.status = 429
    rig = Rig(FakeTape({"A": coin_trades("A", T0)}, fail=5, exc=err))
    rig.sd.on_look("A", T0, T0 - 600)
    await rig.run()
    r = rig.rows()["A"]
    assert r["status"] == "failed: RuntimeError 429" and r["tries"] == S.FETCH_TRIES and len(rig.tape.calls) == 2
    assert len(rig.sd.record) == 0 and rig.store.sd300_record_rows() == []
    rig = Rig(FakeTape({"A": coin_trades("A", T0)}, fail=1))                   # one failure: the retry reads it
    rig.sd.on_look("A", T0, T0 - 600)
    await rig.run()
    assert rig.rows()["A"]["status"] == S.SCORED and rig.rows()["A"]["tries"] == 2
    rig = Rig(FakeTape({}))
    rig.sd.on_look("E", T0, T0 - 600)
    await rig.run()
    assert rig.rows()["E"]["status"] == "failed: empty answer"


async def test_a_restart_keeps_the_record_and_the_scores_and_judges_nothing_twice(tmp_path):
    db = tmp_path / "j.db"
    store = Store(db)
    rig = Rig(FakeTape({"A": coin_trades("A", T0)}), store=store)
    rig.sd.on_look("A", T0, T0 - 600)
    await rig.run()
    rig.sd._put({"key": "X@1", "mint": "X", "ts": T0 + 5, "trigger_ts": T0 - 100, "status": S.FETCHING})
    store.conn.close()
    store = Store(db)
    rig2 = Rig(FakeTape({"A": coin_trades("A", T0)}), store=store)
    rig2.sd.restore(T0 + 60)
    assert len(rig2.sd.record) == 1 and rig2.sd.recent and rig2.sd.recent[0][0] == T0
    assert rig2.rows()["X"]["status"] == "failed: the bot stopped during the read"
    rig2.sd.on_look("A", T0 + 30, T0 - 600)                                    # the same look again: never twice
    await rig2.run()
    assert len(rig2.tape.calls) == 0 and len(store.paper_test_rows("sd300")) == 2


async def test_the_chain_read_is_confirmed_cut_by_block_time_and_paged():
    from solders.pubkey import Pubkey

    mint = str(Pubkey.from_bytes(bytes(range(32))))

    class Rpc:
        def __init__(self, pages):
            self.pages, self.calls = pages, []

        async def call(self, method, params):
            self.calls.append(json.loads(json.dumps(params[1])))
            i = len(self.calls) - 1
            return {"data": self.pages[i], "paginationToken": f"t{i}" if i + 1 < len(self.pages) else None}

    def tx(bt, k):
        return {"blockTime": bt, "slot": bt, "transactionIndex": k, "meta": {}}

    import memebot.data.chain_tape as ct

    def fake_trades(t, m):
        return [[float(t["blockTime"]), f"w{t['transactionIndex']}", True, 1.0, 10.0, 0.1]]
    real = ct.trades_of
    ct.trades_of = fake_trades
    try:
        pages = [[tx(1000 - i // 100, i) for i in range(p * 100, p * 100 + 100)] for p in range(8)]
        tape = ChainTape(Rpc(pages))
        got = await tape.last_trades(mint, 1000.7, 300, 6)
        cfg = tape.rpc.calls[0]
        assert cfg["commitment"] == "confirmed" and cfg["filters"]["blockTime"] == {"lt": 1001}
        assert cfg["filters"]["status"] == "succeeded" and cfg["limit"] == 100
        assert got["pages"] == 3 and len(got["rows"]) == 300 and got["credits"] == 30 and not got["capped"]
        assert [r[0] for r in got["rows"]] == sorted(r[0] for r in got["rows"])          # oldest first
        tape = ChainTape(Rpc(pages))
        got = await tape.last_trades(mint, 1000.7, 1000, 2)                              # the page cap
        assert got["pages"] == 2 and got["capped"] and len(got["rows"]) == 200 and not got["complete"]
        tape = ChainTape(Rpc(pages[:1]))
        got = await tape.last_trades(mint, 1000.7, 300, 6)                               # the history ends
        assert got["pages"] == 1 and got["complete"] and not got["capped"] and len(got["rows"]) == 100
    finally:
        ct.trades_of = real


# ---------------------------------------------------------------------------------------------- the engine


async def test_the_engine_tells_sd300_of_the_looks_the_rule_passed_and_the_buy_never_waits():
    from .test_opportunity_ledger_oct20 import engine
    from .test_review_oct21b import chain, trigger

    eng, _ = engine()
    eng.sol_price = 150.0
    eng.pool_prices = chain({"UNDER": 0.80, "OK": 0.90, "BUY": 0.90})
    calls = []

    class Fake:
        def on_look(self, mint, decided_at, trigger_ts, **kw):
            calls.append((mint, decided_at, trigger_ts, kw["decision"], kw["rule_check"]))
            raise RuntimeError("a broken recorder never stops a buy")
    eng.sd300 = Fake()
    sts = {}
    for mint, ok, why in (("UNDER", False, "entries paused"), ("OK", False, "entries paused"), ("BUY", True, "")):
        t, st = trigger(eng, mint)
        sts[mint] = st
        await eng._boost_buy(t, st, ok, why, t.ts)
    assert [c[0] for c in calls] == ["OK", "BUY"]                  # the rule refused UNDER (back under 85%)
    assert calls[0][3] == "paused" and calls[1][3] == "buying" and calls[1][4] == "pass"
    assert calls[1][2] == sts["BUY"].ts
    assert calls[1][1] == pytest.approx(sts["BUY"].features["decided_at"], abs=0.1)
    assert sts["BUY"].decision == "bought"                         # bought, whatever the recorder did
    t, st = trigger(eng, "AGAIN")
    eng.pool_prices = chain({"AGAIN": 0.9})
    await eng._boost_buy(t, st, True, "", t.ts, again=True)        # back after a slot wait: judged the first time
    assert [c[0] for c in calls] == ["OK", "BUY"]


def test_boosts_fingerprint_and_the_flag():
    from memebot.strategy import boost
    from memebot.strategy.certify import policy_fingerprint

    cfg = Config()
    assert cfg.paper_tests.sd300 is True and policy_fingerprint(cfg, boost.FILL_MODEL) == "1eef0f8e"
    cfg.paper_tests.sd300 = False
    assert policy_fingerprint(cfg, boost.FILL_MODEL) == "1eef0f8e"


# ---------------------------------------------------------------------------------------------- the read


def journal(tmp_path, n, start, ret_of, flag_of=None, status_of=None, open_after=None, rule_buy=True):
    """A journal with SD300 started at `start`, `n` scored decisions from `start` on (every 20 min) and their shadow
    trades."""
    db = tmp_path / "j.db"
    store = Store(db)
    store.kv_set("paper_test_sd300", {"start": start})
    shadow = []
    for i in range(n):
        d = start + i * 1200.0
        mint = f"C{i:05d}"
        flag = (flag_of or (lambda i: i % 10 < 3))(i)
        rec = {"key": f"{mint}@{d:.1f}", "mint": mint, "ts": d, "trigger_ts": d - 300,
               "status": (status_of or (lambda i: S.SCORED))(i), "score": 1.0 if flag else 0.0, "cut": 0.5,
               "flag": flag, "latency_s": 2.0, "pages": 3, "credits": 30, "n_trades": 300}
        store.paper_test_put("sd300", rec["key"], d, rec)
        done = open_after is None or i < open_after
        shadow.append({"mint": mint, "ts": d - 300, "ret_pct": ret_of(i) if done and rule_buy else None,
                       "no_entry": not rule_buy, "graduated_at": d + 60 if ret_of(i) > -50 else None})
    store.shadow_upsert(shadow)
    store.conn.close()
    cfgp = tmp_path / "config.yaml"
    cfgp.write_text(f"storage:\n  db_path: {db.as_posix()}\n")
    return db, cfgp


def decision(mint, d, flag=False):
    return {"mint": mint, "ts": d, "trigger_ts": d - 300, "status": S.SCORED, "flag": flag}


def test_the_window_counts_after_the_warm_up_and_reads_at_1500_or_45_days():
    start = T0
    rows = [decision(f"A{i}", start + i * 1200.0) for i in range(1500)]          # 72 a day: 504 in the warm-up
    trades = {r["mint"]: {"mint": r["mint"], "ts": r["trigger_ts"], "ret_pct": 1.0} for r in rows}
    w = S.window(rows, trades, start, start + 30 * DAY)
    assert w["counting_from"] == start + 7 * DAY and w["counted"] == 996 and w["closed"] == 996 and not w["due"]
    more = [decision(f"B{i}", start + 21 * DAY + i * 60.0) for i in range(600)]
    trades.update({r["mint"]: {"mint": r["mint"], "ts": r["trigger_ts"], "ret_pct": 2.0} for r in more})
    w = S.window(rows + more, trades, start, start + 22 * DAY)
    assert w["due"] and len(w["read"]) == S.READ_N and w["how"].startswith("its first 1500")
    assert all(float(r["ts"]) >= start + 7 * DAY for r, _, _ in w["read"])     # warm-up buys never counted
    assert w["read"][-1][0]["mint"] == "B503"
    trades["A600"]["ret_pct"] = None                                               # an earlier buy still open: waits
    assert not S.window(rows + more, trades, start, start + 22 * DAY)["due"]
    trades["A601"] = dict(trades["A601"], ret_pct=None, no_entry=True)             # the book's replay never bought it
    assert not S.window(rows + more, trades, start, start + 52 * DAY)["due"]       # 7 + 45 days, one still open
    w = S.window(rows + more, trades, start, start + 53 * DAY)                     # ...waits a day at most
    assert w["due"] and w["how"].startswith("the counted rule buys closed") and len(w["read"]) == 996 + 600 - 2
    assert w["kinds"] == {"closed": 1594, "open": 1, "not a rule buy": 1} == w["kinds_read"]
    trades["A600"]["ret_pct"] = 1.0                                                # nothing open: due at day 52
    assert S.window(rows + more, trades, start, start + 52 * DAY)["due"]


def test_a_re_triggered_coin_is_a_named_gap_and_the_read_prints_every_gap():
    rows = [decision(f"C{i}", T0 + 7 * DAY + i * 600.0) for i in range(400)]
    trades = {r["mint"]: {"mint": r["mint"], "ts": r["trigger_ts"], "ret_pct": 1.0, "graduated_at": 1.0}
              for r in rows}
    trades["C1"] = dict(trades["C1"], ts=trades["C1"]["ts"] + 9 * DAY)    # a later trigger replaced its trade
    del trades["C2"]
    trades["C3"] = dict(trades["C3"], ret_pct=None, no_entry=True)
    assert S.outcome(rows[1], trades)[0] == "re-triggered" and S.outcome(rows[2], trades)[0] == "no shadow trade"
    w = S.window(rows, trades, T0, T0 + 60 * DAY)
    assert w["due"] and w["kinds_read"] == {"closed": 397, "re-triggered": 1, "no shadow trade": 1,
                                            "not a rule buy": 1}
    _, lines = S.verdict(w, shuffles=50)
    assert lines[0].startswith("  counted decisions in the window 400: closed rule buys 397 (397 read), still open 0")
    assert "not a rule buy 1, no shadow trade 1, re-triggered (shadow trade replaced) 1" in lines[0]


def test_insufficient_under_300_at_45_days(tmp_path, capsys):
    db, cfgp = journal(tmp_path, 700, T0 - 60 * DAY, lambda i: 1.0)    # every 20 min: 504 in the warm-up, 196 counted
    rows, st, trades, _ = S.load(str(db))
    w = S.window(rows, S.shadow_index(trades), st, T0)
    assert w["due"] and len(w["read"]) == 196
    assert sd300_read.main(["--config", str(cfgp)]) == 0
    out = capsys.readouterr().out
    assert "INSUFFICIENT" in out and "196 counted closed rule buys" in out


def test_the_verdict_is_the_registered_rule():
    rng = random.Random(4)
    rows = []
    for i in range(1500):
        d = T0 + i * 1500.0
        flag = rng.random() < 0.3
        ret = rng.gauss(-15 if flag else 2, 20)
        rows.append(({"mint": f"C{i}", "ts": d, "status": S.SCORED, "flag": flag}, "closed",
                     {"ret_pct": ret, "graduated_at": None if ret < -40 else d}))
    v, lines = S.verdict({"read": rows}, shuffles=500)
    assert v == "GO" and any("P = 0.0000" in x for x in lines) and any("never graduated" in x for x in lines)
    noise = [({**r, "flag": rng.random() < 0.3}, k, t) for r, k, t in rows]
    v2, _ = S.verdict({"read": noise}, shuffles=500)
    assert v2 == "NO GO"
    # the lift, its interval and the shuffle p, by hand on a small set
    rets, skip, days = [1.0, -9.0, 3.0, 5.0], [False, True, False, True], ["a", "a", "b", "b"]
    assert S.lift(rets, skip) == pytest.approx(2.0 - 0.0)
    # kept {1, 3}, {1, 5}, {-9, 3}, {-9, 5}: lifts 2, 3, -3, -2; two of the four reach the real 2
    assert S.shuffle_p(rets, skip, days, S.lift(rets, skip), n=2000) == pytest.approx(0.5, abs=0.05)


def test_before_the_read_only_mechanism_is_shown(tmp_path, capsys):
    secret = 12.3456789
    db, cfgp = journal(tmp_path, 400, T0 - 9 * DAY, lambda i: secret if i % 2 else -77.7,
                       status_of=lambda i: "failed: RuntimeError 429" if i == 5 else S.SCORED)
    assert sd300_read.main(["--config", str(cfgp)]) == 0
    out = capsys.readouterr().out
    assert "SD300 (paper only" in out and "scored 399" in out and "RuntimeError 429 1" in out and "VERDICT" not in out
    assert "reads at 1500 counted closed rule buys" in out
    for leak in ("12.3", "77.7", "mean", "lift", "never grad", "graduated", "kept", "win", "return", "ret_pct", "P ="):
        assert leak not in out.replace("no price, return or graduation count is shown", ""), leak
    store = Store(db)
    (doctor,) = S.doctor_lines(store, Config(), T0)
    status = today.paper_statuses(store, T0)
    store.conn.close()
    for leak in ("12.3", "77.7", "mean", "lift", "kept"):
        assert leak not in doctor[1], leak
    assert "its RPC credits in the last 24 h" in doctor[1]
    (s,) = [x for x in status if x.name == "sd300"]
    assert s.state == "NOT YET" and "counted closed rule buys" in s.note and "12.3" not in s.note
    assert not (tmp_path / S.VERDICT_FILE).exists()


def test_the_read_is_taken_once(tmp_path, capsys):
    rng = random.Random(9)
    flags = [rng.random() < 0.3 for _ in range(2200)]
    db, cfgp = journal(tmp_path, 2200, T0 - 40 * DAY, lambda i: rng.gauss(-20 if flags[i] else 3, 15),
                       flag_of=lambda i: flags[i])
    assert sd300_read.main(["--config", str(cfgp)]) == 0
    out = capsys.readouterr().out
    assert "VERDICT: GO" in out and "its first 1500 counted closed rule buys" in out and "P = " in out
    import registry
    kept = registry.first(tmp_path / S.VERDICT_FILE, S.NAME)
    assert kept["verdict"] == "GO" and kept["buys"] == 1500
    assert sd300_read.main(["--config", str(cfgp)]) == 0
    out = capsys.readouterr().out
    assert "THE SD300 VERDICT (first read" in out and "It was read once" in out


def test_the_calendar_the_commands_and_the_cli(tmp_path, capsys):
    from memebot.cli import main
    from memebot.notify.telegram_bot import HELP, RESEARCH

    assert today.RECORDS["sd300"] == (S.VERDICT_FILE, S.NAME) and today.COMMANDS["sd300"] == "/research sd300"
    assert RESEARCH["sd300"] == [["research/sd300_read.py", "--config", "{config}"]] and "sd300" in HELP
    assert "sd300" in today.PAPER_TESTS
    db = tmp_path / "j.db"
    Store(db).conn.close()
    cfgp = tmp_path / "config.yaml"
    cfgp.write_text(f"storage:\n  db_path: {db.as_posix()}\n")
    assert main(["--config", str(cfgp), "sd300"]) == 0
    assert "SD300: not started yet" in capsys.readouterr().out


# ---------------------------------------------------------------------------------------------- the old history


INPUTS = ROOT / "research" / "quant" / "round2" / "sd300_inputs"


def _old_history() -> bool:
    return bool(os.environ.get("QLAB_DATA")) and Path(os.environ.get("QLAB_DATA", "")).exists()


def test_the_parity_inputs_are_in_the_repository_and_the_model_files():
    import hashlib

    m = json.loads(S.MODEL_FILE.read_text())
    for name in ("x_e_fixed.parquet", "feats_all.parquet", "labels.parquet"):
        assert hashlib.sha256((INPUTS / name).read_bytes()).hexdigest() == m["data"][name], name


@pytest.mark.skipif(not _old_history(), reason="the old history isn't here (set QLAB_DATA to ClaudeBot-data): ~2 min")
def test_the_bots_code_reproduces_the_research_features_and_scores_on_the_old_history(monkeypatch):
    monkeypatch.setenv("QLAB_HOLDOUT_FROM", "2099-12-31")
    import qlab
    import sd300_parity

    monkeypatch.setattr(qlab, "HOLDOUT_FROM", "2099-12-31")      # every old day is research data here

    class A:
        days, ng_cache, audit_cache = 0, INPUTS, INPUTS
    res = sd300_parity.parity(A())
    assert res["rows"] == 7123
    for col, v in res["columns"].items():
        if col != sd300_parity.TIE_COLUMN:
            assert v["equal"] >= 0.99, (col, v)
    assert res["columns"][sd300_parity.TIE_COLUMN]["equal"] >= 0.75      # the audit's tie-sensitive feature
    assert res["score_gap_scorer"] < 1e-9 and res["fit_check"]


# ---------------------------------------------------------------------------------------------- the review (Nov 21)


def test_the_model_file_with_windows_line_ends_is_the_same_file_and_a_changed_one_says_why(tmp_path, monkeypatch):
    raw = S.MODEL_FILE.read_bytes()
    crlf = tmp_path / "crlf.json"
    crlf.write_bytes(raw.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    assert b"\r\n" in crlf.read_bytes() and S.Model(crlf).sha256 == S.MODEL_SHA256
    assert "research/quant/round2/sd300_model.json -text" in (ROOT / ".gitattributes").read_text()
    bad = tmp_path / "bad.json"
    bad.write_bytes(raw.replace(b'"ridge_C": 0.05', b'"ridge_C": 0.5'))
    with pytest.raises(ValueError):
        S.Model(bad)
    store = Store(":memory:")
    assert S.doctor_lines(store, Config(), T0)[0][1].startswith("paper test SD300: on, not started")
    monkeypatch.setattr(S, "MODEL_FILE", bad)
    ((ok, text),) = S.doctor_lines(store, Config(), T0)
    assert ok is False and "OFF, its model file fails its check" in text and "SHA-256" in text
    cfg = Config()
    cfg.paper_tests.sd300 = False
    assert S.doctor_lines(store, cfg, T0) == []                # off on purpose: nothing to fix


async def test_the_record_and_the_scores_are_pruned_after_8_days():
    rig = Rig(FakeTape({}))
    rig.sd._restored = True
    rig.now = T0 + 9 * DAY
    old = one_look(rig.sd.record, "OLD", T0, T0 - 600, ["w1", "w2"], R=T0 + 100, grad=True)
    new = one_look(rig.sd.record, "NEW", T0 + 8.5 * DAY, T0 + 8.5 * DAY - 600, ["w1"], R=T0 + 8.5 * DAY + 60,
                   grad=False)
    for k in (old, new):
        rig.sd._save_look(k)
    rig.sd.recent = [(T0, 1.0), (T0 + 8.5 * DAY, 2.0)]
    assert len(rig.sd.record.rows("w1", T0 + 7 * DAY)) == 1
    await rig.sd.once()
    assert old not in rig.sd.record.looks and new in rig.sd.record.looks
    assert rig.sd.record.rows("w2", T0 + 7 * DAY) == [] and ("w2", "OLD") not in rig.sd.record.first
    assert [r["look"] for r in rig.store.sd300_record_rows()] == [new]
    assert rig.sd.recent == [(T0 + 8.5 * DAY, 2.0)]


async def test_real_transactions_through_trades_of_a_bundle_a_failed_one_and_no_block_time():
    import base64
    import struct

    from solders.pubkey import Pubkey

    import memebot.data.chain_tape as ct

    mint_b = bytes(range(32))
    mint = str(Pubkey.from_bytes(mint_b))

    def event(user: int, ts: int, buy=True, sol=1.0, tok=1e6):
        raw = (ct.TRADE_EVENT + mint_b + struct.pack("<QQ", int(sol * 1e9), int(tok * 1e6)) + bytes([buy])
               + bytes([user]) * 32 + struct.pack("<q", ts))
        return "Program data: " + base64.b64encode(raw + bytes(120 - len(raw))).decode()

    def tx(bt, idx, events, err=None):
        return {"blockTime": bt, "slot": 10, "transactionIndex": idx,
                "meta": {"err": err, "logMessages": ["Program log: Instruction: Buy"] + events}}
    page = [tx(1001, 9, [event(9, 1001)]),                                      # after the cut
            tx(1000, 2, [event(2, 1000), event(3, 1000), event(4, 1000, buy=False)]),   # a bundle: three trades
            tx(1000, 3, [event(5, 1000)], err={"InstructionError": [0, {"Custom": 6005}]}),   # failed
            tx(None, 7, [event(6, 999), event(7, 1002)]),                       # no block time: each event's own
            tx(1000, 1, [event(1, 1000)])]

    class Rpc:
        async def call(self, method, params):
            return {"data": page, "paginationToken": None}
    got = await ChainTape(Rpc()).last_trades(mint, 1000.5, 300, 6)
    wallets = [str(Pubkey.from_bytes(bytes([k]) * 32)) for k in (6, 1, 2, 3, 4)]
    assert [r[1] for r in got["rows"]] == wallets                    # oldest first; the bundle in its own order
    assert [r[2] for r in got["rows"]] == [True, True, True, True, False] and got["complete"]
    assert got["rows"][0][0] == 999.0 and all(r[3] == pytest.approx(1.0) and r[4] == pytest.approx(1e6)
                                              for r in got["rows"])
    sums = S.wallet_sums(got["rows"])
    assert list(sums) == wallets and sums[wallets[4]][4] == pytest.approx(1e6)   # the sell's tokens


async def test_two_looks_finishing_out_of_order():
    d1, d2 = T0 + 100.0, T0 + 200.0
    tape = FakeTape({"A": coin_trades("A", d1, seed=3), "B": coin_trades("B", d2, seed=4)})
    rig = Rig(tape)
    rig.sd._restored = True
    rig.sd.recent = [(T0 - DAY, 0.25)]
    rig.now = d2 + 1
    rig.sd.on_look("A", d1, T0 - 900)
    rig.sd.on_look("B", d2, T0 - 800)
    job_a, job_b = rig.jobs
    rig.jobs.clear()
    await job_b                                       # B's read lands first
    await job_a
    rows = rig.rows()
    assert rows["A"]["status"] == rows["B"]["status"] == S.SCORED
    assert rows["B"]["cut_n"] == 1                    # A, the earlier look, wasn't scored yet: the cut had one score
    assert rows["A"]["cut_n"] == 1                    # B came after A's D: never in A's cut
    assert [x[0] for x in rig.sd.recent] == [T0 - DAY, d1, d2]
    # the record: an earlier look added after a later one of the same coin still holds the wallets they share
    rec = S.Record()
    k2 = one_look(rec, "M", T0 + DAY, T0 + DAY - 60, ["w1", "w2"], R=T0 + DAY + 30, grad=True)
    k1 = one_look(rec, "M", T0, T0 - 60, ["w1"], R=T0 + 30, grad=False)
    assert [r[6] for r in rec.rows("w1", T0 + 2 * DAY)] == [k1] and [r[6] for r in rec.rows("w2", T0 + 2 * DAY)] == [k2]
