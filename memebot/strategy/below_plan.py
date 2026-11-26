"""The "below the plan" warning (Nov 7, the owner's yes; research/EDGE_VS_LUCK_NOV06.md section 9, Ideas #369).

REPORT ONLY: it never says GO, never trades and never changes a setting. The certification (certify.py) can only say
"yes" (GO) or "not yet"; this is the missing "no": a betting score on the certification's own written days against
"the edge is the plan or better", the plan being +3% a buy at the audited costs. It reaches FIRE with at most 1 in
FIRE (5%) chance if the plan holds, however long it runs (Ville's inequality), so a warning means "the edge is
probably below the plan: expect no GO, rethink the plan". It does not prove a loss.

FROZEN Nov 7, before its first day (research/below_plan_design.py computed the numbers on F and checked them):
- DAYS: the running certification test's days as its ledger wrote them (never rewritten), from START (or the test's
  own start, if later). A new certification test (a settings change, or the next test after 90 days) restarts it.
- A DAY: its result S in stakes and its OFFERED buys N (the ledger's n plus capped: the admitted count alone depends on
  the day's results). The factor is 1 + lam (g(N) - min(S, DAY_CAP)), g from G_TABLE (N above its end uses its last
  value, which only makes the bet smaller), one score per lam in LAMS, their mean.
- G_TABLE: the plan's mean day with N offered buys, admitted as the certification admits them (its loss budget and
  reserve), at the book's costs (the ledger's: the plan's +3% audited is -0.13% a buy there), capped at DAY_CAP:
  research/below_plan_design.py, seed 1107, the LOOK shape of research/tail_study.py's model.
- THE COSTS IT WAS SET IN: FROZEN_COSTS, the book's default costs. Under other costs it isn't shown.
- WARNS once the score reaches FIRE; the first day it did stays the warning's day.
- CHECK (the design's simulation, 600 runs of 540 days, CHECK_LINE): with the plan true it warned 3-4% of the time by
  18 months (under the 5% it promises); at 0% a buy (audited) 48-56% of runs by 6 months, 84-88% by a year; at -3%
  70-80% by 3 months.

AMENDED Nov 9 (REVIEW15, research/REVIEW15_STATS_NOV08.md section 1, the owner's yes; EXPOSURE_LOG.md, Amendments),
before any of its days was read:
- W1: for the warning only, an unscored buy (the ledger's unresolved) counts 0, not -reserve, and leaves the offered
  count: S' = S + unresolved x reserve, N' = n + capped - unresolved. The certification keeps its -reserve. (With the
  plan true, 2% of buys unscored made it fire wrongly ~1 time in 4 within 6 months.) The line shows the count.
- W2: the score carries across certification tests run under the same settings (a test retired by its 90 days alone);
  it restarts only when the settings (the fingerprint) change, or isn't shown when the costs differ.

Registered in research/EXPOSURE_LOG.md's tests table. Not in the certification's fingerprint (nothing here trades).
"""

from __future__ import annotations

import math

from . import certify

START = "2026-11-08"
FIRE = 20.0
DAY_CAP = 20.0
LAMS = (1 / 24, 1 / 48, 1 / 96)
FROZEN_COSTS = {"buy_pct": 3.3667, "sell_amm_pct": 2.3323, "sell_curve_pct": 3.3667, "fixed_pct": 0.3143,
                "extra_sell_pct": 0.15}
G_TABLE: tuple[float, ...] = (   # research/below_plan_design.py, Nov 7 (seed 1107, 8,000 days a cell)
    0.000, -0.012, -0.013, -0.013, -0.016, -0.014, -0.013, -0.016, -0.023, -0.023, -0.012, -0.017, -0.019, -0.020,
    -0.026, -0.031, -0.038, -0.040, -0.040, -0.039, -0.037, -0.050, -0.048, -0.040, -0.038, -0.024, -0.017, -0.004,
    -0.003, 0.001, 0.012, 0.015, 0.030, 0.029, 0.021, 0.035, 0.031, 0.048, 0.055, 0.067, 0.075, 0.072, 0.085, 0.091,
    0.109, 0.141, 0.143, 0.155, 0.165, 0.181, 0.202, 0.211, 0.229, 0.238, 0.248, 0.267, 0.274, 0.309, 0.345, 0.368,
    0.377, 0.398, 0.431, 0.465, 0.489, 0.507, 0.531, 0.554, 0.552, 0.561, 0.583, 0.603, 0.618, 0.650, 0.675, 0.702,
    0.714, 0.738, 0.758, 0.782, 0.802, 0.819, 0.850, 0.870, 0.878, 0.891, 0.902, 0.936, 0.953, 0.966, 1.012, 1.044,
    1.053, 1.070, 1.089, 1.089, 1.111, 1.138, 1.155, 1.168, 1.178, 1.168, 1.186, 1.215, 1.237, 1.248, 1.279, 1.278,
    1.285, 1.306, 1.335, 1.394, 1.428, 1.444, 1.439, 1.442, 1.456, 1.469, 1.494, 1.519, 1.537)
