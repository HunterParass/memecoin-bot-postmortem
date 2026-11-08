"""The fifteenth review's re-simulation (research/review15_stats_sim.py): the warning's score restarts with each
certification test as deployed, unscored buys push its bet up, and test C's trend p from within-day permutations
holds its level where the registered z does not."""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "research"))

import review15_stats_sim as rs  # noqa: E402

from memebot.strategy import below_plan as bp  # noqa: E402


def test_a_slow_steady_drift_fires_without_restarts_and_never_with_them():
    g = rs.g_arr()
    raw = np.full(270, 44)
    s = np.full(270, g[44] - 0.5)      # every day's bet is +0.5 stakes: the mixture of bets reaches 20 in ~195 days
    assert 150 < rs.fire_days(raw, s, g, None) <= 270
    assert rs.fire_days(raw, s, g, 90) == 271      # each 90-day test starts the score at 1 again


def test_a_loud_drift_fires_inside_one_test_either_way():
    g = rs.g_arr()
    raw = np.full(120, 44)
    s = np.full(120, g[44] - 3.0)
    assert rs.fire_days(raw, s, g, None) == rs.fire_days(raw, s, g, 90) < 60


def test_within_day_permutations_keep_their_level_under_a_day_confound():
    """A day factor moves both the crowd score and the jackpot rate, no effect within any day: the registered trend z
    passes far more than 5% of the time; the within-day permutation p stays near 5%."""
    rng = np.random.default_rng(3)
    null = np.full(4, rs.C_POOLED)
    plain = perm = 0
    for _ in range(80):
        s, j, day = rs.c_draw(rng, 40, 20, null, rho=0.10, c=1.0)
        plain += rs.trend_z(s, j) > rs.Z_CUT
        perm += rs.within_day_p(s, j, day, rng, shuffles=150) < 0.05
    assert plain / 80 > 0.4
    assert perm / 80 <= 0.15


def test_without_a_confound_both_tests_agree_on_a_real_effect():
    rng = np.random.default_rng(4)
    s, j, day = rs.c_draw(rng, 60, 20, rs.C_RATES, rho=0.0, c=0.0)
    assert rs.trend_z(s, j) > rs.Z_CUT
    assert rs.within_day_p(s, j, day, rng, shuffles=200) < 0.05


def test_unscored_buys_lower_the_ledgers_day_under_the_plan():
    import contextlib
    import io

    import below_plan_design as bd
    import edge_vs_luck_sim as ev

    rng = np.random.default_rng(5)
    with contextlib.redirect_stdout(io.StringIO()):
        models, _, _ = ev.build_models(rng)
    m = models["LOOK"]["model"]
    c0, real, res = bd.costs()
    p = m.p_for(bd.PLAN)
    _, clean = rs.day_sim(m, rng, np.full(400, 44), p, 0.0, c0, real, res)
    _, lost = rs.day_sim(m, rng, np.full(400, 44), p, 0.0, c0, real, res, unscored=0.05)
    gap = np.minimum(clean, bp.DAY_CAP).mean() - np.minimum(lost, bp.DAY_CAP).mean()
    assert 1.0 < gap < 3.0       # ~2.2 buys a day at about -1 stake each, less what the loss budget turns away
