"""Test W (research/week_pattern_test.py, registered Nov 9): learn on 3 days, use on the next 2, one read at 2,000
closed use-day buys or day 75, a within-block p. Synthetic trades only."""

import importlib.util
import sys
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import numpy as np

RESEARCH = Path(__file__).resolve().parent.parent / "research"
sys.path.insert(0, str(RESEARCH))
spec = importlib.util.spec_from_file_location("week_pattern_test", RESEARCH / "week_pattern_test.py")
wp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wp)
DAY = 86400.0


def trade(buy, x, jack, closed=True, exit_after=600.0):
    return SimpleNamespace(ts=buy - 60, entry_ts=buy, frac=0.9, features={"tape_buyers": x, "hour": 12},
                           closed=closed, ret_pct=(150.0 if jack else -20.0) if closed else None,
                           graduated_at=None, exit_ts=buy + exit_after if closed else None)


def world(days, per_day, flips: bool, seed=1):
    """A coin with tape_buyers > 100 jackpots 20% (else 4%) for two weeks, then the other way round for two (a
    pattern that flips every week is only half caught by learning on 3 days); or, with `flips` False, 8% whatever
    the feature."""
    rng = np.random.default_rng(seed)
    out = []
    for d in range(days):
        odd = (d // 14) % 2 == 1
        for i in range(per_day):
            x = float(rng.uniform(0, 200))
            p = (0.20 if (x > 100) != odd else 0.04) if flips else 0.08
            out.append(trade(wp.START + d * DAY + 3600 + i * 600.0, x, rng.random() < p))
    return {"trades": out, "eligible": list(out), "real": None, "c0": None}


def test_counts_only_before_the_read():
    d = world(20, 60, True)
    verdict, lines = wp.run(d, wp.START + 20 * DAY)
    assert verdict is None and "NOT READ YET" in lines[0] and "%" not in lines[0]


def test_a_pattern_that_holds_for_days_pays_and_a_null_one_does_not():
    verdict, lines = wp.run(world(45, 60, True), wp.START + 50 * DAY)
    assert verdict == "PATTERN PAYS" and "the first 2000 use-day buys" in lines[0]
    assert lines[1].split()[0] == "2000"
    assert "(2) THE OWNER'S, Mon-Wed -> Thu-Fri" in lines[2] and "passed: rolling" in lines[-1]
    verdict, _ = wp.run(world(45, 60, False, seed=3), wp.START + 50 * DAY)
    assert verdict == "NOT SHOWN"


def test_learning_uses_only_buys_closed_before_the_use_days():
    ts = [trade(wp.START + 2 * DAY + 80000, 150.0, True, exit_after=7200.0),   # closes after day 3 begins
          trade(wp.START + DAY, 150.0, True)]
    bl = wp.blocks(wp.rows_of(ts, ts, None, None), wp.START + 4 * DAY)
    assert bl[0]["from"] == wp.day_of(wp.START + 3 * DAY) and bl[0]["learned_on"] == 1


def test_a_buy_missing_the_feature_is_kept_and_no_pattern_keeps_all():
    pat = ("tape_buyers", 100.0, True)
    assert wp.keep({"f": {"tape_buyers": None}}, pat) and wp.keep({"f": {"tape_buyers": 150.0}}, pat)
    assert not wp.keep({"f": {"tape_buyers": 50.0}}, pat) and wp.keep({"f": {}}, None)


def test_day_75_with_too_few_is_insufficient():
    d = world(10, 20, True)
    assert wp.run(d, wp.START + 75 * DAY)[0] is None                     # not settled yet
    verdict, lines = wp.run(d, wp.START + 78 * DAY)
    assert verdict == "INSUFFICIENT" and "75 days" in lines[0]


def test_buys_before_start_are_not_read():
    early = [trade(wp.START - DAY, 150.0, True)]
    assert wp.rows_of(early, early, None, None) == []


def test_a_pattern_that_flips_at_the_week_s_turn_is_the_owner_s_version_s():
    """The owner's version learns each calendar week afresh: it catches a pattern that flips every Monday."""
    rng = np.random.default_rng(2)
    out = []
    for d in range(60):
        when = wp.START + d * DAY + 3600
        odd = datetime.fromtimestamp(when, tz=timezone.utc).isocalendar()[1] % 2 == 1
        for i in range(45):
            x = float(rng.uniform(0, 200))
            out.append(trade(when + i * 600.0, x, rng.random() < (0.25 if (x > 100) != odd else 0.03)))
    verdict, lines = wp.run({"trades": out, "eligible": list(out), "real": None, "c0": None}, wp.START + 70 * DAY)
    assert verdict == "PATTERN PAYS" and "the owner's" in lines[-1]
