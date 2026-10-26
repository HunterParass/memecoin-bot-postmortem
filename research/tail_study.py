"""Jackpot-driven profit: how BOOST's right tail should be judged, certified and sized (Oct 26, on F only).

BOOST's edge is its right tail: on F every entry level loses without its jackpots (buys at +100% or more; Ideas #347,
research/entry_level_test.py --f). This study fits that tail, measures how uncertain a mean driven by ~75 jackpots in
two weeks is, simulates droughts, runs the real-money certification's own code on simulated ledgers, sizes the first
live stage, and prices the levers the owner could pull. The plain-English summary is research/TAILS_OCT26.md.

DATA (blinding): only research/shadow_oct16.csv (F, the home PC's export, triggers Oct 2-16, already read). Nothing on
or after 2026-10-17 00:00 UTC is read (F_END; the file holds none, and the loader refuses any). Daytime buys only (the
buy's hour 06-24 UTC, the night skip is on) on F's 13 whole 85%-rule days, Oct 2-14 (Oct 15-16 lost most of the day to
the scanner outage: 20 buys, left out of the day analyses). Two populations:
  ALL   every closed buy of the 1-minute replay (957; the owner's 976 are these plus Oct 16's 20 less one unresolved);
  LOOK  the ones the bot's own look could buy (go_timing_study.would_buy: decision class bought / account, plus F's
        small-buy climbs, which today's rule buys), what the certification counts (certify.eligible).
Two results a buy, both re-costed to the AUDITED costs (SideCosts.realistic: ~3.0% a round trip at 0.07 SOL) from the
book's (~6.0%): FIXED, the 300 s sale after graduation (ret_pct: the owner's "+39.9 stakes, 75 jackpots"); POLICY, the
bot's exits (the g+30 hybrid where scored, else FIXED), what the certification scores. Holds: a graduate to g+300 (g+30
when the hybrid sold it), a never-graduate to the 2 h time stop.

METHOD
  1. The tail: a generalized Pareto (GPD) fitted by maximum likelihood to the excesses above thresholds 30-200%, with
     a parametric-bootstrap Kolmogorov-Smirnov p-value, a likelihood-ratio test against the exponential (xi = 0), the
     Hill estimator, and the implied mean above each threshold. Day clustering: a chi-square dispersion test of the
     jackpots a day (and an hour) against the binomial, with a permutation p-value; the lag autocorrelation of the
     jackpot indicator in buy order; the beta-binomial intra-day correlation; the jackpot rate by market pace (F's
     triggers in the buy's hour, terciles) and by time of day. The mean's uncertainty: t-interval, buy bootstrap,
     day-block bootstrap, and the fitted model's own sampling spread.
  2. THE MODEL: a buy is a jackpot with probability p (a GPD above U = 100% with the fitted xi, sigma, capped at
     +5000%, a 51x: at xi 0.5 that is one buy in ~40,000, nothing in the mean) or a body buy (F's results under 100%,
     resampled with their holds). The edge is set through p alone, the jackpot rate: fewer jackpots is how a thinner
     edge really shows (go_timing_study's location shift is the other way; it is kept as a check). Resampling F's
     days or buys gives the non-parametric versions. Buys a day: F's daily counts resampled; hours: F's.
  3. Droughts: 4,000 runs of 90 days a scenario; the longest stretch without a jackpot (in buys and in days), the
     worst 7 / 14 / 30 calendar days in stakes, the chance a 30-day month loses.
  4. The certification: a library of simulated days built by certify.cohorts itself (the daily loss budget STAKE_CAP,
     the reserve from the book's costs, entry order, holds), then 90-day tests drawn from it and the GO rule
     vectorised (score past 1/alpha_j, 14 active days, 1,000 buys, the last 14 calendar days positive on 10 active
     days, no broken bound); the vectorised rule is checked against certify.first_go_day (go_check on every prefix)
     on sample tests. False GO at zero and -1% a buy; time to GO at F's edge, half, and the planning levels; what the
     last-14-days rule and the loss budget do (a drought's block, the delay, the GO withdrawn at day 90, the capped
     buys' lost value); a streaky zero-mean world (the null the test excludes by design); 14-day alternatives.
  5. Sizing: the growth rate E[log(1 + f R)] on F's buys and on the model at the planning edges; the growth-best f,
     half and quarter Kelly; f under parameter uncertainty (the day bootstrap: the f that maximises the average growth
     over the resampled worlds, and the spread of each world's own optimum). Then 30-day paths at fixed stakes of 0.05
     and 0.1 SOL on 1 / 3 / 5 / 10 SOL at the live bot's buy rate (2 slots), with real money's rules (the 8% daily
     loss limit, the weekly pause after 3 limit days, the kill switch at 25% or 30%) and with the stake compounding
     as a fraction of equity (the money manager's world, the 0.05 SOL minimum skipping a trade under it); the first
     live stage as proposed (0.05 SOL, one slot, 100 round trips or 14 days, the day paused at 0.10 SOL lost, the
     stage ended at 0.25 SOL lost or down from the peak).
  6. Levers: each one's value in points a buy and stakes a day from F itself (the exit variants F recorded, the slot
     replay at 1 / 2 / 3 slots, the audited vs book costs, the fixed fees by stake, a perfect never-graduate filter,
     a jackpot predictor's lift), and the certification's time to GO against buys a day.
Every random draw comes from numpy's default_rng(SEED); the run is deterministic. ~3 minutes.

  python research/tail_study.py

RESULTS (Oct 26, seed 26; research/TAILS_OCT26.md has the plain-English version and every table)
  THE TAIL: ALL/FIXED 957 buys +4.64% a buy (median -0.6, sd 89), 75 jackpots (7.8%) worth +141.8 stakes, -97.5
    without them; LOOK/POLICY 566 buys +11.46%, 44 jackpots, -15.6 without. GPD above +100%: xi +0.50, sigma 47
    (ALL; LOOK 0.50, 40.5), stable 0.38-0.50 from +75% to +200%, Hill 0.42-0.53, KS p 0.35-0.74, the exponential
    rejected (LR 21-37): a jackpot's mean exists (+190%), its variance does not. Jackpots cluster by day (dispersion
    2.1-2.3 a df, permutation p 0.004-0.017; rho 0.015-0.029) and by hour (ALL p 0.004), not buy to buy (lag-1
    autocorrelation +0.00 / +0.09; geometric gaps); flat across market pace (6.8 / 9.2 / 7.2%, p 0.45) and time of
    day; an hour's mean doesn't foretell the next's (r -0.11 / +0.18, p 0.19 / 0.11). The mean, 95%: ALL +4.6
    [-1.3, +9.8] (days resampled; 6% at or below 0), LOOK +11.5 [+2.7, +20.6]; a +-2 point interval needs ~7,100-
    7,600 buys (3-5 months). One buy's variance: 37% is-it-a-jackpot, 27% how-big, 36% the body. Zero edge = a
    jackpot rate of 5.4% (ALL) or 1.6% (LOOK) instead of 7.8%.
  DROUGHTS (the live bot, 31 buys a day; 90-day runs): F's edge, longest drought 92 buys (99% 169), 3 days; worst
    7 / 14 / 30 days -8 / +6 / +53 stakes; losing month 0%. +4%: 167 buys (99% 330), 5 days; -19 / -18 / -4; 10%
    worst -28 / -33 / -31; losing month 11%. +3%: 191 buys, 6 days (99% 12); losing month 17%. Zero: 330 buys
    (99% 681), 10 days (99% 21); worst 30 days -35 (10% worst -59); losing month 52%.
  THE CERTIFICATION (certify.cohorts on 20,000 simulated days a scenario, the GO rule checked against
    certify.first_go_day; LOOK, tests 1 / 2 / 3, GO within 90 days, median day): F's edge audited +11.2% 100 /
    99.8 / 99.8% (28 / 34 / 37); at the book's costs +8.2% 98 / 94 / 91% (40 / 47 / 53); half +5.6% 81 / 68 /
    59%; +4% 46 / 30 / 23%; +3% 26 / 15 / 10%; +2% 11 / 5 / 3%; zero 0.9 / 0.2 / 0.1% (alpha 2.5 / 0.8 / 0.4%);
    -1% 0.2 / 0 / 0%. F's days resampled (go_timing_study's generator) at the book's costs 90 / 83 / 76% (its 86 /
    76 / 70), shifted to +6% 55 / 41 / 33% (edge_forecast's 32 / 30), to +4% 20 / 12 / 8% (7 / 5): that generator
    counts the day spread twice (sd 9.0 vs F's 8.1). The last-14-days rule: passes 56% of zero-edge reads, 80-85%
    at +3-4%; a GO withdrawn at day 90 in 27-33% of tests at +3-4%; an edge that vanished at day 45 is still GO on
    40% of reads from day 60 (37% from day 75), in 74% of tests. Proposed instead: the last 28 days' mean a buy at
    or above half the test's (real 98 / 90 / 83 / 78% at F / half / +4 / +3; vanished 22 / 13%). The loss budget
    turns away 1.1-2.6 buys a day and behaves. A streaky zero-mean world (+-11% a buy, multi-week stretches) is
    GO 33-52% of the time: outside the null by design. More buys a day: 42 / 60 / 76 at +4% give test 2 35 / 57 /
    80% while the budget turns away 1.8 / 5.4 / 10.5 buys a day.
  SIZING: growth-best stake 7.2% (ALL at F's level), 6.0 / 4.5 / 3.0% at +4 / +3 / +2% (ALL shape), 25% on LOOK
    at F's level (not advice); over the sceptical forecast 4.5-7%. The 25% kill switch in a 30-day month at +4% a
    buy: 5% stakes 73%, 3.3% 51%, 2% 37%, 1.7% 31%, 1% 11%, 0.5% 1%; at zero edge 1% 35%, 0.5% 7%. The daily
    loss limit's value depends on within-day persistence F can't confirm. The first live stage (0.05 SOL, one
    slot, 5 stakes of end-loss) ends on its loss rule in 35 / 51 / 54 / 61% of runs at F / +4 / +3 / zero and
    reaches 100 round trips in 65 / 49 / 47 / 39%; it ends in profit in 46% of zero-edge runs. Recommended: 0.05
    SOL fixed stakes on 5-10 SOL (0.5-1% a buy), the kill switch at 25%, no compounding.
  LEVERS: +1 point a buy = 0.44 stakes a day = 0.65 SOL a month at 0.05 SOL; +1 jackpot per 100 buys = +1.83
    points; a third slot 38 of 44 LOOK buys a day against 31 (+30% of the stakes); audited vs book costs +3.4
    points; fixed fees 0.44% at 0.05 SOL, 0.22% at 0.1; a perfect never-graduate skip +12.1 (M's +1.4); no recorded
    exit keeps more of the tail at a profit (g+360: 104 jackpots, +0.1% a buy; the hybrid +5.5% is the best).
"""

