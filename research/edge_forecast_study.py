"""How much of F's +8.1% a buy should we expect forward, and how likely is a GO? (Oct 21, the sixth review's Part B
question 1a, done here while the reviewer was out of tokens)

The certification now counts only the coins the bot would buy (Ideas #336). On F's daytime days (Oct 2-14, already
read) those made +8.1% a buy at the book's costs, and the 90-day test said GO 70-86% of the time
(research/go_timing_study.py). That figure treats +8.1% as the truth. It isn't: it is 13 days, two weeks that
disagree (+12.6% then +4.8%), a few jackpots, and a population chosen after looking at F (B.1). This asks:

  1. how sure are we that the edge on these coins is above 0, from F alone (whole days resampled)?
  2. is it fading inside F (the day-by-day trend, week 1 against week 2)?
  3. what should we expect forward once a sceptical prior is applied (a normal prior centred on 0)?
  4. so what is the chance of GO, integrating over that uncertainty instead of assuming +8.1%?

DATA: only research/shadow_oct16.csv, through research/go_timing_study.py (load(look_only=True): daytime rule buys,
Oct 2-14, the coins the bot would buy by the certification's decision classes, book costs, the bot's exits). The
GO simulation is go_timing_study's (certify's admission, loss budget, mixture score and GO conditions).

RESULTS (Oct 21; 20,000 day-block resamples, GO at 2,000 tests a point)
  1. F alone: +8.1% a buy, 90% interval [+0.8, +15.8] (whole days resampled; standard error 4.5 points); 3.5% of
     resamples at or below 0. Without the best coin +5.7% (8% at or below 0), without the best 3 +4.6% (14%),
     without the best 10 +1.9% (30%). The typical day +3.3%, 8 of 13 days up.
  2. No measurable fade: the day-by-day trend is -0.05 points a day [-2.3, +1.7]. Week 2 minus week 1 is -7.8
     [-24, +8]: noise of that size is what two weeks of jackpot-driven days look like.
  3. Forward, with a sceptical prior centred on 0 (an edge of +10 points or more a buy is unusual for a strategy that
     pays ~6% a round trip in fees):
       prior sd 3 points: expect +2.5% (sd 2.5), 16% chance the edge is at or below 0;
       prior sd 5: +4.4% (sd 3.4), 9%;
       prior sd 10: +6.7% (sd 4.1), 5%.
     If only week 2 counts (a faded edge): +3.0% (sd 3.0).
  4. GO is slower on these coins than on the replay's. There are fewer of them, ~42 a day against ~65, so less
     evidence a day; the replay-population curve in go_timing_study's "what a buy would have to make" doesn't apply
     to the certification any more. If the edge were exactly X, GO within 90 days:
       test 2: +4 7%, +6 32%, +8 75%, +10 94%;
       test 3: +4 5%, +6 30%, +8 69%, +10 93%.
     Averaged over the belief instead of assuming +8.1% (75% / 69%):
       F alone 59% / 57%;
       prior sd 10: 48% / 47%;
       prior sd 5: 27% / 25%;
       prior sd 3: 9% / 7%;
       week 2 only: 15% / 13%.
  5. Dropping the mixture's three smallest bets (BET_KS 4-7) moves this little: test 2, prior sd 5, 27% -> 30%; test
     3 25% -> 26%. The test's design isn't the bottleneck: the size of the edge is.
  So: the edge on the coins the bot buys is probably positive (about 90% under a sceptical prior). It is probably
  smaller than F's +8.1%, and a GO within the first 90 days is more likely not to come (roughly 1 in 4, up to 1 in
  2 if F's level is near the truth). A test that ends without a GO starts the next one, with a higher bar.

  python research/edge_forecast_study.py      # ~2 minutes
"""

from __future__ import annotations

import sys
from math import erf
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import go_timing_study as gt  # noqa: E402

from memebot.strategy.certify import TEST_DAYS, alpha  # noqa: E402

SEED, DRAWS = 37, 20000
PRIOR_SDS = (3.0, 5.0, 10.0)           # sceptical priors: the edge a buy, centred on 0, this many points of spread
GRID = np.arange(-4.0, 16.5, 1.0)      # edges a buy (points) at which the GO chance is simulated
GO_SIMS = 2000


