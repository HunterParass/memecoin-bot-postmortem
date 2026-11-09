"""REVIEW15 TM-1 (Nov 9): T's and M's single read also prints each call's buys split by the tape's source and the
trigger's era, reported only. Synthetic rows only."""

import importlib.util
import sys
from pathlib import Path

RESEARCH = Path(__file__).resolve().parent.parent / "research"
sys.path.insert(0, str(RESEARCH))
spec = importlib.util.spec_from_file_location("nevergrad_entry_study", RESEARCH / "nevergrad_entry_study.py")
ng = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ng)


def row(t, src, ret, never):
    return {"t": t, "f": {"tape_src": src}, "ret": ret, "ng": never}


def test_the_split_by_tape_source_and_trigger_era():
    rows = [row("2026-10-20 10:00:00", "pumpfun", -50.0, True), row("2026-10-21 10:00:00", "pumpfun", 30.0, False),
            row("2026-11-02 10:00:00", "chain", -40.0, True), row("2026-11-03 10:00:00", "chain", 20.0, False),
            row("2026-11-04 10:00:00", "", 10.0, False)]
    flags = [True, False, True, False, None]
    out = ng.tm1_split(rows, flags, "T1")
    assert "on all 5 buys" in out[0]
    text = "\n".join(out)
    assert "board-era triggers: 2 buys; flagged 1 never graduated 1/1, kept 0/1" in text
    assert "chain-era triggers: 3 buys; flagged 1 never graduated 1/1, kept 0/1" in text
    assert "tape from chain: 2 buys" in text and "tape from pumpfun: 2 buys" in text
    assert "tape from nowhere: 1 buys; flagged 0 never graduated 0/0, kept 0/0; a buy flagged -, kept -" in text
