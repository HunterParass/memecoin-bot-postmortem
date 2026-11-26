"""Ideas #347, the buy level: the bot's 85% against 87.5% and 90%, the ONE registered test, written out in full (Oct 26,
before any trigger of its window exists).

WHY: the owner, Oct 26: "we buy at 85%, but a better number could be like 87.2% or something". 85% came from the Sept 28
sweep on the Jul-Sep history (Ideas #175); on our own data only 80% and 90% were ever replayed next to it. F (the home
PC's export, Oct 2-16, exploratory; RESULTS F below) puts 85% at or near the top of 60/70/80/90% per trigger, with 90%
inside its noise. The shadow book now records 87.5% and 92.5% too (strategies.boost.shadow_variants), for every
trigger, from the update that adds this file. A change of buy_frac starts a new certification test (it is in
strategy/certify.py's fingerprint: a new test number, its own 90-day clock and the next, smaller share of alpha), so it
needs a clear win on data nobody has seen, not a lead in the report's variant table.

EVERY CHOICE, fixed now:
- DATA: the home PC's journal (config's storage.db_path, or --db), copied first.
- THE LEVELS: 85% is the shadow trade itself (the buy rule at strategies.boost.buy_frac). The alternatives are the
  shadow variants "buy at 87.5%" and "buy at 90%" (ShadowVariant(entry_frac=...), ALTS). Every level is the same replay
  (boost.replay_variant on pump.fun's 1-minute candles: the bot's 15 s look as a minute that closes at the level, the
  fixed sale 300 s after graduation, the 2 h curve time stop), so the levels differ in the entry only. Not the bot's own
  exits (the 30 s hybrid, the agent-timed sale): the variants aren't scored under them.
- THE START: the first UTC midnight after the first trigger recorded while the bot recorded both alternatives
  (ShadowBook.record stamps it LEVELS_KEY), and not before 2026-10-27 00:00 UTC. The variants' own results can't mark
  it: the bot replays a variant it didn't have on the last 14 days of triggers (VARIANT_BACKFILL_S).
- COUNTING DAYS: whole UTC days from the start with the scanner up 12 h or more (its "up" records, as
  research/slot_test.py reads them); the others are left out and named. Only days that ended 6 h before the journal's
  newest trigger.
- THE TRIGGERS: every shadow trade triggered on a counting day that today's rule doesn't skip for a reason other than
  its level (ShadowBook.rule_skips: the night skip at the 85% buy's hour, else the trigger's; the small-buy and
  slow-market skips while on). The report's variant table reads the same ones. A trigger is ONE pair: 85%'s result
  and each alternative's, on the same coin. AMENDED OCT 26, before the window opened (registered-test audit,
  research/TEST_CALENDAR_OCT26.md bug 5): "today's rule" is the rule as registered, frozen: the night skip at 00-05
  UTC, the small-buy and slow-market skips off, whatever the config says at the read. Read from the config, a night
  skip switched off mid-window (a NIGHTS PAY verdict) would add every night trigger back to the start and move the
  day the window closes.
- STOPPING RULE (counts only, no outcome): the window ends with the first counting day by which there are 28 counting
  days and 6,000 triggers. Later days are never read. Until then: INSUFFICIENT.
- A BUY THE BOT COULD MAKE: a level's replay buy counts only if it bought at or under 97% of the graduation price
  (max_buy_frac) and the coin was still on the curve 20 s after the buy (LOOK_S: the bot's 15 s look and its fill).
  Otherwise it counts as no buy. The same rule for every level, from the replay's own buy price and time (kept with
  each entry-level variant since this update, boost.level_result). Why: the replay also buys coins seconds before
  graduation that the bot's look can't (research/entry_bias_study.py, B.1), and nothing says that share is the same
  at every level (F can't tell: it has no buy times for the variants). On F, of the 85% replay's buys whose coin
  graduated under 10 s after, the bot's look couldn't buy 85%; 15-20 s, 67%; 20-30 s, about half; 2 min+, 17%.
- RESULT: each counted buy's net %, re-costed at the audited costs (SideCosts.realistic, as research/night_test.py and
  research/slot_test.py); no buy = 0. At the book's own costs: reported only.
- UNRESOLVED: a trigger without 85%'s result or either alternative's (or one kept before where it bought was kept):
  left out and counted. Over 5% of the window's triggers: INSUFFICIENT (run it again later; the window stays).
- THE NUMBER, for each alternative: the mean over the window's triggers of (its result - 85%'s result), in points of a
  stake a trigger: total profit at one stake a buy, no slot limit, a level that buys fewer coins scoring 0 on the rest.
- THE INTERVAL: the counting days resampled with replacement (10,000 draws, seed 347; the same draws for both
  alternatives), each draw's summed difference over its triggers. Corrected for the two alternatives (Bonferroni,
  95% familywise): the 1.25th to 98.75th percentiles. The plain 95% interval is reported only.
- VERDICT:
    INSUFFICIENT  no stamped trigger yet, the stopping rule not met, or too many unresolved: run it again later.
                  Nothing changes and nothing is kept.
    87.5% WINS / 90% WINS
                  that alternative's corrected interval is above 0 (both: the one with the higher mean). What it
                  changes: a proposal, the owner's call, to set strategies.boost.buy_frac to it (`memebot set
                  strategies.boost.buy_frac=0.875`). That starts a new certification test at the next UTC midnight
                  (the running one stops scoring), and every test still reading the rule's buys then (the night test, P,
                  the slot test, E/T/M) reads its later days at the new level: wait for them or accept it. Paper first;
                  the shadow book keeps 85% as a variant ("buy at 85%" added by hand) so the change stays measured.
    KEEP 85%      neither wins and both means are 0 or below: 85% did at least as well. Nothing changes; the two rows
                  return to the report, and these levels aren't asked about again on this kind of data.
    INCONCLUSIVE  neither wins, one mean is above 0. 85% stays (a buy_frac change needs a clear win); nothing is
                  claimed. Asking again needs a new registration on later days.
- READ ONCE: the first run that isn't INSUFFICIENT is the verdict, written to entry_level_test_verdict.json next to the
  journal (research/registry.py); a later run prints it first and its own numbers only as "after the verdict". Until
  then `memebot report` (and the weekly message) shows the two alternatives' rows in the variant table as counts only.
- Reported only, never decided on: each level's buys, average a buy, never-graduate share (of its counted buys: the
  coin hadn't graduated when the level sold), stakes, jackpots (+100% or more) and its total without them; each
  difference without the 5 triggers most in the alternative's favour; the days each alternative was ahead; the plain
  95% interval; the same at the book's costs; the raw replay without the look rule.
- AMENDED NOV 26 (the owner's yes, before any of the window's results was read; research/quant/round3/weakest): the
  number above is points a trigger with no buy = 0, so while the rule loses, a level that only buys FEWER coins
  scores a gain, informative or not (on the 58 pre-blind days, a random skip of 20-30% of buys at -5% a buy read a
  false WINS in about 1 window in 3). Printed BESIDE the registered number, never decided on (the verdict rule above
  is unchanged), for each level: THE PER-BUY LIFT, its mean a counted buy minus 85%'s mean a counted buy on the same
  triggers (audited costs, the look rule), with a 90% interval from the registered day draws; and THE SAME-SHARE
  RANDOM-SKIP NULL: within each UTC day, as many of 85%'s counted buys as the level made that day, drawn at random
  (LIFT_DRAWS 10,000 shuffles, LIFT_SEED 7; a day where the level made more buys than 85% draws with replacement, a
  day where 85% made none draws from all of 85%'s buys), p = the share of shuffles whose lift is at least the
  level's. A level that buys more coins than 85% in all has no skip to compare with: said so, no p. With it, one
  sentence: a WINS whose per-buy lift doesn't beat the random skips at p < 0.05 is buying less, not buying better.
  Blind as before: printed only on the registered read (the window closed and its results in), never earlier.

THE MINIMUM SAMPLE (a power calculation on F; `--f` prints it): F's 90% minus 85% per trigger, at audited costs and
without the look rule (F has no buy times for the variants), has a day-block standard error of 0.58 points on 2,725
triggers over 14 days. At 6,000 triggers that is about 0.39, and a level that truly adds 1.2 points a trigger (about 3.3
points a buy at 85%'s buy rate; 85% itself made +1.5 a trigger, +4.1 a buy, on F) is called a win 80% of the time
under the two-level correction; +1.0 63%, +0.5 17%. 87.5% differs from 85% on fewer triggers (its standard error
should be smaller). Smaller gains end INCONCLUSIVE and 85% stays: a gain that small isn't worth a new certification
test. 28 days at least, so the interval resamples a month of days; at F's rate (195 daytime triggers a day) 6,000
triggers take about 31 (if the board scanner sees fewer triggers, longer: the rule counts triggers, not days).

BLINDING: written Oct 26. Nobody who sets or amends tests has read a result of a trigger after Oct 16 for this
question; F (Oct 2-16) is exploratory and picked the alternatives: 87.5% is the owner's number, 90% the level F could
not tell from 85% (F said 80% and lower were worse). The report hides the two rows; `memebot export-shadow` and
`memebot backtest-boost --variant` still show them, and any look at them inside the window by someone who sets tests
goes on research/EXPOSURE_LOG.md the same day. The "buy at 80%" and "buy at 92.5%" rows stay visible: neighbours,
not the test's numbers, but they say something about it (logged here as a known leak).

  python research/entry_level_test.py                 # on the home PC (reads config.yaml's journal); /research levels
  python research/entry_level_test.py --db copy.db    # a copied journal
  python research/entry_level_test.py --f research/shadow_oct16.csv   # F's exploratory read (Oct 2-16 only)

RESULTS F (Oct 26, exploratory, `--f`; the night hours left out as the rule skips them; 2,725 daytime triggers of
3,479 on 14 days, 52 unresolved left out; book costs / audited costs; no look rule, F has no variant buy times):
  level  buys  a buy (audited)  never graduated  stakes book / audited  a trigger book / audited  jackpots (audited)
  60%    2723   -2.3%            36.4%            -145.6 / -63.2         -5.34 / -2.32      375: -780.5 without
  70%    1995   -2.0%            26.4%             -99.6 / -39.5         -3.66 / -1.45      211: -417.6
  80%    1332   +0.6%            19.6%             -32.7 /  +8.4         -1.20 / +0.31      115: -198.0
  85%     976   +4.1%            15.2%              +8.9 / +39.9         +0.33 / +1.46       75: -102.0
  90%     549   +3.8%            13.7%              +3.2 / +20.6         +0.12 / +0.76       35:  -39.9
  minus 85%, points a trigger, 95% interval resampling the 14 days (book; audited):
    60%  -5.67 [-9.62, -1.67]; -3.78 [-7.84, +0.33]      70%  -3.98 [-6.94, -0.71]; -2.91 [-5.90, +0.42]
    80%  -1.52 [-2.66, -0.35]; -1.16 [-2.32, +0.05]      90%  -0.21 [-1.21, +0.96]; -0.71 [-1.74, +0.50]
  8 intervals (4 levels against 85%, at 2 costs). Corrected for the 4 levels (98.75% intervals), 60% and 80% stay
  below 85% at the book's costs (80%: [-2.96, -0.02]), none at the audited ones. 90% minus 85% turns on a few coins:
  +0.75 / +0.29 without its 5 worst triggers, -0.38 / -0.88 without its 5 best; ahead on 7 / 5 of 14 days.
  Every level loses without its jackpots (buys at +100% or more): the jackpots are the edge at every level. Higher
  levels buy fewer coins that fail (36% -> 14% never graduate) but pay more for the same sale, and 90% keeps about
  half of 85%'s jackpots (35 of 75).
"""