def per_day(days) -> tuple[list[str], np.ndarray, np.ndarray]:
    """(day names, the day's summed result in stakes, its buys), before the certification's loss budget."""
    names = [d for d in gt.DAYS if days[d]]
    s = np.array([sum(b[2] for b in days[d]) for d in names])
    n = np.array([len(days[d]) for d in names])
    return names, s, n


def block_means(s, n, rng, draws=DRAWS) -> np.ndarray:
    """The per-buy mean over whole days drawn with replacement."""
    pick = rng.integers(0, len(s), (draws, len(s)))
    return s[pick].sum(1) / n[pick].sum(1)


def trimmed(days, top: int) -> tuple[np.ndarray, np.ndarray]:
    """Per-day sums and counts without the `top` best buys of the whole set."""
    best = sorted((b for d in days.values() for b in d), key=lambda b: -b[2])[:top]
    cut = {(b[0], b[2]) for b in best}
    names = [d for d in gt.DAYS if days[d]]
    s = np.array([sum(b[2] for b in days[d] if (b[0], b[2]) not in cut) for d in names])
    n = np.array([sum(1 for b in days[d] if (b[0], b[2]) not in cut) for d in names])
    return s, n


def go_curve(days, res, rng, j: int, ks=None) -> dict[float, float]:
    """P(GO within TEST_DAYS) for test j if the true edge a buy were each point of GRID (F's days moved to it).
    `ks`: another set of bets for the mixture than certify's BET_KS."""
    flat = [b[2] for d in days.values() for b in d]
    mean = float(np.mean(flat))
    out = {}
    saved = gt.BET_KS
    if ks is not None:
        gt.BET_KS = ks
    try:
        for mu in GRID:
            s_lib, n_lib = gt.library(days, mu / 100 - mean, 0, res, rng)
            out[float(mu)] = float(np.mean(gt.go_days(s_lib, n_lib, j, rng, sims=GO_SIMS) <= TEST_DAYS))
    finally:
        gt.BET_KS = saved
    return out


def integrate(curve: dict[float, float], mu: float, sd: float) -> float:
    """The GO chance averaged over a normal belief about the edge (mean mu, sd sd, both in points)."""
    xs = np.array(sorted(curve))
    w = np.exp(-0.5 * ((xs - mu) / sd) ** 2)
    w /= w.sum()
    return float((w * np.array([curve[x] for x in xs])).sum())


