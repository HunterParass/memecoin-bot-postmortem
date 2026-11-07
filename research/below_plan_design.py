"""The "below the plan" warning's frozen numbers, computed on F and checked by simulation (Nov 7, the owner's yes;
research/EDGE_VS_LUCK_NOV06.md section 9, Ideas #369). F ONLY: research/tail_study.py's model, which refuses any row
on or after 2026-10-17.

The warning is a betting score on the certification's own written days against "the edge is the plan or better",
the plan being +3% a buy at the audited costs. Each day multiplies it by 1 + lam (g(N_d) - min(S_d, DAY_CAP)), S_d the
day's result in stakes and N_d its buys AS THE LEDGER COUNTS THEM: the book's costs (not the audited ones) and the
certification's daily loss budget (memebot/strategy/certify.cohorts: a buy is turned away once the day's settled
result, less every open buy at the reserve, would pass -STAKE_CAP). N_d is the day's OFFERED buys, the ledger's n plus
capped: the admitted count alone depends on the day's results (a bad day stops admitting), so a table by it would
change with how many buys a day offers, which the bet can't know. g(N) is the plan's average day with N offered buys,
admitted as the certification does, capped at DAY_CAP stakes. Under the plan E[factor | N] = 1, so the score is a
fair bet against the plan (Ville: it reaches FIRE with at most 1 / FIRE = 5% chance, however long it runs), as long
as days above DAY_CAP stakes are no richer than the model's tail.

What this script fixes (copied into memebot/strategy/below_plan.py as G_TABLE and LAMS):
- the plan's world: the LOOK shape (the bot's own look and exits, as the certification counts), its jackpot rate set
  so a buy makes PLAN % at the audited costs, the day clustering and swing calibrated on F;
- each simulated buy's result moved to the book's costs (SideCosts.renet, sold on PumpSwap: most buys graduate, and
  every jackpot does), its hold from the model, its time uniform over 06:00-24:00 UTC (the night skip);
- the certification's admission with its STAKE_CAP and the book's reserve, then g(N) = the mean of min(S, DAY_CAP)
  over GDAYS simulated days for each N offered buys (N 1..N_MAX; a busier day uses g(N_MAX)), each cell averaged
  with its SMOOTH neighbours on each side (the simulation's noise);
- the bets: N8's mixture (1/24, 1/48, 1/96) unless a g(N) is so low that a +DAY_CAP day could take a factor below 0,
  then the largest lam that can't, halved twice.

Then the check: SIMS paths of 540 days at 30 and 44 buys a day, in the plan's world and at 0% and -3% a buy (through
the jackpot rate, research/edge_vs_luck_sim.lever), with the frozen table: how often and how soon it fires.

  python research/below_plan_design.py            # ~5-10 minutes; prints the table and the check
  python research/below_plan_design.py --quick    # fewer days, for a look

RESULTS (Nov 7, the full run): the plan's world: jackpot rate 3.28%, +2.99% a buy audited, -0.13% at the book's
  costs (reserve 1.0046, loss budget 8). g(N) runs from -0.01 to -0.05 stakes a day up to ~25 offered buys, then
  rises as the loss budget cuts bad days short (the table is in memebot/strategy/below_plan.py); min -0.050, so
  N8's bets (1/24, 1/48, 1/96) stand. Fires by day 90 / 180 / 365 / 540 (600 runs each):
    30 a day: plan true 1 / 2 / 3 / 3%; 0% 14 / 48 / 84 / 97%; -3% 70 / 99 / 100 / 100%
    44 a day: plan true 2 / 3 / 4 / 4%; 0% 25 / 56 / 88 / 99%; -3% 80 / 100 / 100 / 100%
"""

from __future__ import annotations

import argparse
import contextlib
import io
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))

import edge_vs_luck_sim as ev  # noqa: E402

from memebot.config import Config  # noqa: E402
from memebot.risk.costs import CostModel  # noqa: E402
from memebot.strategy.boost import ShadowBook  # noqa: E402
from memebot.strategy.certify import STAKE_CAP  # noqa: E402

