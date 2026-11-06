"""Bet sizing for a jackpot-driven edge: Kelly, drawdown control, fixed stakes and when to stop (Nov 6, on F only).

research/tail_study.py fitted BOOST's jackpots (a Pareto tail of shape ~0.5: a finite mean, an infinite variance) and
recommended 0.05 SOL fixed stakes on 5-10 SOL with a 25% kill switch. This study puts that advice next to the sizing
rules of the literature and of practice (Kelly and its fractions, Kelly estimated from data, Bayesian shrunk Kelly,
drawdown-constrained sizing after Grossman-Zhou, CPPI, volatility targeting, compounding) and next to stop rules for
the strategy itself (the kill switch, a loss budget, a monitor of the edge's parts), on the tail study's own model.
The plain-English write-up is research/SIZING_FAT_TAILS_NOV06.md.

DATA (blinding): only research/shadow_oct16.csv (F, triggers Oct 2-16, already read), through tail_study.load(),
which refuses anything on or after 2026-10-17. No journal, export or paper result after that is read.

THE MODEL (tail_study's, rebuilt here with its own functions): LOOK/POLICY, what the bot's look buys under its exits,
at the audited costs. A buy is a jackpot (+100% plus a GPD, xi ~0.50, sigma ~40) with probability p, else one of F's
body buys; each day draws its own jackpot rate (beta-binomial, rho as fitted on F) and a gross multiplier (lognormal,
tau as calibrated to F's day-to-day spread). ~31 buys a day (2 slots, slot_replay on F), booked one after another at
the buy as in the tail study. The true edge a buy:
  >= 0   through the jackpot rate alone (0% = p 1.6%, +3% = 3.3%, +4.6% = 4.1%);
  < 0    the zero-edge jackpot rate and every buy 3 points worse ("the edge is gone": fewer jackpots and worse costs).
Four worlds (F cannot say how much a day's results move together, and the drawdown figures depend on it):
  day    the tail study's calibrated model (the day's jackpot rate and its gross multiplier);
  jack   the jackpot rate's day clustering only (tau 0: F shows the clustering, p 0.004-0.017);
  iid    independent buys;
  ALL    the ALL/FIXED shape (a body of -11% and many more jackpots, 0% = p 5.4%), its own clustering.
Also an edge lost through costs alone (the planned jackpot rate, every buy 3 points worse) and one that vanishes after
30 days (+3%, then -3%). Real money's rules are on unless said (the 8% daily loss limit; 3 limit days in 7 pause 3
days); the minimum stake is 0.05 SOL and 0.05 SOL stays in reserve, as risk.min_position_sol / reserve_sol. Rules that
learn (the Bayesian rule, the gate, the monitor) learn from every buy the shadow book scores, traded or not.

METHOD
  1. Kelly: the growth-best share of the bankroll at each edge (both shapes); the growth at fixed shares under each
     true edge (what over-betting costs when the edge is smaller than thought); Kelly ESTIMATED from 566 buys (F's
     size) at a true +3%: the growth of betting the estimate, half, a quarter, an eighth of it, and the Baker-McHale
     shrunk estimate; the sensitivity to the tail's shape.
  2. Ruin under these tails: the Lundberg exponent rho (E[exp(-rho S)] = 1) of one buy and of one day at a fixed
     stake; the chance of ever losing u stakes ~ exp(-rho u), checked by simulation over a year; Thorp's
     fractional-Kelly formula (the chance of ever falling to x of the start, x^(2/c - 1)) against the simulation.
  3. Sizing rules in every world: 90-day paths, common random numbers across rules (the same buys for every rule):
     fixed stakes, %-of-equity (real money's minimum-size skip, or raised to the minimum as paper does), a quarter of
     and full Kelly, Grossman-Zhou (a share of the cushion over 75% of the peak), CPPI (a share of the cushion over 70%
     of the start), volatility targeting, a Bayesian shrunk Kelly (the jackpot rate and the body's mean shrunk to the
     plan's by a prior worth 200 buys each, the jackpot's size held at F's; 0.10 SOL x learned edge / 3%, 0-0.20).
     Mean P&L in SOL, the median end, the median growth a day, a 10% / 25% / 50% drawdown from the peak within 30 and
     90 days, ruin, stalls (no trade in the last 30 days), the average stake, the longest time under water.
  4. Time to recover (day, iid): paths that start 10% and 25% below their peak; the days until the peak is regained.
  5. Stop rules on fixed 0.05 SOL stakes (day, iid; 5 and 10 SOL): none, the kill switch (25% / 50% from the peak), a
     loss budget 25% below the start (and with its floor rising by half of each new high), a Page CUSUM monitor (the
     jackpot rate, +3% vs 0%, and the body's mean, a 3-point drop; h set per world so that a real +3% edge is stopped
     by day 90 in 10% of runs), a learned-edge gate (live buys to paper while the learned edge is under +1.5%, or 0%;
     prior worth 200 or 600 buys; it resumes when the estimate recovers), and combinations.
  6. Which sizing rule loses least while we find out: every rule with the 25% kill switch, the ratcheted loss budget,
     and the gate plus the budget; mean P&L at each edge (day, iid).
  7. The first live stage (0.05 SOL, one slot, 100 round trips or 14 days, the day paused at 0.10 SOL lost) with its
     end-loss counted from the peak (as proposed) or from the start, at 0.25 and 0.5 SOL (day, jack, iid; 6,000 paths).
Deterministic (numpy default_rng, seed 106); 264 s on one core (--sims N for a quicker, noisier run).

  python research/sizing_sim.py

RESULTS (Nov 6, seed 106, 3,000 paths a cell; "day / iid"; research/SIZING_FAT_TAILS_NOV06.md has every table)
  KELLY: the growth-best share 8.0% at +3% (ALL shape 4.0%), 11.8% at +4.6%; at 1% the growth is +0.027% a buy
    (+0.85% a day), a quarter of Kelly's +0.112%. Estimated from 566 buys at a true +3%: 0 / 8.5 / 17% (10 / 50 /
    90%); betting it earns 38% of the attainable growth, half of it 65%, Baker-McHale's shrunk estimate 44%. The
    tail's shape (xi 0.38-0.62) moves the edge at a fixed jackpot rate by +-0.7 points only.
  RUIN: rho 0.070 / 0.147 a stake at +3%, 0.108 / 0.234 at +4.6%: ever losing 25 / 50 stakes 17.5 / 3.1% at +3%
    (checked over a year: 14.1 / 2.6%); 66 stakes for a 1% chance. Compounding 1% (0.12 Kelly): ever 25% below the
    start 12.3% against Thorp's bell-curve 1.3%.
  SIZING (0.05 SOL on 5 SOL, no stop): P&L in 90 days -2.5 / -3.5, +0.3 / 0.0, +4.3 / +4.2, +6.5 / +6.5 SOL at -3 /
    0 / +3 / +4.6%; a 10% drawdown within 30 days 83 / 59% at +3%; a 25% one within 90 days 32 / 5% at +3%, 79 / 61%
    at 0%. %-of-equity at the minimum (rpt 0.3 on 5 SOL) stalls in 90-100% of runs (live skips under the minimum).
    A quarter of Kelly: a 25% drawdown within 90 days in 95 / 82% at +3%. Volatility targeting averages 0.14 SOL on a
    0.10 base, more of it in droughts: deeper drawdowns, no more profit per SOL staked. Grossman-Zhou never passes
    25% but parks at the floor (89-91% at -3%) and never recovers from 25% down; CPPI takes 50-98 days. The Bayesian
    rule: +11.1 / +8.2 at +3% (fixed 0.10: +8.5 / +8.3), +20.1 / +18.5 at +4.6% (+13.0), -0.2 / -0.4 at -3% (-5.1 /
    -6.9).
  RECOVERY (fixed 1%): from 10% down a median 8 / 10 days at +3%, from 25% down 22 / 26; ~1 day a stake lost at +3%.
  STOPS (0.05 SOL on 5 SOL): today's kill switch -0.88 / -1.07 SOL at -3%, stops a real +3% edge in 32 / 5% of runs;
    a loss budget from the start -1.19 / -1.26 and 11 / 1%; the CUSUM monitor -1.91 / -1.03 (h 7.7 / 4.9); the
    learned-edge gate (+1.5%, prior 600 buys) -0.39 / -0.40 at -3%, +3.93 / +3.85 at +3% (none: +4.26 / +4.16),
    +6.29 / +6.40 at +4.6%, +0.32 / +0.42 when the edge vanishes at day 30 (kill switch +0.41 / +0.12).
  LOSES LEAST: with the kill switch every balance-based rule loses about the stop's distance (1.25 SOL on 5 SOL, 2.5
    on 10) when the edge is gone; only the rules that learn the edge lose 0.2-0.4 SOL.
  THE FIRST STAGE: 100 round trips reached (day / jack / iid) with 0.25 SOL from the peak (proposed) 26-57%; with 0.5
    SOL from the start 85-98%; the mean cost at -3% ~0.06-0.14 SOL either way, the worst 5% -0.27 against -0.52 SOL.
"""