from __future__ import annotations

import argparse
import csv
import random
import shutil
import sqlite3
import statistics
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import registry  # noqa: E402
from slot_test import day_of, uptime_by_day, window_end  # noqa: E402  (the same day, uptime and settle rules)

NOT_BEFORE = datetime(2026, 10, 27, tzinfo=timezone.utc).timestamp()
FROZEN_SKIP_HOURS = (0, 1, 2, 3, 4, 5)   # the night skip as registered; the small-buy and slow-market skips off
BASE = "85%"
ALTS = {"buy at 87.5%": 0.875, "buy at 90%": 0.9}   # frozen; memebot.strategy.boost.ENTRY_TEST_LEVELS must match
LOOK_S = 20.0
MAX_BUY_FRAC = 0.97
MIN_UP_S = 12 * 3600.0
MIN_DAYS, MIN_TRIGGERS = 28, 6000
MAX_UNRESOLVED = 0.05
DRAWS, SEED = 10_000, 347
LIFT_DRAWS, LIFT_SEED, LIFT_P = 10_000, 7, 0.05   # AMENDED NOV 26: the per-buy lift's null, beside the verdict
FAMILY_ALPHA = 0.05
Q_LO, Q_HI = FAMILY_ALPHA / len(ALTS) / 2, 1 - FAMILY_ALPHA / len(ALTS) / 2   # 1.25% and 98.75%
JACKPOT_PCT = 100.0
VERDICT_FILE, TEST = "entry_level_test_verdict.json", "entry_level"
F_END = "2026-10-17"   # F's exploratory read stops here: later triggers belong to registered tests


