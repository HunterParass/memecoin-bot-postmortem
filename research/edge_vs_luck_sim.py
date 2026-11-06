"""Edge or a slower loss? What 10,000 simulated outcomes can and cannot say about BOOST's edge (Nov 6, on F only).

The owner (Nov 6): "I heard Claude can simulate 10,000 outcomes on a trade; do a ton of tests to see if we have an
edge or just a slower loss." A simulation draws outcomes FROM a distribution we chose. It shows how far luck alone
moves the results if that distribution is right, and how long the data needs to tell two edges apart; it cannot
create evidence that the edge is real (only fresh data can). The plain-English answer is
research/EDGE_VS_LUCK_NOV06.md.

DATA (blinding): only research/shadow_oct16.csv (F, triggers Oct 2-16, already read), through research/tail_study.py's
own loader, which refuses any row on or after 2026-10-17 00:00 UTC; this script checks again. Nothing else is read:
no journal, no export, no result of any coin from Oct 17 on, and none of the owner's own loss numbers (a generic
"-10% over 5 days" appears in the tables below only as an illustration, labelled so).

THE MODEL (reused from tail_study.py, not refitted another way): a buy is a jackpot with probability p (+100% plus a
generalized Pareto excess, xi 0.50, sigma 47, capped at a 51x), else a body buy resampled from F's results under
+100%; each day has its own jackpot rate (beta-binomial, rho as fitted on F) and, for the look-only shape, its own
gross multiplier; the true edge is set through p (the jackpot rate). Two shapes:
  ALL   (primary) every closed rule buy of F's replay at the fixed 300 s sale and audited costs: F's +4.6% a buy, a body
        of -11.1%, zero edge = a jackpot rate of 5.4% instead of 7.8%;
  LOOK  (sensitivity) the buys the bot's look could make, its exits: the body is -3.0%, zero edge = 1.6% jackpots.
~30 buys a day (the paper bot's two slots), F's day-to-day spread of the count. Edges: -3%, 0%, +3% (the plan), F's
+4.6% a buy. The -3% LOOK world (no jackpot rate can make it) and the "edge through the body" checks move every
result by the edge instead, at the zero-edge jackpot rate.

WHAT IS SIMULATED (seed 1106, deterministic)
  A. 10,000 paths of N = 50 ... 2,000 buys at each edge: how often a 0% or -3% strategy LOOKS profitable (its mean
     above 0; a naive one-sided t-test "significant"), how often a +3% one LOOKS like a loss.
  B. The same paths as days (540 days each, ~16,000 buys): how many days before "the running mean a buy is above
     the midpoint" calls +3% from 0% correctly 80 / 90 / 95% of the time under both.
  C. Losing stretches of 5, 10, 20 days: their chance at each edge and the likelihood ratio (+3% : 0%) a stretch
     carries; the chance of k losing days in a row and of an X-stake drawdown within 5 / 14 / 30 days.
  D. Sequential tests on the same days: the certification (certify.cohorts on simulated days through
     tail_study.day_library, then today's GO rule, version 8, checked against certify.first_go_day), its score alone,
     a mixture tuned to +3%, Wald's SPRT on the day's jackpot count (model-based) and on the day's result (a
     textbook normal one), and a pair of per-buy e-processes (one against "no edge", one against "+3% or more" on
     results capped at 11x). Their false alarms and the days they need. Plus the same under "the edge through the
     body" and independent buys.
  E. Multiple testing: peeking at a naive test daily; the best of M zero-edge strategies on F-sized samples; the
     deflated Sharpe ratio (Bailey & Lopez de Prado); the probability of backtest overfitting (CSCV) and White's
     reality check / Hansen's SPA on F's eight recorded exits.

  D also has the same two bets on WHOLE days (the certification's way): the per-buy ones turned out invalid when a
  day's buys share a common swing (the LOOK shape's day multiplier), the whole-day ones stay valid.

  python research/edge_vs_luck_sim.py            # ~3-4 minutes on 4 cores
  python research/edge_vs_luck_sim.py --quick    # 1,000 paths, for a smoke run

RESULTS (Nov 6, seed 1106, 193 s; the ALL shape at 30 buys a day unless marked; research/EDGE_VS_LUCK_NOV06.md)
  A. 10,000 paths. A zero-edge strategy looks profitable 45% of the time at 50 buys and 49% at 2,000 (never much
    less than half); a naive t-test calls it an edge 3-4% (per single look) but a LOSS 9-11% (twice its nominal 5%:
    the heavy right tail). A -3% one looks profitable 36% at 50 buys, 20% at 500, 13% at 1,000, 6% at 2,000. A +3%
    one looks like a loss 45% at 50 buys, 35% at 200, 25% at 500, 17% at 1,000, 8% at 2,000; F's +4.6% 41 / 15 /
    7 / 2% at 50 / 500 / 1,000 / 2,000. The mean's 5-95% range at +3%: [-4, +11] at 500 buys, [-0, +7] at 2,000.
  B. The running mean a buy above +1.5% tells +3% from 0% right 80 / 90 / 95% of the time under both from day
    101 / 225 / 368 (3,030 / 6,750 / 11,040 buys); independent buys 92 / 195 / 323; LOOK 101 / 231 / 359. F's +4.6%
    from 0%: day 48 / 107 / 172. +3% from -3%: day 25 / 59 / 94. F's +4.6% from +3%: 80% only from day 386.
  C. A 5-day stretch (~150 buys) loses 10+ stakes 30 / 17 / 9 / 6% of the time at -3 / 0 / +3% / F; likelihood
    ratio (+3% : 0%) 0.53 for "10+ or worse", 0.63 for "about -10": from even odds 35-39% that it is +3%. Every one of
    5 days lost: 10 / 5.0 / 2.4 / 1.6%, LR 0.49. 10 days at about -10: LR 0.59; 20 days at about -20: 0.35, about
    -30: 0.24. The sceptical forecast (discretised: 41% at or below 0) moves to 59% after 5 days at about -10, 86%
    after 20 days at about -30. What is normal at +3%: a day loses 48% (0%: 55%); 5+ losing days in a row within 30 /
    90 days 32 / 70% (0%: 50 / 90%); a drawdown of 10+ stakes within 5 / 14 / 30 days 19 / 57 / 85% (0%: 29 / 75 /
    96%); the worst 5-day stretch of 90 days a median -18 stakes, -10 or worse in 98% of 90-day runs. LOOK alike.
  D. At +3% (0% / -3% for the false alarms). Wald's SPRT on the day's jackpot count (model-based, 5% / 5%): says
    "edge" by day 90 in 72%, median day 57, wrongly "no edge" 4%; at 0% "edge" 4%. At alpha 1/120: 42% by day 90, 82%
    by 180. But when the edge comes through the body (jackpots at the zero-edge rate), it says "no edge" 95% of the
    time at a real +3%: blind. The normal SPRT on the day's result: median day 127, false "edge" 6% (ALL) and 17%
    (LOOK): invalid. Per-buy e-processes: against "no edge" 27 / 56 / 87% by day 90 / 180 / 365 (1/alpha 20), false
    alarm 3.7% (ALL) but 12.6% (LOOK); against "+3% or more" (buys capped at 11x) false alarm 5.1% (ALL) and 14.8%
    (LOOK): the day's shared swing breaks per-buy bets. The WHOLE-DAY bet against "+3% or more" (days capped at +20
    stakes): fires at -3% by day 90 in 76% (median day 67), at 0% 16 / 48 / 82% by day 90 / 180 / 365 (median day
    180), falsely at +3% 2.6% by day 540 (LOOK 1.8%, the edge through the body 2.1%). The whole-day bet against "no
    edge" without the certification's loss budget can bet only 1/46 of its score a stake: median day 260 at +3%.
    Peeking at a naive t-test every day from day 7 to 90: "edge" at 0% 20% (one look at day 90: 4%), "loss" at 0% 37%.
  D2. The certification (today's GO rule, version 8; matched certify.first_go_day on 42 sampled tests). At +3%: test
    2 GO within its 90 days 3.9% (ALL, 30 a day), 4.4% (LOOK, 30), 13.6% (LOOK, 44; the tail study's 15%); a 365-day
    test 2 56 / 62 / 89%; a mixture tuned to +3% 1.8 / 4.7 / 17.6% by day 90, 71 / 77 / 94% by day 365. At F's +4.6%:
    14.6 / 17.2 / 41.5%. False GO at 0%: at most 0.2% in 90 days, 1.1% in 365; at -3%: 0.
  E. The best of M zero-edge strategies on F-sized samples reaches F's +4.6%: M 1 8%, 5 35%, 10 58%, 20 82%, 50 99%.
    The deflated Sharpe ratio of F (0.052 a buy, skew 4.9): PSR 97%; DSR 52% / 23% / 15% / 7% for 10 / 50 / 100 / 355
    trials. F's eight exits: PBO (CSCV) 24%; White's reality check p 0.04, Hansen's SPA p 0.02 for the best (the
    hybrid, +5.5%), p 0.01 if it had been the only exit tried (13 days: an illustration only).
"""