PLAN = 3.0                       # % a buy at the audited costs
DAY_CAP, FIRE = 20.0, 20.0
LAMS_N8 = (1 / 24, 1 / 48, 1 / 96)
N_MAX = 120
GDAYS = 8_000                    # simulated days for each N
SMOOTH = 5
SEED = 1107
DAY_START, DAY_END = 6 * 3600.0, 86400.0


def costs():
    book = ShadowBook(Config().strategies.boost, None, costs=CostModel(Config().execution))
    c0, real = book.costs, book.realistic_costs
    return c0, real, 1 + (c0.fixed_pct + c0.extra_sell_pct) / 100


def to_book(x: np.ndarray, c0, real) -> np.ndarray:
    """SideCosts.renet(c0 <- real, amm=True), vectorised: an audited result in % at the book's costs."""
    gross = (1 + x / 100 + real.fixed_pct / 100) / ((1 - real.buy_pct / 100) * (1 - real.sell_amm_pct / 100))
    return (gross * (1 - c0.buy_pct / 100) * (1 - c0.sell_amm_pct / 100) - c0.fixed_pct / 100 - 1) * 100


def admitted(t: np.ndarray, hold: np.ndarray, r: np.ndarray, res: float, cap: float = STAKE_CAP) -> np.ndarray:
    """Which of a day's buys (sorted by time; r in stakes) certify.cohorts admits."""
    n = len(t)
    ex = t + hold
    before = np.tri(n, k=-1, dtype=bool)                      # j < i
    done = before & (ex[None, :] <= t[:, None])
    settled = done.astype(float) @ r
    still = (before & ~done).sum(1)
    bad = settled - (still + 1) * res < -cap
    keep = np.ones(n, bool)
    if not bad.any():
        return keep
    k = int(bad.argmax())
    keep[k:] = False
    for i in range(k, n):                                      # the state differs from here: one buy at a time
        a = keep[:i]
        s = r[:i][a & (ex[:i] <= t[i])].sum()
        o = int((a & (ex[:i] > t[i])).sum())
        keep[i] = not (s - (o + 1) * res < -cap)
    return keep


def days(model, rng, counts: np.ndarray, p: float, c0, real, res: float) -> tuple[np.ndarray, np.ndarray]:
    """(admitted buys, their result in stakes at the book's costs) for days with these offered buy counts."""
    pd, m = model.day_effects(rng, len(counts), p)
    day_of = np.repeat(np.arange(len(counts)), counts)
    x, hold, _ = model.draw(len(day_of), rng, p_by=pd[day_of], mult=m[day_of])
    r = to_book(x, c0, real) / 100
    t = rng.uniform(DAY_START, DAY_END, len(day_of))
    n_out, s_out = np.zeros(len(counts), int), np.zeros(len(counts))
    starts = np.concatenate([[0], np.cumsum(counts)])
    for d in range(len(counts)):
        a, b = starts[d], starts[d + 1]
        o = np.argsort(t[a:b])
        keep = admitted(t[a:b][o], hold[a:b][o], r[a:b][o], res)
        n_out[d], s_out[d] = keep.sum(), r[a:b][o][keep].sum()
    return n_out, s_out


def g_table(model, rng, c0, real, res: float, per_n: int) -> np.ndarray:
    """g(N), N 0..N_MAX: the plan's mean day with N offered buys, admitted as the certification does, capped."""
    g = np.zeros(N_MAX + 1)
    for k in range(1, N_MAX + 1):
        _, s = days(model, rng, np.full(per_n, k), model.p_for(PLAN), c0, real, res)
        g[k] = float(np.minimum(s, DAY_CAP).mean())
    # each cell's simulation noise, averaged out over its neighbours (+-SMOOTH); g(0) = 0 exactly (no buys, no bet)
    out = g.copy()
    for k in range(1, N_MAX + 1):
        lo, hi = max(1, k - SMOOTH), min(N_MAX, k + SMOOTH)
        out[k] = g[lo:hi + 1].mean()
    return out