from __future__ import annotations

import contextlib
import io
import sys
import time
from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np
from scipy import optimize, stats

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import tail_study as ts  # noqa: E402

SEED = 106
SIMS = int(sys.argv[sys.argv.index("--sims") + 1]) if "--sims" in sys.argv else 3000
DAYS = 90
EDGES = {"-3%": -3.0, "0%": 0.0, "+3%": 3.0, "+4.6%": 4.6}
PLAN = 3.0                      # the planning edge a buy, %
MIN_STAKE, RESERVE = ts.MIN_STAKE_SOL, ts.RESERVE_SOL
DAILY, WEEKLY_HITS, WEEKLY_WINDOW, WEEKLY_PAUSE = ts.DAILY_LIMIT, ts.WEEKLY_HITS, ts.WEEKLY_WINDOW, ts.WEEKLY_PAUSE
FALSE_STOP = 0.10               # the monitor's target: a real +3% edge stopped by day 90 in this share of runs
BODY_DROP = 3.0                 # the body monitor's alternative: the body's mean this many points lower


# ------------------------------------------------------------------------------------------------- the models

def build() -> dict:
    """tail_study's LOOK/POLICY and ALL/FIXED models, fitted and calibrated on F as tail_study.main does."""
    rng = np.random.default_rng(SEED)
    buys, _ = ts.load()
    look = [b for b in buys if b.look]
    out = {}
    for name, bb, x in (("LOOK", look, np.array([b.policy for b in look])),
                        ("ALL", buys, np.array([b.fixed for b in buys]))):
        exc = x[x > ts.U] - ts.U
        xi, _, sig = stats.genpareto.fit(exc, floc=0)
        m = ts.fit_model(bb, x, {ts.U: (xi, sig, len(exc))})
        j = (x >= ts.JACKPOT).astype(float)
        days = sorted({b.day for b in bb})
        di = np.array([days.index(b.day) for b in bb])
        n_d = np.bincount(di).astype(float)
        k_d = np.bincount(di, weights=j)
        p = j.mean()
        phi = float(np.sum((k_d - n_d * p) ** 2 / (n_d * p * (1 - p)))) / (len(days) - 1)
        rho = max(0.0, (phi - 1) / (n_d.mean() - 1))       # the beta-binomial intra-day correlation, as clustering()
        with contextlib.redirect_stdout(io.StringIO()):
            ts.calibrate(m, rho, ts.day_sums(bb, x).std(ddof=1), rng)
        out[name] = {"model": m, "x": x, "second": float(np.mean((x / 100) ** 2))}
    out["per_day"] = len(ts.slot_replay(look, 2)) / len(ts.WHOLE_DAYS)
    out["per_day_1"] = len(ts.slot_replay(look, 1)) / len(ts.WHOLE_DAYS)
    out["n_look"] = len(look)
    return out


def lever(m: ts.TailModel, edge: float) -> tuple[float, float]:
    """(jackpot rate, shift in points on every buy) for a true edge a buy."""
    if edge >= 0:
        return m.p_for(edge), 0.0
    return m.p_for(0.0), edge


@dataclass
class Plan:
    """What the bot can observe at an edge: the jackpot rate (results >= +100%), the body's mean and variance."""
    p: float
    body: float
    var: float
    jack: float


