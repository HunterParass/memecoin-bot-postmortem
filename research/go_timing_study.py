"""How long would the real-money certification take to say GO? (fifth outside review, Part B, Oct 20)

The certification (memebot/strategy/certify.py) scores whole days with a mixture of bets and says GO when the score
reaches 1/alpha_j (40 for the first test, 120 for the second, 240 for the third: every change of the settings that
change what a trade makes starts the next test), with 14+ days, 1,000+ buys and the last 14 days positive. A fat
tail (a few coins make most of the money) makes a day's result jumpy, and a jumpy edge takes longer to show. This
simulates the test on days drawn from what the bot has already seen, BEFORE any of the forward data is read.

DATA: only research/shadow_oct16.csv (F, read already). Its whole 85%-rule days with the scanner up, Oct 2-14 (13
days; Oct 15-16 lost most of their buys to the scanner outage), daytime buys only (06-24 UTC: the night skip is on),
each buy's result at the BOOK's costs (what the certification counts: the hybrid where scored, else the fixed sale).
F has no exit times: a graduate is taken as sold 5 minutes after it graduated, any other coin at the 2 h time stop
(the most it can hold, so the day's loss budget binds at least as often as it would).

A SIMULATED DAY: one of the 13 days at random, its buys drawn again with replacement (as many as it had, at their
times), each admitted as certify.cohorts admits them (the day's settled result less every open buy and the new one
at the reserve stays above -8 stakes). A test: 90 such days (TEST_DAYS). Scenarios: F as found; F without its single
best coin; half of F's edge; none (each result shifted so F's mean a buy is 0: under it a GO is a false one, at most
alpha by Ville's inequality).

RESULTS (Oct 20; 4,000 tests of 90 days each, the day library 6,500 days a scenario):
  F's 957 daytime rule buys on Oct 2-14: +2.3% a buy at book costs (median +0.1%, best +1318%). A day's result
  swings hard: +1.25 stakes on average, sd 8.4 (Oct 4 -6.6, Oct 8 +15.5); the 13 days as they came score 1.28.
  As found: GO by day 90 8% (test 1), 4% (test 2), 2% (test 3), and almost never by day 30. Without its single best
  coin (+0.9% a buy) 2% / 0.5% / 0.3%; half the edge about the same; no edge 0.2% / 0% / 0% (the false GO stays far
  under alpha, as it must).
  What the test needs: +4% a buy, GO by day 90 60% / 46% / 39%; +6%, 94% / 88% / 84% (median day 40-53); +8%, all
  of them, median day 26-35; +10%, median day 20-27. A later test number costs a few days and a few percent at a real
  edge; at F's edge every test number is close to hopeless.
  Capping winners in the score keeps it valid but doesn't help: the edge IS the tail (capped at +500% F makes +1.2%
  a buy, at +200% about 0), and most of a day's swing comes from the many -30 to -80% losers, not the jackpots.
  So: at the edge F showed, the certification won't say GO this year, and that is the test working. +2% a buy with
  this spread is hard to tell from zero in 90 days: a plain t-test on it would need about 7,000 buys, ~110 days, for
  one look (a power calculation for these conditions, not a proof that no test could; sixth review, finding 10).
  Real money needs a bigger edge first (an exit or entry change worth +4 points a buy or more), not a faster test.
  ADDED OCT 21 (the owner's question, what gets +4 points a buy): the same test on only the coins the bot's own look
  could buy (B.1's split: the replay also "buys" fast graduates inside the 15 s look and brief spikes the bot never
  sees at 85%). 568 of the 957: +8.1% a buy (the other 389 -6.2%), median buy +3.3% (all: +0.1%), 8 of 13 days up,
  Oct 2-8 +12.6% and Oct 9-14 +4.8%. GO within 90 days 86% / 76% / 70% (tests 1-3, median day 45-58); without its
  best coin (+5.7%) 60% / 43% / 36%; without its best 3 (+4.6%) 36% / 23% / 17%; no edge 0%. RERUN Oct 21 with the
  certification's explicit decision classes (fifth review, Part A; would_buy): 566 of the 957, +8.1% a buy (the rest
  -6.1%); GO 86% / 76% / 70%; without the best coin 59% / 43% / 35%; without the best 3 39% / 23% / 18%. So most of the missing
  "+4 points" is in what the certification counts, not in the trading. Caveats: F was read already (B.1 was found
  on it); these are still the replay's prices (B.1: ~1-2% dearer than the bot's own on shared buys); and 91 of the
  paper bot's buys (90% graduated) have no replay result and are left out.

WHAT THESE NUMBERS ARE (sixth outside review, finding 10, Oct 21): conditional simulations under F's empirical
distribution, not a forecast of the next 90 days. Where they differ from the bot's own test:
  - exits: a graduate is sold at g+300 and anything else at the 2 h stop; the hybrid's early sales and the agent's
    timing aren't modelled, so the day's loss budget sees longer holds than the bot's (which trades it admits can go
    either way);
  - days: one of 13 days drawn independently for each of 90, its buys resampled: no run of good or bad days, nothing
    the 13 days didn't hold;
  - the score's arithmetic matches certify.score (checked on one sequence of days), not the whole settle-and-renew
    pipeline;
  - "the last 14 days" was read by calendar position here while the bot read its last 14 ACTIVE days; the bot now
    reads calendar days too (certify, same finding 7);
  - the needed-edge rows add a constant to every buy: a location shift, not what an entry filter or more jackpots
    would do;
  - results come from policy_ret_pct where scored; the bot's certification also has final_result's candle rule, and
    F's small-buy exception (would_buy) isn't the bot's forward classifier;
  - "no edge" shifts F's mean a buy to 0; that isn't the certification's null (every day's conditional mean at or
    below 0), so its false-GO rate is an illustration, not a check of Ville's bound.
The probabilities are therefore too sure of themselves as forecasts: they condition on a small, already-explored
period. research/edge_forecast_study.py shrinks F's level toward 0 for that reason.

  python research/go_timing_study.py          # ~1 minute
"""