def level_name(name: str) -> str:
    return name.replace("buy at ", "") if name != BASE else BASE


def window_start(trades: list) -> float | None:
    """The first UTC midnight after the first trigger stamped by a bot recording both alternatives, not before
    NOT_BEFORE; None before there is one."""
    from memebot.strategy.boost import LEVELS_KEY, LEVELS_VERSION

    first = min((t.ts for t in trades if (t.features or {}).get(LEVELS_KEY) == LEVELS_VERSION), default=None)
    if first is None:
        return None
    return max(first - first % 86400 + 86400, NOT_BEFORE)


def close_window(start: float, up: dict[str, float], last_end: float,
                 per_day: dict[str, int]) -> tuple[list[str], list[str], bool]:
    """(the counting days, the days left out, whether the stopping rule was met): whole days from `start` that ended by
    `last_end`, up to the first counting day by which there are MIN_DAYS of them and MIN_TRIGGERS triggers."""
    days, out, n = [], [], 0
    d = start
    while d + 86400 <= last_end:
        name = day_of(d)
        if up.get(name, 0.0) >= MIN_UP_S:
            days.append(name)
            n += per_day.get(name, 0)
            if len(days) >= MIN_DAYS and n >= MIN_TRIGGERS:
                return days, out, True
        else:
            out.append(name)
        d += 86400
    return days, out, False


