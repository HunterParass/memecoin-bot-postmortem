"""The fifteenth review's re-simulations (Nov 8): the "below the plan" warning and test C, checked as deployed.

F ONLY (research/shadow_oct16.csv through research/tail_study.py's loader, which refuses any row on or after
2026-10-17): the same LOOK model and seed family as research/below_plan_design.py. Nothing from any journal.

WHAT IT CHECKS
  W1  The frozen G_TABLE (memebot/strategy/below_plan.py) against fresh simulated plan days at a few N: is the bet
      fair (mean of g(N) - min(S, 20) about 0) under the plan?
  W2  The design's cost conversion: it re-nets every buy as sold on PumpSwap (renet amm=True); F's never-graduates
      sold on the curve. The per-buy error, measured on F's LOOK buys (policy_book is the book's own number).
  W3  Paths of 540 days at 30 and 44 offered buys a day, truth +3% / 0% / -3% audited, scored two ways from the same
      days: as the design checked it (one 540-day run) and AS DEPLOYED (certify.TEST_DAYS = 90: a new certification
      test every 90 days restarts the warning at 1). Fires by day 90 / 180 / 365 / 540.
  W4  Unscored trades: an eligible buy GeckoTerminal never scores counts -1.0046 stakes in the ledger (certify.cohorts,
      "unresolved"), which the design didn't simulate. The plan true, a share u of each day's buys unscored: the bet's
      drift a day and the false-alarm rate by 90 / 180 / 365 / 540 days.
  W5  The tail assumption: the plan true but a fatter tail (xi 0.7, the jackpot rate reset so a buy still makes +3%
      audited), and the plan through the body (every result shifted, F's zero-edge jackpot rate): false alarms.
  C1  Test C's primary (trend z > 1.645 AND the 3-vs-0 gap's 90% bootstrap above 0) with no effect: buys independent
      (as research/retail_crowd_screen.py --power simulated) and buys clustered by day (60 days x 20 scored buys, the
      day's jackpot rate beta-binomial with rho, the day's crowd score shifted with the same day factor by c): the
      false-alarm rate, and the same with the trend test's p from permutations WITHIN days (the proposed fix).
  C2  Test C's power at half of F's effect: at F's pooled jackpot rate 8.2% and at 5%, at 1,200 / 900 / 600 buys,
      independent and clustered, both tests.

  python research/review15_stats_sim.py            # ~6-8 minutes on an idle core
  python research/review15_stats_sim.py --quick    # a smoke run
"""

from __future__ import annotations

import argparse
import contextlib
import dataclasses
import io
import math
import sys
import time
from pathlib import Path

import numpy as np
from scipy import stats

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))

import below_plan_design as bd  # noqa: E402
import edge_vs_luck_sim as ev  # noqa: E402

from memebot.strategy import below_plan as bp  # noqa: E402
from memebot.strategy.certify import STAKE_CAP, TEST_DAYS  # noqa: E402

SEED = 1108
HORIZONS = (90, 180, 365, 540)
# test C's score groups on F (retail_crowd_screen.py RESULTS, Nov 6: 486 scored buys, already-read data)
C_SHARE = np.array([119, 137, 97, 133], dtype=float) / 486
C_RATES = np.array([0.025, 0.058, 0.093, 0.150])
C_POOLED = float((C_SHARE * C_RATES).sum())
Z_CUT, BOOT = 1.645, 200


# ------------------------------------------------------------------------------------------------ the warning

def g_arr() -> np.ndarray:
    return np.array(bp.G_TABLE)


def day_sim(model, rng, counts: np.ndarray, p: float, shift: float, c0, real, res: float,
            unscored: float = 0.0) -> tuple[np.ndarray, np.ndarray]:
    """(admitted buys, their result in stakes) for days with these offered counts, as the ledger would write them:
    the book's costs, the certification's admission; a share `unscored` of buys never scored (-res, never settled)."""
    pd, m = model.day_effects(rng, len(counts), p)
    day_of = np.repeat(np.arange(len(counts)), counts)
    x, hold, _ = model.draw(len(day_of), rng, p_by=pd[day_of], shift=shift, mult=m[day_of])
    r = bd.to_book(x, c0, real) / 100
    if unscored > 0:
        lost = rng.random(len(r)) < unscored
        r[lost] = -res
        hold[lost] = 10 * 86400.0      # never settles inside the day: counted open at -res, as cohorts does
    t = rng.uniform(bd.DAY_START, bd.DAY_END, len(day_of))
    starts = np.concatenate([[0], np.cumsum(counts)])
    n_out, s_out = np.zeros(len(counts), int), np.zeros(len(counts))
    for d in range(len(counts)):
        a, b = starts[d], starts[d + 1]
        o = np.argsort(t[a:b])
        keep = bd.admitted(t[a:b][o], hold[a:b][o], r[a:b][o], res)
        n_out[d], s_out[d] = keep.sum(), r[a:b][o][keep].sum()
    return n_out, s_out


