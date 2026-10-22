"""The journal's own invariants (memebot/strategy/ledger_check.py), checked on a written ledger."""

from memebot.config import Config
from memebot.portfolio.store import Store
from memebot.strategy.ledger_check import journal_checks

NOW = 1_790_000_000.0


def opp(store, stage, mint, ts, **data):
    store.event("opp", stage, mint, data={"v": 2, "stage": stage, **data}, ts=ts)


def test_a_clean_ledger_passes_and_each_broken_invariant_is_named():
    store, cfg = Store(":memory:"), Config()
    opp(store, "watch", "A", NOW - 9000)
    opp(store, "decide", "A", NOW - 8990, scan_at=NOW - 8990, validated_at=NOW - 8989, outcome_at=NOW - 8988)
    opp(store, "end", "A", NOW - 8990, why="decided")
    opp(store, "watch", "B", NOW - 60)                                   # still inside its wait
    opp(store, "up", None, NOW - 600, **{"from": NOW - 1200, "to": NOW - 600, "ok_s": 600})
    opp(store, "up", None, NOW, **{"from": NOW - 600, "to": NOW, "ok_s": 600})
    checks = journal_checks(store, cfg, NOW)
    assert [ok for ok, _ in checks[:3]] == [True, True, True]
    assert "1 still watched; 0 without an end" in checks[0][1]
    opp(store, "watch", "C", NOW - 20000)                                # never ended
    opp(store, "end", "A", NOW - 8000, why="decided")                    # a second end
    opp(store, "decide", "D", NOW - 50, scan_at=NOW - 40, validated_at=NOW - 50, outcome_at=NOW - 30)
    opp(store, "up", None, NOW + 1, **{"from": NOW - 300, "to": NOW + 1, "ok_s": 300})   # overlaps the one before
    checks = journal_checks(store, cfg, NOW)
    assert [ok for ok, _ in checks[:3]] == [False, False, False]
    assert "1 without an end past their wait; 1 with more than one end" in checks[0][1]
    assert "1 with their clocks out of order" in checks[1][1] and "1 overlapping" in checks[2][1]