from __future__ import annotations

import contextlib
import io
import math
import sys
import time
from itertools import combinations
from pathlib import Path

import numpy as np
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import tail_study as ts  # noqa: E402

from memebot.strategy.certify import (  # noqa: E402
    BET_KS,
    LATEST_DAYS,
    MIN_DAYS,
    MIN_FILLS,
    RECENT_DAYS,
    RECENT_MIN_ACTIVE,
    RECENT_SHARE,
    STAKE_CAP,
    TEST_DAYS,
    Cohort,
    alpha,
    day_name,
    day_start,
    first_go_day,
)

QUICK = "--quick" in sys.argv
SEED = 1106
PATHS = 1_000 if QUICK else 10_000          # the primary scenarios
PATHS_SENS = 500 if QUICK else 4_000        # the sensitivity scenarios
CHUNK = 500
PER_DAY = 30.0                              # the paper bot's buys a day (2 slots)
DAYS, DAYS_SENS = 540, 365
NS = (50, 100, 200, 300, 500, 750, 1000, 1500, 2000)
KEEP = max(NS)
STRETCHES = (5, 10, 20)
LOSS_X = (5, 10, 15, 20, 30)                # stakes
CAP_STAKES = 10.0                           # the "+3% or more" e-process counts a buy at most +1000% (11x)
DAY_CAP = 20.0                              # ...and its whole-day version a day at most +20 stakes
LAM_DN_DAY = (1 / 24, 1 / 48, 1 / 96)       # its bets: a day capped at +20 can't take it below 0
LAM_UP = (1 / 128, 1 / 64, 1 / 32, 1 / 16)  # per-buy bets on the edge (a buy loses at most ~1.003 stakes)
LAM_DN = (1 / 64, 1 / 32, 1 / 16)           # per-buy bets against "+3% or more" (capped buys: at most 10 stakes)
A5 = 0.05
A2 = alpha(2)                               # the certification's test 2: 1/120
LIB_DAYS = 3_000 if QUICK else 20_000
TESTS = 1_000 if QUICK else 10_000
BINS = np.arange(-150.0, 600.0 + 1e-9, 1.0)
F_ALL_EDGE = None                            # F's ALL/FIXED mean a buy, set from the data (+4.64)


def pct(v: float, digits: int = 0) -> str:
    return f"{100 * v:.{digits}f}%"


# ------------------------------------------------------------------------------------------- the model, from F

def build_models(rng) -> tuple[dict, list, float]:
    """tail_study's model for the ALL and LOOK shapes, fitted and calibrated exactly as tail_study.main does."""
    buys, costs = ts.load()                     # refuses any row on or after Oct 17
    if any(b.day >= ts.F_END for b in buys):
        raise SystemExit("a buy on or after Oct 17: this study reads F only")
    look = [b for b in buys if b.look]
    out = {}
    for name, bb, x in (("ALL", buys, np.array([b.fixed for b in buys])),
                        ("LOOK", look, np.array([b.policy for b in look]))):
        exc = x[x > ts.U] - ts.U
        xi, sig, ks_p, _ = ts.gpd_fit(exc, rng, boots=50)
        m = ts.fit_model(bb, x, {ts.U: (xi, sig, len(exc))})
        with contextlib.redirect_stdout(io.StringIO()):     # its permutation p-values are printed by tail_study
            rho = ts.clustering(bb, x, rng, name)
        sd_f = ts.day_sums(bb, x).std(ddof=1)
        tau, sd_iid, sd = ts.calibrate(m, rho, sd_f, rng)
        out[name] = {"model": m, "x": x, "buys": bb, "sd_f": sd_f, "sd_model": sd, "ks_p": ks_p}
        print(f"  {name}: {len(x)} buys on {len(m.counts)} days, {x.mean():+.2f}% a buy (sd {x.std():.0f}); GPD above "
              f"+100% xi {xi:.2f}, sigma {sig:.0f} (KS p {ks_p:.2f}); jackpot rate {m.p:.1%}, body "
              f"{m.body.mean():+.1f}%, a jackpot {m.tail_mean:+.0f}%; zero edge = {m.p_for(0.0):.1%} jackpots, +3% "
              f"= {m.p_for(3.0):.1%}; "
              f"day clustering rho {m.rho:.4f}, day multiplier sigma {m.tau:.2f}; a day's sd {sd_f:.1f} stakes on F, "
              f"{sd:.1f} in the model at F's {m.counts.mean():.0f} buys a day")
    reserve = 1 + (costs["book"].fixed_pct + costs["book"].extra_sell_pct) / 100
    return out, buys, reserve