def base_side(t) -> dict | None:
    """The 85% buy as {"ret", "entry_frac", "to_grad_s", "grad"}; {"ret": None} for no buy; None while unresolved."""
    from memebot.strategy.boost import GRAD_PRICE_SOL

    if not t.done:
        return None
    if t.no_entry or t.ret_pct is None:
        return {"ret": None}
    g = t.graduated_at
    return {"ret": t.ret_pct, "entry_frac": (t.entry_price or t.price_sol) / GRAD_PRICE_SOL,
            "to_grad_s": None if g is None else g - (t.entry_ts or t.ts), "grad": g is not None}


def alt_side(t, name: str) -> dict | None:
    """An alternative's buy, as base_side; None while unresolved or kept without where it bought."""
    r = (t.variants or {}).get(name)
    if not isinstance(r, dict) or "ret" not in r:
        return None
    if r["ret"] is None:
        return {"ret": None}
    if "entry_frac" not in r:
        return None
    return {"ret": r["ret"], "entry_frac": r["entry_frac"], "to_grad_s": r.get("to_grad_s"),
            "grad": bool(r.get("grad"))}


def could_buy(side: dict) -> bool:
    """A replay buy the bot's own look could have made: at or under 97%, the coin on the curve LOOK_S after it."""
    return side["entry_frac"] <= MAX_BUY_FRAC and (side["to_grad_s"] is None or side["to_grad_s"] >= LOOK_S)


def value(side: dict, real=None, c0=None, rule: bool = True) -> float:
    """% of a stake: 0 for no buy (and, under the look rule, for one the bot couldn't have made); audited with
    `real`."""
    if side["ret"] is None or (rule and not could_buy(side)):
        return 0.0
    return real.renet(c0, side["ret"], side["grad"]) if real is not None and c0 is not None else side["ret"]


def rows_from_book(book, trades: list, start: float, days: set[str]) -> tuple[list, int]:
    """(the window's resolved triggers as (day, {level: side}), the unresolved count)."""
    rows, unresolved = [], 0
    for t in trades:
        if t.ts < start or day_of(t.ts) not in days or book.rule_skips(t):
            continue
        sides = {BASE: base_side(t), **{n: alt_side(t, n) for n in ALTS}}
        if any(s is None for s in sides.values()):
            unresolved += 1
            continue
        rows.append((day_of(t.ts), sides))
    return rows, unresolved


def _draws(n_days: int) -> list[list[int]]:
    rnd = random.Random(SEED)
    return [[rnd.randrange(n_days) for _ in range(n_days)] for _ in range(DRAWS)]


def _quantile(sorted_xs: list[float], q: float) -> float:
    return sorted_xs[min(len(sorted_xs) - 1, max(0, int(q * len(sorted_xs))))]


def day_interval(per_day: list[tuple[float, int]], draws: list[list[int]]) -> list[float]:
    """Each draw's mean a trigger (its days' summed differences over their triggers), sorted."""
    out = []
    for ix in draws:
        s = sum(per_day[i][0] for i in ix)
        n = sum(per_day[i][1] for i in ix)
        if n:
            out.append(s / n)
    return sorted(out)


