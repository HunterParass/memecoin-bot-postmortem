"""The registered tests at the chain era's rates (Nov 8, round 6, TEST_CALENDAR): three mechanism-only calculations.

Since Oct 30 the bot finds coins on-chain (~280 triggers a day, ~61 buys a day the bot's look could make, no buys
00-06 UTC) and scores its shadow trades from GeckoTerminal's candles, which never answer for some coins: those trades
stay open for good, and the certification counts one the bot's look bought as a total loss (-reserve, 1.0046 stakes).
This script asks what that does to the tests' power and bias. F ONLY (research/shadow_oct16.csv, Oct 2-16, exploratory,
already read); nothing after 2026-10-17 is opened. No registered test's rule changes here: the findings are proposals in
research/TEST_CALENDAR_NOV08.md.

1. UNSCORED BUYS: the "below the plan" warning (memebot/strategy/below_plan.py) and the certification's score with k
   eligible buys a day never scored, each counted -1.0046 stakes while its true result is r (a dead coin's time-stop
   sale ~-0.8 stakes, an average coin ~0). Deterministic days: each day's result is the plan's mean g(N) minus the bias
   k (1.0046 + r). Prints the day the warning fires with the plan TRUE (it promises at most 5% ever), and the bias as a
   share of a +3%-a-buy day.
2. THE SLOT TEST (research/slot_test.py) at ~61 eligible buys a day: synthetic 20- and 28-day windows drawn from F's
   eligible daytime buys (each buy keeps its own time of day and hold), results shifted to a target mean a buy at the
   audited costs; the test's own statistic (3 slots minus 2, the counting days resampled, 95%). Power = the share of
   windows that read THIRD SLOT; also KEEP TWO and INCONCLUSIVE.
3. THE ENTRY-LEVEL TEST (research/entry_level_test.py): the 6,000-trigger stopping rule was set at F's buy share of
   daytime triggers (35%); the chain era's is different, so the same trigger count holds a different number of buys.
   Prints F's share and the power at 6,000 triggers for a few buy shares (the per-trigger SE scales with the buy share).

  python research/test_calendar_power_nov08.py            # ~1-2 minutes
  python research/test_calendar_power_nov08.py --quick    # fewer windows
"""

from __future__ import annotations

import argparse
import csv
import math
import random
import statistics as st
import sys
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

F_CSV = ROOT / "research" / "shadow_oct16.csv"
F_START, F_END = "2026-10-02", "2026-10-17"
CHAIN_BUYS_A_DAY = 61          # the population check, Nov 6: the bot's look could buy a median 61 a day (counts only)
TIME_STOP_S, HYBRID_S, SALE_S = 7200.0, 30.0, 300.0
GRAD_RESERVE = 1.0046          # certify.reserve at the book's default costs


def utc(s: str) -> float:
    return datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp()


# ------------------------------------------------------------------------------------------- 1. unscored buys

def unscored(buys_a_day: int, k: float, true_ret: float) -> tuple[float, int | None, float]:
    """(the bias a day in stakes, the day the below-plan warning fires with the plan true, the plan's day g(N))."""
    from memebot.strategy import below_plan as bp
    from memebot.strategy.certify import Cohort

    bias = k * (GRAD_RESERVE + true_ret)
    g = bp.g(buys_a_day)
    # the warning as it was before REVIEW15's W1 (Nov 9), which this measured: it didn't read `unresolved`, so 0 here
    # reproduces it (W1 now gives each unscored buy's -reserve back)
    days = [Cohort(f"d{i}", buys_a_day, g - bias, 0, 0) for i in range(720)]
    _, first = bp.path(days, 0.0)
    return bias, (int(first[1:]) + 1 if first else None), g