def lever(model: ts.TailModel, edge: float, how: str = "rate") -> tuple[float, float]:
    """(jackpot rate, shift in points) for a true edge: through the jackpot rate where it can be, else (or with
    how="body") the zero-edge jackpot rate with every result moved by `edge` points."""
    raw = (edge - model.body.mean()) / (model.tail_mean - model.body.mean())
    if how == "rate" and raw > 0.001:
        return model.p_for(edge), 0.0
    return model.p_for(0.0), edge - model.mean(model.p_for(0.0))


def capped_mean(model: ts.TailModel, p: float, shift: float, rng, cap: float = CAP_STAKES) -> float:
    """E[min(result, cap)] in stakes at this world, by simulation (the day effects included)."""
    res = model.run(rng, 200_000, p, PER_DAY / model.counts.mean(), shift)[0] / 100
    return float(np.minimum(res, cap).mean())


# ------------------------------------------------------------------------------------- the paths (A, B, C, D)

def first_day(hit: np.ndarray) -> np.ndarray:
    """The first day (1-based) a (paths, days) condition holds; days + 1 if never."""
    return np.where(hit.any(1), hit.argmax(1) + 1, hit.shape[1] + 1)


def longest_run(flags: np.ndarray) -> np.ndarray:
    run = best = np.zeros(flags.shape[0], int)
    for d in range(flags.shape[1]):
        run = np.where(flags[:, d], run + 1, 0)
        best = np.maximum(best, run)
    return best


def simulate(model: ts.TailModel, p: float, shift: float, rng, paths: int, days: int, design: dict,
             day_fx: bool = True) -> dict:
    """`paths` runs of `days` days at PER_DAY buys a day. Everything the report needs, per path or as counts.
    `design`: the sequential tests' fixed hypotheses (they don't know the world they run in)."""
    scale = PER_DAY / model.counts.mean()
    keep = {k: [] for k in ("mean_n", "t_n", "run_mean", "streak30", "streak90", "dd5", "dd14", "dd30", "worst5",
                            "peek_up", "peek_dn", "sprt5", "sprt2", "nsprt5", "nsprt2", "eup5", "eup2", "edn5",
                            "edn2", "dup5", "dup2", "ddn5")}
    hist = {k: np.zeros(len(BINS) + 1) for k in STRETCHES}
    all_lost = {k: 0 for k in STRETCHES}
    most_lost = {k: 0 for k in STRETCHES}
    blocks = {k: 0 for k in STRETCHES}
    lost_days = total_days = 0
    day_sum = buy_sum = buy_n = var_acc = 0.0
    bb = design["bb"]
    for c0 in range(0, paths, CHUNK):
        c = min(CHUNK, paths - c0)
        res, _, jack, day_of, counts = model.run(rng, c * days, p, scale, shift, day_fx)
        x = res / 100.0
        nd = c * days
        S = np.bincount(day_of, weights=x, minlength=nd).reshape(c, days)
        Q = np.bincount(day_of, weights=x * x, minlength=nd).reshape(c, days)
        K = np.bincount(day_of, weights=jack, minlength=nd).reshape(c, days)
        N = counts.reshape(c, days).astype(float)
        buy_sum += x.sum()
        buy_n += len(x)
        var_acc += (x * x).sum()
        day_sum += S.sum()
        # A: the first KEEP buys of each path
        cum = np.concatenate([[0], np.cumsum(counts)])
        starts = cum[np.arange(c) * days]
        assert (cum[(np.arange(c) + 1) * days] - starts >= KEEP).all()
        xb = x[starts[:, None] + np.arange(KEEP)]
        cs, cq = np.cumsum(xb, 1), np.cumsum(xb * xb, 1)
        n_ = np.array(NS)
        mn = cs[:, n_ - 1] / n_
        sd = np.sqrt(np.maximum(1e-12, (cq[:, n_ - 1] - n_ * mn * mn) / (n_ - 1)))
        keep["mean_n"].append(mn * 100)
        keep["t_n"].append(mn / (sd / np.sqrt(n_)))
        # B: the running mean a buy by day
        cS, cN, cQ = np.cumsum(S, 1), np.cumsum(N, 1), np.cumsum(Q, 1)
        keep["run_mean"].append((cS / cN * 100).astype(np.float32))
        # C: stretches, streaks, drawdowns
        lost = S < 0
        lost_days += lost.sum()
        total_days += lost.size
        for k in STRETCHES:
            w = days // k * k
            sums = S[:, :w].reshape(c, -1, k).sum(2).ravel()
            nl = lost[:, :w].reshape(c, -1, k).sum(2).ravel()
            idx = np.searchsorted(BINS, sums, side="right")
            hist[k] += np.bincount(idx, minlength=len(BINS) + 1)
            all_lost[k] += int((nl == k).sum())
            most_lost[k] += int((nl >= math.ceil(0.8 * k)).sum())
            blocks[k] += len(sums)
        keep["streak30"].append(longest_run(lost[:, :30]))
        keep["streak90"].append(longest_run(lost[:, :90]))
        eq = np.concatenate([np.zeros((c, 1)), cS], 1)
        dd = np.maximum.accumulate(eq, 1) - eq
        for w in (5, 14, 30):
            keep[f"dd{w}"].append(dd[:, :w + 1].max(1))
        keep["worst5"].append((eq[:, 5:91] - eq[:, :86]).min(1))
        # E: a naive one-sided t-test on the buys so far, looked at every day from day 7 to day 90
        mean_d = cS / cN
        sd_d = np.sqrt(np.maximum(1e-12, (cQ - cN * mean_d ** 2) / np.maximum(1, cN - 1)))
        t_d = mean_d / (sd_d / np.sqrt(cN))
        look = np.zeros(days, bool)
        look[6:90] = True
        keep["peek_up"].append(first_day((t_d > 1.645) & look))
        keep["peek_dn"].append(first_day((t_d < -1.645) & look))
        # D: Wald's SPRT on the day's jackpot count, beta-binomial days (the model's own likelihood)
        llr = (stats.betabinom.logpmf(K, N, bb[1][0], bb[1][1]) - stats.betabinom.logpmf(K, N, bb[0][0], bb[0][1]))
        cl = np.cumsum(llr, 1)
        nl = design["delta"] / design["var"] * (S - N * design["mid"])     # the textbook normal SPRT, a day
        cn = np.cumsum(nl, 1)
        for key, cum_, a, b in (("sprt5", cl, A5, 0.05), ("sprt2", cl, A2, 0.05), ("nsprt5", cn, A5, 0.05),
                                ("nsprt2", cn, A2, 0.05)):
            up, dn = first_day(cum_ >= math.log((1 - b) / a)), first_day(cum_ <= math.log(b / (1 - a)))
            keep[key].append(np.where(up < dn, up, -dn))     # + the day it said "edge", - the day it said "no edge"
        # D: per-buy e-processes, read at each day's end: against "no edge" (bets on x) and against "+3% or more"
        # (bets on m_c - min(x, cap), valid if the tail above 11x is no heavier than the fitted GPD)
        xc = np.minimum(x, CAP_STAKES)
        logs_up = [np.cumsum(np.bincount(day_of, weights=np.log1p(lam * x), minlength=nd).reshape(c, days), 1)
                   for lam in LAM_UP]
        logs_dn = [np.cumsum(np.bincount(day_of, weights=np.log1p(lam * (design["m_c3"] - xc)),
                                         minlength=nd).reshape(c, days), 1) for lam in LAM_DN]
        w_up = np.logaddexp.reduce(np.array(logs_up), 0) - math.log(len(LAM_UP))
        w_dn = np.logaddexp.reduce(np.array(logs_dn), 0) - math.log(len(LAM_DN))
        for a, tag in ((A5, "5"), (A2, "2")):
            keep["eup" + tag].append(first_day(w_up >= math.log(1 / a)))
            keep["edn" + tag].append(first_day(w_dn >= math.log(1 / a)))
        # D: the same two bets on WHOLE days (valid whatever the buys of one day share, as the certification's):
        # against "no edge" 1 + lam S_d (lam small enough that the worst day keeps it above 0), and against "+3% or
        # more" 1 + lam (g(N_d) - min(S_d, DAY_CAP)), g the +3% world's mean capped day at that many buys (valid if
        # the days above +DAY_CAP stakes are no richer than the fitted model says)
        gN = design["g_day"][counts.reshape(c, days)]
        assert not np.isnan(gN).any(), "a day's buy count the design has no capped mean for"
        d_up = [np.cumsum(np.log1p(lam * S), 1) for lam in design["lam_up_day"]]
        d_dn = [np.cumsum(np.log1p(lam * (gN - np.minimum(S, DAY_CAP))), 1) for lam in LAM_DN_DAY]
        w_up = np.logaddexp.reduce(np.array(d_up), 0) - math.log(len(d_up))
        w_dn = np.logaddexp.reduce(np.array(d_dn), 0) - math.log(len(d_dn))
        keep["dup5"].append(first_day(w_up >= math.log(1 / A5)))
        keep["dup2"].append(first_day(w_up >= math.log(1 / A2)))
        keep["ddn5"].append(first_day(w_dn >= math.log(1 / A5)))
    out = {k: np.concatenate(v) for k, v in keep.items()}
    out.update(hist=hist, all_lost=all_lost, most_lost=most_lost, blocks=blocks, days=days, paths=paths,
               p_lose_day=lost_days / total_days, mean_buy=100 * buy_sum / buy_n, a_day=day_sum / (paths * days),
               sd_buy=100 * math.sqrt(var_acc / buy_n - (buy_sum / buy_n) ** 2))
    return out