def observe(m: ts.TailModel, edge: float, rng, n: int = 400_000, p: float | None = None,
            shift: float | None = None) -> Plan:
    p0, s0 = lever(m, edge)
    res = m.draw(n, rng, p=p0 if p is None else p, shift=s0 if shift is None else shift)[0]
    j = res >= ts.JACKPOT
    return Plan(float(j.mean()), float(res[~j].mean()), float(res[~j].var()), float(res[j].mean()))


@dataclass
class Scenario:
    label: str
    R: np.ndarray            # (days, buys a day at most, sims): each buy's result in stakes, 0 where no buy
    n: np.ndarray            # (days, sims): buys a day

    @property
    def days(self) -> int:
        return self.R.shape[0]

    def mean_pct(self) -> float:
        mask = np.arange(self.R.shape[1])[None, :, None] < self.n[:, None, :]
        return float(self.R[mask].mean() * 100)


def scenario(m: ts.TailModel, edges: list[float], per_day: float, seed: int, sims: int = SIMS, day_fx: bool = True,
             label: str = "", p_over: float | None = None) -> Scenario:
    """`edges`: the true edge on each day (a change of edge mid-run is a list that changes). `p_over`: the jackpot
    rate to use whatever the edge (the edge then reached by the shift alone: the "costs ate it" world)."""
    rng = np.random.default_rng(seed)
    days = len(edges)
    n = m.day_counts(rng, days * sims, per_day / m.counts.mean()).reshape(days, sims)
    cmax = int(n.max())
    R = np.zeros((days, cmax, sims), np.float32)
    fx = {}
    for e in sorted(set(edges)):
        p, _ = lever(m, e)
        if p_over is not None:
            p = p_over
        if day_fx:
            pd, mu = m.day_effects(rng, days * sims, p)
        else:
            pd, mu = np.full(days * sims, p), np.ones(days * sims)
        fx[e] = (pd.reshape(days, sims), mu.reshape(days, sims))
    for d, e in enumerate(edges):
        _, shift = lever(m, e)
        if p_over is not None:
            shift = e - (m.mean(p_over))
        pd, mu = fx[e]
        res = m.draw(cmax * sims, rng, p_by=np.tile(pd[d], cmax), shift=shift, mult=np.tile(mu[d], cmax))[0]
        R[d] = (res / 100).reshape(cmax, sims)
    R[np.arange(cmax)[None, :, None] >= n[:, None, :]] = 0
    return Scenario(label, R, n)


# -------------------------------------------------------------------------------------------- 1. Kelly

def growth_curve(R: np.ndarray, grid: np.ndarray) -> np.ndarray:
    return np.array([np.mean(np.log1p(f * R)) for f in grid])


def kelly_section(models: dict, rng) -> dict:
    print("\n== 1. KELLY (growth a buy = E[log(1 + f R)], f the share of the bankroll a buy)")
    grid = np.round(np.arange(0.0, 0.3001, 0.0025), 4)
    out = {}
    for shape in ("LOOK", "ALL"):
        m = models[shape]["model"]
        R = {e: m.draw(300_000, rng, *lever(m, e)[:1], shift=lever(m, e)[1])[0] / 100 for e in EDGES.values()}
        curves = {e: growth_curve(R[e], grid) for e in EDGES.values()}
        cells = []
        for label, e in EDGES.items():
            g = curves[e]
            i = int(g.argmax())
            cells.append(f"{label} best {grid[i]:.1%} (growth {g[i] * 100:+.3f}% a buy)")
        print(f"  {shape} shape: " + "; ".join(cells))
        fs = (0.005, 0.01, 0.02, 0.041, 0.082)
        for f in fs:
            k = int(np.abs(grid - f).argmin())
            print(f"    betting {f:.1%} of the bankroll a buy: growth a buy " + ", ".join(
                f"{label} {curves[e][k] * 100:+.3f}%" for label, e in EDGES.items())
                + f"; a day at 31 buys at +3%: {curves[3.0][k] * 31 * 100:+.2f}%")
        out[shape] = {"grid": grid, "curves": curves}
    # Kelly estimated from a sample the size of F's look-only buys, at a true +3%
    m = models["LOOK"]["model"]
    true = out["LOOK"]["curves"][3.0]
    n = models["n_look"]
    est, shrunk = [], []
    for _ in range(400):
        x = m.draw(n, rng, m.p_for(3.0))[0] / 100
        f_hat = grid[int(growth_curve(x, grid).argmax())]
        est.append(f_hat)
        mu, se = x.mean(), x.std(ddof=1) / np.sqrt(n)
        shrunk.append(f_hat * (mu ** 2 / (mu ** 2 + se ** 2)) if mu > 0 else 0.0)
    est, shrunk = np.array(est), np.array(shrunk)

    def g_of(f):
        return float(np.mean([true[int(np.abs(grid - v).argmin())] for v in np.atleast_1d(f)]))

    f_star = grid[int(true.argmax())]
    print(f"  Kelly estimated from {n} buys (F's look-only size), true edge +3% (true best {f_star:.1%}, growth "
          f"{true.max() * 100:+.3f}% a buy): the estimate's 10 / 50 / 90% {np.percentile(est, 10):.1%} / "
          f"{np.median(est):.1%} / {np.percentile(est, 90):.1%} (0 in {np.mean(est == 0):.0%}, the grid's 30% top in "
          f"{np.mean(est >= 0.3):.0%}); the true growth of betting it: full {g_of(est) * 100:+.3f}%, half "
          f"{g_of(est / 2) * 100:+.3f}%, quarter {g_of(est / 4) * 100:+.3f}%, eighth {g_of(est / 8) * 100:+.3f}%, "
          f"Baker-McHale shrunk (x mu^2 / (mu^2 + se^2)) {g_of(shrunk) * 100:+.3f}% (median shrink "
          f"{np.median(shrunk[est > 0] / est[est > 0]):.2f}); a fixed 1% {g_of(0.01) * 100:+.3f}%, 0.5% "
          f"{g_of(0.005) * 100:+.3f}%")
    out["estimated"] = {"est": est, "shrunk": shrunk, "f_star": f_star}
    # the tail's shape at the plan's jackpot rate
    p3 = m.p_for(3.0)
    cells = []
    for xi in (0.38, 0.50, 0.62):
        mm = ts.TailModel(xi, m.sigma, p3, m.body, m.body_hold, m.tail_hold, m.counts, m.hours)
        x = mm.draw(300_000, rng)[0] / 100
        g = growth_curve(x, grid)
        cells.append(f"xi {xi:.2f}: the edge {x.mean() * 100:+.1f}%, best {grid[int(g.argmax())]:.1%}")
    print(f"  the tail's shape at the +3% plan's jackpot rate ({p3:.1%}): " + "; ".join(cells))
    return out