from __future__ import annotations

import csv
import sys
import time
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from memebot.strategy.certify import (  # noqa: E402
    BET_KS,
    MIN_DAYS,
    MIN_FILLS,
    RECENT_DAYS,
    RECENT_MIN_ACTIVE,
    STAKE_CAP,
    TEST_DAYS,
    Cohort,
    alpha,
    cohorts,
    day_name,
    day_start,
    first_go_day,
    score,
)

EXPORT = ROOT / "research/shadow_oct16.csv"
F_START, F_END = "2026-10-02", "2026-10-17"          # nothing on or after F_END is ever read
WHOLE_DAYS = [f"2026-10-{d:02d}" for d in range(2, 15)]
SEED = 26
JACKPOT = 100.0
U = 100.0
THRESHOLDS = (30.0, 50.0, 75.0, 100.0, 150.0, 200.0)
SIMS, LIBRARY, BOOT = 4000, 6000, 10_000
LIBRARY_MAIN = 20_000     # the certification's main table: at +3% a buy a 6,000-day library moves GO by +-3 points
SOLD_AFTER_GRAD_S, HYBRID_S, TIME_STOP_S = 300.0, 30.0, 7200.0
CAP_PCT = 5000.0
EXIT_VARIANTS = ("sell 180 s after grad.", "sell 240 s after grad.", "sell 360 s after grad.",
                 "30-min curve time stop", "stop -30%", "stop -50%")
MIN_STAKE_SOL, RESERVE_SOL = 0.05, 0.05           # risk.min_position_sol, risk.reserve_sol
DAILY_LIMIT, WEEKLY_HITS, WEEKLY_WINDOW, WEEKLY_PAUSE = 0.08, 3, 7, 3
STAGE_STAKE, STAGE_TRIPS, STAGE_DAYS, STAGE_DAY_LOSS, STAGE_END_LOSS = 0.05, 100, 14, 0.10, 0.25


def num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return None if np.isnan(v) else v


def ts_of(s: str) -> float:
    return datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp()


# ------------------------------------------------------------------------------------------------------ the data

@dataclass
class Buy:
    ts: float
    exit: float
    fixed: float
    policy: float
    book: float
    policy_book: float
    grad: bool
    look: bool
    day: str
    hour: int
    pace: int
    variants: dict = field(default_factory=dict)

    @property
    def hold(self) -> float:
        return max(1.0, self.exit - self.ts)


def would_buy(decision: str) -> bool:
    from memebot.strategy.boost import decision_class

    return decision_class(decision) in ("bought", "account") or decision.startswith("small-buy climb")


def load() -> tuple[list[Buy], dict]:
    """F's daytime rule buys on its whole days, re-costed to the audited costs; and the cost models."""
    from memebot.config import Config
    from memebot.risk.costs import CostModel
    from memebot.strategy.boost import ShadowBook

    cfg = Config()
    book = ShadowBook(cfg.strategies.boost, None, costs=CostModel(cfg.execution))
    real, c0 = book.realistic_costs, book.costs
    rows, late = [], 0
    with EXPORT.open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["time_utc"] >= F_END:
                late += 1                    # a registered test's data: never read
                continue
            if r["time_utc"] >= F_START:
                rows.append(r)
    if late:
        raise SystemExit(f"{late} triggers on or after {F_END} in {EXPORT.name}: this study reads F only")
    pace = Counter(r["time_utc"][:13] for r in rows)
    out = []
    for r in rows:
        if r.get("bought_by_rule") != "True" or r.get("closed") != "True" or num(r["ret_pct"]) is None:
            continue
        bt = r.get("buy_time_utc") or r["time_utc"]
        hour = int(bt[11:13])
        if bt[:10] not in WHOLE_DAYS or hour < 6:
            continue
        grad = r["graduated"] == "True"
        fixed_book = num(r["ret_pct"])
        pol_book = num(r.get("policy_ret_pct"))
        if pol_book is None:
            pol_book = fixed_book
        buy = ts_of(bt)
        g = num(r.get("minutes_to_graduation"))
        if grad and g is not None:
            g_at = ts_of(r["time_utc"]) + g * 60
            hybrid_sold = r.get("policy_key") and pol_book != fixed_book
            exit_ = g_at + (HYBRID_S if hybrid_sold else SOLD_AFTER_GRAD_S)
        else:
            exit_ = buy + TIME_STOP_S
        variants = {}
        for name in EXIT_VARIANTS:
            v = num(r.get(f"variant: {name}"))
            if v is None:
                continue
            vg = r.get(f"variant graduated: {name}")
            variants[name] = real.renet(c0, v, vg == "True" if vg in ("True", "False") else grad)
        out.append(Buy(buy, max(exit_, buy + 1), real.renet(c0, fixed_book, grad), real.renet(c0, pol_book, grad),
                       fixed_book, pol_book, grad, would_buy(r["decision"]), bt[:10], hour, pace[bt[:13]], variants))
    out.sort(key=lambda b: b.ts)
    return out, {"real": real, "book": c0, "cfg": cfg}


# ------------------------------------------------------------------------------------------------- 1. the tail

def describe(x: np.ndarray, grad: np.ndarray, label: str) -> None:
    j = x >= JACKPOT
    top = np.sort(x)[::-1]
    print(f"  {label}: {len(x)} buys, {x.mean():+.2f}% a buy (median {np.median(x):+.1f}, sd {x.std():.0f}, skew "
          f"{stats.skew(x):.1f}), {x.sum() / 100:+.1f} stakes; {j.sum()} jackpots ({j.mean():.1%}) worth "
          f"{x[j].sum() / 100:+.1f} stakes, {x[~j].sum() / 100:+.1f} without them; the best coin {top[0]:+.0f}%, "
          f"the best 3 {top[:3].sum() / 100:+.1f} stakes; never graduated {(~grad).mean():.0%} at "
          f"{x[~grad].mean():+.0f}%, graduates {x[grad].mean():+.1f}%")


def gpd_fit(exc: np.ndarray, rng, boots: int = 200) -> tuple[float, float, float, float]:
    """(xi, sigma, KS p by parametric bootstrap, LR statistic against the exponential) for excesses over 0."""
    xi, _, sig = stats.genpareto.fit(exc, floc=0)
    ks = stats.kstest(exc, "genpareto", args=(xi, 0, sig)).statistic
    worse = 0
    for _ in range(boots):
        sim = stats.genpareto.rvs(xi, 0, sig, size=len(exc), random_state=rng)
        xi_b, _, sig_b = stats.genpareto.fit(sim, floc=0)
        worse += stats.kstest(sim, "genpareto", args=(xi_b, 0, sig_b)).statistic >= ks
    ll_gpd = stats.genpareto.logpdf(exc, xi, 0, sig).sum()
    ll_exp = stats.expon.logpdf(exc, 0, exc.mean()).sum()
    return xi, sig, worse / boots, 2 * (ll_gpd - ll_exp)


def tail_table(x: np.ndarray, rng) -> dict:
    """The GPD by threshold; returns the fit at U."""
    out = {}
    print("  threshold  n over  xi (shape)  sigma  mean excess  model mean over  KS p  LR vs exponential")
    for u in THRESHOLDS:
        exc = x[x > u] - u
        if len(exc) < 15:
            continue
        xi, sig, p, lr = gpd_fit(exc, rng)
        model_mean = u + sig / (1 - xi) if xi < 1 else float("inf")
        print(f"  {u:6.0f}%    {len(exc):4}    {xi:+.3f}    {sig:6.1f}   {exc.mean():7.1f}      {model_mean:7.0f}"
              f"     {p:.2f}    {lr:5.1f}")
        out[u] = (xi, sig, len(exc))
    pos = np.sort(x[x > 0])[::-1]
    hills = [(k, float(np.mean(np.log(pos[:k]) - np.log(pos[k])))) for k in (20, 40, 60, 80, 120) if k < len(pos)]
    print("  Hill estimator of xi by the k largest: " + ", ".join(f"k {k}: {h:.2f}" for k, h in hills))
    xi, sig, n = out[U]
    print(f"  at the jackpot line ({U:.0f}%): xi {xi:+.2f} (xi 0.5 = the variance is infinite, 1 = the mean is), "
          f"so a jackpot's mean exists and its spread is at the edge of what the usual error bars assume")
    return out