def design_for(model: ts.TailModel, rng) -> dict:
    """The sequential tests' fixed hypotheses: 0% against +3% through the jackpot rate, the model's rho."""
    p0, p1 = model.p_for(0.0), model.p_for(3.0)
    rho = max(model.rho, 1e-6)

    def ab(p):
        a = p * (1 - rho) / rho
        return a, a * (1 - p) / p

    mid = model.draw(2_000_000, rng, model.p_for(1.5))[0] / 100
    # the whole-day bets: the +3% world's mean day capped at DAY_CAP stakes, by the day's buy count
    scale = PER_DAY / model.counts.mean()
    res, _, _, day_of, counts = model.run(rng, 600_000, p1, scale)
    capped = np.minimum(np.bincount(day_of, weights=res / 100, minlength=len(counts)), DAY_CAP)
    g = np.full(int(counts.max()) + 1, np.nan)
    for n in np.unique(counts):
        g[n] = capped[counts == n].mean()
    n_max = int(np.max(np.maximum(1, np.round(model.counts * scale))))
    lam_max = 1 / (1.01 * n_max * -ts.FLOOR_PCT / 100)        # the worst day: every buy at its floor
    assert np.nanmin(g) > DAY_CAP - 1 / max(LAM_DN_DAY)
    return {"bb": (ab(p0), ab(p1)), "delta": 0.03, "mid": 0.015, "var": float(mid.var()),
            "m_c3": capped_mean(model, p1, 0.0, rng), "p0": p0, "p1": p1, "g_day": g,
            "lam_up_day": (lam_max, lam_max / 2, lam_max / 4), "n_max": n_max}


# ------------------------------------------------------------------------------------------------- reports

def report_a(res: dict[str, dict]) -> None:
    print("\n== A. N BUYS AT EACH TRUE EDGE: how the result LOOKS (the share of paths)")
    print("  'looks profitable' = the mean a buy above 0; 't > 1.645' = a naive one-sided t-test says 'edge' (p < "
          "0.05); 't < -1.645' says 'loss'; the mean's 5-95% range")
    hdr = "  N buys (days) | " + " | ".join(f"{e}: >0  t>1.6  t<-1.6  5-95%" for e in res)
    print(hdr)
    for i, n in enumerate(NS):
        cells = []
        for e, r in res.items():
            m, t = r["mean_n"][:, i], r["t_n"][:, i]
            cells.append(f"{np.mean(m > 0):5.1%} {np.mean(t > 1.645):5.1%} {np.mean(t < -1.645):5.1%} "
                         f"[{np.percentile(m, 5):+.0f}, {np.percentile(m, 95):+.0f}]")
        print(f"  {n:5} ({n / PER_DAY:4.1f}) | " + " | ".join(cells))


def separation(hi: dict, lo: dict, mid: float) -> str:
    """The first day the running mean a buy calls `hi` above `mid` and `lo` at or below it right 80 / 90 / 95% of
    the time under both."""
    both = np.minimum((hi["run_mean"] > mid).mean(0), (lo["run_mean"] <= mid).mean(0))
    days = hi["run_mean"].shape[1]
    cells = []
    for q in (0.8, 0.9, 0.95):
        d = int(np.argmax(both >= q)) + 1 if (both >= q).any() else None
        cells.append(f"day {d} ({d * PER_DAY:,.0f} buys)" if d else f"> {days} days")
    return " / ".join(cells)


