"""Test C (research/crowd_test.py, registered Nov 7): the frozen score, the start after T and M's read, counts only
before the read, one read at 1,200 closed scored buys or day 60, and the verdict kept. Synthetic trades only."""

import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import numpy as np

RESEARCH = Path(__file__).resolve().parent.parent / "research"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, RESEARCH / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ct = _load("crowd_test")
DAY = 86400.0
T_END = "2026-11-08 17:00:00"
START = datetime(2026, 11, 9, tzinfo=timezone.utc).timestamp()
ENTITIES = {"T": {"calls": {"T1": "no"}, "window": ["2026-10-16 22:18:00", T_END]},
            "M": {"calls": {"M": "no"}, "window": ["2026-10-16 22:18:00", "2026-11-07 09:00:00"]}}


def trade(ts, s, jack, closed=True, obs_late=False):
    """A rule buy at `ts` meeting `s` of the three signs, a jackpot or a -20% loss."""
    f = {"tape_buyers": 200.0 if s >= 1 else 100.0, "crowd_buyers": 60.0 if s >= 2 else 40.0,
         "farm_share": 2.0 if s >= 3 else 9.0, "crowd_obs_at": ts + (60.0 if obs_late else 0.0)}
    return SimpleNamespace(ts=ts, entry_ts=ts, features=f, closed=closed, ret_pct=(150.0 if jack else -20.0)
                           if closed else None, graduated_at=ts + 60 if jack else None)


def book(trades):
    return {"trades": trades, "eligible": list(trades), "real": None, "c0": None}


def synthetic(n, rates, seed=1, start=START):
    rng = np.random.default_rng(seed)
    out = []
    for i in range(n):
        s = int(rng.integers(0, 4))
        out.append(trade(start + i * 600.0, s, rng.random() < rates[s]))
    return out


def test_the_cuts_are_the_screens_and_a_score_needs_all_three():
    screen = _load("retail_crowd_screen")
    assert ct.CUTS == screen.CROWD_CUTS
    assert ct.score({"tape_buyers": 141, "crowd_buyers": 53, "farm_share": 3.67}) == 3
    assert ct.score({"tape_buyers": 140, "crowd_buyers": 52, "farm_share": 3.68}) == 0
    assert ct.score({"tape_buyers": 141, "crowd_buyers": 53}) is None
    assert ct.score({"tape_buyers": 141, "crowd_buyers": 53, "farm_share": float("nan")}) is None


def test_c_starts_only_after_t_and_m_are_read():
    assert ct.start_after({}) is None
    assert ct.start_after({"T": ENTITIES["T"]}) is None
    assert ct.start_after(ENTITIES) == START                       # the midnight after the later window end
    verdict, lines, _ = ct.run(book([]), {"T": ENTITIES["T"]}, None, START)
    assert verdict is None and "HASN'T STARTED" in lines[0]


def test_before_the_read_only_counts_are_shown():
    trades = synthetic(500, [0.02, 0.05, 0.1, 0.3]) + [trade(START - 3600, 3, True)]   # one before the window
    trades.append(trade(START + 10 * DAY, 3, True, obs_late=True))
    verdict, lines, _ = ct.run(book(trades), ENTITIES, None, START + 20 * DAY)
    text = "\n".join(lines)
    assert verdict is None and "NOT READ YET" in text and "500 scored buys" in text
    assert "1 with the crowd read after the buy" in text
    assert "jackpot" not in text.lower() and "%" not in text


def test_the_read_at_1200_closed_finds_a_real_effect_and_not_a_null_one():
    strong = synthetic(1300, [0.02, 0.05, 0.10, 0.16])
    verdict, lines, desc = ct.run(book(strong), ENTITIES, None, START + 30 * DAY)
    assert verdict == "CROWD PREDICTS" and "the first 1200 scored buys" in lines[0] and desc.endswith("2026-11-09")
    assert lines[1].split()[0] == "1200"
    null = synthetic(1300, [0.08, 0.08, 0.08, 0.08], seed=3)
    verdict, _, _ = ct.run(book(null), ENTITIES, None, START + 30 * DAY)
    assert verdict == "NOT SHOWN"


def test_the_first_1200_must_all_be_closed():
    trades = synthetic(1300, [0.02, 0.05, 0.10, 0.16])
    trades[5].closed, trades[5].ret_pct = False, None
    verdict, lines, _ = ct.run(book(trades), ENTITIES, None, START + 30 * DAY)
    assert verdict is None and "NOT READ YET" in lines[0]


def test_day_60_with_too_few_is_insufficient():
    few = synthetic(300, [0.02, 0.05, 0.10, 0.16])
    assert ct.run(book(few), ENTITIES, None, START + 60 * DAY)[0] is None          # not settled yet
    verdict, lines, _ = ct.run(book(few), ENTITIES, None, START + 61 * DAY + 1)
    assert verdict == "INSUFFICIENT" and "60 days" in lines[0]


def test_the_verdict_is_kept_and_repeated(tmp_path, monkeypatch, capsys):
    db = tmp_path / "journal.db"
    db.write_text("")
    for test in ("T", "M"):
        ct.registry.save(tmp_path / ct.ENTITIES_FILE, test, ENTITIES[test])
    monkeypatch.setattr(ct, "load", lambda db, config: book(synthetic(1300, [0.02, 0.05, 0.10, 0.16])))
    monkeypatch.setattr(ct.time, "time", lambda: START + 30 * DAY)
    assert ct.main(["--db", str(db)]) == 0
    out = capsys.readouterr().out
    assert "VERDICT: CROWD PREDICTS" in out and "written to" in out
    saved = json.loads((tmp_path / ct.VERDICT_FILE).read_text())["C"]
    assert saved["buys"] == 1200 and saved["verdict"] == "CROWD PREDICTS"
    monkeypatch.setattr(ct, "load", lambda db, config: book(synthetic(1300, [0.08] * 4, seed=3)))
    assert ct.main(["--db", str(db)]) == 0
    out = capsys.readouterr().out
    assert out.startswith("THE C VERDICT") and "CROWD PREDICTS" in out.splitlines()[0]
    assert "after the verdict: not a decision" in out


def test_c1_a_between_day_link_alone_is_not_shown():
    """REVIEW15 C1 (Nov 9): busy days with big crowds and more jackpots, but no link inside a day. The registered z
    would pass; the within-day permutation p doesn't."""
    rng = np.random.default_rng(5)
    trades = []
    for d in range(60):
        hot = d % 2 == 0
        for i in range(20):
            s = int(rng.integers(2, 4)) if hot else int(rng.integers(0, 2))
            trades.append(trade(START + d * DAY + i * 600.0, s, rng.random() < (0.16 if hot else 0.02)))
    rows = [{"score": score, "jack": t.ret_pct >= 100, "day": ct.day_of(t.ts)}
            for t in trades for score in [ct.score(t.features)]]
    s = np.array([r["score"] for r in rows], dtype=float)
    j = np.array([r["jack"] for r in rows], dtype=float)
    assert ct.trend_z(s, j) > ct.Z_CUT                         # the registered test would have said yes
    assert ct.perm_p(s, j, np.array([r["day"] for r in rows])) > ct.P_CUT
    verdict, lines, _ = ct.run(book(trades), ENTITIES, None, START + 30 * DAY)
    assert verdict == "NOT SHOWN" and "within days" in lines[1]