def clustering(buys: list[Buy], x: np.ndarray, rng, label: str) -> float:
    """Jackpot dispersion by day and by hour (permutation p-values), lag autocorrelation, pace, time of day. Returns
    the beta-binomial intra-day correlation rho (0 = independent)."""
    j = (x >= JACKPOT).astype(float)
    p = j.mean()
    days = sorted({b.day for b in buys})
    di = np.array([days.index(b.day) for b in buys])
    n_d = np.bincount(di, minlength=len(days)).astype(float)

    def chi2(labels, idx, n):
        k = np.bincount(idx, weights=labels, minlength=len(n))
        return float(np.sum((k - n * p) ** 2 / (n * p * (1 - p))))

    obs = chi2(j, di, n_d)
    perms = np.array([chi2(rng.permutation(j), di, n_d) for _ in range(2000)])
    phi = obs / (len(days) - 1)
    rho = max(0.0, (phi - 1) / (n_d.mean() - 1))
    k_d = np.bincount(di, weights=j, minlength=len(days))
    print(f"  {label}: jackpots a day " + ", ".join(f"{int(k)}/{int(n)}" for k, n in zip(k_d, n_d))
          + f"; dispersion chi2 {obs:.1f} on {len(days) - 1} df (1.0 a df if independent: {phi:.2f}), permutation p "
            f"{np.mean(perms >= obs):.3f}; beta-binomial intra-day correlation rho {rho:.4f} (a day's jackpot rate "
            f"wanders by about +-{np.sqrt(rho * p * (1 - p)):.1%} around {p:.1%})")
    # hours with 5+ buys
    hk = [f"{b.day} {b.hour:02d}" for b in buys]
    keys = sorted({k for k in hk if hk.count(k) >= 5})
    hi = np.array([keys.index(k) if k in keys else -1 for k in hk])
    m = hi >= 0
    n_h = np.bincount(hi[m], minlength=len(keys)).astype(float)
    obs_h = chi2(j[m], hi[m], n_h)
    perms_h = np.array([chi2(rng.permutation(j[m]), hi[m], n_h) for _ in range(2000)])
    print(f"    by hour ({len(keys)} hours with 5+ buys): chi2 a df {obs_h / (len(keys) - 1):.2f}, permutation p "
          f"{np.mean(perms_h >= obs_h):.3f}")
    # autocorrelation in buy order
    ac = []
    for lag in (1, 2, 3, 5):
        r = np.corrcoef(j[:-lag], j[lag:])[0, 1]
        perm = [np.corrcoef(q[:-lag], q[lag:])[0, 1] for q in (rng.permutation(j) for _ in range(500))]
        ac.append(f"lag {lag} {r:+.3f} (p {np.mean(np.abs(perm) >= abs(r)):.2f})")
    print("    jackpot indicator in buy order, autocorrelation: " + ", ".join(ac))
    # the gap between jackpots, in buys, against the geometric
    where = np.flatnonzero(j)
    gaps = np.diff(where)
    print(f"    gaps between jackpots: mean {gaps.mean():.1f} buys (geometric: {1 / p:.1f}), sd {gaps.std():.1f} "
          f"(geometric: {np.sqrt(1 - p) / p:.1f}); longest {gaps.max()} buys")
    # pace and time of day
    pace = np.array([b.pace for b in buys])
    cuts = np.percentile(pace, [100 / 3, 200 / 3])
    cells = []
    for name, lo, hi_ in (("slow", -1, cuts[0]), ("mid", cuts[0], cuts[1]), ("fast", cuts[1], 1e9)):
        s = (pace > lo) & (pace <= hi_)
        cells.append(f"{name} ({s.sum()}) jackpots {j[s].mean():.1%}, {x[s].mean():+.1f}% a buy")
    ct = np.array([[j[(pace > lo) & (pace <= hi_)].sum(), ((pace > lo) & (pace <= hi_)).sum()]
                   for lo, hi_ in ((-1, cuts[0]), (cuts[0], cuts[1]), (cuts[1], 1e9))])
    chi_p = stats.chi2_contingency(np.c_[ct[:, 0], ct[:, 1] - ct[:, 0]])[1]
    print("    by market pace (triggers in the buy's hour, terciles): " + "; ".join(cells) + f" (chi2 p {chi_p:.2f})")
    hours = np.array([b.hour for b in buys])
    cells = []
    for lo, hi_ in ((6, 12), (12, 18), (18, 24)):
        s = (hours >= lo) & (hours < hi_)
        cells.append(f"{lo:02d}-{hi_:02d} UTC ({s.sum()}) jackpots {j[s].mean():.1%}, {x[s].mean():+.1f}% a buy")
    print("    by time of day: " + "; ".join(cells))
    # the day's mean result: more spread than independent buys give?
    means = np.array([x[di == i].mean() for i in range(len(days))])
    obs_v = float(np.var(means))
    perm_v = np.array([np.var([q[di == i].mean() for i in range(len(days))])
                       for q in (rng.permutation(x) for _ in range(1000))])
    print(f"    the day's mean a buy: sd {np.sqrt(obs_v):.1f} points across days (independent buys would give "
          f"{np.sqrt(perm_v.mean()):.1f}; permutation p {np.mean(perm_v >= obs_v):.2f})")
    # does a bad hour foretell the next? the hourly mean against the next hour's, same day, 3+ buys each
    hk = [f"{b.day} {b.hour:02d}" for b in buys]
    hours_all = sorted(set(hk))
    ha = np.array([hours_all.index(k) for k in hk])
    n_a = np.bincount(ha)
    pairs = [(i, i + 1) for i in range(len(hours_all) - 1)
             if hours_all[i][:10] == hours_all[i + 1][:10] and int(hours_all[i][11:]) + 1 == int(hours_all[i + 1][11:])
             and n_a[i] >= 3 and n_a[i + 1] >= 3]

    def hour_r(q):
        mh = np.bincount(ha, weights=q) / n_a
        return np.corrcoef([mh[i] for i, _ in pairs], [mh[k] for _, k in pairs])[0, 1]

    r_h = hour_r(x)
    perm_h = np.array([hour_r(rng.permutation(x)) for _ in range(1000)])
    print(f"    within the day: an hour's mean against the next hour's ({len(pairs)} pairs) r {r_h:+.2f} (permutation "
          f"p {np.mean(np.abs(perm_h) >= abs(r_h)):.2f}): no measurable persistence inside a day, so a day-wide "
          f"effect is an assumption the clustering above allows, not one F proves")
    return rho


def mean_uncertainty(buys: list[Buy], x: np.ndarray, model, rng, label: str) -> None:
    n = len(x)
    se = x.std(ddof=1) / np.sqrt(n)
    boot = np.array([x[rng.integers(0, n, n)].mean() for _ in range(BOOT)])
    days = sorted({b.day for b in buys})
    di = np.array([days.index(b.day) for b in buys])
    sums = np.array([x[di == i].sum() for i in range(len(days))])
    cnts = np.array([(di == i).sum() for i in range(len(days))])
    pick = rng.integers(0, len(days), (BOOT, len(days)))
    dboot = sums[pick].sum(1) / cnts[pick].sum(1)
    sim = np.array([model.draw(n, rng)[0].mean() for _ in range(2000)])
    print(f"  {label}: mean {x.mean():+.2f}% a buy; t-interval +-{1.96 * se:.1f} [{x.mean() - 1.96 * se:+.1f}, "
          f"{x.mean() + 1.96 * se:+.1f}]; buys resampled [{np.percentile(boot, 2.5):+.1f}, "
          f"{np.percentile(boot, 97.5):+.1f}]; whole days resampled [{np.percentile(dboot, 2.5):+.1f}, "
          f"{np.percentile(dboot, 97.5):+.1f}] (at or below 0 in {np.mean(dboot <= 0):.0%}); the fitted model's own "
          f"spread at {n} buys [{np.percentile(sim, 2.5):+.1f}, {np.percentile(sim, 97.5):+.1f}]")
    # where the spread comes from: the count of jackpots, their sizes, the body
    j = x >= JACKPOT
    p, body, tail = j.mean(), x[~j], x[j]
    var_count = p * (1 - p) * (tail.mean() - body.mean()) ** 2
    var_tail = p * tail.var()
    var_body = (1 - p) * body.var()
    tot = var_count + var_tail + var_body
    need = (1.96 * np.sqrt(tot) / 2) ** 2
    widen = (np.percentile(dboot, 97.5) - np.percentile(dboot, 2.5)) / (np.percentile(boot, 97.5)
                                                                        - np.percentile(boot, 2.5))
    print(f"    the variance of one buy ({np.sqrt(tot):.0f} points sd): {var_count / tot:.0%} from whether it is a "
          f"jackpot, {var_tail / tot:.0%} from the jackpot's size, {var_body / tot:.0%} from the body; a +-2 point "
          f"interval needs ~{int(need):,} independent buys (~{need / (n / len(days)) / 30:.0f} months at F's rate); "
          f"the day clustering widens the day-block interval over the buy one by {widen:.2f}x")



# --------------------------------------------------------------------------------------------- 2. the model

FLOOR_PCT = -100.3   # a result can't lose more than the stake and the fixed fees (the reserve is 1.0046 stakes)