def bad_week_update(res: dict[str, dict]) -> None:
    """What a bad stretch does to belief about the edge: from even odds between +3% and 0%, and from a discrete
    version of the sceptical forecast (research/EDGE_TEST.md: +2.8 points, sd 4.9) over the four simulated edges."""
    edges = edges_for()
    prior = np.array([stats.norm.pdf(v, 2.8, 4.9) for v in edges.values()])
    prior /= prior.sum()
    vals = np.array(list(edges.values()))
    print(f"\n== C3. WHAT A BAD STRETCH DOES TO BELIEF (the likelihood: the stretch ended within 2 stakes of the "
          f"result; the sceptical prior over {', '.join(edges)}: " + ", ".join(f"{w:.0%}" for w in prior)
          + f", mean {prior @ vals:+.1f}%, {prior[vals <= 0].sum():.0%} at or below 0)")
    for k, x in ((5, 5), (5, 10), (5, 20), (10, 10), (10, 20), (20, 10), (20, 20), (20, 30)):
        like = np.array([below(r, k, -x + 2) - below(r, k, -x - 2) for r in res.values()])
        lr = like[2] / max(1e-12, like[1])
        post = prior * like
        post /= post.sum()
        print(f"  {k:2} days at -{x} stakes: LR(+3:0) {lr:.2f}, from even odds {lr / (1 + lr):.0%} that it is +3%; "
              f"the sceptical prior moves to " + ", ".join(f"{w:.0%}" for w in post)
              + f" (mean {post @ vals:+.1f}%, {post[vals <= 0].sum():.0%} at or below 0)")


def days_needed(res: dict[str, dict]) -> None:
    print("\n== B. DAYS BEFORE THE DATA SEPARATES TWO EDGES (the running mean a buy above the midpoint; 30 buys a day)")
    pairs = [("+3%", "0%", 1.5), ("F +4.6%", "0%", F_ALL_EDGE / 2), ("+3%", "-3%", 0.0),
             ("F +4.6%", "+3%", (F_ALL_EDGE + 3) / 2)]
    days = np.arange(1, DAYS + 1)
    marks = (7, 14, 30, 60, 90, 120, 180, 270, 365, 450, 540)
    for hi, lo, mid in pairs:
        r_hi = (res[hi]["run_mean"] > mid).mean(0)
        r_lo = (res[lo]["run_mean"] <= mid).mean(0)
        both = np.minimum(r_hi, r_lo)
        need = {q: (int(days[np.argmax(both >= q)]) if (both >= q).any() else None) for q in (0.8, 0.9, 0.95)}
        print(f"  {hi} vs {lo} (midpoint {mid:+.2f}%): right under both " + ", ".join(
            f"day {d} {r_hi[d - 1]:.0%}/{r_lo[d - 1]:.0%}" for d in marks)
              + "; right 80 / 90 / 95% of the time under both from day " + " / ".join(
            f"{v} ({v * PER_DAY:,.0f} buys)" if v else f"> {DAYS}" for v in need.values()))
    print("  the running mean a buy above 0 ('in profit so far'), by day: " + "; ".join(
        f"{e} " + " ".join(f"d{d} {np.mean(r['run_mean'][:, d - 1] > 0):.0%}" for d in (5, 14, 30, 90, 180, 365))
        for e, r in res.items()))


def below(r: dict, k: int, v: float) -> float:
    """P(a k-day stretch's result < v stakes), v on the BINS grid (bin i holds [BINS[i-1], BINS[i]))."""
    return float(np.cumsum(r["hist"][k])[np.searchsorted(BINS, v)] / r["blocks"][k])


def stretch_tables(res: dict[str, dict]) -> None:
    print("\n== C1. LOSING STRETCHES: the chance at each edge, and the likelihood ratio (+3% : 0%) they carry")
    print("  LR = P(this | +3%) / P(this | 0%): below 1 favours 0%; from even odds the chance it is +3% is LR / (1 + "
          "LR). 'local' = the stretch ended within 2 stakes of that result, the right LR for an exact result")
    for k in STRETCHES:
        rows = []
        for x in [0] + list(LOSS_X):
            probs = {e: below(r, k, -x) for e, r in res.items()}
            cells = [f"{v:6.1%}" for v in probs.values()]
            lr = probs["+3%"] / max(1e-12, probs["0%"])
            loc = ""
            if x:
                def band(r):
                    return below(r, k, -x + 2) - below(r, k, -x - 2)
                loc = f"; local LR {band(res['+3%']) / max(1e-12, band(res['0%'])):.2f}"
            what = "lost anything" if x == 0 else f"lost {x}+ stakes"
            rows.append(f"    {k:2} days, {what:16}: " + " / ".join(cells)
                        + f"  LR(+3:0) {lr:.2f} -> {lr / (1 + lr):.0%}" + loc)
        for label, d in (("every day lost", "all_lost"), (f"{math.ceil(0.8 * k)}+ of {k} days lost", "most_lost")):
            probs = {e: r[d][k] / r["blocks"][k] for e, r in res.items()}
            lr = probs["+3%"] / max(1e-12, probs["0%"])
            rows.append(f"    {k:2} days, {label:16}: " + " / ".join(f"{v:6.1%}" for v in probs.values())
                        + f"  LR(+3:0) {lr:.2f} -> {lr / (1 + lr):.0%}")
        print(f"  {k} days (~{k * PER_DAY:.0f} buys); columns " + " / ".join(res) + ":")
        print("\n".join(rows))
    print("  ILLUSTRATION ONLY (not the owner's data): '-10% over 5 days' is -10 stakes if each buy stakes 1% of the "
          "bankroll, -20 at 0.5%, -5 at 2%; read those rows above")


def loss_table(res: dict[str, dict]) -> None:
    print("\n== C2. WHAT IS NORMAL: losing days in a row, drawdowns (in stakes, from the start's high water mark, on "
          "daily closes)")
    for e, r in res.items():
        s30, s90 = r["streak30"], r["streak90"]
        cells = ", ".join(f"{k}+ in a row {np.mean(s30 >= k):.0%} / {np.mean(s90 >= k):.0%}" for k in (3, 4, 5, 7, 10))
        dds = "; ".join(f"within {w} days " + " ".join(f"{x}+ {np.mean(r[f'dd{w}'] >= x):.0%}" for x in LOSS_X)
                        for w in (5, 14, 30))
        w5 = r["worst5"]
        print(f"  {e}: a day loses {r['p_lose_day']:.0%} (a day {r['a_day']:+.2f} stakes, {r['mean_buy']:+.2f}% a "
              f"buy, sd {r['sd_buy']:.0f}); in 30 / 90 days {cells}; drawdown {dds}; the worst 5-day stretch of 90 "
              f"days median {np.median(w5):+.1f} stakes, at -10 or worse {np.mean(w5 <= -10):.0%}, -20 or worse "
              f"{np.mean(w5 <= -20):.0%}")


def seq_line(label: str, d: np.ndarray, two_sided: bool, horizons=(90, 180, 365, 540)) -> str:
    """d: + the day it said 'edge', - the day it said 'no edge', days + 1 if neither."""
    out = []
    for h in horizons:
        if two_sided:
            out.append(f"by day {h}: edge {np.mean((d > 0) & (d <= h)):.1%}, "
                       f"no edge {np.mean((d < 0) & (-d <= h)):.1%}")
        else:
            out.append(f"by day {h} {np.mean(d <= h):.1%}")
    dec = np.abs(d)[np.abs(d) <= horizons[-1]]
    med = f"median day {np.median(dec):.0f}" if len(dec) > len(d) / 2 else "median beyond the horizon"
    return f"    {label:44} " + "; ".join(out) + f" ({med})"