def lams_for(g: np.ndarray) -> tuple[float, float, float]:
    low = float(g.min())
    if low > DAY_CAP - 1 / LAMS_N8[0]:
        return LAMS_N8
    top = 1 / (1.01 * (DAY_CAP - low))
    return top, top / 2, top / 4


def check(model, rng, c0, real, res: float, g, lams, per_day: float, edge: float, sims: int, horizon: int) -> list:
    """The share of `sims` paths of `horizon` days that fire by day 90 / 180 / 365 / 540 when the truth is `edge`."""
    p, shift = ev.lever(model, edge)
    scale = per_day / model.counts.mean()
    fired = np.full(sims, horizon + 1)
    for i in range(sims):
        raw = model.day_counts(rng, horizon, scale)
        if shift:
            pd, m = model.day_effects(rng, horizon, p)
            day_of = np.repeat(np.arange(horizon), raw)
            x, hold, _ = model.draw(len(day_of), rng, p_by=pd[day_of], shift=shift, mult=m[day_of])
            n, s = _admit_all(raw, x, hold, rng, c0, real, res)
        else:
            n, s = days(model, rng, raw, p, c0, real, res)
        gn = g[np.minimum(raw, N_MAX)]
        logs = [np.cumsum(np.log(np.maximum(1e-300, 1 + lam * (gn - np.minimum(s, DAY_CAP))))) for lam in lams]
        w = np.logaddexp.reduce(np.array(logs), 0) - math.log(len(lams))
        hit = w >= math.log(FIRE)
        if hit.any():
            fired[i] = int(hit.argmax()) + 1
    return [float((fired <= h).mean()) for h in (90, 180, 365, 540) if h <= horizon]


def _admit_all(raw, x, hold, rng, c0, real, res):
    r = to_book(x, c0, real) / 100
    t = rng.uniform(DAY_START, DAY_END, len(r))
    starts = np.concatenate([[0], np.cumsum(raw)])
    n, s = np.zeros(len(raw), int), np.zeros(len(raw))
    for d in range(len(raw)):
        a, b = starts[d], starts[d + 1]
        o = np.argsort(t[a:b])
        keep = admitted(t[a:b][o], hold[a:b][o], r[a:b][o], res)
        n[d], s[d] = keep.sum(), r[a:b][o][keep].sum()
    return n, s


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--quick", action="store_true")
    a = ap.parse_args(argv)
    rng = np.random.default_rng(SEED)
    with contextlib.redirect_stdout(io.StringIO()):
        models, _, _ = ev.build_models(rng)
    model = models["LOOK"]["model"]
    c0, real, res = costs()
    x = model.draw(400_000, rng, p=model.p_for(PLAN))[0]
    print(f"the plan's world (LOOK): jackpot rate {model.p_for(PLAN):.2%}, {x.mean():+.2f}% a buy audited, "
          f"{to_book(x, c0, real).mean():+.2f}% at the book's costs; reserve {res:.4f}, loss budget {STAKE_CAP:g}")
    g = g_table(model, rng, c0, real, res, 1_000 if a.quick else GDAYS)
    lams = lams_for(g)
    print("G_TABLE = (" + ", ".join(f"{v:.3f}" for v in g) + ")")
    print(f"LAMS = ({', '.join(f'1 / {1 / x:.2f}' for x in lams)})   (min g {g.min():+.3f})")
    sims, horizon = (100, 365) if a.quick else (600, 540)
    for per_day in (30.0, 44.0):
        for edge in (PLAN, 0.0, -3.0):
            shares = check(model, rng, c0, real, res, g, lams, per_day, edge, sims, horizon)
            print(f"  {per_day:.0f} buys a day, truth {edge:+.0f}% audited: fires by day 90/180/365/540 "
                  + " / ".join(f"{v:.0%}" for v in shares))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
