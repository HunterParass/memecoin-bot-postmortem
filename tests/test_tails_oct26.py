"""The certification's "last 14 calendar days positive" rule under jackpot-driven results (Oct 26,
research/tail_study.py, research/TAILS_OCT26.md). Both failed on the 14-day rule; the owner adopted the study's
replacement on Oct 26 (certify: the last 28 calendar days, 20 with buys, their mean a buy at least half the test's).
The first now holds; the second checks the trade-off the study measured: a thin real edge keeps its GO about as often
as under the old rule (neither rule keeps it every time: a drought can withdraw it).

The rule's stated purpose (memebot/strategy/certify.py's docstring): the mixture score is a test against "no edge on any
stretch", so "an edge that came and went can pass it, which is why GO also needs the last 14 days positive". With
results like F's (a -3% body, 7.8% jackpots at +100% to +1,300%, ~44 buys a day) a 14-day sum at ZERO edge is positive
about half the time, and at a real +3% a buy it is negative about a quarter of the time. So the rule neither catches an
edge that vanished (test 1) nor keeps a real thin edge's GO standing (test 2). The proposal, measured in
research/tail_study.py (section 3, "alternatives"): "the last 28 days' mean a buy at or above half the test's mean a
buy" passes a real edge at F's level / half / +4% / +3% on 98 / 89 / 82 / 75% of reads (the 14-day rule: 99 / 91 / 84 /
76%) and a vanished one on 22% (15 days after) and 12% (30 days after) against the 14-day rule's 54% / 55%.

The generator is a stripped-down F: a buy is a jackpot with probability p (+100% plus a generalized Pareto with F's
shape 0.5 and scale 40, capped at +5000%), else a body buy (a never-graduate at -83% with probability 0.14, else a
graduate at +10% with sd 30, as F's look-only buys at audited costs). F's edge is p = 7.8% (+11% a buy); zero edge is
p = 1.6%. The day's result in stakes and the certification's own Cohort, score, go_check and first_go_day do the rest
(no loss budget: it only turns buys away on bad days, which makes a zero-edge stretch look better, not worse).
"""

from __future__ import annotations

import numpy as np

from memebot.strategy.certify import SETTLE_S, TEST_DAYS, Cohort, alpha, day_name, day_start, first_go_day, go_check

N_A_DAY, XI, SIGMA, CAP = 44, 0.5, 40.0, 5000.0
P_EDGE, P_ZERO = 0.078, 0.016          # +11% a buy (F's look-only level, audited costs) and 0% a buy
START = day_start("2026-11-01")


def day_result(rng, p: float, n: int = N_A_DAY) -> float:
    """One day's net result in stakes."""
    jack = rng.random(n) < p
    body = np.where(rng.random(n) < 0.14, -83.0, rng.normal(10.0, 30.0, n))
    tail = np.minimum(100.0 + rng.pareto(1 / XI, n) * SIGMA / XI, CAP)   # a GPD(xi, sigma) above 100%
    return float(np.where(jack, tail, body).sum() / 100)


def ledger(rng, p_by_day: list[float]) -> list[Cohort]:
    return [Cohort(day_name(START + d * 86400), N_A_DAY, day_result(rng, p), 0, 0) for d, p in enumerate(p_by_day)]


def at_end_of(days: list[Cohort]) -> float:
    return day_start(days[-1].day) + 86400 + SETTLE_S


def mean_a_buy(days: list[Cohort]) -> float:
    return sum(c.s for c in days) / max(1, sum(c.n for c in days))


def test_a_vanished_edge_is_not_certified_go_weeks_later():
    """F's edge for 45 days, then no edge for 45: read 30 days after it vanished (day 75) and at the test's end, the
    certification says GO in most runs. The score, a test of 'no edge on any stretch', stays past the bar (it decays
    slowly at zero edge), and the last-14-days rule passes a zero-edge fortnight about half the time."""
    rng = np.random.default_rng(26)
    test = {"j": 2, "start": START, "policy": "synthetic"}
    runs, go_75, go_90, recent_pass, went_go, alt_pass = 200, 0, 0, 0, 0, 0
    for _ in range(runs):
        days = ledger(rng, [P_EDGE] * 45 + [P_ZERO] * 45)
        went_go += first_go_day(days[:45], test) is not None          # GO before the edge went (the premise)
        ok75, d75 = go_check(days[:75], test, at_end_of(days[:75]))
        ok90, d90 = go_check(days, test, at_end_of(days))
        go_75 += ok75
        go_90 += ok90
        recent_pass += d90["recent"] > 0
        # the proposed replacement: the last 28 days' mean a buy at or above half the test's mean a buy
        alt_pass += mean_a_buy(days[-28:]) >= 0.5 * mean_a_buy(days)
    assert went_go / runs > 0.6, "the premise: the edge was certified before it vanished"
    # GO still standing 30 days and 45 days after the edge vanished: this should be rare, and it isn't
    assert go_75 / runs <= 0.25 and go_90 / runs <= 0.25, (
        f"an edge that vanished at day 45 is GO on day 75 in {go_75 / runs:.0%} of runs and on day 90 in "
        f"{go_90 / runs:.0%} (the last 14 days read positive in {recent_pass / runs:.0%}; the proposed 28-day rule "
        f"would pass {alt_pass / runs:.0%}); the 14-day rule doesn't do what the docstring says it is for")


def test_a_real_thin_edge_keeps_its_go_about_as_often_as_under_the_old_rule():
    """At a real +3% a buy that reached GO, a day-90 read withdraws it in about a fifth of runs under the old 14-day
    rule (a 14-day sum at that edge is negative about a quarter of the time). The 28-day rule was chosen to keep a
    real edge's GO about as often (research/TAILS_OCT26.md: 78% vs 80% of reads at +3%) while catching a vanished one
    ~4x better; this holds it to that."""
    rng = np.random.default_rng(27)
    test = {"j": 2, "start": START, "policy": "synthetic"}
    # the jackpot rate at +3% a buy: (3 - body) / (tail - body), body -3.0, a jackpot +180 on average
    p3 = (3.0 + 3.0) / (180.0 + 3.0)
    runs, reached, kept, kept_old = 300, 0, 0, 0
    for _ in range(runs):
        days = ledger(rng, [p3] * TEST_DAYS)
        if first_go_day(days, test) is None:
            continue
        reached += 1
        ok, d = go_check(days, test, at_end_of(days))
        kept += ok
        # the old rule on the same ledger: everything else the same, the last 14 days positive with 10 active
        base = d["score"] >= d["needed"] and d["active"] >= 14 and d["buys"] >= 1000 and not d["violations"]
        kept_old += base and sum(c.s for c in days[-14:]) > 0 and sum(1 for c in days[-14:] if c.n) >= 10
    assert reached >= 10, f"only {reached} of {runs} runs reached GO at +3% a buy (test 2 needs {1 / alpha(2):.0f})"
    assert kept / reached >= kept_old / reached - 0.10, (
        f"of {reached} runs at a real +3% a buy that said GO, the GO stands at day 90 in {kept / reached:.0%} under "
        f"the 28-day rule against {kept_old / reached:.0%} under the old 14-day rule")