def decide(stats: dict[str, tuple[float, float]]) -> str:
    """{alternative: (mean, corrected lower end)} -> the verdict line."""
    wins = [n for n, (_, lo) in stats.items() if lo > 0]
    if wins:
        best = max(wins, key=lambda n: stats[n][0])
        return (f"{level_name(best)} WINS: propose `memebot set strategies.boost.buy_frac={ALTS[best]:g}` (your "
                f"call; a new certification test starts at the next UTC midnight)")
    if all(m <= 0 for m, _ in stats.values()):
        return "KEEP 85%: neither level did better on the same triggers; nothing changes"
    return "INCONCLUSIVE: 85% stays; nothing is claimed either way"


def level_lines(rows: list, days: list[str], real, c0) -> list[str]:
    """The reported-only lines (never decided on)."""
    out = []
    for name in (BASE, *ALTS):
        sides = [s[name] for _, s in rows]
        bought = [s for s in sides if s["ret"] is not None]
        kept = [s for s in bought if could_buy(s)]
        vals = [value(s, real, c0) for s in kept]
        if not vals:
            out.append(f"  {level_name(name):6} no counted buys")
            continue
        jack = [v for v in vals if v >= JACKPOT_PCT]
        ng = sum(not s["grad"] for s in kept) / len(kept)
        out.append(f"  {level_name(name):6} {len(kept)} buys ({len(bought) - len(kept)} more the bot's look couldn't "
                   f"make), {statistics.mean(vals):+.1f}% a buy, {ng:.0%} never graduated, {sum(vals) / 100:+.2f} "
                   f"stakes; {len(jack)} jackpots (+{JACKPOT_PCT:g}%+), "
                   f"{(sum(vals) - sum(jack)) / 100:+.2f} stakes without them")
    for name in ALTS:
        diffs = [value(s[name], real, c0) - value(s[BASE], real, c0) for _, s in rows]
        book = [value(s[name]) - value(s[BASE]) for _, s in rows]
        raw = [value(s[name], real, c0, rule=False) - value(s[BASE], real, c0, rule=False) for _, s in rows]
        ahead = sum(sum(d for (day, _), d in zip(rows, diffs) if day == x) > 0 for x in days)
        trimmed = sorted(diffs)[:-5] if len(diffs) > 5 else []
        without5 = (sum(trimmed) / len(diffs)) if trimmed else float("nan")
        out.append(f"  {level_name(name)} minus 85%: at the book's costs {statistics.mean(book):+.2f}; without the "
                   f"look rule {statistics.mean(raw):+.2f}; without its 5 best triggers {without5:+.2f}; ahead on "
                   f"{ahead} of {len(days)} days")
    return out


def buy_values(rows: list, name: str, real=None, c0=None) -> dict[str, list[float]]:
    """A level's counted buys (the look rule), their audited values by UTC day."""
    out: dict[str, list[float]] = {}
    for day, s in rows:
        side = s[name]
        if side["ret"] is not None and could_buy(side):
            out.setdefault(day, []).append(value(side, real, c0))
    return out


def per_buy_lift(rows: list, days: list[str], day_draws: list[list[int]], name: str, real=None,
                 c0=None) -> dict | None:
    """AMENDED NOV 26 (reported beside the verdict, never decided on): the level's mean a counted buy minus 85%'s on
    the same triggers, its 90% interval over the registered day draws, and its same-share random-skip null (the
    module docstring). None when either side made no counted buy."""
    base, lev = buy_values(rows, BASE, real, c0), buy_values(rows, name, real, c0)
    nb, nl = sum(len(v) for v in base.values()), sum(len(v) for v in lev.values())
    if not nb or not nl:
        return None
    mb = sum(sum(v) for v in base.values()) / nb
    ml = sum(sum(v) for v in lev.values()) / nl
    lift = ml - mb
    index = {d: i for i, d in enumerate(days)}
    sums = [[0.0, 0, 0.0, 0] for _ in days]   # a day's base sum, base buys, level sum, level buys
    for side, by in ((0, base), (2, lev)):
        for d, v in by.items():
            sums[index[d]][side] += sum(v)
            sums[index[d]][side + 1] += len(v)
    dist = []
    for ix in day_draws:
        b = [sum(sums[i][k] for i in ix) for k in range(4)]
        if b[1] and b[3]:
            dist.append(b[2] / b[3] - b[0] / b[1])
    dist.sort()
    out = {"lift": lift, "lo": _quantile(dist, 0.05), "hi": _quantile(dist, 0.95), "n_level": nl, "mean_level": ml,
           "n_base": nb, "mean_base": mb, "p": None}
    if nl > nb:   # buys more than 85%: no skip of 85%'s buys to compare with
        return out
    pooled = [x for d in days for x in base.get(d, [])]
    plan = [(base.get(d) or pooled, len(lev[d])) for d in days if lev.get(d)]
    rng = random.Random(LIFT_SEED)
    hits = 0
    for _ in range(LIFT_DRAWS):
        tot = 0.0
        for vals, k in plan:
            tot += sum(rng.sample(vals, k) if k <= len(vals) else rng.choices(vals, k=k))
        hits += tot / nl - mb >= lift - 1e-9
    out["p"] = (1 + hits) / (1 + LIFT_DRAWS)
    return out