def report_seq(res: dict[str, dict], title: str, horizons=(90, 180, 365, 540)) -> None:
    print(f"\n== D. SEQUENTIAL TESTS ON THE SAME DAYS, {title}")
    for e, r in res.items():
        print(f"  true edge {e} ({r['mean_buy']:+.2f}% a buy simulated):")
        print(seq_line("SPRT, jackpot count, alpha = beta = 5%", r["sprt5"], True, horizons))
        print(seq_line("SPRT, jackpot count, alpha 1/120, beta 5%", r["sprt2"], True, horizons))
        print(seq_line("SPRT, normal on the day's result, 5% / 5%", r["nsprt5"], True, horizons))
        print(seq_line("SPRT, normal, alpha 1/120, beta 5%", r["nsprt2"], True, horizons))
        print(seq_line("e-process vs 'no edge', per buy, 1/alpha 20", r["eup5"], False, horizons))
        print(seq_line("e-process vs 'no edge', per buy, 1/alpha 120", r["eup2"], False, horizons))
        print(seq_line("e-process vs '+3% or more', capped, 1/alpha 20", r["edn5"], False, horizons))
        pair = np.where(r["eup5"] < r["edn5"], r["eup5"], np.where(r["edn5"] < r["eup5"], -r["edn5"], r["days"] + 1))
        print(seq_line("both e-processes (5% each): the first to fire", pair, True, horizons))
        print(seq_line("e-process vs 'no edge', whole days, 1/alpha 20", r["dup5"], False, horizons))
        print(seq_line("e-process vs 'no edge', whole days, 1/alpha 120", r["dup2"], False, horizons))
        print(seq_line("e-process vs '+3% or more', whole days, 20", r["ddn5"], False, horizons))
        pair = np.where(r["dup5"] < r["ddn5"], r["dup5"], np.where(r["ddn5"] < r["dup5"], -r["ddn5"], r["days"] + 1))
        print(seq_line("both whole-day e-processes: the first to fire", pair, True, horizons))
        print(f"    naive t-test looked at daily, days 7-90: says 'edge' {np.mean(r['peek_up'] <= 90):.1%}, says "
              f"'loss' {np.mean(r['peek_dn'] <= 90):.1%} (at day 90 alone: from section A's N ~2,700)")


# ---------------------------------------------------------------------------------------- the certification

def go_now(S: np.ndarray, N: np.ndarray, V: np.ndarray, j: int, ks=BET_KS) -> tuple[np.ndarray, np.ndarray]:
    """certify.go_check (version 8) on (tests, days) arrays, read after each day settles: (GO by day, the score)."""
    sims = S.shape[0]
    m = np.mean([np.exp(np.cumsum(np.log(np.maximum(1e-300, 1 + 2.0 ** -k * S)), 1)) for k in ks], axis=0)
    cS, cN, cA = np.cumsum(S, 1), np.cumsum(N, 1), np.cumsum(N > 0, 1)

    def lag(c, w):
        return c - np.concatenate([np.zeros((sims, w)), c[:, :-w]], 1) if c.shape[1] > w else c

    rS, rN, rA = lag(cS, RECENT_DAYS), lag(cN, RECENT_DAYS), lag(cA, RECENT_DAYS)
    lS, lN = lag(cS, LATEST_DAYS), lag(cN, LATEST_DAYS)
    bad = np.cumsum(V + (S < -STAKE_CAP - 1e-9), 1)
    rmean, tmean, lmean = rS / np.maximum(1, rN), cS / np.maximum(1, cN), lS / np.maximum(1, lN)
    ok = ((m >= 1 / alpha(j)) & (cA >= MIN_DAYS) & (cN >= MIN_FILLS) & (rmean > 0) & (rmean >= RECENT_SHARE * tmean)
          & (rA >= RECENT_MIN_ACTIVE) & (lmean > 0) & (bad == 0))
    return ok, m


def check_go(S, N, V, j: int, rng, k: int = 12) -> int:
    """go_now against certify.first_go_day on sampled tests, GO and no-GO ones; returns how many were checked."""
    ok, _ = go_now(S, N, V, j)
    test = {"j": j, "start": day_start("2026-11-01"), "policy": "sim"}
    went = np.flatnonzero(ok.any(1))
    never = np.flatnonzero(~ok.any(1))
    pick = list(rng.choice(went, min(k, len(went)), replace=False)) + list(rng.choice(never, min(k, len(never)),
                                                                                       replace=False))
    for i in pick:
        days = [Cohort(day_name(test["start"] + d * 86400), int(N[i, d]), float(S[i, d]), 0, 0, int(V[i, d]))
                for d in range(S.shape[1])]
        mine = day_name(test["start"] + int(ok[i].argmax()) * 86400) if ok[i].any() else None
        assert first_go_day(days, test) == mine, (first_go_day(days, test), mine)
    return len(pick)


def certification(models: dict, reserve: float, rng) -> None:
    print("\n== D2. THE CERTIFICATION ON THE SAME WORLDS (certify.cohorts through tail_study.day_library: the 8-stake "
          f"day budget, the reserve {reserve:.4f}; {LIB_DAYS} simulated days a world, {TESTS} tests drawn from them; "
          "today's GO rule, version 8)")
    checked = 0
    for shape, per_day in (("ALL", PER_DAY), ("LOOK", PER_DAY), ("LOOK", 44.0)):
        m = models[shape]["model"]
        libs = {}
        print(f"  {shape} shape at {per_day:.0f} buys a day:")
        for e, edge in edges_for().items():
            p, shift = lever(m, edge)
            libs[e] = ts.day_library(m, p, rng, reserve, n_days=LIB_DAYS, rate_scale=per_day / m.counts.mean(),
                                     shift=shift)
        # a bet tuned to +3%: the growth-best fraction of the score on a +3% day
        s3 = libs["+3%"]["s"]
        grid = 2.0 ** -np.arange(3.0, 10.01, 0.25)
        g = [np.mean(np.log1p(lam * s3)) for lam in grid]
        lam3 = float(grid[int(np.argmax(g))])
        focus = [lam for lam in (lam3 / 2, lam3, 2 * lam3) if lam <= 1 / 16]
        for e, lib in libs.items():
            pick = rng.integers(0, len(lib["s"]), (TESTS, 365))
            S, N, V = lib["s"][pick], lib["n"][pick], lib["viol"][pick]
            cells = []
            for j in (2, 3):
                ok, _ = go_now(S[:, :TEST_DAYS], N[:, :TEST_DAYS], V[:, :TEST_DAYS], j)
                first = first_day(ok)
                med = f", median day {np.median(first[first <= TEST_DAYS]):.0f}" if (first <= TEST_DAYS).any() else ""
                cells.append(f"test {j} GO in its 90 days {np.mean(first <= TEST_DAYS):.1%}{med}")
                if shape == "ALL" and j == 2 and e in ("0%", "F +4.6%"):
                    checked += check_go(S[:, :TEST_DAYS], N[:, :TEST_DAYS], V[:, :TEST_DAYS], j, rng)
            ok, score = go_now(S, N, V, 2)
            sc = first_day(score >= 1 / A2)
            k_lam = [-math.log2(lam) for lam in focus]
            _, fscore = go_now(S, N, V, 2, ks=k_lam)
            fs = first_day(fscore >= 1 / A2)
            go365 = first_day(ok)
            cells.append(f"a 365-day test 2: GO {np.mean(go365 <= 365):.1%}; its score alone past 120 by day 90 / 180 "
                         f"/ 365: {np.mean(sc <= 90):.1%} / {np.mean(sc <= 180):.1%} / {np.mean(sc <= 365):.1%}")
            cells.append(f"a mixture tuned to +3% (bets {', '.join(f'1/{1 / lam:.0f}' for lam in focus)}): "
                         f"{np.mean(fs <= 90):.1%} / {np.mean(fs <= 180):.1%} / {np.mean(fs <= 365):.1%}")
            cells.append(f"score past 20 (one test at 5%) by day 90 / 365: {np.mean(first_day(score >= 20) <= 90):.1%}"
                         f" / {np.mean(first_day(score >= 20) <= 365):.1%}")
            print(f"    {e:8} (a day {lib['s'].mean():+.2f} stakes, sd {lib['s'].std():.1f}, {lib['n'].mean():.0f} "
                  f"buys, budget turned away {lib['capped'].mean():.2f}): " + "; ".join(cells))
    print(f"  (the vectorised GO rule matched certify.first_go_day on {checked} sampled tests)")