def fire_days(raw: np.ndarray, s: np.ndarray, g: np.ndarray, restart: int | None) -> int:
    """The first day (1-based) the mixture score reaches FIRE, or len + 1; the score restarts every `restart` days."""
    gn = g[np.minimum(raw, len(g) - 1)]
    bet = gn - np.minimum(s, bp.DAY_CAP)
    logs = np.array([np.log(np.maximum(1e-300, 1 + lam * bet)) for lam in bp.LAMS])
    if restart:
        seg = np.arange(len(raw)) // restart
        cum = np.cumsum(logs, 1)
        base = np.zeros_like(cum)
        for k in range(1, seg.max() + 1):
            base[:, seg == k] = cum[:, np.searchsorted(seg, k) - 1][:, None]
        cum = cum - base
    else:
        cum = np.cumsum(logs, 1)
    w = np.logaddexp.reduce(cum, 0) - math.log(len(bp.LAMS))
    hit = w >= math.log(bp.FIRE)
    return int(hit.argmax()) + 1 if hit.any() else len(raw) + 1


def paths(model, rng, c0, real, res: float, g, per_day: float, p: float, shift: float, sims: int, horizon: int,
          unscored: float = 0.0) -> dict:
    scale = per_day / model.counts.mean()
    first = {None: np.full(sims, horizon + 1), TEST_DAYS: np.full(sims, horizon + 1)}
    drift = []
    for i in range(sims):
        raw = model.day_counts(rng, horizon, scale)
        _, s = day_sim(model, rng, raw, p, shift, c0, real, res, unscored)
        drift.append(float((g[np.minimum(raw, len(g) - 1)] - np.minimum(s, bp.DAY_CAP)).mean()))
        for restart in first:
            first[restart][i] = fire_days(raw, s, g, restart)
    return {"first": first, "drift": float(np.mean(drift))}


def shares(first: np.ndarray, horizon: int) -> str:
    return " / ".join(f"{(first <= h).mean():.0%}" for h in HORIZONS if h <= horizon)


def w1_table_check(model, rng, c0, real, res, g, per_n: int) -> None:
    print("\nW1. the frozen G_TABLE against fresh plan days (the bet's mean a day, g(N) - min(S, 20), should be ~0)")
    p = model.p_for(bd.PLAN)
    for n in (10, 20, 30, 44, 60, 90):
        _, s = day_sim(model, rng, np.full(per_n, n), p, 0.0, c0, real, res)
        cap = np.minimum(s, bp.DAY_CAP)
        se = cap.std(ddof=1) / math.sqrt(per_n)
        print(f"  N {n:3d}: table {g[n]:+.3f}, fresh {cap.mean():+.3f} (se {se:.3f}); bet mean {g[n] - cap.mean():+.3f}"
              f"; a day's sd {s.std():.2f} stakes, share of days above the cap {(s > bp.DAY_CAP).mean():.2%}")


def w2_cost_conversion(models, c0, real) -> float:
    """The design's amm=True conversion against the book's own numbers on F's LOOK buys; returns the mean error a buy
    in stakes (positive: the design's book result is too high)."""
    look = models["LOOK"]["buys"]
    pol = np.array([b.policy for b in look])
    truth = np.array([b.policy_book for b in look])
    grad = np.array([b.grad for b in look])
    conv = bd.to_book(pol, c0, real)
    err = conv - truth
    print("\nW2. the cost conversion (audited -> book, renet amm=True for every buy) on F's LOOK buys")
    print(f"  {len(look)} buys, {grad.mean():.1%} graduated; mean error {err.mean():+.3f} points a buy "
          f"(graduates {err[grad].mean():+.3f}, never-graduates {err[~grad].mean():+.3f}); at 44 buys a day "
          f"{44 * err.mean() / 100:+.3f} stakes a day of bet drift against the plan")
    return float(err.mean() / 100)