def lift_lines(rows: list, days: list[str], day_draws: list[list[int]], real=None, c0=None) -> list[str]:
    """The lines printed beside the registered number (AMENDED NOV 26)."""
    out = ["  beside the verdict, never decided on (amended Nov 26): a level that buys fewer coins scores a gain a "
           "trigger whenever the rule loses; per buy, does it buy better or only less?"]
    for name in ALTS:
        r = per_buy_lift(rows, days, day_draws, name, real, c0)
        if r is None:
            out.append(f"    {level_name(name)}: no counted buys at this level or at 85%: no per-buy lift")
            continue
        head = (f"    {level_name(name)}: {r['n_level']} buys at {r['mean_level']:+.2f}% a buy against 85%'s "
                f"{r['n_base']} at {r['mean_base']:+.2f}% ({r['n_level'] / r['n_base']:.0%} as many): per-buy lift "
                f"{r['lift']:+.2f} [90%: {r['lo']:+.2f}, {r['hi']:+.2f}, days resampled]")
        if r["p"] is None:
            out.append(head + "; it buys more coins than 85%, so there is no skip to compare with")
            continue
        better = r["p"] < LIFT_P
        out.append(head + f"; against random skips of 85%'s buys, as many each day ({LIFT_DRAWS:,} shuffles): p "
                   f"{r['p']:.4f}, {'better' if better else 'not better'} than random skips")
    out.append(f"  how to read it: a WINS whose per-buy lift doesn't beat the random skips at p < {LIFT_P:g} is "
               "buying less, not buying better (it gains while the rule loses and costs once the rule makes money)")
    return out


def entry_test(rows: list, unresolved: int, days: list[str], left_out: list[str], reached: bool,
               real=None, c0=None) -> tuple[str, list[str]]:
    """The registered reading. `rows` as rows_from_book's; `real`/`c0`: the audited and the book's costs (None: the
    results as recorded)."""
    lines = [f"  counting days: {len(days)}" + (f"; left out (scanner up under 12 h): {', '.join(left_out)}"
                                                 if left_out else "")]
    n = len(rows) + unresolved
    if not reached:
        return "INSUFFICIENT", lines + [f"  {len(days)} counting days of {MIN_DAYS} and {n} triggers of "
                                        f"{MIN_TRIGGERS} so far (days that ended 6 h before the newest trigger): run "
                                        f"it again later"]
    if n and unresolved / n > MAX_UNRESOLVED:
        return "INSUFFICIENT", lines + [f"  {unresolved} of {n} triggers have no result at every level yet: run it "
                                        f"again later"]
    draws = _draws(len(days))
    index = {d: i for i, d in enumerate(days)}
    stats = {}
    lines.append(f"  {len(rows)} triggers ({unresolved} unresolved, left out); each level's buys counted only where "
                 f"the bot's look could make them (at most {MAX_BUY_FRAC:.0%}, the coin still on the curve "
                 f"{LOOK_S:g} s later)")
    for name in ALTS:
        per_day = [[0.0, 0] for _ in days]
        total = 0.0
        for day, s in rows:
            d = value(s[name], real, c0) - value(s[BASE], real, c0)
            per_day[index[day]][0] += d
            per_day[index[day]][1] += 1
            total += d
        mean = total / len(rows) if rows else 0.0
        dist = day_interval([tuple(x) for x in per_day], draws)
        lo, hi = _quantile(dist, Q_LO), _quantile(dist, Q_HI)
        plo, phi = _quantile(dist, 0.025), _quantile(dist, 0.975)
        stats[name] = (mean, lo)
        lines.append(f"  {level_name(name)} minus 85%: {mean:+.2f} points a trigger [{lo:+.2f}, {hi:+.2f}] (95% for "
                     f"the two levels together, days resampled); plain 95% [{plo:+.2f}, {phi:+.2f}]")
    lines += lift_lines(rows, days, draws, real, c0)   # AMENDED NOV 26: beside the number, never in the verdict
    lines.append("  reported only:")
    lines += level_lines(rows, days, real, c0)
    return decide(stats), lines