@dataclass
class TailModel:
    """A buy: with probability p a jackpot (U + GPD(xi, sigma), capped), else a body buy resampled from F. A day has
    its own jackpot rate (beta-binomial, correlation rho) and its own multiplier on every gross result (lognormal,
    sigma tau, mean 1): the day clustering and the day-to-day swing F shows, both calibrated on F."""
    xi: float
    sigma: float
    p: float
    body: np.ndarray        # results under U, in %
    body_hold: np.ndarray
    tail_hold: np.ndarray
    counts: np.ndarray      # buys a day on F's whole days
    hours: np.ndarray       # the buys' hours
    rho: float = 0.0
    tau: float = 0.0

    @property
    def tail_mean(self) -> float:
        return U + self.sigma / (1 - self.xi) - self._cap_loss()

    def _cap_loss(self) -> float:
        z = CAP_PCT - U
        surv = (1 + self.xi * z / self.sigma) ** (-1 / self.xi)
        return surv * (self.sigma + self.xi * z) / (1 - self.xi)   # E[(X - cap)+] of the GPD

    def mean(self, p: float | None = None) -> float:
        p = self.p if p is None else p
        return (1 - p) * self.body.mean() + p * self.tail_mean

    def p_for(self, target: float) -> float:
        """The jackpot rate at which a buy makes `target` % on average."""
        return max(0.001, (target - self.body.mean()) / (self.tail_mean - self.body.mean()))

    def draw(self, n: int, rng, p: float | None = None, shift: float = 0.0, p_by: np.ndarray | None = None,
             mult: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """(results in %, holds in s, jackpot flags) for n buys; `p_by` a rate per buy, `mult` a gross multiplier."""
        pe = p_by if p_by is not None else np.full(n, self.p if p is None else p)
        jack = rng.random(n) < pe
        res, hold = np.empty(n), np.empty(n)
        bi = rng.integers(0, len(self.body), n)
        res[~jack] = self.body[bi[~jack]]
        hold[~jack] = self.body_hold[bi[~jack]]
        k = int(jack.sum())
        res[jack] = U + stats.genpareto.rvs(self.xi, 0, self.sigma, size=k, random_state=rng)
        hold[jack] = self.tail_hold[rng.integers(0, len(self.tail_hold), k)]
        if mult is not None:
            res = ((1 + res / 100) * mult - 1) * 100
        return np.clip(res + shift, FLOOR_PCT, CAP_PCT), hold, jack

    def day_effects(self, rng, n_days: int, p: float) -> tuple[np.ndarray, np.ndarray]:
        """(the jackpot rate a day, the gross multiplier a day)."""
        if self.rho > 0:
            a = p * (1 - self.rho) / self.rho
            pd = rng.beta(a, a * (1 - p) / p, n_days)
        else:
            pd = np.full(n_days, p)
        m = np.exp(rng.normal(0, self.tau, n_days) - self.tau ** 2 / 2) if self.tau > 0 else np.ones(n_days)
        return pd, m

    def day_counts(self, rng, n: int, scale: float = 1.0) -> np.ndarray:
        return np.maximum(1, np.round(self.counts[rng.integers(0, len(self.counts), n)] * scale)).astype(int)

    def run(self, rng, n_days: int, p: float, rate_scale: float = 1.0, shift: float = 0.0,
            day_fx: bool = True) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """n_days of buys: (results, holds, jackpot flags, each buy's day, buys a day)."""
        counts = self.day_counts(rng, n_days, rate_scale)
        day_of = np.repeat(np.arange(n_days), counts)
        if day_fx:
            pd, m = self.day_effects(rng, n_days, p)
        else:
            pd, m = np.full(n_days, p), np.ones(n_days)
        res, hold, jack = self.draw(len(day_of), rng, p_by=pd[day_of], shift=shift, mult=m[day_of])
        return res, hold, jack, day_of, counts


def fit_model(buys: list[Buy], x: np.ndarray, fit: dict) -> TailModel:
    xi, sig, _ = fit[U]
    j = x >= JACKPOT
    holds = np.array([b.hold for b in buys])
    days = sorted({b.day for b in buys})
    counts = np.array([sum(1 for b in buys if b.day == d) for d in days])
    return TailModel(xi, sig, float(j.mean()), x[~j], holds[~j], holds[j], counts, np.array([b.hour for b in buys]))


def day_sums(buys: list[Buy], x: np.ndarray) -> np.ndarray:
    days = sorted({b.day for b in buys})
    return np.array([x[np.array([b.day == d for b in buys])].sum() / 100 for d in days])


def calibrate(model: TailModel, rho: float, target_sd: float, rng) -> tuple[float, float, float]:
    """Sets rho and the tau at which a simulated day's result has F's day-to-day spread (the sd of the day's stakes,
    the count variation included). Returns (tau, the independent-buy sd, the calibrated sd)."""
    model.rho, model.tau = 0.0, 0.0
    res, _, _, day_of, _ = model.run(rng, 3000, model.p)
    sd_iid = float(np.bincount(day_of, weights=res).std() / 100)
    model.rho = rho
    sd = sd_iid
    for tau in np.arange(0.0, 0.81, 0.05):
        model.tau = float(tau)
        res, _, _, day_of, _ = model.run(rng, 3000, model.p)
        sd = float(np.bincount(day_of, weights=res).std() / 100)
        if sd >= target_sd:
            break
    return model.tau, sd_iid, sd


# ------------------------------------------------------------------------------------------------ 3. droughts

def longest_zero_run(flags: np.ndarray) -> int:
    if flags.all():
        return 0
    idx = np.flatnonzero(np.concatenate([[True], flags, [True]]))
    return int(np.max(np.diff(idx)) - 1)


def droughts(model: TailModel, p: float, rng, rate_scale: float, label: str, generator: str = "model",
             x_days: list[np.ndarray] | None = None, sims: int = SIMS, day_fx: bool = True) -> dict:
    """90-day runs; `generator`: "model", "days" (F's whole days resampled, buys resampled within) or "buys"."""
    longest_b, longest_d, worst7, worst14, worst30, month, total = [], [], [], [], [], [], []
    for _ in range(sims):
        if generator == "model":
            res, _, jack, day_of, n_d = model.run(rng, TEST_DAYS, p, rate_scale, day_fx=day_fx)
        elif generator == "buys":
            n_d = model.day_counts(rng, TEST_DAYS, rate_scale)
            pool = np.concatenate(x_days)
            res = pool[rng.integers(0, len(pool), int(n_d.sum()))]
            jack = res >= JACKPOT
            day_of = np.repeat(np.arange(TEST_DAYS), n_d)
        else:
            src = rng.integers(0, len(x_days), TEST_DAYS)
            parts = [x_days[s][rng.integers(0, len(x_days[s]), len(x_days[s]))] for s in src]
            res = np.concatenate(parts)
            jack = res >= JACKPOT
            n_d = np.array([len(q) for q in parts])
            day_of = np.repeat(np.arange(TEST_DAYS), n_d)
        s_d = np.bincount(day_of, weights=res, minlength=TEST_DAYS) / 100
        j_d = np.bincount(day_of, weights=jack, minlength=TEST_DAYS)
        longest_b.append(longest_zero_run(jack))
        longest_d.append(longest_zero_run(j_d > 0))
        c = np.concatenate([[0.0], np.cumsum(s_d)])
        worst7.append((c[7:] - c[:-7]).min())
        worst14.append((c[14:] - c[:-14]).min())
        worst30.append((c[30:] - c[:-30]).min())
        month.append(c[30] < 0)
        total.append(c[-1])
    q = lambda v, k: np.percentile(v, k)  # noqa: E731
    print(f"  {label}: longest jackpot drought median {q(longest_b, 50):.0f} buys (90% {q(longest_b, 90):.0f}, "
          f"99% {q(longest_b, 99):.0f}), {q(longest_d, 50):.0f} days (90% {q(longest_d, 90):.0f}, 99% "
          f"{q(longest_d, 99):.0f}); worst 7 / 14 / 30 days: median {q(worst7, 50):+.1f} / {q(worst14, 50):+.1f} / "
          f"{q(worst30, 50):+.1f} stakes, 10% worst {q(worst7, 10):+.1f} / {q(worst14, 10):+.1f} / "
          f"{q(worst30, 10):+.1f}; a losing month {np.mean(month):.0%}; 90 days median {q(total, 50):+.1f} stakes "
          f"[{q(total, 10):+.1f}, {q(total, 90):+.1f}]")
    return {"longest_buys": np.array(longest_b), "month": float(np.mean(month))}


# -------------------------------------------------------------------------------------- 4. the certification

@dataclass
class T:
    ts: float
    entry_ts: float
    exit_ts: float
    res: float
    closed: bool = True


def day_library(model: TailModel, p: float, rng, reserve: float, n_days: int = LIBRARY, rate_scale: float = 1.0,
                shift: float = 0.0, day_fx: bool = True, pool: list[tuple] | None = None) -> dict[str, np.ndarray]:
    """n_days simulated days through certify.cohorts: (s, n, capped, violations, jackpots drawn, value turned away).
    `pool`: F's own days as [(results, holds, hours)], each simulated day one of them with its buys resampled
    (research/go_timing_study.py's generator) instead of the model."""
    d0 = day_start("2026-11-01")
    if pool is None:
        res, hold, jack, day_of, counts = model.run(rng, n_days, p, rate_scale, shift, day_fx)
        hours = model.hours[rng.integers(0, len(model.hours), len(res))]
    else:
        src = rng.integers(0, len(pool), n_days)
        picks = [rng.integers(0, len(pool[s][0]), len(pool[s][0])) for s in src]
        res = np.concatenate([pool[s][0][i] + shift for s, i in zip(src, picks)])
        hold = np.concatenate([pool[s][1][i] for s, i in zip(src, picks)])
        hours = np.concatenate([pool[s][2][i] for s, i in zip(src, picks)])
        counts = np.array([len(i) for i in picks])
        jack = res >= JACKPOT
    at = d0 + hours * 3600 + rng.random(len(res)) * 3600
    out = {k: [] for k in ("s", "n", "capped", "viol", "jack", "lost")}
    starts = np.concatenate([[0], np.cumsum(counts)])
    for k in range(n_days):
        sl = slice(starts[k], starts[k + 1])
        trades = [T(float(a), float(a), float(a + h), float(r)) for a, h, r in zip(at[sl], hold[sl], res[sl])]
        [c] = cohorts(trades, lambda t: t.res, d0 + 10 * 86400, d0, d0 + 86400, res=reserve)
        out["s"].append(c.s)
        out["n"].append(c.n)
        out["capped"].append(c.capped)
        out["viol"].append(c.violations)
        out["jack"].append(int(jack[sl].sum()))
        out["lost"].append(res[sl].sum() / 100 - c.s if c.capped else 0.0)
    return {k: np.array(v) for k, v in out.items()}


def go_vec(S: np.ndarray, N: np.ndarray, V: np.ndarray, j: int) -> tuple[np.ndarray, np.ndarray, dict]:
    """The GO rule on (sims, days) arrays: (ok by day, the score by day, the parts)."""
    sims = S.shape[0]
    m = np.mean([np.cumprod(np.maximum(0.0, 1 + 2.0 ** -k * S), axis=1) for k in BET_KS], axis=0)
    cs, cn, ca, cv = np.cumsum(S, 1), np.cumsum(N, 1), np.cumsum(N > 0, 1), np.cumsum(V, 1)

    def lagged(c):
        return c - np.concatenate([np.zeros((sims, RECENT_DAYS)), c[:, :-RECENT_DAYS]], 1)

    recent, ract = lagged(cs), lagged(ca)
    parts = {"score": m >= 1 / alpha(j), "days": ca >= MIN_DAYS, "buys": cn >= MIN_FILLS, "recent": recent > 0,
             "recent_active": ract >= RECENT_MIN_ACTIVE, "bound": cv == 0}
    ok = np.logical_and.reduce(list(parts.values()))
    return ok, m, parts


def check_against_certify(S, N, V, j: int, rng, k: int = 25) -> None:
    """The vectorised rule against certify.first_go_day (go_check on every prefix) on k sampled tests."""
    ok = go_vec(S, N, V, j)[0]
    test = {"j": j, "start": day_start("2026-11-01"), "policy": "sim"}
    for i in rng.choice(S.shape[0], min(k, S.shape[0]), replace=False):
        days = [Cohort(day_name(test["start"] + d * 86400), int(N[i, d]), float(S[i, d]), 0, 0, int(V[i, d]))
                for d in range(S.shape[1])]
        first = first_go_day(days, test)
        mine = day_name(test["start"] + int(ok[i].argmax()) * 86400) if ok[i].any() else None
        assert first == mine, (first, mine)
        mine_score = np.mean([np.prod(np.maximum(0.0, 1 + 2.0 ** -k_ * S[i])) for k_ in BET_KS])
        assert abs(score(days) - mine_score) < 1e-9 * max(1.0, mine_score)


def run_tests(lib: dict, rng, j: int, sims: int = SIMS, days: int = TEST_DAYS) -> dict:
    pick = rng.integers(0, len(lib["s"]), (sims, days))
    S, N, V = lib["s"][pick], lib["n"][pick], lib["viol"][pick]
    ok, m, parts = go_vec(S, N, V, j)
    first = np.where(ok.any(1), ok.argmax(1) + 1, days + 1)
    bar = np.where(parts["score"].any(1), parts["score"].argmax(1) + 1, days + 1)
    return {"first": first, "bar": bar, "ok": ok, "parts": parts, "S": S, "N": N, "V": V, "m": m}


def go_cells(lib: dict, rng, sims: int = SIMS) -> tuple[list[str], dict]:
    cells, res = [], {}
    for j in (1, 2, 3):
        r = run_tests(lib, rng, j, sims)
        done = r["first"] <= TEST_DAYS
        med = f"{int(np.median(r['first'][done]))}" if done.any() else "-"
        cells.append(f"{np.mean(r['first'] <= 30):.0%} / {np.mean(r['first'] <= 60):.0%} / {np.mean(done):.1%} "
                     f"({med})")
        res[j] = r
    return cells, res


def lib_line(label: str, edge: float, p: float, lib: dict) -> str:
    return (f"  {label:36} {edge:+5.1f}% {p:8.1%} {lib['s'].mean():+5.2f} sd {lib['s'].std():4.1f} "
            f"{lib['capped'].mean():7.2f}  ")


def certification(look: TailModel, look_buys: list[Buy], reserve: float, rng) -> dict:
    print(f"  the library: {LIBRARY_MAIN} days a scenario through certify.cohorts (reserve {reserve:.4f} stakes a "
          f"buy, loss budget {STAKE_CAP:g} stakes a day; its mean day result is known to about +-"
          f"{7 / np.sqrt(LIBRARY_MAIN):.2f} stakes, which at +3% a buy moves GO by about +-1.5 points; the other "
          f"generators' rows use {LIBRARY}); {SIMS} tests of {TEST_DAYS} days each; GO needs 1/alpha_j = "
          + ", ".join(f"{1 / alpha(j):.0f} (test {j})" for j in (1, 2, 3)))
    edges = {"F's edge (LOOK, audited)": look.mean(), "F at book costs (-3 points)": look.mean() - 3.0,
             "half of F's": look.mean() / 2, "+4% (the ALL population's level)": 4.0, "+3% (the sceptical plan)": 3.0,
             "+2%": 2.0, "zero edge": 0.0, "-1% a buy": -1.0}
    out = {}
    print(f"\n  {'scenario (the calibrated model)':36} {'a buy':>6} {'jackpots':>8} {'a day':>13} {'capped':>7}  "
          f"GO by 30 / 60 / 90 days (median day): test 1 | test 2 | test 3")
    for label, edge in edges.items():
        p = look.p_for(edge)
        lib = day_library(look, p, rng, reserve, n_days=LIBRARY_MAIN)
        cells, res = go_cells(lib, rng)
        if label in ("F's edge (LOOK, audited)", "zero edge"):
            check_against_certify(res[1]["S"], res[1]["N"], res[1]["V"], 1, rng)
        print(lib_line(label, edge, p, lib) + " | ".join(cells))
        out[label] = (lib, res, p)
    # the generators beside it
    print("  other generators:")
    lib = day_library(look, look.p, rng, reserve, day_fx=False)
    print(lib_line("F, independent buys (no day effect)", look.mean(), look.p, lib) + " | ".join(go_cells(lib, rng)[0]))
    lib = day_library(look, look.p_for(0.0), rng, reserve, day_fx=False)
    print(lib_line("zero, independent buys", 0.0, look.p_for(0.0), lib) + " | ".join(go_cells(lib, rng)[0]))
    lib = day_library(look, look.p, rng, reserve, shift=-look.mean() / 2)
    print(lib_line("half of F by a location shift", look.mean() / 2, look.p, lib) + " | ".join(go_cells(lib, rng)[0]))
    days = sorted({b.day for b in look_buys})
    for key, costs_label, ref in (("policy", "audited", ""),
                                  ("policy_book", "book", " [go_timing_study: 86 / 76 / 70]")):
        pool = []
        for d in days:
            bb = [b for b in look_buys if b.day == d]
            pool.append((np.array([getattr(b, key) for b in bb]), np.array([b.hold for b in bb]),
                         np.array([b.hour for b in bb])))
        lib = day_library(look, look.p, rng, reserve, pool=pool)
        x = np.array([getattr(b, key) for b in look_buys])
        print(lib_line(f"F's days resampled, {costs_label} costs", x.mean(), float(np.mean(x >= JACKPOT)), lib)
              + " | ".join(go_cells(lib, rng)[0]) + ref)
        if key == "policy_book":   # edge_forecast_study's rows: the same days shifted to +6 and +4 a buy
            for target, ref2 in ((6.0, " [edge_forecast_study: test 2 32%, test 3 30%]"),
                                 (4.0, " [edge_forecast_study: 7%, 5%]")):
                lib = day_library(look, look.p, rng, reserve, pool=pool, shift=target - x.mean())
                print(lib_line(f"  ... shifted to {target:+.0f}% a buy", target, float(np.mean(x >= JACKPOT)), lib)
                      + " | ".join(go_cells(lib, rng)[0]) + ref2)
    print("  (resampling F's 13 days takes each day's observed sum as its truth and resamples its buys on top: the "
          "day-to-day spread is counted twice, sd 8.9 against F's 8.1; the calibrated model matches F's 8.1)")
    return out


def window_sum(S: np.ndarray, w: int) -> np.ndarray:
    c = np.cumsum(S, 1)
    return c - np.concatenate([np.zeros((S.shape[0], w)), c[:, :-w]], 1)


def window_score(S: np.ndarray, w: int) -> np.ndarray:
    comps = []
    for k in BET_KS:
        lg = np.log(np.maximum(1e-12, 1 + 2.0 ** -k * S))
        comps.append(np.exp(window_sum(lg, w)))
    return np.mean(comps, axis=0)


def rule_diagnostics(out: dict, look: TailModel, rng, reserve: float) -> None:
    """What the last-14-days rule and the loss budget do."""
    print("\n  the last-14-days rule and the loss budget, test 2 (the likely test number after the pending update):")
    for label, (lib, res, p) in out.items():
        r = res[2]
        parts, first, bar = r["parts"], r["first"], r["bar"]
        reached = bar <= TEST_DAYS
        after = np.arange(1, TEST_DAYS + 1) >= MIN_DAYS
        pass_rate = parts["recent"][:, after].mean()
        line = (f"  {label:36}: the last 14 days positive on {pass_rate:.0%} of reads from day 14; the budget turned "
                f"away {lib['capped'].mean():.2f} buys a day on {np.mean(lib['capped'] > 0):.0%} of days, worth "
                f"{lib['lost'].mean():+.3f} stakes a day")
        if reached.any():
            same = (first == bar)[reached]
            later = ((first > bar) & (first <= TEST_DAYS))[reached]
            never = (first > TEST_DAYS)[reached]
            delay = (first - bar)[reached & (first > bar) & (first <= TEST_DAYS)]
            held = r["ok"][:, -1][first <= TEST_DAYS]
            line += (f"; of the {reached.mean():.0%} of tests whose score reached the bar: GO that day "
                     f"{same.mean():.0%}, later {later.mean():.0%} (median {np.median(delay) if len(delay) else 0:.0f}"
                     f" days late), not by day 90 {never.mean():.0%}; a GO still standing at day 90 "
                     f"{held.mean() if len(held) else 0:.0%}")
        print(line)
    # the rule against a vanished edge: F's edge for 45 days, then zero
    lib_f, lib_0 = out["F's edge (LOOK, audited)"][0], out["zero edge"][0]
    pick = rng.integers(0, min(len(lib_f["s"]), len(lib_0["s"])), (SIMS, TEST_DAYS))
    before = np.arange(TEST_DAYS) < 45
    S = np.where(before, lib_f["s"][pick], lib_0["s"][pick])
    N = np.where(before, lib_f["n"][pick], lib_0["n"][pick])
    ok, m, parts = go_vec(S, N, np.zeros_like(N), 2)
    late = np.arange(TEST_DAYS) >= 60    # reads 15+ days after the edge vanished
    later = np.arange(TEST_DAYS) >= 75   # 30+ days after
    print(f"  an edge that vanished at day 45 (F's edge, then zero): from day 60 the score is past test 2's bar on "
          f"{(m[:, late] >= 1 / alpha(2)).mean():.0%} of reads and the last-14-days rule still passes "
          f"{parts['recent'][:, late].mean():.0%} of them: GO on {ok[:, late].mean():.0%} of reads, "
          f"{np.mean(ok[:, late].any(1)):.0%} of tests; from day 75: GO on {ok[:, later].mean():.0%} of reads")
    print("  alternatives (the rule's pass rate when the edge is real at F's level / half / +4% / +3%, and when it "
          "vanished 15+ / 30+ days ago):")
    rules = {}
    for w in (14, 28):
        rules[f"the last {w} days positive"] = lambda S_, N_, w=w: window_sum(S_, w) > 0
        for c in (1.0, 2.0):
            rules[f"the last {w} days' own mixture score >= {c:g}"] = (lambda S_, N_, w=w, c=c:
                                                                       window_score(S_, w) >= c)
    rules["the last 28 days' mean a buy >= half the test's mean a buy"] = (
        lambda S_, N_: window_sum(S_, 28) / np.maximum(1, window_sum(N_, 28))
        >= 0.5 * np.cumsum(S_, 1) / np.maximum(1, np.cumsum(N_, 1)))
    cols = [(out[k][1][2]["S"], out[k][1][2]["N"]) for k in ("F's edge (LOOK, audited)", "half of F's",
                                                           "+4% (the ALL population's level)",
                                                           "+3% (the sceptical plan)")]
    for name, rule in rules.items():
        vals = [rule(S_, N_)[:, 28:].mean() for S_, N_ in cols]
        gone = rule(S, N)
        print(f"    {name:62}: " + " / ".join(f"{v:.0%}" for v in vals) + f"; vanished {gone[:, late].mean():.0%} / "
              f"{gone[:, later].mean():.0%}")
    # a streaky zero-mean world: good and bad stretches (the null the test excludes by design)
    for level in (look.mean(), 4.0):
        good = day_library(look, look.p_for(level), rng, reserve, n_days=LIBRARY // 3)
        bad = day_library(look, look.p_for(-level), rng, reserve, n_days=LIBRARY // 3)
        cells = []
        for stay in (0.8, 0.95):
            state = np.zeros((SIMS, TEST_DAYS), bool)
            state[:, 0] = rng.random(SIMS) < 0.5
            flip = rng.random((SIMS, TEST_DAYS)) > stay
            for d in range(1, TEST_DAYS):
                state[:, d] = np.where(flip[:, d], ~state[:, d - 1], state[:, d - 1])
            pg = rng.integers(0, LIBRARY // 3, (SIMS, TEST_DAYS))
            S = np.where(state, good["s"][pg], bad["s"][pg])
            N = np.where(state, good["n"][pg], bad["n"][pg])
            cells.append(f"stretches that stay with probability {stay:.2f} a day: " + ", ".join(
                f"test {j} GO by day 90 {np.mean(go_vec(S, N, np.zeros_like(N), j)[0].any(1)):.1%}" for j in (1, 2)))
        print(f"  a streaky zero-mean world (days at +{level:.0f}% or -{level:.0f}% a buy, long-run mean 0): "
              + "; ".join(cells) + f" (alpha {alpha(1):.1%} / {alpha(2):.1%})")


def buys_per_day_for_go(look: TailModel, reserve: float, rng) -> None:
    print("\n  more buys a day at the same edge (+4% a buy): GO by day 90, tests 1 / 2 / 3; buys the budget turns away")
    for scale in (1.0, 1.5, 2.0):
        lib = day_library(look, look.p_for(4.0), rng, reserve, n_days=LIBRARY // 2, rate_scale=scale)
        cells = [f"{np.mean(run_tests(lib, rng, j, sims=SIMS // 2)['first'] <= TEST_DAYS):.0%}" for j in (1, 2, 3)]
        print(f"    {lib['n'].mean():.0f} buys a day: " + " / ".join(cells) + f"; capped {lib['capped'].mean():.2f} "
              f"a day ({lib['lost'].mean():+.3f} stakes a day)")


# ----------------------------------------------------------------------------------------------- 5. sizing

def growth(R: np.ndarray, f: np.ndarray) -> np.ndarray:
    """E[log(1 + f R)] for each f (R as fractions)."""
    return np.array([np.mean(np.log1p(fi * R)) for fi in f])


def kelly(R: np.ndarray, grid: np.ndarray) -> tuple[float, float]:
    g = growth(R, grid)
    i = int(g.argmax())
    return float(grid[i]), float(g[i])


def sizing(buys: list[Buy], x: np.ndarray, model: TailModel, rng, per_day: float, label: str) -> None:
    grid = np.arange(0.0, 0.301, 0.0025)
    R = x / 100
    f_star, g_star = kelly(R, grid)
    g_at = {f: growth(R, np.array([f]))[0] for f in (0.01, 0.02, 0.05, 0.10)}
    print(f"  {label}: growth-best stake {f_star:.1%} of the bankroll (growth {g_star * 100:.2f}% a buy, "
          f"{g_star * per_day * 100:.1f}% a day at {per_day:.0f} buys); half Kelly {f_star / 2:.1%}, quarter "
          f"{f_star / 4:.1%}; growth at 1 / 2 / 5 / 10%: " + ", ".join(f"{v * 100:+.2f}%" for v in g_at.values())
          + " a buy")
    days = sorted({b.day for b in buys})
    di = np.array([days.index(b.day) for b in buys])
    gs, fs = [], []
    for _ in range(600):
        pick = rng.integers(0, len(days), len(days))
        Rb = np.concatenate([R[di == i] for i in pick])
        g = growth(Rb, grid)
        gs.append(g)
        fs.append(grid[g.argmax()])
    gs, fs = np.array(gs), np.array(fs)
    avg = gs.mean(0)
    print(f"    F's days resampled: each world's own optimum 10 / 50 / 90%: {np.percentile(fs, 10):.1%} / "
          f"{np.percentile(fs, 50):.1%} / {np.percentile(fs, 90):.1%} (0 in {np.mean(fs == 0):.0%} of worlds); the "
          f"stake that maximises the growth averaged over the worlds {grid[avg.argmax()]:.1%} (average growth "
          f"{avg.max() * 100:+.2f}% a buy)")
    cells = []
    for edge in (4.0, 3.0, 2.0, 1.0):
        Rm = model.draw(200_000, rng, model.p_for(edge))[0] / 100
        f_m, g_m = kelly(Rm, grid)
        cells.append(f"+{edge:.0f}%: best {f_m:.1%} (growth {g_m * 100:.2f}% a buy), half {f_m / 2:.1%}")
    print("    the model at a planning edge of " + "; ".join(cells))
    # the edge drawn from the sceptical forecast (research/EDGE_TEST.md: +2.8 points, 90% range -5.3 to +10.8)
    coarse = np.arange(0.0, 0.201, 0.005)
    edges = rng.normal(2.8, 4.9, 150)
    gs = np.array([growth(model.draw(10_000, rng, model.p_for(e))[0] / 100, coarse) for e in edges])
    avg = gs.mean(0)
    print(f"    the edge drawn from the sceptical forecast (mean +2.8, sd 4.9 points; {np.mean(edges <= 0):.0%} at or "
          f"below 0): the stake with the best average growth {coarse[avg.argmax()]:.1%} ({avg.max() * 100:+.3f}% a "
          f"buy); at 1 / 2 / 5%: " + ", ".join(f"{avg[np.abs(coarse - f).argmin()] * 100:+.3f}%"
                                              for f in (0.01, 0.02, 0.05)))


def live_paths(model: TailModel, p: float, rng, per_day: float, days: int, bankroll: float, stake: float,
               compound: bool = False, rules: bool = True, sims: int = SIMS, day_fx: bool = True) -> dict:
    """30-day paths at a fixed stake, or compounding (a fixed fraction of equity, raised to the 0.05 SOL minimum as
    paper does; `under_min` counts the trades real money's rule would skip instead) with real money's rules: the 8%
    daily loss limit, 3 limit days in 7 pause 3 days; the kill switch is reported as the chance the drawdown
    reaches 25% or 30% (where it would stop), not applied."""
    eq = np.full(sims, bankroll)
    peak = eq.copy()
    maxdd = np.zeros(sims)
    frac = stake / bankroll
    halted = np.zeros(sims, int)
    limit_days = np.zeros((sims, days), bool)
    under_min = np.zeros(sims, int)
    ruined = np.zeros(sims, bool)
    trades = np.zeros(sims, int)
    counts = model.day_counts(rng, days, per_day / model.counts.mean())
    if day_fx:
        pd, m = model.day_effects(rng, sims * days, p)        # each path its own days
        pd, m = pd.reshape(sims, days), m.reshape(sims, days)
    else:
        pd, m = np.full((sims, days), p), np.ones((sims, days))
    for d in range(days):
        day_start_eq = eq.copy()
        active = halted == 0
        halted = np.maximum(0, halted - 1)
        day_done = ~active
        for _ in range(int(counts[d])):
            size = np.maximum(MIN_STAKE_SOL, frac * eq) if compound else np.full(sims, stake)
            can = (~day_done) & (~ruined) & (eq - size >= RESERVE_SOL)
            if compound:
                under_min += can & (frac * eq < MIN_STAKE_SOL)
            r = model.draw(sims, rng, p_by=pd[:, d], mult=m[:, d])[0] / 100
            eq = np.where(can, eq + size * r, eq)
            trades += can
            peak = np.maximum(peak, eq)
            maxdd = np.maximum(maxdd, 1 - eq / peak)
            ruined |= eq < (MIN_STAKE_SOL if compound else stake) + RESERVE_SOL
            if rules:
                hit = can & (eq <= day_start_eq * (1 - DAILY_LIMIT))
                day_done |= hit
                limit_days[:, d] |= hit
        if rules:
            recent = limit_days[:, max(0, d - WEEKLY_WINDOW + 1):d + 1].sum(1)
            fire = limit_days[:, d] & (recent >= WEEKLY_HITS)
            halted = np.where(fire, WEEKLY_PAUSE, halted)
            limit_days[fire, :d + 1] = False
    return {"end": eq, "dd": maxdd, "ruined": ruined, "under_min": under_min / np.maximum(1, trades),
            "trades": trades, "limit_days": limit_days.sum(1)}


def drawdown_table(model: TailModel, rng, per_day: float, edges: dict[str, float]) -> None:
    print(f"\n  30 days at {per_day:.0f} buys a day (the live bot's 2 slots), real money's rules on (the 8% daily "
          f"loss limit, the weekly pause); the kill switch's trip chance at 25% / 30% from the peak; 'ruin' = too "
          f"little left to trade; 'below' = ending under the start; compounding = the stake a fixed share of equity "
          f"(raised to 0.05 SOL as paper does; 'skip' = the trades real money's minimum would skip instead)")
    print(f"  {'edge':10} {'bankroll':>8} {'stake':>6} {'% a buy':>7} | fixed stake: dd>=25% / 30%  ruin  below  "
          f"median end (10% worst)  limit days | compounding: dd>=25% / 30%  skip  below  median end")
    for label, edge in edges.items():
        p = model.p_for(edge)
        for bankroll in (1.0, 3.0, 5.0, 10.0):
            for stake in (0.05, 0.10):
                a = live_paths(model, p, rng, per_day, 30, bankroll, stake, sims=SIMS // 2)
                b = live_paths(model, p, rng, per_day, 30, bankroll, stake, compound=True, sims=SIMS // 2)
                print(f"  {label:10} {bankroll:8.0f} {stake:6.2f} {stake / bankroll:7.1%} | "
                      f"{np.mean(a['dd'] >= 0.25):5.0%} / {np.mean(a['dd'] >= 0.30):4.0%}  {np.mean(a['ruined']):4.0%}"
                      f"  {np.mean(a['end'] < bankroll):4.0%}  {np.median(a['end']) / bankroll:5.2f}x "
                      f"({np.percentile(a['end'], 10) / bankroll:4.2f})   {a['limit_days'].mean():5.1f}     | "
                      f"{np.mean(b['dd'] >= 0.25):5.0%} / {np.mean(b['dd'] >= 0.30):4.0%}  {b['under_min'].mean():4.0%}"
                      f"  {np.mean(b['end'] < bankroll):4.0%}  {np.median(b['end']) / bankroll:5.2f}x")
    print("  what the daily loss limit and the weekly pause do (the day-wide effect makes a day's bad start foretell "
          "its end, which F can't confirm: both ways shown):")
    for edge in (4.0, 0.0):
        p = model.p_for(edge)
        for bankroll, stake in ((1.0, 0.05), (5.0, 0.05)):
            for day_fx in (True, False):
                cells = []
                for rules in (True, False):
                    a = live_paths(model, p, rng, per_day, 30, bankroll, stake, rules=rules, sims=SIMS // 2,
                                   day_fx=day_fx)
                    cells.append(f"rules {'on' if rules else 'off'}: dd>=30% {np.mean(a['dd'] >= 0.30):.0%}, trades "
                                 f"{a['trades'].mean():.0f}, median end {np.median(a['end']):.2f} SOL (10% worst "
                                 f"{np.percentile(a['end'], 10):.2f}), below the start "
                                 f"{np.mean(a['end'] < bankroll):.0%}")
                print(f"  {edge:+.0f}%, {bankroll:.0f} SOL at {stake} ({stake / bankroll:.0%}), "
                      f"{'day-wide effect' if day_fx else 'independent buys'}: " + "; ".join(cells))


def first_stage(model: TailModel, rng, per_day_one_slot: float, edges: dict[str, float]) -> None:
    print(f"\n  the first live stage as proposed (0.05 SOL, one slot ~{per_day_one_slot:.0f} buys a day, "
          f"{STAGE_TRIPS} round trips or {STAGE_DAYS} days, the day paused at {STAGE_DAY_LOSS} SOL lost, ended at "
          f"{STAGE_END_LOSS} SOL lost or down from the peak = {STAGE_END_LOSS / STAGE_STAKE:.0f} stakes):")
    for label, edge in list(edges.items()) + [("+4%, independent buys", 4.0)]:
        p = model.p_for(edge)
        ended, trips, profit, pnl = [], [], [], []
        for _ in range(SIMS):
            counts = model.day_counts(rng, STAGE_DAYS, per_day_one_slot / model.counts.mean())
            if label.endswith("independent buys"):
                pd, m = np.full(STAGE_DAYS, p), np.ones(STAGE_DAYS)
            else:
                pd, m = model.day_effects(rng, STAGE_DAYS, p)
            eq = peak = 0.0
            n = 0
            stop = False
            for d in range(STAGE_DAYS):
                day0 = eq
                k = int(counts[d])
                res = model.draw(k, rng, p_by=np.full(k, pd[d]), mult=np.full(k, m[d]))[0] / 100 * STAGE_STAKE
                for r in res:
                    eq += r
                    n += 1
                    peak = max(peak, eq)
                    if eq <= -STAGE_END_LOSS or peak - eq >= STAGE_END_LOSS:
                        stop = True
                        break
                    if n >= STAGE_TRIPS or day0 - eq >= STAGE_DAY_LOSS:
                        break
                if stop or n >= STAGE_TRIPS:
                    break
            ended.append(stop)
            trips.append(n)
            profit.append(eq > 0)
            pnl.append(eq)
        trips, ended = np.array(trips), np.array(ended)
        at = np.median(trips[ended]) if ended.any() else 0
        print(f"    {label:22}: ended by the loss rule {ended.mean():.0%} (after a median {at:.0f} round trips), "
              f"reached {STAGE_TRIPS} round trips {np.mean(trips >= STAGE_TRIPS):.0%}, ended in profit "
              f"{np.mean(profit):.0%}, median result {np.median(pnl):+.3f} SOL [{np.percentile(pnl, 10):+.3f}, "
              f"{np.percentile(pnl, 90):+.3f}]")


# ----------------------------------------------------------------------------------------------- 6. levers

def slot_replay(buys: list[Buy], slots: int | None) -> list[Buy]:
    held: list[float] = []
    out = []
    for b in buys:
        held = [e for e in held if e > b.ts]
        if slots is None or len(held) < slots:
            held.append(b.exit)
            out.append(b)
    return out


def levers(all_buys: list[Buy], look: list[Buy], m: TailModel, costs: dict, go_table: dict) -> None:
    x_look = np.array([b.policy for b in look])
    x_all = np.array([b.fixed for b in all_buys])
    days = len(WHOLE_DAYS)
    per_day = len(look) / days
    print(f"  the unit: at {per_day:.0f} LOOK buys a day, +1 point a buy = {per_day * 0.01:.2f} stakes a day = "
          f"{per_day * 0.01 * 0.05 * 30:.2f} SOL a month at 0.05 SOL stakes ({per_day * 0.01 * 0.1 * 30:.2f} at 0.1)")
    print(f"  1. a jackpot predictor: a jackpot is worth {m.tail_mean:+.0f}% against the body's {m.body.mean():+.1f}%, "
          f"so +1 jackpot per 100 buys = {(m.tail_mean - m.body.mean()) / 100:+.2f} points a buy. A predictor that "
          f"skips the half of buys with the lower jackpot chance keeps a share q of the jackpots: q 60% = "
          f"{lever_predictor(m, 0.6):+.1f} points a buy on the kept half, 70% = {lever_predictor(m, 0.7):+.1f}, 80% = "
          f"{lever_predictor(m, 0.8):+.1f} (and halves the buys a day, so the stakes a day gain only past q ~"
          f"{lever_breakeven(m):.0%}); nothing visible at the buy has shown that (Ideas #188, #248)")
    ng = ~np.array([b.grad for b in look])
    print(f"  2. a never-graduate filter: the LOOK never-graduates ({ng.mean():.0%} of buys at "
          f"{x_look[ng].mean():+.0f}%) cost {-x_look[ng].sum() / len(x_look):.1f} points a buy: a perfect skip is "
          f"worth that, M's forward estimate +1.4 (Ideas #336); skipping them keeps every jackpot")
    print("  3. exits (F's recorded exit variants, ALL population, audited costs; the fixed 300 s sale and the bot's "
          "hybrid for reference):")
    print(f"     {'exit':26} {'a buy':>7} {'stakes':>7} {'jackpots':>8} {'jackpot stakes':>14}")
    rows = [("300 s sale (FIXED)", x_all), ("the hybrid (POLICY)", np.array([b.policy for b in all_buys]))]
    for name in EXIT_VARIANTS:
        v = np.array([b.variants[name] for b in all_buys if name in b.variants])
        if len(v) >= len(all_buys) * 0.9:
            rows.append((name, v))
    for name, v in rows:
        print(f"     {name:26} {v.mean():+7.2f} {v.sum() / 100:+7.1f} {int((v >= JACKPOT).sum()):8} "
              f"{v[v >= JACKPOT].sum() / 100:+14.1f}")
    for slots in (1, 2, 3, None):
        t = slot_replay(look, slots)
        xs = np.array([b.policy for b in t])
        print(f"  4. slots: {slots or 'unlimited'} -> {len(t) / days:.0f} of {per_day:.0f} LOOK buys a day "
              f"({len(t) / len(look):.0%}), {xs.mean():+.1f}% a buy, {xs.sum() / 100 / days:+.2f} stakes a day")
    real, book = costs["real"], costs["book"]
    fixed_look, book_look = np.array([b.fixed for b in look]), np.array([b.book for b in look])
    print(f"  5. costs: the audited round trip {real.round_trip_pct:.1f}% against the book's "
          f"{book.round_trip_pct:.1f}%: {fixed_look.mean() - book_look.mean():+.1f} points a buy on LOOK (the fixed "
          f"sale: book {book_look.mean():+.1f}%, audited {fixed_look.mean():+.1f}%); fixed fees by stake: "
          + ", ".join(f"{s} SOL {fixed_fee_pct(costs['cfg'], s):.2f}%" for s in (0.02, 0.05, 0.1, 0.2))
          + "; each point of cost is a point of edge on every buy")
    print("  6. what the edge is worth in the certification (test 2, GO by day 90, from the table): "
          + "; ".join(f"{lbl.split(' (')[0]} {np.mean(res[2]['first'] <= TEST_DAYS):.0%}"
                      for lbl, (_, res, _) in go_table.items()))


def lever_predictor(m: TailModel, q: float) -> float:
    """Keep half the buys holding a share q of the jackpots: the kept half's mean a buy."""
    p_kept = 2 * q * m.p
    return (1 - p_kept) * m.body.mean() + p_kept * m.tail_mean


def lever_breakeven(m: TailModel) -> float:
    """The share of jackpots the kept half must hold for the stakes a day to stay the same: half the buys at
    (1 - 2qp) body + 2qp tail equals all of them at (1 - p) body + p tail, so q = 1 + body / (2 p (tail - body))."""
    return 1 + m.body.mean() / (2 * m.p * (m.tail_mean - m.body.mean()))


def fixed_fee_pct(cfg, size_sol: float) -> float:
    from memebot.risk.costs import CostModel
    from memebot.strategy.boost import SideCosts

    return SideCosts.realistic(CostModel(cfg.execution), size_sol).fixed_pct


# -------------------------------------------------------------------------------------------------- main

def main() -> None:
    t0 = time.time()
    rng = np.random.default_rng(SEED)
    buys, costs = load()
    look = [b for b in buys if b.look]
    pops = {"ALL/FIXED": (buys, np.array([b.fixed for b in buys])),
            "ALL/POLICY": (buys, np.array([b.policy for b in buys])),
            "LOOK/POLICY": (look, np.array([b.policy for b in look]))}
    from memebot.strategy.certify import reserve as reserve_of

    reserve = 1 + (costs["book"].fixed_pct + costs["book"].extra_sell_pct) / 100
    assert abs(reserve - reserve_of(type("B", (), {"costs": costs["book"]})())) < 1e-12

    print(f"F: {len(buys)} daytime rule buys on {len(WHOLE_DAYS)} whole days (Oct 2-14), {len(look)} the bot's look "
          f"could buy; audited costs {costs['real'].round_trip_pct:.1f}% a round trip (book "
          f"{costs['book'].round_trip_pct:.1f}%)")
    print("\n== 1. THE TAIL")
    for k, (bb, x) in pops.items():
        describe(x, np.array([b.grad for b in bb]), k)
    fits, models = {}, {}
    for k, (bb, x) in pops.items():
        print(f"\n  GPD fits, {k}:")
        fits[k] = tail_table(x, rng)
        models[k] = fit_model(bb, x, fits[k])
    print("\n  day clustering of the jackpots:")
    rho = {}
    for k in ("ALL/FIXED", "LOOK/POLICY"):
        rho[k] = clustering(pops[k][0], pops[k][1], rng, k)
    print("\n  the mean's uncertainty (95%):")
    for k, (bb, x) in pops.items():
        mean_uncertainty(bb, x, models[k], rng, k)
    print("\n  the model (calibrated to F's day-to-day spread):")
    for k, m in models.items():
        bb, x = pops[k]
        sd_f = day_sums(bb, x).std(ddof=1)
        tau, sd_iid, sd = calibrate(m, rho.get(k, rho["ALL/FIXED"]), sd_f, rng)
        print(f"  {k}: jackpot rate {m.p:.1%}, body {m.body.mean():+.1f}%, a jackpot {m.tail_mean:+.0f}% (xi "
              f"{m.xi:.2f}, sigma {m.sigma:.0f}): mean {m.mean():+.2f}% (F {x.mean():+.2f}); zero edge at a jackpot "
              f"rate of {m.p_for(0.0):.1%}, half of F's at {m.p_for(m.mean() / 2):.1%}; {m.counts.mean():.0f} buys a "
              f"day; a day's result sd {sd_f:.1f} stakes on F, {sd_iid:.1f} with independent buys, {sd:.1f} with "
              f"the day clustering (rho {m.rho:.3f}) and a day multiplier of sigma {m.tau:.2f}")

    print("\n== 2. DROUGHTS (90-day runs; the model with its day effects)")
    for k in ("ALL/FIXED", "LOOK/POLICY"):
        m = models[k]
        bb, x = pops[k]
        days = sorted({b.day for b in bb})
        x_days = [x[np.array([b.day == d for b in bb])] for d in days]
        print(f"  {k} at {m.counts.mean():.0f} buys a day:")
        for label, edge in (("F's edge", m.mean()), ("half", m.mean() / 2), ("zero", 0.0)):
            droughts(m, m.p_for(edge), rng, 1.0, f"    model, {label} ({edge:+.1f}% a buy)")
        droughts(m, m.p, rng, 1.0, "    model, F's edge, independent buys", day_fx=False)
        droughts(m, m.p, rng, 1.0, "    F's days resampled", generator="days", x_days=x_days)
        droughts(m, m.p, rng, 1.0, "    F's buys resampled", generator="buys", x_days=x_days)
    m = models["LOOK/POLICY"]
    print("  the live bot (2 slots, ~70% of LOOK's buys):")
    for label, edge in (("F's edge", m.mean()), ("+4%", 4.0), ("+3%", 3.0), ("zero", 0.0)):
        droughts(m, m.p_for(edge), rng, 0.7, f"    model, {label} ({edge:+.1f}% a buy)")

    print("\n== 3. THE CERTIFICATION (certify.cohorts on simulated days; the GO rule checked against certify.go_check)")
    lookm = models["LOOK/POLICY"]
    go_table = certification(lookm, look, reserve, rng)
    rule_diagnostics(go_table, lookm, rng, reserve)
    buys_per_day_for_go(lookm, reserve, rng)

    print("\n== 4. SIZING")
    taken = {s: len(slot_replay(look, s)) / len(WHOLE_DAYS) for s in (1, 2, 3)}
    print(f"  buys a day: {lookm.counts.mean():.0f} LOOK; the bot takes " + ", ".join(
        f"{v:.0f} with {s} slot{'s' if s > 1 else ''}" for s, v in taken.items()))
    sizing(look, pops["LOOK/POLICY"][1], lookm, rng, taken[2], "LOOK/POLICY (what the bot trades, F's level)")
    sizing(buys, pops["ALL/FIXED"][1], models["ALL/FIXED"], rng, taken[2] * len(buys) / len(look),
           "ALL/FIXED (the owner's 976-buy framing)")
    edges = {"F's (LOOK)": lookm.mean(), "+4%": 4.0, "zero": 0.0}
    drawdown_table(lookm, rng, taken[2], edges)
    first_stage(lookm, rng, taken[1], {**edges, "+3%": 3.0})

    print("\n== 5. LEVERS")
    levers(buys, look, lookm, costs, go_table)
    print(f"\n{time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