def part_unscored() -> list[str]:
    out = ["1. UNSCORED BUYS counted as total losses (-1.0046 stakes) for good: the bias and the false warning"]
    plan_day = CHAIN_BUYS_A_DAY * 0.03     # a +3% day in stakes, at the audited costs
    for buys in (33, CHAIN_BUYS_A_DAY):
        out.append(f"  at {buys} eligible buys a day (the plan's mean day at the book's costs g(N) = "
                   f"{unscored(buys, 0, 0)[2]:+.3f} stakes; a +3% day is {buys * 0.03:+.2f} stakes audited):")
        for k in (0.5, 1.0, 2.0):
            for true_ret, kind in ((-0.8, "dead coins, ~-80%"), (0.0, "average coins, ~0%")):
                bias, day, _ = unscored(buys, k, true_ret)
                out.append(f"    {k:g} a day never scored, {kind:22}: bias {bias:+.2f} stakes a day "
                           f"({bias / plan_day:.0%} of a +3% day); the warning fires on day "
                           f"{day if day else 'never (720 days)'} with the plan TRUE")
    out.append("  (the warning promises at most a 5% false alarm ever; the certification's days carry the same bias, so"
               " its score drifts down by the same stakes a day: a GO becomes harder by that share of the edge)")
    return out


# ------------------------------------------------------------------------------------------- 2. the slot test