# ----------------------------------------------------------------------------------------------- 2. ruin

def lundberg(S: np.ndarray) -> float:
    """rho > 0 with E[exp(-rho S)] = 1 (0 when the mean is not positive)."""
    if S.mean() <= 0:
        return 0.0

    def f(r):
        return float(np.mean(np.exp(-r * S)) - 1)
    hi = 0.01
    while f(hi) < 0:
        hi *= 2
    return float(optimize.brentq(f, 1e-7, hi))


def ruin_section(models: dict, kel: dict, rng) -> dict:
    print("\n== 2. RUIN UNDER THESE TAILS (fixed stakes; u = the loss in stakes)")
    m = models["LOOK"]["model"]
    per_day = models["per_day"]
    out = {}
    for label, e in EDGES.items():
        if e <= 0:
            continue
        p, shift = lever(m, e)
        S = m.draw(400_000, rng, p, shift=shift)[0] / 100
        rho_buy = lundberg(S)
        res, _, _, day_of, _ = m.run(rng, 40_000, p, per_day / m.counts.mean(), shift=shift)
        D = np.bincount(day_of, weights=res / 100)
        rho_day = lundberg(D)
        out[e] = (rho_buy, rho_day)
        print(f"  {label}: rho {rho_buy:.4f} a stake with independent buys, {rho_day:.4f} with the day effects "
              f"(31 buys a day): the chance of ever losing 25 / 50 / 100 stakes ~ "
              + " / ".join(f"{np.exp(-rho_day * u):.1%}" for u in (25, 50, 100))
              + " (independent: " + " / ".join(f"{np.exp(-rho_buy * u):.1%}" for u in (25, 50, 100))
              + f"); stakes for a 5% / 1% chance: {np.log(20) / rho_day:.0f} / {np.log(100) / rho_day:.0f}")
    # a year at fixed stakes, no daily rules: the share of runs that ever lose 25 / 50 stakes from the start
    for e in (3.0, 4.6):
        sc = scenario(m, [e] * 365, per_day, SEED + int(e * 10), sims=1500)
        cum = np.cumsum(sc.R.reshape(-1, sc.R.shape[2]), axis=0)
        low = cum.min(0)
        print(f"  checked over a year, +{e:g}%: ever 25 / 50 stakes below the start "
              f"{np.mean(low <= -25):.1%} / {np.mean(low <= -50):.1%} (rho's estimate {np.exp(-out[e][1] * 25):.1%} / "
              f"{np.exp(-out[e][1] * 50):.1%})")
        # Thorp: compounding at a share c of Kelly, the chance of ever falling to x of the start is x^(2/c - 1)
        f = 0.01
        logw = np.cumsum(np.log1p(f * sc.R.reshape(-1, sc.R.shape[2]).astype(np.float64)), axis=0)
        grid, curve = kel["LOOK"]["grid"], kel["LOOK"]["curves"][e]
        f_star = float(grid[int(curve.argmax())])
        c = f / f_star
        print(f"    compounding 1% of the bankroll (~{c:.2f} of Kelly at this edge): ever 25% / 50% below the start "
              f"{np.mean(logw.min(0) <= np.log(0.75)):.1%} / {np.mean(logw.min(0) <= np.log(0.5)):.2%}; Thorp's "
              f"Gaussian formula {0.75 ** (2 / c - 1):.1%} / {0.5 ** (2 / c - 1):.4%}")
    return out


# ------------------------------------------------------------------------------------- 3. the simulator


@dataclass
class Rule:
    name: str
    bankroll: float
    kind: str = "fixed"       # fixed | prop | gz | cppi | vol | bayes
    stake: float = 0.05       # the fixed stake, or the base stake (vol, bayes)
    frac: float = 0.0         # prop: the share of equity
    cap: float = 10.0
    floor: float = 0.0        # gz: the floor as a share of the peak; cppi: of the start
    mult: float = 0.0         # gz / cppi: the stake as a share of the cushion above the floor
    skip_below_min: bool = True


@dataclass
class Monitor:
    """Two Page CUSUMs on what the bot observes, each a log-likelihood ratio: the jackpot rate (p0, the plan's,
    against p1, zero edge's) and the body's mean (mu0 against mu0 - BODY_DROP, variance var). Alarm at h."""
    p0: float
    p1: float
    mu0: float
    var: float
    h: float = 5.0


@dataclass
class Stop:
    """Stops new buys for good (`peak_dd`, `start_loss`, `monitor`) or while the learned edge is low (`gate`).
    The loss budget's floor: start x (1 - start_loss) + ratchet x (the peak's gain over the start)."""
    name: str = "none"
    peak_dd: float | None = None
    start_loss: float | None = None
    ratchet: float = 0.0
    monitor: Monitor | None = None
    gate: bool = False
    gate_n0: float | None = None
    gate_level: float = PLAN / 2