from __future__ import annotations

import csv
import heapq
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from memebot.strategy.certify import (BET_KS, MIN_DAYS, MIN_FILLS, STAKE_CAP, TEST_DAYS, Cohort, alpha,  # noqa: E402
                                      score)

EXPORT = ROOT / "research/shadow_oct16.csv"
DAYS = [f"2026-10-{d:02d}" for d in range(2, 15)]
SIMS, LIBRARY, SEED = 4000, 500, 21
SOLD_AFTER_GRAD_S, TIME_STOP_S = 300.0, 7200.0


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def ts_of(s: str) -> float:
    return datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp()


def would_buy(decision: str) -> bool:
    """The certification's own test (boost.bot_would_buy, by explicit decision classes), with one change for F: its
    small-buy climbs were refused by that week's rule, and today's rule (the skip off) buys them."""
    from memebot.strategy.boost import decision_class

    return decision_class(decision) in ("bought", "account") or decision.startswith("small-buy climb")


def load(look_only: bool = False) -> dict[str, list[tuple[float, float, float]]]:
    """{day: [(buy time, exit time, result in stakes at book costs)]}, daytime rule buys of F's whole days.
    `look_only`: only the coins the bot would buy (would_buy: its recorded decision; B.1, entry_bias_study.py)."""
    out: dict[str, list] = {d: [] for d in DAYS}
    for r in csv.DictReader(EXPORT.open(encoding="utf-8")):
        if r.get("bought_by_rule") != "True" or r.get("closed") != "True":
            continue
        if look_only and not would_buy(r["decision"]):
            continue
        res = next((num(r[k]) for k in ("policy_ret_pct", "tick_ret_pct", "ret_pct") if num(r.get(k)) is not None),
                   None)
        bt = r.get("buy_time_utc") or r["time_utc"]
        if res is None or bt[:10] not in out or int(bt[11:13]) < 6:
            continue
        buy = ts_of(bt)
        g = num(r.get("minutes_to_graduation"))
        exit_ = (ts_of(r["time_utc"]) + g * 60 + SOLD_AFTER_GRAD_S if r["graduated"] == "True" and g is not None
                 else buy + TIME_STOP_S)
        out[bt[:10]].append((buy, max(exit_, buy + 1), res / 100))
    return out


