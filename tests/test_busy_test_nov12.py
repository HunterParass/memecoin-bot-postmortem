"""Test V (research/busy_test.py, registered Nov 12): the busy-coin skip, counts only before the read, one read at 800
closed buys or day 60, a within-day p. Synthetic trades only."""

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

RESEARCH = Path(__file__).resolve().parent.parent / "research"
sys.path.insert(0, str(RESEARCH))
spec = importlib.util.spec_from_file_location("busy_test", RESEARCH / "busy_test.py")
bt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bt)
DAY = 86400.0


def trade(ts, vol, ret, closed=True, src="chain"):
    return SimpleNamespace(ts=ts, entry_ts=ts + 30, features={"tape_vol_5m_sol": vol, "tape_src": src}, closed=closed,
                           ret_pct=ret if closed else None, graduated_at=ts + 60 if ret > -50 else None)


def world(n, effect, seed=1, per_day=40):
    rng = np.random.default_rng(seed)
    out = []
    for i in range(n):
        busy = rng.random() < 0.35
        ret = float(rng.normal(5.0 - (effect if busy else 0.0), 40.0))
        out.append(trade(bt.START + (i // per_day) * DAY + 3600 + (i % per_day) * 900, 150.0 if busy else 40.0, ret))
    return {"trades": out, "eligible": list(out), "real": None, "c0": None}


def test_counts_only_before_the_read():
    d = world(500, 15.0)
    verdict, lines = bt.run(d, bt.START + 15 * DAY)
    assert verdict is None and "NOT READ YET" in lines[0] and "%" not in lines[0]


def test_a_real_skip_pays_and_a_null_one_does_not():
    verdict, lines = bt.run(world(900, 15.0), bt.START + 30 * DAY)
    assert verdict == "SKIP BUSY PAYS" and "the first 800 buys" in lines[0] and lines[1].split()[0] == "800"
    assert any("tape from chain" in s for s in lines)
    verdict, _ = bt.run(world(900, 0.0, seed=4), bt.START + 30 * DAY)
    assert verdict == "NOT SHOWN"


def test_the_cut_missing_volumes_and_the_start():
    early = trade(bt.START - DAY, 150.0, 10.0)
    no_vol = trade(bt.START + DAY, None, 10.0)
    at_cut, under = trade(bt.START + DAY, bt.CUT_SOL, 10.0), trade(bt.START + DAY, bt.CUT_SOL - 0.1, 10.0)
    rows = bt.rows_of([early, no_vol, at_cut, under], [early, no_vol, at_cut, under], None, None)
    assert [r["busy"] for r in rows] == [True, False]


def test_the_first_800_must_all_be_closed_and_day_60_with_too_few_is_insufficient():
    d = world(900, 15.0)
    d["trades"][5].closed, d["trades"][5].ret_pct = False, None
    assert bt.run(d, bt.START + 30 * DAY)[0] is None
    few = world(300, 15.0)
    assert bt.run(few, bt.START + 60 * DAY)[0] is None
    verdict, lines = bt.run(few, bt.START + 63 * DAY)
    assert verdict == "INSUFFICIENT" and "60 days" in lines[0]