@dataclass
class Learn:
    """What the shadow book has seen (every buy, traded or not)."""
    sims: int
    prior_p: float = 0.0
    prior_body: float = 0.0
    n0: float = 200.0
    jack_mean: float = 180.0
    second: float = 0.75
    nn: np.ndarray = field(init=False)
    nj: np.ndarray = field(init=False)
    bs: np.ndarray = field(init=False)
    bn: np.ndarray = field(init=False)
    ewma2: np.ndarray = field(init=False)
    cj: np.ndarray = field(init=False)
    cb: np.ndarray = field(init=False)
    cmax: np.ndarray = field(init=False)

    def __post_init__(self):
        z = np.zeros(self.sims)
        self.nn, self.nj, self.bs, self.bn = z.copy(), z.copy(), z.copy(), z.copy()
        self.ewma2 = np.full(self.sims, self.second)
        self.cj, self.cb, self.cmax = z.copy(), z.copy(), z.copy()

    def post_edge(self) -> np.ndarray:
        """The plug-in posterior edge: the jackpot rate and the body's mean shrunk to the plan's by n0 buys each,
        the jackpot's size held at F's (a sample mean of an infinite-variance tail is the part not to learn from)."""
        p = (self.prior_p * self.n0 + self.nj) / (self.n0 + self.nn)
        b = (self.prior_body * self.n0 + self.bs) / (self.n0 + self.bn)
        return (1 - p) * b + p * self.jack_mean

    def see(self, has: np.ndarray, r: np.ndarray, mon: Monitor | None, post: bool, vol: bool) -> None:
        jack = has & (r >= 1.0)
        body = has & ~jack
        x = r * 100
        if post:
            self.nn += has
            self.nj += jack
            self.bs += np.where(body, x, 0.0)
            self.bn += body
        if vol:
            self.ewma2 = np.where(has, self.ewma2 + (r * r - self.ewma2) / 144.0, self.ewma2)   # half-life ~100 buys
        if mon is not None:
            inc_j = np.where(jack, np.log(mon.p1 / mon.p0), np.log((1 - mon.p1) / (1 - mon.p0)))
            self.cj = np.maximum(0.0, self.cj + np.where(has, inc_j, 0.0))
            mu1 = mon.mu0 - BODY_DROP
            inc_b = (mu1 - mon.mu0) / mon.var * (x - (mon.mu0 + mu1) / 2)
            self.cb = np.maximum(0.0, self.cb + np.where(body, inc_b, 0.0))
            np.maximum(self.cmax, np.maximum(self.cj, self.cb), out=self.cmax)


def stake_of(rule: Rule, eq: np.ndarray, peak: np.ndarray, learn: Learn) -> np.ndarray:
    k = rule.kind
    if k == "fixed":
        s = np.full_like(eq, rule.stake)
    elif k == "prop":
        s = rule.frac * eq
    elif k in ("gz", "cppi"):
        floor = rule.floor * (peak if k == "gz" else rule.bankroll)
        cushion = eq - floor
        s = np.minimum(np.maximum(rule.mult * cushion, MIN_STAKE), cushion)   # never more than the cushion
    elif k == "vol":
        s = rule.stake * np.sqrt(learn.second / np.maximum(learn.ewma2, 1e-6))
    elif k == "bayes":
        s = rule.stake * np.clip(learn.post_edge() / PLAN, 0.0, 2.0)
    else:
        raise ValueError(k)
    s = np.minimum(s, rule.cap)
    return np.where(s < MIN_STAKE - 1e-9, 0.0 if rule.skip_below_min else MIN_STAKE, s)


def simulate(sc: Scenario, rule: Rule, stop: Stop | None = None, learn_kw: dict | None = None, rules_on: bool = True,
             start_eq: float | None = None) -> dict:
    days, _, sims = sc.R.shape
    B = rule.bankroll
    eq = np.full(sims, B if start_eq is None else start_eq)
    peak = np.full(sims, B)
    maxdd, min_eq = 1 - eq / peak, eq.copy()
    halted = np.zeros(sims, int)
    limit_days = np.zeros((days, sims), bool)
    stopped = np.zeros(sims, bool)
    stop_day = np.full(sims, -1)
    trades, skipped, staked, gated = np.zeros(sims), np.zeros(sims), np.zeros(sims), np.zeros(sims)
    last_trade = np.full(sims, -1)
    uw, uw_max = np.zeros(sims, int), np.zeros(sims, int)
    recovered = np.full(sims, -1)
    kw = dict(learn_kw or {})
    if stop is not None and stop.gate_n0 is not None:
        kw["n0"] = stop.gate_n0
    learn = Learn(sims, **kw)
    mon = stop.monitor if stop is not None else None
    want_post = rule.kind == "bayes" or (stop is not None and stop.gate)
    snap = {}
    for d in range(days):
        day0 = eq.copy()
        done = halted > 0
        halted = np.maximum(0, halted - 1)
        for k in range(int(sc.n[d].max())):
            has = sc.n[d] > k
            r = sc.R[d, k].astype(np.float64)
            size = stake_of(rule, eq, peak, learn)
            want = has & ~done & ~stopped
            if stop is not None and stop.gate:
                low = learn.post_edge() < stop.gate_level
                gated += want & low
                want &= ~low
            can = want & (size > 0) & (eq - size >= RESERVE)
            skipped += want & ~can
            eq = np.where(can, eq + size * r, eq)
            trades += can
            staked += np.where(can, size, 0.0)
            last_trade = np.where(can, d, last_trade)
            learn.see(has, r, mon, want_post, rule.kind == "vol")
            np.maximum(peak, eq, out=peak)
            dd = 1 - eq / peak
            np.maximum(maxdd, dd, out=maxdd)
            np.minimum(min_eq, eq, out=min_eq)
            if rules_on:
                hit = can & (eq <= day0 * (1 - DAILY))
                done |= hit
                limit_days[d] |= hit
            if stop is not None:
                trip = np.zeros(sims, bool)
                if stop.peak_dd is not None:
                    trip |= dd >= stop.peak_dd - 1e-12
                if stop.start_loss is not None:
                    trip |= eq <= B * (1 - stop.start_loss) + stop.ratchet * np.maximum(0.0, peak - B) + 1e-12
                if mon is not None:
                    trip |= (learn.cj >= mon.h) | (learn.cb >= mon.h)
                stop_day = np.where(trip & ~stopped, d, stop_day)
                stopped |= trip
        if rules_on:
            recent = limit_days[max(0, d - WEEKLY_WINDOW + 1):d + 1].sum(0)
            fire = limit_days[d] & (recent >= WEEKLY_HITS)
            halted = np.where(fire, WEEKLY_PAUSE, halted)
            limit_days[:d + 1, fire] = False
        under = eq < peak * (1 - 1e-9)
        uw = np.where(under, uw + 1, 0)
        np.maximum(uw_max, uw, out=uw_max)
        recovered = np.where((recovered < 0) & (eq >= B * (1 - 1e-9)), d, recovered)
        if d == 29:
            snap = {"eq30": eq.copy(), "dd30": maxdd.copy(), "min30": min_eq.copy()}
    return {"eq": eq, "dd": maxdd, "min": min_eq, "stopped": stopped, "stop_day": stop_day, "trades": trades,
            "skipped": skipped, "staked": staked, "gated": gated, "last_trade": last_trade, "uw_max": uw_max,
            "recovered": recovered, "B": B, "days": days, **snap}