def f_eligible() -> tuple[list[dict], object, object]:
    """F's eligible daytime buys (decision class bought/account, closed, bought 06-24 UTC) with their hold and their
    result at the audited costs; the two cost models."""
    from memebot.config import Config
    from memebot.risk.costs import CostModel
    from memebot.strategy.boost import ShadowBook, decision_class

    cfg = Config()
    book = ShadowBook(cfg.strategies.boost, None, costs=CostModel(cfg.execution))
    real, c0 = book.realistic_costs, book.costs
    rows = []
    with open(F_CSV, newline="", encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            if not F_START <= r["time_utc"] < F_END or r["bought_by_rule"] != "True" or r["closed"] != "True":
                continue
            if decision_class(r["decision"]) not in ("bought", "account") or r["ret_pct"] in ("", "None"):
                continue
            buy = utc(r["buy_time_utc"]) if r["buy_time_utc"] else utc(r["time_utc"]) + 60 * float(r["minutes_to_buy"])
            if datetime.fromtimestamp(buy, tz=timezone.utc).hour < 6:
                continue
            grad = r["graduated"] == "True"
            m2g = r["minutes_to_graduation"]
            g = utc(r["time_utc"]) + 60 * float(m2g) if grad and m2g else None
            end = (g + SALE_S) if g is not None else buy + TIME_STOP_S
            rows.append({"tod": buy % 86400, "hold": max(60.0, end - buy), "grad_after": (g - buy) if g else None,
                         "ret": real.renet(c0, float(r["ret_pct"]), grad), "grad": grad})
    return rows, real, c0


def synthetic_day(pool: list[dict], day0: float, n: int, shift: float, rng: random.Random) -> list:
    out = []
    for _ in range(n):
        b = rng.choice(pool)
        at = day0 + b["tod"]
        g = at + b["grad_after"] if b["grad_after"] is not None else None
        t = SimpleNamespace(ts=at - 600, entry_ts=at, exit_ts=at + b["hold"], graduated_at=g, ret_pct=b["ret"],
                            closed=True, policy_key="", policy_reason=None, real=b["ret"] + shift)
        out.append(t)
    return out


def slot_window(pool: list[dict], days: int, n_a_day: int, shift: float, rng: random.Random, draws: int) -> str:
    """One synthetic window read by slot_test's statistic: THIRD SLOT, KEEP TWO or INCONCLUSIVE."""
    from memebot.strategy.boost import slot_replay

    per_day = []
    for d in range(days):
        rows = synthetic_day(pool, d * 86400.0, n_a_day, shift, rng)
        now = (d + 2) * 86400.0
        two, three = slot_replay(rows, 2, now, TIME_STOP_S, HYBRID_S, ""), slot_replay(rows, 3, now, TIME_STOP_S,
                                                                                       HYBRID_S, "")
        per_day.append((sum(t.real for t in three) - sum(t.real for t in two)) / 100)
    total = sum(per_day)
    boot = sorted(sum(rng.choice(per_day) for _ in per_day) for _ in range(draws))
    lo = boot[int(0.025 * draws)]
    return "THIRD SLOT" if lo > 0 else "KEEP TWO" if total <= 0 else "INCONCLUSIVE"


def part_slots(windows: int, draws: int) -> list[str]:
    pool, _, _ = f_eligible()
    mean_f = st.mean(b["ret"] for b in pool)
    out = [f"2. THE SLOT TEST at {CHAIN_BUYS_A_DAY} eligible buys a day (F's eligible daytime buys: {len(pool)}, "
           f"{mean_f:+.1f}% a buy audited, {sum(b['grad'] for b in pool) / len(pool):.0%} graduated; "
           f"{windows} windows)"]
    rng = random.Random(344)
    from memebot.strategy.boost import slot_replay

    # how many buys each slot count takes on a typical day, and the extra buys a third slot adds
    taken = {2: [], 3: []}
    for d in range(60):
        rows = synthetic_day(pool, 0.0, CHAIN_BUYS_A_DAY, 0.0, rng)
        for s in (2, 3):
            taken[s].append(len(slot_replay(rows, s, 2 * 86400.0, TIME_STOP_S, HYBRID_S, "")))
    two, three = st.mean(taken[2]), st.mean(taken[3])
    out.append(f"  a day of {CHAIN_BUYS_A_DAY} buys: 2 slots take {two:.1f}, 3 take {three:.1f} (the extra buys: "
               f"{three - two:+.1f} a day)")
    for target, label in ((0.0, "0% a buy (no edge)"), (3.0, "+3% a buy (the plan)"), (mean_f, "F's own level")):
        shift = target - mean_f
        for days in (20, 28, 56):          # 56: what a window twice as long would read (a proposal, not the rule)
            calls = [slot_window(pool, days, CHAIN_BUYS_A_DAY, shift, rng, draws) for _ in range(windows)]
            share = {k: calls.count(k) / len(calls) for k in ("THIRD SLOT", "KEEP TWO", "INCONCLUSIVE")}
            out.append(f"  {label:22} {days} counting days: THIRD SLOT {share['THIRD SLOT']:.0%}, KEEP TWO "
                       f"{share['KEEP TWO']:.0%}, INCONCLUSIVE {share['INCONCLUSIVE']:.0%}")
    return out


# ------------------------------------------------------------------------------------------- 3. the entry level

def part_levels() -> list[str]:
    """The registered power (entry_level_test.py's docstring: a day-block SE of 0.39 points a trigger at 6,000
    triggers, at F's buy share) at other buy shares: a trigger's difference is 0 unless a level buys, so the SE per
    trigger scales about with sqrt(share), and so does the gain a trigger for the same gain a buy."""
    share_f, se_f = 0.351, 0.39
    z = st.NormalDist().inv_cdf
    out = ["3. THE ENTRY-LEVEL TEST: the 6,000-trigger rule at other buy shares (F: 85% bought 35% of daytime "
           "triggers)"]
    for share in (0.35, 0.28, 0.21):
        se = se_f * math.sqrt(share / share_f)
        gain_trig = 3.3 * share                      # +3.3 points a buy, as the docstring's example
        power = 1 - st.NormalDist().cdf(z(1 - 0.0125) - gain_trig / se)
        out.append(f"  buy share {share:.0%}: 6,000 triggers hold ~{6000 * share:,.0f} 85%-buys; a level that adds "
                   f"+3.3 points a buy (+{gain_trig:.2f} a trigger) is called a win {power:.0%} of the time")
    out.append("  (the chain era's share isn't known here: the test's own INSUFFICIENT line gives the trigger count, "
               "and the report's variant table the 85% buy count)")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--quick", action="store_true")
    a = ap.parse_args(argv)
    windows, draws = (60, 300) if a.quick else (300, 1000)
    for lines in (part_unscored(), part_slots(windows, draws), part_levels()):
        print("\n".join(lines))
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
