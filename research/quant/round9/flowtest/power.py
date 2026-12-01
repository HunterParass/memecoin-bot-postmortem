"""Round 9, flowtest: how likely the read is to pass a real effect (PLAN_TEST.md section 6), from the pre-blind spread.

Reads research/shadow_oct16.csv only (refuses any trigger on or after 2026-10-17): the results of the bot's own daytime
buys (round 9 score's population B, daytime; Sept 25 - Oct 16, already-read exploratory data), as a pool of per-buy
results to resample. No feature is read here, so no feature is matched against a result.

The simulation: N buys over the window's days, each buy's result drawn from that pool. A candidate skips a random
share q of each day's buys whose results are lowered by L / q (the kept ones raised so the mean stays put): its true
lift over a random skip of the same size is then L points a trigger. The bar as read_test.py applies it: P under
0.05 / 6 against the within-day random skip (here its exact normal approximation; read_test.py permutes), and the
lift above zero in at least 75% of the 7-day blocks with 30+ buys. Deterministic (seed 29); ~1 min on one core.

  python -I research/quant/round9/flowtest/power.py
"""

from __future__ import annotations

import csv
import sys
from math import erf, sqrt
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT))

from memebot.strategy.boost import decision_class  # noqa: E402

EXPORT = ROOT / "research/shadow_oct16.csv"
BLIND = "2026-10-17"
ALPHA = 0.05 / 6
DAYS = 92            # Oct 17 - Jan 28 is 104 days; ~12 void (Nov 21 - Dec 2 at most of the void and its extension)
BLOCK_DAYS = 7
WEEK_MIN_BUYS, WEEK_SHARE = 30, 0.75
SIMS, NULL_SIMS, SEED = 2000, 40000, 29
LIFTS = (0.0, 1.0, 1.5, 2.0, 2.5, 3.0)


def pool() -> np.ndarray:
    out = []
    with EXPORT.open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["time_utc"] >= BLIND:
                raise SystemExit(f"a trigger on or after {BLIND}: this script never reads it")
            if r.get("bought_by_rule") != "True" or r.get("closed") != "True" or int(float(r["hour"])) < 6:
                continue
            if decision_class(r.get("decision")) not in ("bought", "account"):
                continue
            v = r.get("policy_ret_pct") or r.get("ret_pct")
            try:
                out.append(float(v))
            except (TypeError, ValueError):
                continue
    return np.array(out)


def p_normal(z: float) -> float:
    return 0.5 * (1 - erf(z / sqrt(2)))


def one(rng, res_pool: np.ndarray, n: int, q: float, lift: float) -> tuple[bool, float, bool]:
    """(passes by the normal approximation, the lift a trigger seen, the weeks' signs hold)."""
    day = np.sort(rng.integers(0, DAYS, n))
    x = rng.choice(res_pool, n)
    skip = rng.random(n) < q
    d = lift / q
    x = np.where(skip, x - d, x + d * q / (1 - q))
    m = np.bincount(day, minlength=DAYS).astype(float)
    k = np.bincount(day, weights=skip.astype(float), minlength=DAYS)
    s = np.bincount(day, weights=x, minlength=DAYS)
    s2 = np.bincount(day, weights=x * x, minlength=DAYS)
    kept = np.bincount(day, weights=np.where(skip, 0.0, x), minlength=DAYS)
    ok = (k > 0) & (k < m)
    mm = np.where(ok, m, 2.0)
    gap = np.where(ok, kept - s * (m - k) / mm, 0.0)       # kept minus a random skip's expected kept sum, by day
    var = float(np.where(ok, k * (m - k) / (mm * (mm - 1)) * (s2 - s * s / mm), 0.0).sum())
    p = p_normal(gap.sum() / sqrt(var)) if var > 0 else 1.0
    wk = np.arange(DAYS) // BLOCK_DAYS
    wgap = np.bincount(wk, weights=gap)
    wn = np.bincount(wk, weights=m)
    counted = wgap[wn >= WEEK_MIN_BUYS]
    signs = len(counted) >= 6 and (counted > 0).sum() >= WEEK_SHARE * len(counted)
    return p < ALPHA and signs, float(gap.sum()) / n, bool(signs)


def main() -> None:
    res = pool()
    print(f"pre-blind pool: {len(res)} daytime buys of the bot's own; per-buy spread (SD) {res.std():.1f} points, "
          f"clipped to -100..+300: {np.clip(res, -100, 300).std():.1f}")
    rng = np.random.default_rng(SEED)
    print(f"The lift a random skip reaches 1 time in 120 (P = 0.05/6), from {NULL_SIMS} skips with no effect (the "
          "skewed tail as it is), and the chance to PASS (that lift beaten AND 75%+ of the weeks up; in brackets "
          "the P part alone), by the true lift in points a trigger:")
    for n in (1000, 2000, 3000):
        for q in (0.135, 0.20, 0.27):
            null = np.array([one(rng, res, n, q, 0.0)[1] for _ in range(NULL_SIMS)])
            crit = float(np.quantile(null, 1 - ALPHA))
            cells = []
            for lift in LIFTS:
                sims = [one(rng, res, n, q, lift) for _ in range(SIMS)]
                cells.append(f"{lift:+.1f}: {np.mean([g > crit and s for _, g, s in sims]):.0%} "
                             f"({np.mean([g > crit for _, g, _ in sims]):.0%})")
            normal = 2.394 * res.std() * sqrt(q * (1 - q) / n)
            print(f"  N {n}, skip {q:.1%}: crit +{crit:.2f} (normal +{normal:.2f}); " + ", ".join(cells))


if __name__ == "__main__":
    main()