def row(o: dict) -> dict:
    B, days = o["B"], o["days"]
    pnl = o["eq"] - B
    return {"pnl": float(pnl.mean()), "pnl_med": float(np.median(pnl)), "end": float(np.median(o["eq"]) / B),
            "p10": float(np.percentile(o["eq"], 10) / B), "pnl_p10": float(np.percentile(pnl, 10)),
            "g": float(np.median(np.log(np.maximum(o["eq"], 1e-9) / B)) / days * 100),
            "dd10_30": float(np.mean(o["dd30"] >= 0.10)), "dd25_30": float(np.mean(o["dd30"] >= 0.25)),
            "dd25": float(np.mean(o["dd"] >= 0.25)), "dd50_30": float(np.mean(o["dd30"] >= 0.50)),
            "dd50": float(np.mean(o["dd"] >= 0.50)), "ruin": float(np.mean(o["min"] < MIN_STAKE + RESERVE)),
            "stall": float(np.mean(o["last_trade"] < days - 30)), "tpd": float(o["trades"].mean() / days),
            "avg": float(o["staked"].sum() / max(1.0, o["trades"].sum())),
            "uw": float(np.median(o["uw_max"])), "uw90": float(np.percentile(o["uw_max"], 90)),
            "stop": float(np.mean(o["stopped"])), "below": float(np.mean(o["eq"] < B))}


# ------------------------------------------------------------------------------------- 3. sizing rules

def rules() -> list[Rule]:
    return [
        Rule("fixed 0.05 SOL on 5 SOL (1%)", 5.0, "fixed", 0.05),
        Rule("fixed 0.05 SOL on 10 SOL (0.5%)", 10.0, "fixed", 0.05),
        Rule("fixed 0.10 SOL on 10 SOL (1%)", 10.0, "fixed", 0.10),
        Rule("1% of equity on 5 SOL, real money's minimum (the tail study's rpt 0.3)", 5.0, "prop", frac=0.01),
        Rule("1% of equity on 10 SOL, real money's minimum", 10.0, "prop", frac=0.01),
        Rule("2% of equity on 5 SOL (quarter Kelly at +3%), raised to the minimum", 5.0, "prop", frac=0.02,
             skip_below_min=False),
        Rule("8% of equity on 5 SOL (full Kelly at +3%), raised to the minimum", 5.0, "prop", frac=0.08,
             skip_below_min=False),
        Rule("drawdown-constrained (Grossman-Zhou): 4% of the cushion over 75% of the peak, 10 SOL", 10.0, "gz",
             floor=0.75, mult=0.04, cap=0.2),
        Rule("CPPI: 1/30 of the cushion over 70% of the start, 10 SOL", 10.0, "cppi", floor=0.70, mult=1 / 30,
             cap=0.2),
        Rule("volatility-targeted: 0.10 SOL x F's sd / recent sd, 0.05-0.20, 10 SOL", 10.0, "vol", 0.10, cap=0.2,
             skip_below_min=False),
        Rule("Bayesian shrunk Kelly: 0.10 SOL x learned edge / 3%, 0-0.20, 10 SOL", 10.0, "bayes", 0.10, cap=0.2),
    ]


WORLDS = {"day": "the LOOK shape, the tail study's day effects (jackpot rate and a gross multiplier a day)",
          "jack": "the LOOK shape, the jackpot rate's day clustering only (no gross multiplier)",
          "iid": "the LOOK shape, independent buys",
          "ALL": "the ALL shape (body -11%, more jackpots), its own day clustering"}


def world_model(models: dict, world: str) -> tuple[ts.TailModel, bool]:
    if world == "ALL":
        return models["ALL"]["model"], True
    m = models["LOOK"]["model"]
    if world == "jack":
        return replace(m, tau=0.0), True
    return m, world == "day"


def learn_kw_for(models: dict, world: str, rng) -> dict:
    shape = "ALL" if world == "ALL" else "LOOK"
    m, _ = world_model(models, world)
    pl = observe(m, PLAN, rng)
    return {"prior_p": pl.p, "prior_body": pl.body, "jack_mean": pl.jack, "second": models[shape]["second"]}


def print_rows(title: str, cells: list[tuple[str, str, dict]]) -> None:
    print(title)
    print(f"  {'rule':74} {'edge':>6} | P&L SOL mean (10%)  median end  growth/day | dd>=10% 30d  25% 30d/90d  "
          f"50% 30d/90d  ruin  stall | buys/day  avg stake  longest under water (90%)")
    for name, label, r in cells:
        print(f"  {name[:74]:74} {label:>6} | {r['pnl']:+7.2f} ({r['pnl_p10']:+6.2f})   {r['end']:5.2f}x    "
              f"{r['g']:+6.3f}%  |   {r['dd10_30']:4.0%}      {r['dd25_30']:4.0%} / {r['dd25']:4.0%}   "
              f"{r['dd50_30']:4.0%} / {r['dd50']:4.0%}  {r['ruin']:4.0%}  {r['stall']:4.0%} |  {r['tpd']:5.1f}    "
              f"{r['avg']:6.3f}    {r['uw']:3.0f} d ({r['uw90']:3.0f})")


def sizing_section(models: dict, scen: dict, rng) -> dict:
    print("\n== 3. SIZING RULES (90 days, ~31 buys a day, real money's daily rules on, no kill switch: the drawdown "
          "columns are the chance a 25% / 50% kill switch would trip)")
    out = {}
    for world, what in WORLDS.items():
        kw = learn_kw_for(models, world, rng)
        cells = []
        for rule in rules():
            for label in EDGES:
                r = row(simulate(scen[(world, label)], rule, learn_kw=kw))
                out[(world, rule.name, label)] = r
                cells.append((rule.name, label, r))
        print_rows(f"  {world}: {what}", cells)
    return out