def admit(buys, res: float) -> tuple[float, int]:
    """(the day's result in stakes, buys admitted), as certify.cohorts admits them."""
    settled, admitted, open_ = 0.0, 0, []    # open_: a heap of (exit time, result)
    for at, ex, r in sorted(buys):
        while open_ and open_[0][0] <= at:
            settled += heapq.heappop(open_)[1]
        if settled - (len(open_) + 1) * res < -STAKE_CAP:
            continue
        heapq.heappush(open_, (ex, r))
        admitted += 1
    return settled + sum(r for _, r in open_), admitted


def library(days, shift: float, drop_best: int, res: float, rng) -> tuple[np.ndarray, np.ndarray]:
    """LIBRARY simulated days per source day: (results in stakes, buys admitted). `drop_best`: leave out that many
    of the best coins."""
    best = set(sorted((b for d in days.values() for b in d), key=lambda b: -b[2])[:int(drop_best)])
    s, n = [], []
    for d in DAYS:
        pool = [(a, e, r + shift) for a, e, r in days[d] if (a, e, r) not in best]
        for _ in range(LIBRARY):
            pick = [pool[i] for i in rng.integers(0, len(pool), len(pool))]
            x, k = admit(pick, res)
            s.append(x)
            n.append(k)
    return np.array(s), np.array(n)


def go_days(s_lib, n_lib, j: int, rng, sims=SIMS) -> np.ndarray:
    """The day each simulated test first says GO (TEST_DAYS + 1: never)."""
    pick = rng.integers(0, len(s_lib), (sims, TEST_DAYS))
    s, n = s_lib[pick], n_lib[pick]
    m = np.mean([np.cumprod(np.maximum(0.0, 1 + 2.0 ** -k * s), axis=1) for k in BET_KS], axis=0)
    fills = np.cumsum(n, axis=1)
    c = np.cumsum(s, axis=1)
    last14 = c - np.concatenate([np.zeros((sims, MIN_DAYS)), c[:, :-MIN_DAYS]], axis=1)
    day = np.arange(1, TEST_DAYS + 1)
    ok = (m >= 1 / alpha(j)) & (day >= MIN_DAYS) & (fills >= MIN_FILLS) & (last14 > 0)
    return np.where(ok.any(1), ok.argmax(1) + 1, TEST_DAYS + 1)


