"""Daily loss limit, and "3 daily-limit days in a week -> pause": do they protect the bankroll or just stop it? (Oct 10)

The user's idea, with the money manager compounding profits: if the daily loss limit (risk.daily_loss_limit_pct, 8%)
is hit 3 times in 7 days, pause for a few days. Simulated months of the bot as it trades today:

  trades     70 a day (the home PC's first day on the new code: 69 paper trades), one at a time, 1%, 2% or 5% of
             the bankroll each (5% is today's: risk 1.5% at a 30% sizing stop), 3% round-trip costs (audited)
  outcomes   a coin graduates with probability s (85%, the home PC's shadow book), then its October 1-s candle trade
             under the paper bot's exit (g+30 unless 1.1x+, else g+300; research/skip_oct_study.py bought()); else one
             of the live watches' never-graduates at the 120-min time stop (research/nongrad_study.py; -67% on average)
  regimes    i.i.d. days, AND a regime model where bad stretches persist (each day good s=90% or bad s=80%, 85% on
             average like the independent days, a 20% chance a day to switch): the only world in which pausing after bad days can help. The regime numbers are an
             assumption, not measured (7 days of home data can't measure day-to-day persistence).
  rules      no limit; the 8% daily limit alone; 8% + "3 hits in 7 days -> pause 3 days"; looser daily limits.

  python research/pause_rule_study.py

Results (Oct 10, 2,000 two-month runs each; a trade +0.8% on average after costs at 85% graduating):
  Size decides most of it. Independent days, median bankroll after two months / worst 10%: 1% a trade 1.21 / 0.71
  with or without any limit (the daily limit hits ~4 days in 56, the weekly rule pauses <1 day); 2% 1.23 / 0.42 with
  no limit, 1.18 / 0.47 with the 8% daily limit, 1.11 / 0.51 adding the weekly rule (13 days paused); 5% (today's)
  0.48 / 0.04, 0.70 / 0.13, 0.76 / 0.24: at 5% the bankroll shrinks in 60% of runs whatever the rule, the rules
  only help by trading less. With bad stretches (90% / 80% graduating days, 85% on average): 1% 1.28 / 0.58 ->
  1.31 / 0.64; 2% 1.38 / 0.28 -> 1.81 / 0.52 (daily limit) -> 1.80 / 0.61 (weekly rule); 5% 0.63 / 0.01 -> 2.33 /
  0.26 -> 1.72 / 0.36. The daily limit pays when bad days cluster; the weekly rule mostly trims the worst runs.
"""

from __future__ import annotations

import random
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import stop_loss_study  # noqa: E402

TRADES, COST, DAYS, RUNS, SEED = 70, 0.03, 56, 2000, 7


def outcome_pools() -> tuple[list[float], list[float]]:
    grads = [t["ret"] for t in stop_loss_study.october() if t["grad"]]
    nongrads = [t["ret"] for t in stop_loss_study.watches() if not t["grad"]]
    return grads, nongrads


def run(rng, grads, nongrads, limit, weekly, pause_days, regime, size) -> dict:
    eq, peak, max_dd = 1.0, 1.0, 0.0
    hits: list[int] = []
    paused_until, paused_days, limit_days, weekly_fires = -1, 0, 0, 0
    bad = False
    for day in range(DAYS):
        if regime:
            if rng.random() < 0.2:
                bad = not bad
            s = 0.80 if bad else 0.90
        else:
            s = 0.85
        if day <= paused_until:
            paused_days += 1
            continue
        start = eq
        for _ in range(TRADES):
            r = (rng.choice(grads) if rng.random() < s else rng.choice(nongrads)) - COST
            eq += eq * size * r
            peak = max(peak, eq)
            max_dd = max(max_dd, 1 - eq / peak)
            if limit and eq <= start * (1 - limit):
                limit_days += 1
                hits.append(day)
                if weekly and sum(1 for d in hits if d > day - 7) >= weekly:
                    paused_until, weekly_fires, hits = day + pause_days, weekly_fires + 1, []
                break
    return {"end": eq, "dd": max_dd, "paused": paused_days, "limit_days": limit_days, "weekly": weekly_fires}


def main() -> None:
    grads, nongrads = outcome_pools()
    print(f"outcome pools: {len(grads)} October graduates (mean {st.mean(grads):+.1%} before costs), "
          f"{len(nongrads)} never-graduates (mean {st.mean(nongrads):+.1%})")
    mean_trade = 0.85 * st.mean(grads) + 0.15 * st.mean(nongrads) - COST
    print(f"a trade on average at 85% graduating, after costs: {mean_trade:+.2%}")
    rules = [("no daily limit", 0.0, 0, 0), ("daily limit 8%", 0.08, 0, 0),
             ("8% + 3 in 7 days -> pause 3 days", 0.08, 3, 3)]
    for regime in (False, True):
        print(f"\n== {'regime model (bad stretches persist)' if regime else 'independent days'}: "
              f"{RUNS} runs of {DAYS} days, ending bankroll x the start")
        print(f"   {'size':>4} {'rule':<34} {'median':>7} {'10% worst':>9} {'below start':>11} {'max dd 30%+':>11} "
              f"{'limit days':>10} {'paused days':>11}")
        for size in (0.01, 0.02, 0.05):
            for name, limit, weekly, pause in rules:
                rng = random.Random(SEED)
                res = [run(rng, grads, nongrads, limit, weekly, pause, regime, size) for _ in range(RUNS)]
                ends = sorted(r["end"] for r in res)
                print(f"   {size:>4.0%} {name:<34} {st.median(ends):>7.2f} {ends[len(ends) // 10]:>9.2f} "
                      f"{sum(e < 1 for e in ends) / RUNS:>11.0%} {sum(r['dd'] >= 0.3 for r in res) / RUNS:>11.0%} "
                      f"{st.mean(r['limit_days'] for r in res):>10.1f} {st.mean(r['paused'] for r in res):>11.1f}")

if __name__ == "__main__":
    main()