def w3_w4_w5(models, rng, c0, real, res, g, sims: int, horizon: int) -> None:
    model = models["LOOK"]["model"]
    print(f"\nW3. fires by day {' / '.join(map(str, HORIZONS))} ({sims} runs); 'design' = one {horizon}-day run, "
          f"'deployed' = the warning restarts with each certification test ({TEST_DAYS} days)")
    for per_day in (30.0, 44.0):
        for edge in (bd.PLAN, 0.0, -3.0):
            p, shift = ev.lever(model, edge)
            r = paths(model, rng, c0, real, res, g, per_day, p, shift, sims, horizon)
            print(f"  {per_day:.0f} a day, truth {edge:+.0f}%: design {shares(r['first'][None], horizon)}; "
                  f"deployed {shares(r['first'][TEST_DAYS], horizon)}; bet drift {r['drift']:+.3f} stakes a day")
    print(f"\nW4. the plan true, a share of each day's buys never scored (counted -{res:.4f} stakes, as the ledger "
          "does)")
    p = model.p_for(bd.PLAN)
    for per_day, u in ((44.0, 0.01), (44.0, 0.02), (44.0, 0.05), (30.0, 0.02)):
        r = paths(model, rng, c0, real, res, g, per_day, p, 0.0, sims, horizon, unscored=u)
        print(f"  {per_day:.0f} a day, {u:.0%} unscored: false alarms design {shares(r['first'][None], horizon)}; "
              f"deployed {shares(r['first'][TEST_DAYS], horizon)}; bet drift {r['drift']:+.3f} stakes a day")
    print("  drift alone (no noise), 1/24 bet: days to reach 20 = ln 20 / ln(1 + d / 24): "
          + "; ".join(f"d {d:.2f} -> {math.log(bp.FIRE) / math.log(1 + d / 24):.0f} days" for d in (0.25, 0.5, 1, 2)))
    print("\nW5. the plan true under another shape (44 a day)")
    fat = dataclasses.replace(model, xi=0.7)
    p_fat = fat.p_for(bd.PLAN)
    r = paths(fat, rng, c0, real, res, g, 44.0, p_fat, 0.0, sims, horizon)
    print(f"  fatter tail (xi 0.7, jackpot rate {p_fat:.2%}): false alarms design {shares(r['first'][None], horizon)}; "
          f"deployed {shares(r['first'][TEST_DAYS], horizon)}; drift {r['drift']:+.3f}")
    p0, shift = ev.lever(model, bd.PLAN, how="body")
    r = paths(model, rng, c0, real, res, g, 44.0, p0, shift, sims, horizon)
    print(f"  the plan through the body (jackpots {p0:.2%}, every result {shift:+.1f} points): false alarms design "
          f"{shares(r['first'][None], horizon)}; deployed {shares(r['first'][TEST_DAYS], horizon)}; drift "
          f"{r['drift']:+.3f}")


# -------------------------------------------------------------------------------------------------- test C

def trend_z(s: np.ndarray, j: np.ndarray) -> float:
    p = j.mean()
    if p in (0.0, 1.0):
        return 0.0
    t = s - s.mean()
    return float((t * j).sum() / math.sqrt(p * (1 - p) * (t ** 2).sum()))


def within_day_p(s: np.ndarray, j: np.ndarray, day: np.ndarray, rng, shuffles: int = 400) -> float:
    """The trend statistic's one-sided p from shuffling the scores WITHIN each day (the day's composition kept)."""
    z = trend_z(s, j)
    t = s - s.mean()
    denom = math.sqrt(max(1e-12, j.mean() * (1 - j.mean()) * (t ** 2).sum()))
    keys = day[None, :] + rng.random((shuffles, len(s)))     # sorting by day + noise permutes inside each day
    order = np.argsort(keys, 1)
    zs = (t[order] * j[None, :]).sum(1) / denom
    return float((zs >= z - 1e-12).mean())