def edges_for() -> dict[str, float]:
    return {"-3%": -3.0, "0%": 0.0, "+3%": 3.0, "F +4.6%": F_ALL_EDGE}


# ------------------------------------------------------------------------------------------ E. multiple testing

def best_of_m(model: ts.TailModel, n_buys: int, f_edge: float, rng, reps: int = 20_000) -> None:
    """M zero-edge strategies, each F's size (its buys over its days at F's rate): the best one's mean a buy."""
    means = np.empty(reps)
    days = len(model.counts)
    for i in range(0, reps, 1000):
        k = min(1000, reps - i)
        res, _, _, day_of, counts = model.run(rng, k * days, model.p_for(0.0))
        tot = np.bincount(day_of // days, weights=res, minlength=k)
        n = np.bincount(day_of // days, minlength=k)
        means[i:i + k] = tot / n
    cdf = lambda v: np.mean(means <= v)  # noqa: E731
    print(f"\n== E1. THE BEST OF M ZERO-EDGE STRATEGIES on F-sized samples ({days} days at F's rate, ~{n_buys} buys; "
          f"independent strategies, the worst case; {reps} draws of one strategy, the best of M by F^M)")
    cells = []
    for M in (1, 5, 10, 20, 50, 100, 355):
        q50 = np.quantile(means, 0.5 ** (1 / M))
        cells.append(f"M {M}: the best's median {q50:+.1f}%, at or above F's {f_edge:+.1f}% "
                     f"{1 - cdf(f_edge) ** M:.0%}")
    print("  " + "; ".join(cells))


def deflated_sharpe(x: np.ndarray) -> None:
    """Bailey & Lopez de Prado's probabilistic and deflated Sharpe ratio on F's buys (per buy, not annualised)."""
    T = len(x)
    sr = x.mean() / x.std(ddof=1)
    g3, g4 = stats.skew(x), stats.kurtosis(x, fisher=False)
    denom = math.sqrt(max(1e-9, 1 - g3 * sr + (g4 - 1) / 4 * sr ** 2))
    psr = lambda sr0: stats.norm.cdf((sr - sr0) * math.sqrt(T - 1) / denom)  # noqa: E731
    em = 0.5772156649
    v = 1 / (T - 1)            # the spread of the trials' Sharpe ratios if none has an edge
    cells = []
    for n in (1, 10, 50, 100, 355):
        sr0 = 0.0 if n == 1 else math.sqrt(v) * ((1 - em) * stats.norm.ppf(1 - 1 / n)
                                                 + em * stats.norm.ppf(1 - 1 / (n * math.e)))
        cells.append(f"{n} trials: SR0 {sr0:.3f}, DSR {psr(sr0):.0%}")
    print(f"\n== E2. DEFLATED SHARPE RATIO on F (ALL / FIXED, {T} buys): Sharpe a buy {sr:.3f}, skew {g3:.1f}, "
          f"kurtosis {g4:.0f} (at xi 0.5 the true kurtosis is infinite: the formula's moments don't exist); PSR(0) "
          f"{psr(0):.0%}; "
          + "; ".join(cells))


def exits_matrix(buys: list) -> tuple[list[str], np.ndarray, np.ndarray, list[str]]:
    """F's eight recorded exits on the same buys: (names, results (buys, 8), each buy's day index, days)."""
    names = ["300 s sale (FIXED)", "the hybrid (POLICY)"] + list(ts.EXIT_VARIANTS)
    rows = [b for b in buys if all(n in b.variants for n in ts.EXIT_VARIANTS)]
    R = np.array([[b.fixed, b.policy] + [b.variants[n] for n in ts.EXIT_VARIANTS] for b in rows])
    days = sorted({b.day for b in rows})
    di = np.array([days.index(b.day) for b in rows])
    return names, R, di, days


def pbo_and_rc(buys: list, rng, boot: int = 10_000) -> None:
    names, R, di, days = exits_matrix(buys)
    nd, k = len(days), R.shape[1]
    sums = np.array([R[di == d].sum(0) for d in range(nd)])        # (days, strategies)
    cnt = np.array([(di == d).sum() for d in range(nd)])
    means = sums.sum(0) / cnt.sum()
    print(f"\n== E3. F's {k} RECORDED EXITS on the same {len(R)} buys ({nd} days, audited costs; ALL population): "
          + ", ".join(f"{n} {m:+.1f}%" for n, m in zip(names, means)))
    # CSCV (Bailey, Borwein, Lopez de Prado, Zhu): every split of the days into 6 in-sample, 7 out-of-sample
    lam, oos_best, oos_neg = [], [], 0
    splits = list(combinations(range(nd), nd // 2))
    for ins in splits:
        mask = np.zeros(nd, bool)
        mask[list(ins)] = True
        m_in = sums[mask].sum(0) / cnt[mask].sum()
        m_out = sums[~mask].sum(0) / cnt[~mask].sum()
        b = int(np.argmax(m_in))
        rank = (m_out < m_out[b]).sum() + 1                        # 1 = the worst out of sample, k = the best
        w = rank / (k + 1)
        lam.append(math.log(w / (1 - w)))
        oos_best.append(m_out[b] - np.median(m_out))
        oos_neg += m_out[b] < 0
    lam = np.array(lam)
    print(f"  probability of backtest overfitting (CSCV, {len(splits)} splits of the days): {np.mean(lam <= 0):.0%} "
          f"(the in-sample best lands in the bottom half out of sample); the in-sample best beats the out-of-sample "
          f"median by {np.mean(oos_best):+.1f} points on average; it loses out of sample in "
          f"{oos_neg / len(splits):.0%} of splits")
    # White's reality check and Hansen's SPA: is the best of these better than not trading? Days resampled
    pick = rng.integers(0, nd, (boot, nd))
    mb = sums[pick].sum(1) / cnt[pick].sum(1)[:, None]               # (boot, strategies)
    n = nd
    t_rc = math.sqrt(n) * means.max()
    rc = np.mean(math.sqrt(n) * (mb - means).max(1) >= t_rc)
    om = (math.sqrt(n) * mb).std(0)
    t_spa = max(0.0, (math.sqrt(n) * means / om).max())
    keep = math.sqrt(n) * means / om >= -math.sqrt(2 * math.log(math.log(n)))
    g = np.where(keep, means, 0.0)
    spa = np.mean(np.maximum(0.0, (math.sqrt(n) * (mb - g) / om).max(1)) >= t_spa)
    best = int(np.argmax(means))
    alone = np.mean(mb[:, best] - means[best] >= means[best])
    print(f"  White's reality check, the best of the {k} ({names[best]}, {means[best]:+.1f}%) against not trading: p "
          f"{rc:.2f}; Hansen's SPA (studentised, consistent): p {spa:.2f}; the same exit tested alone as if it were "
          f"the only one tried: p {alone:.2f} ({nd} days resampled, {boot} times; 13 days is too few for any of these "
          f"to be more than an illustration)")


# -------------------------------------------------------------------------------------------------- main

def main() -> None:
    global F_ALL_EDGE
    t0 = time.time()
    rng = np.random.default_rng(SEED)
    print(f"F only (research/shadow_oct16.csv, Oct 2-14 whole days, daytime); {PATHS} paths a world, {PER_DAY:.0f} "
          f"buys a day, {DAYS} days ({'QUICK' if QUICK else 'full'} run)")
    models, buys, reserve = build_models(rng)
    F_ALL_EDGE = float(models["ALL"]["x"].mean())
    m_all = models["ALL"]["model"]
    design = design_for(m_all, rng)
    print(f"  the sequential tests' design (ALL shape): 0% = {design['p0']:.2%} jackpots, +3% = {design['p1']:.2%}; "
          f"the normal SPRT's variance a buy {design['var']:.3f} stakes^2; the capped (11x) mean at +3% "
          f"{design['m_c3'] * 100:+.2f}%; the whole-day bets: up to {design['n_max']} buys a day, against 'no edge' "
          f"1/{1 / design['lam_up_day'][0]:.0f} to 1/{1 / design['lam_up_day'][-1]:.0f} of the score a stake, the "
          f"+3% world's day capped at +{DAY_CAP:.0f} stakes " + ", ".join(
              f"{n} buys {v:+.2f}" for n, v in enumerate(design["g_day"]) if not np.isnan(v)))

    res = {}
    for e, edge in edges_for().items():
        p, shift = lever(m_all, edge)
        res[e] = simulate(m_all, p, shift, rng, PATHS, DAYS, design)
        print(f"  simulated {e}: p {p:.2%}, shift {shift:+.1f}; {res[e]['mean_buy']:+.2f}% a buy, sd "
              f"{res[e]['sd_buy']:.0f} ({time.time() - t0:.0f} s)")
    report_a(res)
    days_needed(res)
    stretch_tables(res)
    bad_week_update(res)
    loss_table(res)
    report_seq(res, "ALL shape, the model as fitted")
    print(f"  ({time.time() - t0:.0f} s)")

    # sensitivity: the edge through the body; independent buys; the LOOK shape
    sens = {}
    for e, edge in (("+3% via the body", 3.0), ("-3% via the body", -3.0)):
        p, shift = lever(m_all, edge, how="body")
        sens[e] = simulate(m_all, p, shift, rng, PATHS_SENS, DAYS_SENS, design)
    for e, edge in (("0%, independent buys", 0.0), ("+3%, independent buys", 3.0)):
        p, shift = lever(m_all, edge)
        sens[e] = simulate(m_all, p, shift, rng, PATHS_SENS, DAYS_SENS, design, day_fx=False)
    report_seq(sens, "ALL shape: the edge through the body (every result moved, jackpots at the zero-edge rate), and "
               "independent buys (no day clustering)", horizons=(90, 180, 365))
    print("  the same worlds, how they look: " + "; ".join(
        f"{e}: a day loses {r['p_lose_day']:.0%}, at N 500 / 2,000 looks profitable "
        f"{np.mean(r['mean_n'][:, 4] > 0):.0%} / {np.mean(r['mean_n'][:, -1] > 0):.0%}" for e, r in sens.items()))
    print("  independent buys, +3% vs 0% (midpoint +1.5%): the running mean right 80 / 90 / 95% of the time under both "
          "from " + separation(sens["+3%, independent buys"], sens["0%, independent buys"], 1.5))
    print(f"  ({time.time() - t0:.0f} s)")

    m_look = models["LOOK"]["model"]
    d_look = design_for(m_look, rng)
    look = {}
    for e, edge in edges_for().items():
        p, shift = lever(m_look, edge)
        look[e] = simulate(m_look, p, shift, rng, PATHS_SENS, DAYS_SENS, d_look)
    print(f"\n== LOOK SHAPE (sensitivity; its own design: 0% = {d_look['p0']:.2%} jackpots, +3% = {d_look['p1']:.2%})")
    report_a(look)
    print("  +3% vs 0% (midpoint +1.5%): the running mean right 80 / 90 / 95% of the time under both from "
          + separation(look["+3%"], look["0%"], 1.5))
    stretch_tables(look)
    loss_table(look)
    report_seq(look, "LOOK shape", horizons=(90, 180, 365))
    print(f"  ({time.time() - t0:.0f} s)")

    certification(models, reserve, rng)
    print(f"  ({time.time() - t0:.0f} s)")
    print("\n== E0. PEEKING (from D): a naive t-test looked at every day from day 7 to day 90 says 'edge' at a true "
          + ", ".join(f"{e} {np.mean(r['peek_up'] <= 90):.0%}" for e, r in res.items())
          + "; at day 90 alone (N ~2,700, section A at 2,000 for scale): "
          + ", ".join(f"{e} {np.mean(r['t_n'][:, -1] > 1.645):.0%}" for e, r in res.items()))
    best_of_m(m_all, len(models["ALL"]["x"]), F_ALL_EDGE, rng)
    deflated_sharpe(models["ALL"]["x"])
    pbo_and_rc(buys, rng)
    print(f"\n{time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
