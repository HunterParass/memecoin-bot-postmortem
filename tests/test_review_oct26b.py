"""The thirteenth outside review (Oct 26, read-only at 34d26cd; the diff 82f8545..34d26cd): one failing test per
Part A finding a test can reproduce. Both fail at 34d26cd. Synthetic ledgers only: no journal, no coin's result.

1. The certification's new 28-day rule (certify.go_check: the last 28 calendar days' mean a buy at least half the
   test's, replacing "the last 14 days positive") is WEAKER than the rule it replaced for the first two to three
   weeks after an edge vanishes, and adds nothing at all while the test is 28 days old or younger (the window is the
   whole test, so "half the test's mean" is always true). The tail study measured a vanish at day 45 read 15 and 30
   days later; the first GO reads of a test come at days 20-45, where the window is mostly the strong stretch. On the
   tail study's own generator (tests/test_tails_oct26.py: F's jackpot tail, 44 buys a day), F's edge for 28 days
   then no edge, read at day 42: the score alone passes 70% of runs, the new rule 62%, the old 14-day rule 41%
   (300 runs, seed 13); at day 49: 65 / 31 / 41%; from day 56 the new rule catches it (2%). The GO never turns money
   on by itself, but it is the owner's cue to start the first live stage. Fix: GO needs both (the 28-day share rule
   AND the last 14 calendar days' mean a buy above 0), measured on the generator before adopting; the owner's call on
   the power it costs a real thin edge (the study put the old rule's cost at 15-20% of reads at +3-4% a buy).
"""

from __future__ import annotations

import numpy as np

from memebot.strategy.certify import SETTLE_S, Cohort, day_name, day_start, go_check

START = day_start("2026-11-01")
TEST = {"j": 1, "start": START, "policy": "p"}
N_A_DAY = 44


def ledger(results: list[float]) -> list[Cohort]:
    return [Cohort(day_name(START + d * 86400), N_A_DAY, s, 0, 0) for d, s in enumerate(results)]


def read_at(days: list[Cohort]) -> float:
    return day_start(days[-1].day) + 86400 + SETTLE_S


def old_rule(days: list[Cohort], d: dict) -> bool:
    """The rule the Oct 26 change replaced, on go_check's own figures: the last 14 calendar days positive, 10 active."""
    recent = days[-14:]
    return (d["score"] >= d["needed"] and d["active"] >= 14 and d["buys"] >= 1000 and not d["violations"]
            and sum(c.s for c in recent) > 0 and sum(1 for c in recent if c.n) >= 10)


# ------------------------------------------------------------------------------------------------ 1. the GO rule

def test_go_is_not_said_after_a_fortnight_of_losses_that_followed_a_strong_month():
    """28 days at +6 stakes a day (+13.6% a buy: F's jackpot level), then 14 days at -1 stake a day: every one of the
    last 14 settled days lost. The score stays past 40 on the strong month, and the window's mean (+5.7% a buy) is
    over half the test's (+8.3%), so go_check says GO. The 14-day rule said no here (certify.py's docstring: the
    recent-window rule exists because "an edge that came and went can pass" the score)."""
    days = ledger([6.0] * 28 + [-1.0] * 14)
    ok, d = go_check(days, TEST, read_at(days))
    assert d["score"] >= d["needed"] and d["recent_complete"] and d["recent_active"] >= 20   # only the rule can stop it
    assert all(c.s < 0 for c in days[-14:])
    assert not ok, f"GO with every one of the last 14 settled days negative: {d}"


def test_the_28_day_rule_catches_an_edge_gone_two_weeks_ago_at_least_as_often_as_the_old_rule():
    """The tail study's own generator (tests/test_tails_oct26.py): F's edge for 28 days, then none; read 14 days
    later (day 42, where a test's first GO reads fall). The rule chosen to catch a vanished edge "~4x better" must
    not say GO MORE often than the 14-day rule it replaced; at 34d26cd it does (about 62% against 41%; the score alone
    passes about 70%)."""
    from .test_tails_oct26 import P_EDGE, P_ZERO, day_result

    rng = np.random.default_rng(13)
    runs, new, old = 150, 0, 0
    for _ in range(runs):
        days = ledger([day_result(rng, p) for p in [P_EDGE] * 28 + [P_ZERO] * 14])
        ok, d = go_check(days, TEST, read_at(days))
        new += ok
        old += old_rule(days, d)
    assert new <= old + 0.05 * runs, (
        f"F's edge for 28 days then none, read at day 42: GO in {new / runs:.0%} of runs under the 28-day rule, "
        f"{old / runs:.0%} under the 14-day rule it replaced")