def main() -> None:
    from memebot.cli import boost_book
    from memebot.config import Config
    from memebot.strategy.certify import reserve

    rng = np.random.default_rng(SEED)
    res = reserve(boost_book(Config(), None, api=None))
    days = gt.load(look_only=True)
    names, s, n = per_day(days)
    mu = s.sum() / n.sum() * 100
    bm = block_means(s, n, rng) * 100
    se = float(bm.std())
    lo, hi = np.percentile(bm, [5, 95])
    print(f"F's daytime coins the bot would buy, Oct 2-14: {n.sum()} buys on {len(names)} days, {mu:+.1f}% a buy "
          f"(book costs, the bot's exits)")
    print(f"1. whole days resampled: 90% interval [{lo:+.1f}, {hi:+.1f}], standard error {se:.1f} points; "
          f"{np.mean(bm <= 0):.1%} of the resamples at or below 0")
    for top in (1, 3, 10):
        ts, tn = trimmed(days, top)
        tb = block_means(ts, tn, rng) * 100
        print(f"   without the best {top:>2}: {ts.sum() / tn.sum() * 100:+.1f}% a buy, [{np.percentile(tb, 5):+.1f}, "
              f"{np.percentile(tb, 95):+.1f}], {np.mean(tb <= 0):.1%} at or below 0")
    mom = s / n * 100
    print(f"   median of the 13 day means {np.median(mom):+.1f}% (days up: {int((s > 0).sum())} of {len(s)})")

    # 2. fading?
    x = np.arange(len(names), dtype=float)
    w = n / n.sum()
    xm, ym = (w * x).sum(), (w * mom).sum()
    slope = float((w * (x - xm) * (mom - ym)).sum() / (w * (x - xm) ** 2).sum())
    sl = []
    for _ in range(4000):
        k = rng.integers(0, len(s), len(s))
        xx, yy, ww = x[k], mom[k], n[k] / n[k].sum()
        den = (ww * (xx - (ww * xx).sum()) ** 2).sum()
        if den > 0:
            sl.append((ww * (xx - (ww * xx).sum()) * (yy - (ww * yy).sum())).sum() / den)
    a, b = np.percentile(sl, [5, 95])
    half = len(names) // 2 + 1
    w1 = s[:half].sum() / n[:half].sum() * 100
    w2 = s[half:].sum() / n[half:].sum() * 100
    b1 = block_means(s[:half], n[:half], rng) * 100
    b2 = block_means(s[half:], n[half:], rng) * 100
    print(f"2. the trend: {slope:+.2f} points a buy per day [{a:+.2f}, {b:+.2f}] (buy-weighted, days resampled); "
          f"{names[0][5:]}-{names[half - 1][5:]} {w1:+.1f}% [{np.percentile(b1, 5):+.1f}, {np.percentile(b1, 95):+.1f}], "
          f"{names[half][5:]}-{names[-1][5:]} {w2:+.1f}% [{np.percentile(b2, 5):+.1f}, {np.percentile(b2, 95):+.1f}]; "
          f"the second minus the first {w2 - w1:+.1f} [{np.percentile(b2 - b1, 5):+.1f}, "
          f"{np.percentile(b2 - b1, 95):+.1f}]")

    # 3. a sceptical prior: normal, centred on 0
    print("3. forward, with a sceptical prior (normal, centred on 0) and F as the evidence (normal, se above):")
    post = {}
    for sd0 in PRIOR_SDS:
        k = sd0 ** 2 / (sd0 ** 2 + se ** 2)
        pm, ps = k * mu, (sd0 ** 2 * se ** 2 / (sd0 ** 2 + se ** 2)) ** 0.5
        post[sd0] = (pm, ps)
        p0 = 0.5 * (1 + erf((0 - pm) / (ps * 2 ** 0.5)))
        print(f"   prior sd {sd0:>4.0f} points: expect {pm:+.1f}% a buy (sd {ps:.1f}), chance the edge is at or below 0 "
              f"{p0:.0%}")

    # the second week alone, as the prior's data (a fading edge)
    se2 = float(b2.std())
    k = 5.0 ** 2 / (5.0 ** 2 + se2 ** 2)
    w2pm, w2ps = k * w2, (25 * se2 ** 2 / (25 + se2 ** 2)) ** 0.5
    print(f"   if only the second week counts (a faded edge), prior sd 5: expect {w2pm:+.1f}% (sd {w2ps:.1f})")

    # 4. the chance of GO, over that belief
    print("4. the chance of GO within the 90-day test, averaged over the belief (the curve: F's days moved to each "
          "edge):")
    for j in (2, 3):
        curve = go_curve(days, res, rng, j)
        pts = ", ".join(f"{m:+.0f}: {curve[m]:.0%}" for m in (0.0, 2.0, 4.0, 6.0, 8.0, 10.0))
        print(f"   test {j} (GO at {1 / alpha(j):.0f}) if the edge were exactly ... {pts}")
        cells = [f"taking +{mu:.1f}% as true {integrate(curve, mu, 0.01):.0%}",
                 f"F alone (sd {se:.1f}) {integrate(curve, mu, se):.0%}"]
        cells += [f"prior sd {sd0:.0f} {integrate(curve, *post[sd0]):.0%}" for sd0 in PRIOR_SDS]
        cells.append(f"second week only {integrate(curve, w2pm, w2ps):.0%}")
        print("      averaged: " + "; ".join(cells))

    # 5. the mixture's smallest bets (2^-8 .. 2^-10 of the score a stake) grow too slowly to reach the bar within 90
    # days at any edge here, so they only dilute the average: the same test with bets 2^-4 .. 2^-7 (still valid: any
    # mixture fixed in advance is)
    print("5. the same, if the mixture kept only its bets 1/16 .. 1/128 (BET_KS 4-7 instead of 4-10):")
    for j in (2, 3):
        curve = go_curve(days, res, rng, j, ks=tuple(range(4, 8)))
        pts = ", ".join(f"{m:+.0f}: {curve[m]:.0%}" for m in (0.0, 2.0, 4.0, 6.0, 8.0, 10.0))
        print(f"   test {j}: {pts}; averaged, prior sd 5 {integrate(curve, *post[5.0]):.0%}, F alone "
              f"{integrate(curve, mu, se):.0%}")


if __name__ == "__main__":
    main()