# ---------------------------------------------------------------------------------------- 4. recovery

def recovery_section(models: dict, rng) -> dict:
    print("\n== 4. TIME TO RECOVER (paths that start 10% / 25% below their peak; 180 days; daily rules on)")
    out = {}
    sel = [r for r in rules() if r.name.startswith(("fixed", "1% of equity on 10", "drawdown", "CPPI", "volatility",
                                                     "Bayesian"))]
    for world in ("day", "iid"):
        m, fx = world_model(models, world)
        kw = learn_kw_for(models, world, rng)
        for label in ("0%", "+3%", "+4.6%"):
            sc = scenario(m, [EDGES[label]] * 180, models["per_day"], SEED + 400 + int(EDGES[label] * 10),
                          sims=min(SIMS, 2000), day_fx=fx)
            for dd in (0.10, 0.25):
                for rule in sel:
                    o = simulate(sc, rule, start_eq=rule.bankroll * (1 - dd), learn_kw=kw)
                    rec = o["recovered"]
                    ok = rec >= 0
                    med = float(np.median(np.where(ok, rec + 1, 10_000)))
                    v = (med, float(np.mean(ok & (rec < 30))), float(np.mean(ok & (rec < 90))), float(np.mean(ok)))
                    out[(world, label, dd, rule.name)] = v
                    print(f"  {world:4} {label:>6}, {dd:.0%} down, {rule.name[:70]:70}: median "
                          f"{'>180' if med > 180 else f'{med:.0f}'} days; back within 30 / 90 / 180 days "
                          f"{v[1]:.0%} / {v[2]:.0%} / {v[3]:.0%}")
    return out


# --------------------------------------------------------------------------------------- 5. stop rules

def calibrate_monitor(models: dict, world: str, rng) -> Monitor:
    """h at which a real +3% edge is stopped by day 90 in FALSE_STOP of runs, in this world."""
    m, fx = world_model(models, world)
    pl, pz = observe(m, PLAN, rng), observe(m, 0.0, rng)
    mon = Monitor(pl.p, pz.p, pl.body, pl.var, h=1e9)
    sc = scenario(m, [PLAN] * DAYS, models["per_day"], SEED + 900, day_fx=fx)
    learn = Learn(SIMS)
    for d in range(DAYS):
        for k in range(int(sc.n[d].max())):
            learn.see(sc.n[d] > k, sc.R[d, k].astype(np.float64), mon, False, False)
    mon.h = float(np.percentile(learn.cmax, 100 * (1 - FALSE_STOP)))
    print(f"\n  the monitor ({world}): jackpot rate {pl.p:.2%} (+3%) against {pz.p:.2%} (0%); the body's mean "
          f"{pl.body:+.1f}% (sd {np.sqrt(pl.var):.0f}) against {pl.body - BODY_DROP:+.1f}%; alarm at h = {mon.h:.2f} "
          f"(a real +3% edge stopped by day 90 in {FALSE_STOP:.0%} of runs; for independent buys Wald's bound "
          f"exp(-h) on a single test would be {np.exp(-mon.h):.2%})")
    return mon


def stop_rules(mon: Monitor) -> list[Stop]:
    return [Stop("none"), Stop("kill switch 25% from the peak (today's)", peak_dd=0.25),
            Stop("kill switch 50% from the peak", peak_dd=0.50),
            Stop("loss budget 25% below the start", start_loss=0.25),
            Stop("loss budget 25%, the floor rising by half of each new high", start_loss=0.25, ratchet=0.5),
            Stop("monitor (jackpot rate + body CUSUM)", monitor=mon),
            Stop("learned-edge gate (paper while it is under +1.5%)", gate=True),
            Stop("learned-edge gate, prior worth 600 buys", gate=True, gate_n0=600.0),
            Stop("learned-edge gate at 0% (paper only while it is negative)", gate=True, gate_level=0.0),
            Stop("gate + ratcheted loss budget 25%", start_loss=0.25, ratchet=0.5, gate=True),
            Stop("monitor + ratcheted loss budget 25%", start_loss=0.25, ratchet=0.5, monitor=mon)]


def stops_section(models: dict, scen: dict, mons: dict, rng) -> dict:
    print("\n== 5. STOP RULES FOR THE STRATEGY (fixed 0.05 SOL stakes; 90 days; daily rules on)")
    out = {}
    for world in ("day", "iid"):
        m, fx = world_model(models, world)
        kw = learn_kw_for(models, world, rng)
        extra = {
            "vanish@30": scenario(m, [PLAN] * 30 + [-3.0] * 60, models["per_day"], SEED + 700, day_fx=fx),
            "0% by costs": scenario(m, [0.0] * DAYS, models["per_day"], SEED + 710, day_fx=fx, p_over=m.p_for(PLAN)),
        }
        for B in (5.0, 10.0):
            rule = Rule(f"fixed 0.05 SOL on {B:.0f} SOL", B, "fixed", 0.05)
            print(f"  {world}, {rule.name}:")
            for stop in stop_rules(mons[world]):
                cells = []
                for label in list(EDGES) + list(extra):
                    sc = scen[(world, label)] if label in EDGES else extra[label]
                    o = simulate(sc, rule, stop, learn_kw=kw)
                    sd = o["stop_day"]
                    after = sd[sd >= 30] - 30 if label == "vanish@30" else sd[sd >= 0]
                    r = {"pnl": float((o["eq"] - B).mean()), "p10": float(np.percentile(o["eq"] - B, 10)),
                         "stop30": float(np.mean((sd >= 0) & (sd < 30))), "stop90": float(np.mean(o["stopped"])),
                         "day": float(np.median(after)) if len(after) else -1.0,
                         "gated": float(o["gated"].sum() / max(1.0, o["gated"].sum() + o["trades"].sum()))}
                    out[(world, B, stop.name, label)] = r
                    cells.append(f"{label} {r['pnl']:+.2f} ({r['p10']:+.2f}) "
                                 + (f"gated {r['gated']:.0%}" if stop.gate and not stop.start_loss
                                    else f"stop {r['stop30']:.0%}/{r['stop90']:.0%}"
                                    + (f" d{r['day']:.0f}" if r["day"] >= 0 else "")))
                print(f"    {stop.name[:50]:50}: " + "; ".join(cells))
    print("  (each cell: the mean P&L at day 90 in SOL (10% worst); stopped by day 30 / by day 90, the median day it "
          "stopped (vanish@30: the days after the edge went); for a gate alone, the share of buys it sent to paper. "
          "vanish@30 = +3% for 30 days, then -3%; '0% by costs' = the planned jackpot rate, every buy 3 points worse)")
    return out