def main() -> None:
    from memebot.cli import boost_book
    from memebot.config import Config
    from memebot.strategy.certify import reserve

    rng = np.random.default_rng(SEED)
    res = reserve(boost_book(Config(), None, api=None))
    days = load()
    flat = [b[2] for d in days.values() for b in d]
    mean = float(np.mean(flat))
    best = max(flat)
    per_day = {d: admit(days[d], res) for d in DAYS}
    print(f"F's daytime rule buys, Oct 2-14: {len(flat)} on {len(DAYS)} days, {mean * 100:+.1f}% a buy at book costs "
          f"(median {np.median(flat) * 100:+.1f}%, best {best * 100:+.0f}%); reserve {res:.3f} stakes")
    print("   each day as it was, in stakes (buys admitted): "
          + ", ".join(f"{d[5:]} {s:+.1f} ({k})" for d, (s, k) in per_day.items()))
    # the check that the vectorised score is certify's own
    sample = [Cohort(d, k, s, 0, 0) for d, (s, k) in per_day.items()]
    m = np.mean([np.prod([max(0.0, 1 + 2.0 ** -k * c.s) for c in sample]) for k in BET_KS])
    assert abs(m - score(sample)) < 1e-9 * max(1.0, m)
    print(f"   the 13 days as they came: score {score(sample):.2f} (GO needs 40 / 120 / 240 for tests 1 / 2 / 3)")

    no_best = (sum(flat) - best) / (len(flat) - 1)
    for label, shift, drop in (("as found", 0.0, 0), ("without its best coin", 0.0, 1),
                               ("half the edge", -mean / 2, 0), ("no edge (null)", -mean, 0)):
        s_lib, n_lib = library(days, shift, drop, res, rng)
        print(f"\n== {label}: {np.mean(s_lib) / max(1, np.mean(n_lib)) * 100:+.1f}% a buy admitted, a day "
              f"{np.mean(s_lib):+.2f} stakes (sd {np.std(s_lib):.2f}), {np.mean(n_lib):.0f} buys"
              + (f" [without the best coin F reads {no_best * 100:+.1f}% a buy]" if drop else ""))
        for j in (1, 2, 3):
            g = go_days(s_lib, n_lib, j, rng)
            done = g <= TEST_DAYS
            med = f"median day {int(np.median(g[done]))}" if done.any() else "never"
            print(f"   test {j} (GO at {1 / alpha(j):.0f}): GO by day 30 {np.mean(g <= 30):.0%}, by 60 "
                  f"{np.mean(g <= 60):.0%}, by 90 {np.mean(done):.1%} ({med} of those that do)")

    print("\n== what a buy would have to make (F's days moved up to it) for the test to say GO in time")
    for target in (0.04, 0.06, 0.08, 0.10):
        s_lib, n_lib = library(days, target - mean, 0, res, rng)
        cells = []
        for j in (1, 2, 3):
            g = go_days(s_lib, n_lib, j, rng, sims=SIMS // 2)
            done = g <= TEST_DAYS
            cells.append(f"test {j} by 30 {np.mean(g <= 30):.0%} / 60 {np.mean(g <= 60):.0%} / 90 {np.mean(done):.0%}"
                         + (f" (median {int(np.median(g[done]))})" if done.any() else ""))
        print(f"   {target * 100:+.0f}% a buy: " + "; ".join(cells))
    # capping the winners in the score would keep the test valid (a capped day can only be lower), but the edge is
    # the tail: capped at +200% F's mean a buy is about 0
    for cap in (5.0, 2.0):
        capped = {d: [(a, e, min(r, cap)) for a, e, r in v] for d, v in days.items()}
        s_lib, n_lib = library(capped, 0.0, 0, res, rng)
        g = go_days(s_lib, n_lib, 2, rng, sims=SIMS // 2)
        print(f"   F with each buy capped at +{cap * 100:.0f}% in the score: {np.mean(np.minimum(flat, cap)) * 100:+.1f}% "
              f"a buy, test 2 GO by 90 days {np.mean(g <= TEST_DAYS):.0%}")

    # Oct 21 (the owner's question: what gets +4 points a buy?): the same test on the coins the bot's own look could
    # buy. The replay also "buys" coins no bot can (B.1): fast graduates in the 15 s look, brief spikes it never sees
    look = load(look_only=True)
    lflat = [b[2] for d in look.values() for b in d]
    lmean = float(np.mean(lflat))
    print(f"\n== only the coins the bot would buy: {len(lflat)} of the {len(flat)}, {lmean * 100:+.1f}% a buy "
          f"(the rest {(sum(flat) - sum(lflat)) / (len(flat) - len(lflat)) * 100:+.1f}%), median "
          f"{np.median(lflat) * 100:+.1f}%")
    top = sorted(lflat, reverse=True)
    for label, shift, drop in (("as found", 0.0, 0), ("without its best coin", 0.0, 1),
                               ("without its best 3", 0.0, 3), ("no edge (null)", -lmean, 0)):
        s_lib, n_lib = library(look, shift, drop, res, rng)
        left = (sum(lflat) - sum(top[:drop])) / (len(lflat) - drop)
        cells = []
        for j in (1, 2, 3):
            g = go_days(s_lib, n_lib, j, rng)
            done = g <= TEST_DAYS
            cells.append(f"test {j} by 30 {np.mean(g <= 30):.0%} / 60 {np.mean(g <= 60):.0%} / 90 {np.mean(done):.0%}"
                         + (f" (median {int(np.median(g[done]))})" if done.any() else ""))
        print(f"   {label} ({left * 100 + shift * 100:+.1f}% a buy, a day {np.mean(s_lib):+.2f} sd "
              f"{np.std(s_lib):.2f}, {np.mean(n_lib):.0f} buys): " + "; ".join(cells))


if __name__ == "__main__":
    main()
