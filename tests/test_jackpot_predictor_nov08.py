"""The jackpot-predictor study's building blocks (Nov 8, research/jackpot_predictor_study.py): the blinding guard,
the derived features, the frozen rules' sides, the sign count, BH and the within-day permutation. No outcome data."""

from __future__ import annotations

import csv
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "research"))

import jackpot_predictor_study as jp  # noqa: E402

COLS = ["mint", "symbol", "time_utc", "bought_by_rule", "closed", "ret_pct", "graduated", "decision",
        "tape_buyers", "tape_n_trades"]


def write_csv(path: Path, rows: list[dict]) -> Path:
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS)
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in COLS})
    return path


def row(t: str, ret: str = "10.0", grad: str = "True", **extra) -> dict:
    return {"mint": "m" + t, "symbol": "SYM", "time_utc": t, "bought_by_rule": "True", "closed": "True",
            "ret_pct": ret, "graduated": grad, "decision": "bought", **extra}


def test_loader_refuses_blinded_rows(tmp_path):
    """A trigger on or after Oct 17 anywhere in the file stops the study before it reads anything."""
    p = write_csv(tmp_path / "x.csv", [row("2026-10-10 10:00:00"), row("2026-10-17 00:00:00")])
    with pytest.raises(SystemExit, match="2026-10-17"):
        jp.load(p)


def test_loader_keeps_rule_buys_at_audited_costs(tmp_path):
    p = write_csv(tmp_path / "x.csv", [
        row("2026-10-10 10:00:00", "100.0", tape_buyers="50", tape_n_trades="100"),
        row("2026-10-10 10:05:00", "-80.0", "False"),
        {**row("2026-10-10 10:06:00"), "bought_by_rule": "False"},
        {**row("2026-10-10 10:07:00"), "closed": "False"},
    ])
    buys = jp.load(p)
    assert [b.grad for b in buys] == [True, False]
    assert buys[0].ret > 100.0 > buys[1].ret          # the audited costs are lower than the book's: re-netted up
    assert buys[0].f["tape_trades_per_buyer"] == 2.0
    assert buys[1].f["tape_trades_per_buyer"] is None
    assert buys[0].day == "2026-10-10"


def test_copycat_flag_uses_the_24h_memory():
    seen: dict[str, str] = {}
    a = jp.features({"symbol": "CAT", "time_utc": "2026-10-10 10:00:00"}, seen)
    b = jp.features({"symbol": "cat", "time_utc": "2026-10-10 20:00:00"}, seen)
    c = jp.features({"symbol": "CAT", "time_utc": "2026-10-12 10:00:00"}, seen)
    assert (a["copycat"], b["copycat"], c["copycat"]) == (0.0, 1.0, 0.0)
    assert jp.features({"symbol": "", "time_utc": "2026-10-12 10:00:00"}, seen)["copycat"] is None


def test_good_side_and_sign_count_follow_the_frozen_rule():
    up = jp.Rule("a", 1.0, True, 50, 0.1, 0.01)
    down = jp.Rule("b", 1.0, False, 50, 0.1, 0.01)
    x = np.array([0.0, 1.0, 2.0])
    assert jp.good_side(x, up).tolist() == [False, False, True]
    assert jp.good_side(x, down).tolist() == [True, True, False]
    buys = [jp.Buy("2026-10-10 10:00:00", 0.0, True, True, {"a": 2.0, "b": None}),
            jp.Buy("2026-10-10 10:01:00", 0.0, True, True, {"a": 0.0, "b": 0.0})]
    assert jp.sign_count([up, down], buys).tolist() == [1.5, 1.0]   # a missing value counts as half


def test_bh_is_monotone_and_bounded():
    q = jp.bh(np.array([0.01, 0.04, 0.03, 0.5]))
    assert np.allclose(q, [0.04, 0.0533333, 0.0533333, 0.5])
    assert (q <= 1).all() and (q >= np.array([0.01, 0.04, 0.03, 0.5])).all()


def test_within_day_permutation_sees_a_day_only_signal():
    """A score that only knows which day was busy is worth nothing within days: p near 1, not near 0."""
    rng = np.random.default_rng(0)
    days = ["d1"] * 100 + ["d2"] * 100
    j = np.r_[rng.random(100) < 0.2, rng.random(100) < 0.02].astype(float)
    day_score = np.r_[np.ones(100), np.zeros(100)] + rng.uniform(0, 1e-3, 200)
    assert jp.auc(day_score, j) > 0.6                       # looks predictive across days
    assert jp.within_day_p(day_score, j, days, rng) > 0.3    # nothing within them
    real = j + rng.normal(0, 0.5, 200)
    assert jp.within_day_p(real, j, days, rng) < 0.05


def test_perm_p_is_small_for_a_real_gap_and_large_for_none():
    rng = np.random.default_rng(1)
    j = np.r_[np.ones(30), np.zeros(70), np.ones(5), np.zeros(95)]
    side = np.r_[np.ones(100, bool), np.zeros(100, bool)]
    assert jp.perm_p(j, side, rng) < 0.01
    assert jp.perm_p(j, ~side, rng) > 0.99