def loses_least_section(models: dict, scen: dict, mons: dict, rng) -> dict:
    print("\n== 6. WHICH SIZING RULE LOSES LEAST WHILE WE FIND OUT (mean P&L at day 90 in SOL, 10% worst, stopped)")
    out = {}
    for world in ("day", "iid"):
        kw = learn_kw_for(models, world, rng)
        for stop in (Stop("kill switch 25%", peak_dd=0.25),
                     Stop("ratcheted loss budget 25%", start_loss=0.25, ratchet=0.5),
                     Stop("gate + ratcheted budget 25%", start_loss=0.25, ratchet=0.5, gate=True)):
            for rule in rules():
                cells = []
                for label in EDGES:
                    o = simulate(scen[(world, label)], rule, stop, learn_kw=kw)
                    r = {"pnl": float((o["eq"] - rule.bankroll).mean()), "stop": float(np.mean(o["stopped"])),
                         "p10": float(np.percentile(o["eq"] - rule.bankroll, 10)), "avg": row(o)["avg"]}
                    out[(world, stop.name, rule.name, label)] = r
                    cells.append(f"{label} {r['pnl']:+.2f} ({r['p10']:+.2f}, stop {r['stop']:.0%})")
                print(f"  {world:4} {stop.name[:27]:27} {rule.name[:66]:66}: " + "; ".join(cells))
    return out


# --------------------------------------------------------------------------------- 7. the first live stage

def stage_section(models: dict, rng) -> dict:
    print("\n== 7. THE FIRST LIVE STAGE (0.05 SOL, one slot ~20 buys a day, 100 round trips or 14 days, the day paused "
          "at 0.10 SOL lost)")
    variants = (("0.25 SOL lost or down from the peak (proposed)", 0.25, True),
                ("0.5 SOL lost or down from the peak", 0.5, True),
                ("0.25 SOL below the start only", 0.25, False),
                ("0.5 SOL below the start only", 0.5, False))
    out = {}
    for world in ("day", "jack", "iid"):
        m, fx = world_model(models, world)
        for label, e in EDGES.items():
            sc = scenario(m, [e] * 14, models["per_day_1"], SEED + 800 + int(e * 10), sims=6000, day_fx=fx)
            R = sc.R.astype(np.float64) * 0.05
            for vname, lim, from_peak in variants:
                sims = R.shape[2]
                eq, peak = np.zeros(sims), np.zeros(sims)
                n = np.zeros(sims, int)
                ended, full = np.zeros(sims, bool), np.zeros(sims, bool)
                for d in range(14):
                    day0 = eq.copy()
                    paused = np.zeros(sims, bool)
                    for k in range(int(sc.n[d].max())):
                        go = (sc.n[d] > k) & ~ended & ~full & ~paused
                        eq = np.where(go, eq + R[d, k], eq)
                        n += go
                        np.maximum(peak, eq, out=peak)
                        hit = eq <= -lim + 1e-12
                        if from_peak:
                            hit |= peak - eq >= lim - 1e-12
                        ended |= go & hit
                        full |= n >= 100
                        paused |= go & (day0 - eq >= 0.10 - 1e-12)
                r = {"ended": float(ended.mean()), "full": float(full.mean()), "trips": float(np.median(n)),
                     "pnl": float(eq.mean()), "worst": float(np.percentile(eq, 5)), "profit": float(np.mean(eq > 0))}
                out[(world, label, vname)] = r
                print(f"  {world:4} {label:>6} {vname:48}: ended by the loss rule {r['ended']:.0%}, reached 100 round "
                      f"trips {r['full']:.0%} (median {r['trips']:.0f}), mean result {r['pnl']:+.3f} SOL (5% worst "
                      f"{r['worst']:+.3f}), in profit {r['profit']:.0%}")
    return out


# ------------------------------------------------------------------------------------------------- main

def main() -> None:
    t0 = time.time()
    rng = np.random.default_rng(SEED)
    models = build()
    for shape in ("LOOK", "ALL"):
        m = models[shape]["model"]
        print(f"{shape}: xi {m.xi:.2f}, sigma {m.sigma:.1f}, F's jackpot rate {m.p:.1%}, body {m.body.mean():+.1f}%, "
              f"a jackpot {m.tail_mean:+.0f}%, rho {m.rho:.3f}, tau {m.tau:.2f}; the jackpot rate at "
              + ", ".join(f"{k} {lever(m, e)[0]:.2%}" + (f" (shift {lever(m, e)[1]:+.0f})" if e < 0 else "")
                          for k, e in EDGES.items()))
    print(f"buys a day: {models['per_day']:.1f} with 2 slots, {models['per_day_1']:.1f} with 1; {SIMS} paths a cell")
    kel = kelly_section(models, rng)
    ruin_section(models, kel, rng)
    scen = {}
    for w_i, world in enumerate(WORLDS):
        m, fx = world_model(models, world)
        for i, (label, e) in enumerate(EDGES.items()):
            scen[(world, label)] = scenario(m, [e] * DAYS, models["per_day"], SEED + 10 * w_i + i, day_fx=fx)
    print("\n  the scenarios' realised mean a buy: " + ", ".join(
        f"{k[0]} {k[1]} {v.mean_pct():+.2f}%" for k, v in scen.items()))
    sizing_section(models, scen, rng)
    print(f"  ({time.time() - t0:.0f} s)")
    recovery_section(models, rng)
    print(f"  ({time.time() - t0:.0f} s)")
    mons = {w: calibrate_monitor(models, w, rng) for w in ("day", "iid")}
    stops_section(models, scen, mons, rng)
    print(f"  ({time.time() - t0:.0f} s)")
    loses_least_section(models, scen, mons, rng)
    stage_section(models, rng)
    print(f"\n{time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