def load(db: str, config: str | None):
    """(rows, unresolved, counting days, days left out, reached, start, costs), from a consistent copy of the
    journal."""
    from memebot.cli import boost_book
    from memebot.config import load_config
    from memebot.portfolio.store import Store

    cfg = load_config(config or str(ROOT / "config.yaml"))
    # the population as registered (AMENDED OCT 26), whatever a later verdict switches: as pace_week_study freezes P's
    b = cfg.strategies.boost
    b.skip_hours_utc, b.min_climb_avg_buy_sol, b.slow_market_max_grads = list(FROZEN_SKIP_HOURS), 0.0, 0
    tmp = Path(tempfile.mkdtemp()) / "journal.db"
    src = sqlite3.connect(Path(db).resolve().as_uri() + "?mode=ro", uri=True)
    dst = sqlite3.connect(str(tmp))
    src.backup(dst)
    src.close()
    dst.close()
    store = Store(str(tmp))
    try:
        book = boost_book(cfg, store, api=None)
        trades = book.all_trades()
        start = window_start(trades)
        if start is None:
            return [], 0, [], [], False, None, (None, None)
        newest = max(t.ts for t in trades)
        per_day: dict[str, int] = {}
        for t in trades:
            if t.ts >= start and not book.rule_skips(t):
                per_day[day_of(t.ts)] = per_day.get(day_of(t.ts), 0) + 1
        days, left_out, reached = close_window(start, uptime_by_day(store), window_end(newest), per_day)
        if not reached:   # counts only until the window is complete
            n = sum(per_day.get(d, 0) for d in days)
            return [None] * n, 0, days, left_out, False, start, (None, None)
        rows, unresolved = rows_from_book(book, trades, start, set(days))
        return rows, unresolved, days, left_out, True, start, (book.realistic_costs, book.costs)
    finally:
        store.conn.close()
        shutil.rmtree(tmp.parent, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", help="the journal (default: config's storage.db_path)")
    ap.add_argument("--config", help="config.yaml (default: the repo's)")
    ap.add_argument("--f", help="F's exploratory read: the home PC's Oct 16 export (triggers Oct 2-16 only)")
    a = ap.parse_args(argv)
    if a.f:
        return explore_f(a.f)
    db = a.db
    if not db:
        from memebot.config import load_config
        try:
            db = load_config(str(registry.config_file(a.config, ROOT / "config.yaml"))).storage.db_path
        except registry.RegistryError as exc:
            print(f"NOT READ: {exc}")
            return 1
    if not Path(db).exists():
        print(f"no journal at {db}")
        return 1
    record = Path(db).resolve().parent / VERDICT_FILE
    try:
        with registry.lock(record):
            return _read(a, db, record)
    except registry.RegistryError as exc:
        print(f"NOT READ: {exc}")
        return 1


def _read(a, db: str, record: Path) -> int:
    first = registry.first(record, TEST)
    if first:
        print(f"THE VERDICT (first decisive run, {first['run_utc']}, window {first['window']}): {first['verdict']}")
        print("The numbers below are after the verdict: reported only.\n")
    rows, unresolved, days, left_out, reached, start, (real, c0) = load(db, a.config)
    if start is None:
        print("  VERDICT: INSUFFICIENT: no trigger recorded with the entry-level variants yet (the bot needs the Oct "
              "26 update, git pull and a restart, with strategies.boost.shadow_variants at its defaults)")
        return 0
    window = f"{days[0]} to {days[-1]}" if days else "no counting day yet"
    print(f"window {window} (whole UTC days from {day_of(start)}, the first midnight after the first stamped trigger, "
          f"with the scanner up 12 h+; it closes at {MIN_DAYS} such days and {MIN_TRIGGERS} triggers)")
    verdict, lines = entry_test(rows, unresolved, days, left_out, reached, real, c0)
    print("\n".join(lines))
    print(f"  VERDICT: {verdict}" + (" (after the verdict: not a decision)" if first else ""))
    if not first and not verdict.startswith("INSUFFICIENT"):
        registry.save(record, TEST, {"verdict": verdict, "window": window,
                                     "run_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")})
        print(f"  written to {record}: later runs repeat it")
    return 0


# --- F, exploratory (Oct 26): the levels the export holds, 60/70/80/90% against 85% -----------------------------------

F_LEVELS = {"60%": "variant: buy at the trigger (60%+)", "70%": "variant: buy at 70%", "80%": "variant: buy at 80%",
            "90%": "variant: buy at 90%"}


def _num(x: str) -> float | None:
    return None if x in ("", "no trade") else float(x)


def explore_f(path: str) -> int:
    """F's numbers in this file's docstring, and the power calculation behind MIN_TRIGGERS. Never reads a trigger on or
    after F_END."""
    from memebot.config import Config
    from memebot.risk.costs import CostModel
    from memebot.strategy.boost import ShadowBook

    cfg = Config()
    book = ShadowBook(cfg.strategies.boost, None, costs=CostModel(cfg.execution))
    real, c0 = book.realistic_costs, book.costs
    rows, late = [], 0
    with open(path, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["time_utc"] >= F_END:
                late += 1          # never read: a registered test's
                continue
            if r["time_utc"] >= "2026-10-02":
                rows.append(r)
    pop, unresolved, night = [], 0, 0
    for r in rows:
        if r["reason"] == "" or any(r[c] == "" for c in F_LEVELS.values()):
            unresolved += 1
        elif int((r["buy_time_utc"] or r["time_utc"])[11:13]) in cfg.strategies.boost.skip_hours_utc:
            night += 1
        else:
            pop.append(r)
    days = sorted({r["time_utc"][:10] for r in pop})
    print(f"F: {len(rows)} triggers Oct 2-16 ({late} on or after {F_END} left unread), {unresolved} unresolved, "
          f"{night} in the skipped hours; {len(pop)} triggers on {len(days)} days")

    def val(r, lv, audited):
        x = _num(r["ret_pct"]) if lv == BASE else _num(r[F_LEVELS[lv]])
        if x is None:
            return None
        return real.renet(c0, x, r["graduated"] == "True") if audited else x

    draws = _draws(len(days))
    index = {d: i for i, d in enumerate(days)}
    se90 = None
    for audited in (False, True):
        print("\nat " + ("the audited costs:" if audited else "the book's costs:"))
        for lv in ("60%", "70%", "80%", BASE, "90%"):
            b = [(r, val(r, lv, audited)) for r in pop if val(r, lv, audited) is not None]
            vals = [x for _, x in b]
            jack = [x for x in vals if x >= JACKPOT_PCT]
            ng = sum(r["graduated"] != "True" for r, _ in b) / len(b)
            print(f"  {lv:4} {len(b)} buys, {statistics.mean(vals):+.1f}% a buy, {ng:.1%} never graduated, "
                  f"{sum(vals) / 100:+.1f} stakes, {sum(vals) / len(pop):+.2f} a trigger; {len(jack)} jackpots, "
                  f"{(sum(vals) - sum(jack)) / 100:+.1f} stakes without them")
        for lv in ("60%", "70%", "80%", "90%"):
            per_day = [[0.0, 0] for _ in days]
            diffs = []
            for r in pop:
                d = (val(r, lv, audited) or 0.0) - (val(r, BASE, audited) or 0.0)
                diffs.append(d)
                per_day[index[r["time_utc"][:10]]][0] += d
                per_day[index[r["time_utc"][:10]]][1] += 1
            dist = day_interval([tuple(x) for x in per_day], draws)
            m = sum(diffs) / len(diffs)
            s = sorted(diffs)
            print(f"  {lv} minus 85%: {m:+.2f} a trigger [{_quantile(dist, 0.025):+.2f}, "
                  f"{_quantile(dist, 0.975):+.2f}] (95%), [{_quantile(dist, 0.00625):+.2f}, "
                  f"{_quantile(dist, 0.99375):+.2f}] (4 comparisons); without "
                  f"its 5 best triggers {sum(s[:-5]) / len(s):+.2f}, its 5 worst {sum(s[5:]) / len(s):+.2f}; ahead on "
                  f"{sum(x[0] > 0 for x in per_day)} of {len(days)} days")
            if audited and lv == "90%":
                se90 = statistics.stdev(dist)
    if not se90:
        return 0
    z = statistics.NormalDist().inv_cdf
    se = se90 * (len(pop) / MIN_TRIGGERS) ** 0.5
    print(f"\npower: 90% minus 85% (audited) has a day-block SE of {se90:.2f} on F's {len(pop)} triggers, so "
          f"{se:.2f} at {MIN_TRIGGERS}; a level is called a win (corrected for {len(ALTS)}) "
          + ", ".join(f"{1 - statistics.NormalDist().cdf(z(1 - Q_LO) - g / se):.0%} of the time at {g:+.1f}"
                      for g in (0.5, 1.0, 1.2, 1.5))
          + f" a trigger; 80% at {(z(1 - Q_LO) + z(0.8)) * se:+.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