CHECK_LINE = ("the design's check, 600 runs of 540 days (fires by day 90 / 180 / 365 / 540): at 30 buys a day "
              "+3% 1% / 2% / 3% / 3%, 0% 14% / 48% / 84% / 97%, -3% 70% / 99% / 100% / 100%; at 44 "
              "+3% 2% / 3% / 4% / 4%, 0% 25% / 56% / 88% / 99%, -3% 80% / 100% / 100% / 100%")


def g(n: int) -> float:
    return G_TABLE[min(max(n, 0), len(G_TABLE) - 1)] if G_TABLE else 0.0


def costs_match(book) -> bool:
    c = getattr(book, "costs", None)
    return c is not None and all(abs(getattr(c, k, math.nan) - v) < 5e-4 for k, v in FROZEN_COSTS.items())


def path(days: list, res: float) -> tuple[float, str | None]:
    """(the score after these days, the first day it reached FIRE or None). `days`: certify.Cohort, in order; `res`:
    one buy's reserve (certify.reserve), the stakes the ledger took for each unscored buy (W1 gives them back)."""
    logs = [0.0] * len(LAMS)
    first = None
    for c in days:
        offered = c.n + c.capped - c.unresolved
        bet = g(offered) - min(c.s + c.unresolved * res, DAY_CAP)
        for i, lam in enumerate(LAMS):
            logs[i] += math.log(max(1e-300, 1 + lam * bet))
        score = sum(math.exp(x) for x in logs) / len(LAMS)
        if first is None and score >= FIRE:
            first = c.day
    return (sum(math.exp(x) for x in logs) / len(LAMS) if days else 1.0), first


def carried(store, test: dict) -> tuple[list, float]:
    """W2: the running test's written days and, before them, those of the tests before it under the same settings
    (archived by certify under LEDGER_KEY_<j>), back to the last settings change; and the first such test's start."""
    days, start = certify.ledger(store, test), test["start"]
    j = test["j"] - 1
    while j >= 1:
        led = store.kv_get(f"{certify.LEDGER_KEY}_{j}") or {}
        if led.get("policy") != test["policy"] or led.get("j") != j:
            break
        days, start = certify.read_ledger(led) + days, led["start"]   # its void days too (certify.VOIDS)
        j -= 1
    return days, start


def lines(book, store, now: float) -> list[str]:
    """The report's line (report only)."""
    test = store.kv_get(certify.KV_KEY) if store is not None else None
    if not test or not G_TABLE:
        return []
    if not costs_match(book):
        return ["  below the plan (report only): not shown, its bar was set at the book's default costs"]
    allday, start = carried(store, test)
    since = max(START, certify.day_name(start))
    days = [c for c in allday if c.day >= since]
    if not days:
        return [f"  below the plan (report only, against +3% a buy): starts with the ledger's first day from {since}"]
    score, first = path(days, certify.reserve(book))
    unscored = sum(c.unresolved for c in days)
    out = [f"  below the plan (report only, against +3% a buy at the audited costs): {score:.2f} after {len(days)} "
           f"days from {since} (warns at {FIRE:g})"
           + (f"; {unscored} unscored buys counted 0 here (-1 stake each in the certification)" if unscored else "")]
    if first:
        out.append(f"  BELOW THE PLAN since {first}: the edge is probably under +3% a buy. Expect no GO; the plan "
                   "needs rethinking (this doesn't prove a loss)")
    return out