def c_draw(rng, n_days: int, per_day: int, rates: np.ndarray, rho: float, c: float) -> tuple:
    """Scores and jackpots for n_days x per_day buys. Each day's jackpot rate is beta-distributed (mean the pooled
    rate, correlation rho; 0 = none) and its score distribution shifts with the same day factor by c (an ordered
    probit on the base shares). Within a day the jackpot odds by score are `rates` scaled to the day's rate."""
    n = n_days * per_day
    day = np.repeat(np.arange(n_days), per_day)
    pooled = float((C_SHARE * rates).sum())
    z = rng.standard_normal(n_days)
    if rho > 0:
        a = pooled * (1 - rho) / rho
        pd = stats.beta.ppf(stats.norm.cdf(z), a, a * (1 - pooled) / pooled)
    else:
        pd = np.full(n_days, pooled)
    cuts = stats.norm.ppf(np.cumsum(C_SHARE)[:-1])
    latent = rng.standard_normal(n) + c * z[day]
    s = np.searchsorted(cuts, latent).astype(float)
    r = rates[s.astype(int)] * (pd[day] / pooled)
    j = (rng.random(n) < np.minimum(r, 1.0)).astype(float)
    return s, j, day


def c_pass(s, j, day, rng, perm: bool) -> bool:
    if perm:
        if within_day_p(s, j, day, rng) >= 0.05:
            return False
    elif trend_z(s, j) <= Z_CUT:
        return False
    top, bot = j[s == 3], j[s == 0]
    if not (top.size and bot.size):
        return False
    gaps = rng.choice(top, (BOOT, top.size)).mean(1) - rng.choice(bot, (BOOT, bot.size)).mean(1)
    return bool(np.percentile(gaps, 5) > 0)


def c_cell(rng, n_days: int, per_day: int, rates: np.ndarray, rho: float, c: float, sims: int) -> tuple[float, float]:
    plain = perm = 0
    for _ in range(sims):
        s, j, day = c_draw(rng, n_days, per_day, rates, rho, c)
        plain += c_pass(s, j, day, rng, False)
        perm += c_pass(s, j, day, rng, True)
    return plain / sims, perm / sims


def test_c(rng, sims: int) -> None:
    null = np.full(4, C_POOLED)
    print(f"\nC1. test C's false-alarm rate with NO effect, 1,200 scored buys ({sims} runs): registered test / with "
          f"the trend p from within-day permutations")
    a, b = c_cell(rng, 60, 20, null, 0.0, 0.0, sims)
    print(f"  buys independent (as --power simulated): {a:.1%} / {b:.1%}")
    for rho in (0.03, 0.10):
        for c in (0.0, 0.3, 0.6, 1.0):
            a, b = c_cell(rng, 60, 20, null, rho, c, sims)
            print(f"  60 days x 20, day rho {rho:.2f}, score-day link c {c:.1f}: {a:.1%} / {b:.1%}")
    print(f"\nC2. power at half of F's effect ({sims} runs): registered / within-day permutation")
    for pooled in (C_POOLED, 0.05):
        half = pooled * (1 + 0.5 * (C_RATES / C_POOLED - 1))
        for n in (1200, 900, 600):
            a, b = c_cell(rng, n // 20, 20, half, 0.0, 0.0, sims)
            d, e = c_cell(rng, n // 20, 20, half, 0.03, 0.3, sims)
            print(f"  jackpots {pooled:.1%}, {n} buys: independent {a:.0%} / {b:.0%}; clustered (rho 0.03, c 0.3) "
                  f"{d:.0%} / {e:.0%}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--only", choices=["w", "c"], help="run only the warning's or test C's part")
    a = ap.parse_args(argv)
    t0 = time.time()
    rng = np.random.default_rng(SEED)
    if a.only != "c":
        with contextlib.redirect_stdout(io.StringIO()):
            models, _, _ = ev.build_models(rng)
        model = models["LOOK"]["model"]
        c0, real, res = bd.costs()
        g = g_arr()
        print(f"the plan's world (LOOK): jackpot rate {model.p_for(bd.PLAN):.2%}; reserve {res:.4f}; loss budget "
              f"{STAKE_CAP:g}; certify.TEST_DAYS {TEST_DAYS}")
        w1_table_check(model, rng, c0, real, res, g, 600 if a.quick else 4000)
        w2_cost_conversion(models, c0, real)
        w3_w4_w5(models, rng, c0, real, res, g, 60 if a.quick else 300, 540)
    if a.only != "w":
        test_c(rng, 100 if a.quick else 1000)
    print(f"\n{time.time() - t0:.0f} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
