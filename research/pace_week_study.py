"""Do slow market hours lose (Ideas #157, from #140's pace log)? Do weekends (#156)? Pre-registered Oct 15.

QUESTION
October's jackpots are rarer (1.5 in 100 buys at 3x+, none at 10x in ~650), so the edge rests on the graduation share
and the typical graduate's gain. Two cheap regime questions, both on the home PC's own journal:
  P  #157: does the bot do worse when the market is slow, i.e. when few coins graduated in the hour before the buy?
     If so, "skip slow hours" would be a live switch the bot can read from its own feed.
  W  #156: do weekends (Sat/Sun UTC) do worse than weekdays?
Earlier evidence, all against (stated now so the result can't be spun): #98's day-ahead pace switch failed; on Oct 4-8
the graduation count didn't explain the night (42.5 vs 47.6 an hour, and 08-12 UTC was quieter still and fine:
research/hours_study.py); weekend vs weekday on 618 buyable graduations had no pattern (H1 weekends better, H2
weekdays better; Ideas #205). Expected verdict for both: NO.

DATA (written before the journal below was read; nothing from it has been looked at)
- The home PC's journal (config's storage.db_path, or --db), copied first so the running bot isn't blocked.
- BUYS: every closed shadow trade the CURRENT rule buys (ShadowBook.rule_skips: the night skip 00-06 UTC and, if on,
  the small-buy skip leave trades out, as every "as the rule buys them" number does), bought (entry time, else the
  trigger) from 2026-10-02 00:00 UTC (the start of the 85% rule's paper run) to 6 h before the journal's newest
  trade. RESULT = ShadowBook.result: net % after the book's costs under the bot's exits (the 30 s hybrid, scored in
  memory where the bot hasn't); also GRADUATED (0/1).
- PACE at a buy (P only): G = distinct coins in the journal's "graduation" events (PumpPortal's migration feed) in the
  60 min before the buy; L = launches in the journal's launches table in the same hour. A buy counts only if the
  feed was up the whole hour: no gap over 120 s between launches (pump.fun launches every few seconds). The journal
  forgets launches after 30 days, so the oldest buys drop out by this rule on their own.

TEST P (#157), one primary
- SLOW = buys whose G is at or below the G of the buy at rank ceil(n/3) in ascending order (the bottom third, ties
  kept together); REST = the others. The cut comes from G alone, never from results.
- PRIMARY: mean RESULT, SLOW minus REST, with a 90% interval from a DAY-BLOCK bootstrap (UTC days of the buy drawn
  with replacement 5,000 times, all of a drawn day's buys come along; draws without a SLOW or a REST buy dropped).
- LEAD iff all three: the difference is below 0 with its 90% interval below 0; SLOW's mean RESULT is below 0; and SLOW
  trails the same day's REST (mean) on most of the days with 3+ buys in each. Then the cut is frozen and measured on
  the next two weeks (report line, no trading change); a skip rule only if it holds there. Anything else: NO, and
  #157 closes like #98.
- Reported only: graduation share by group; the same split on L and on G / L; G relative to the median G at the same
  UTC hour (a slow day vs a slow hour); thirds of G; the mean without each group's best buy.

TEST W (#156), one primary
- WEEKEND = buys on Saturday or Sunday (UTC); WEEKDAY = the rest. Needs 4+ weekend days and 10+ weekdays with buys,
  else NOT ENOUGH YET (run it again later).
- PRIMARY: mean RESULT, WEEKEND minus WEEKDAY, day-block 90% interval as above.
- LEAD iff the difference is below 0 with its 90% interval below 0, WEEKEND's mean is below 0, and each weekend
  (its Sat + Sun) trails the weekdays of its own week (Mon-Fri before it) on most weekends. Then the next two
  weekends decide, before any skip. Weekends doing BETTER changes nothing (the bot buys every day). Anything else: NO.
- Reported only: graduation share, medians, per-weekend table, the mean without each group's best buy.

Two tests, each only a lead that needs a forward check before anything trades differently, so no correction for
the second test.

ADDED OCT 16, BEFORE THE JOURNAL IS READ (an outside review of the pre-registrations, research/REVIEW_OCT15.md):
- The window ends 6 h before the journal's newest trade (any shadow trade's trigger, as written above; the first
  version used the newest CLOSED buy). Rule buys in the window without a result are left out and counted; over 5% of
  the window's buys and both tests are NOT ENOUGH DATA (run again once the replays catch up).
- RESULT falls back, where the hybrid can't be scored from the journal's path or candles, to the fixed 300 s sale
  (second by second where replayed, else candles); how many of each is printed.
- P needs 30+ covered buys on 5+ days, else NOT ENOUGH DATA (in the code from the start, not in the rule above).
- W's per-weekend comparison counts an ISO week only if its Saturday AND Sunday have buys and 3+ of its Mon-Fri do;
  it needs 2+ such weeks, else NOT ENOUGH YET.
- READ ONCE: each test's first verdict that isn't NOT ENOUGH is final; it's written to pace_week_verdict.json next to
  the journal (with the window and P's cut) and a later run prints it first, its own numbers after it only as reported.
- FORWARD CHECKS, numbers fixed now (python research/pace_week_study.py --confirm-from YYYY-MM-DD [--cut G]; the date
  is the first UTC midnight after the discovery window's end, which the discovery run prints). ADDED OCT 19 (a second
  outside review; no number changed): each forward check runs only on its own test's discovery LEAD in the verdict
  record, W from W's own window's date (the command's date is P's); each applies the 5% unresolved gate to its own
  period; W's two weeks come from the first CONFIRM_WEEKS weeks that start on or after its date, however late it runs.
    P  the frozen cut G <= c from the discovery run; the 14 whole UTC days from that date, covered buys only. HOLDS iff
       SLOW's mean is below REST's, SLOW's mean is below 0, and SLOW trails the same day's REST on more than half of
       the days with 3+ buys each. Needs 30+ covered buys and 10+ SLOW buys: if the 14 days have fewer, the period
       becomes 28 days (decided by the counts alone, once); still fewer: NO. Not holding: NO, and no skip.
    W  the first two ISO weeks starting on or after that date that qualify as above (both weekend days and 3+
       weekdays with buys). HOLDS iff in BOTH weeks the weekend's mean is below its own weekdays' mean AND the two
       weekends' buys together average below 0. No two qualifying weeks within 4 weeks of the date: NO.

ADDED OCT 20, before any forward check is read (a third outside review; no number changed): the forward checks take
their date and P's cut from the discovery record next to the journal, never from the command (one that disagrees is
refused); with no record they don't run. Each check's first decisive verdict is kept as the discovery's are (the
record and an append-only log beside it, research/registry.py). The population is frozen as the discovery read it:
the night skip on (00-06 UTC), the small-buy skip off, the slow-market skip off, whatever the bot trades with later.
W's deadline, stated exactly: the first four ISO weeks that start on or after its date (a date mid-week waits for the
next Monday); the unresolved gate covers all of them that have ended before any is chosen.

AMENDED OCT 20, before P's forward period is read (B.2 of the fourth outside review; research/power_study.py,
simulated on the discovery's own days, Oct 2-16): as written, P's forward check HOLDS 26-34% of the time when slow
hours are no worse at all (it asks only that SLOW's mean is below REST's and below 0 and trails on most days, each
close to a coin flip with no effect), and that would switch the skip on. Now: one period of 28 whole UTC days from the
date (Oct 17 - Nov 13; read from Nov 14), 30+ covered buys and 10+ SLOW buys or NO, and HOLDS needs, besides the three
conditions above, SLOW - REST's day-block 90% interval below 0 (as the discovery needed). With no effect it holds
7-8% of the time; with the discovery's -8.6 points 56-58% (half that: 26-27%). W's check is unchanged.

AMENDED OCT 20 again, before P's forward period is read (fifth outside review, Part B): SLOW trailing REST is not
what the skip earns. Skipping SLOW buys adds money only if they lose money on their own, so the skip is proposed only
if, besides HOLDS, SLOW's own mean has its day-block 90% interval below 0 (the night test's (c)). HOLDS without it is
kept as "HOLDS, NO GAIN SHOWN" and the skip stays off. research/power_study.py prints how often each outcome comes up.

AMENDED OCT 21, before P's forward period is read (sixth outside review, finding 3): the counts above are of buys,
and the intervals resample days. A single day of 10 SLOW buys at -20% and 20 REST at +5% passed every condition (both
intervals collapse onto that day, and it trails on 1 of 1). P's check now also needs 20+ covered UTC days of its 28
and 10+ days with both SLOW and REST buys; fewer is NOT ENOUGH DAYS, a decisive verdict (kept like the others) under
which the skip stays off, since the period can't grow. What those words mean (seventh outside review, finding 5; the
wording only, no rule changed): a "covered day" is a UTC date with at least one covered buy, not a fully observed
day (hours the PC was off still leave it counted), and a day "with both" has at least one SLOW and one REST buy, not
three of each. The power simulation (research/power_study.py) assumes every generated day is covered.

ADDED OCT 19 (no rule or number above changed): the bot now has P's skip as a switch, off
(strategies.boost.slow_market_max_grads; 40 once the forward check HOLDS). Whatever it is set to, this script reads
every buy as the rule made them without it: the slow buys are the test, so a skip switched on early can't empty the
SLOW group.

AMENDED OCT 26, before P's forward period is read (registered-test audit, research/TEST_CALENDAR_OCT26.md, bugs 1
and 2; no rule or number above changed): a buy's G, L and launch gap come from the bot's own record of them on the
trade (ShadowBook.pace_once: the same count, Store.market_pace, from the same tables), else from the journal's tables
as before. The bot deletes launches older than 30 days that didn't graduate (reputation.prune), so read from the
tables alone a late read would call P's first days uncovered. And a run without --confirm (the one W needs) doesn't
print P's results while P's LEAD waits on its forward check: they are inside its forward window.

  python research/pace_week_study.py                 # on the home PC (reads config.yaml's journal)
  python research/pace_week_study.py --db copy.db    # a copied journal

RESULTS (Oct 16, the home PC, buys Oct 2-16; 0 of 869 unresolved; 852 scored under the hybrid, 17 on candles):
  P  LEAD (against the expected NO). 843 covered buys; SLOW = G <= 40 (median 49): 288 buys -5.5% a trade (median
     -1.3%), REST 555 +3.1% (median -0.6%); SLOW - REST -8.6% [-15.1, -2.5]; worse on 7 of 9 days. Graduated 84% vs
     85%: the gap is in what the graduates make. Reported only: slow for its hour -7.4% [-13.5, -1.3]; launches
     (L) and G / L show nothing. The cut is frozen at G <= 40; the forward check reads Oct 17-30:
       python research/pace_week_study.py --confirm-from 2026-10-17 --cut 40     (from Oct 31; AMENDED OCT 20:
       28 days, from Nov 14, with --confirm)
     A caution for it: G counts PumpPortal's migration feed; an hour the feed missed reads slow.
  W  NOT ENOUGH YET: 4 weekend days, 9 weekdays (the scanner outage Oct 14-16 took Oct 15). Run again after Monday.
"""

from __future__ import annotations

import argparse
import bisect
import math
import random
import re
import shutil
import sqlite3
import statistics as st
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import registry  # noqa: E402

START = datetime(2026, 10, 2, tzinfo=timezone.utc).timestamp()
SETTLE_S = 6 * 3600.0
MAX_GAP_S = 120.0
DRAWS = 5000
MIN_WEEKEND_DAYS, MIN_WEEKDAYS = 4, 10
MIN_WEEK_WEEKDAYS, MIN_WEEKS = 3, 2      # a week the per-weekend comparison counts; how many it needs (Oct 16)
MAX_UNRESOLVED = 0.05
CONFIRM_DAYS, CONFIRM_WEEKS = 28, 4     # AMENDED OCT 20: P's period is 28 days (14, or 28 short of buys)
# AMENDED OCT 21 (sixth outside review, finding 3), before any forward check is read: P's check also needs this many
# covered UTC days, and this many days with both SLOW and REST buys, or it can't say anything (NOT ENOUGH DAYS)
CONFIRM_MIN_DAYS, CONFIRM_MIN_BOTH = 20, 10
VERDICT_FILE = "pace_week_verdict.json"


def day_of(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")


def buy_time(t) -> float:
    return t.entry_ts or t.ts


def load(db: str, config: str | None, start: float = START):
    """(the rule's buys as dicts {ts, day, ret, grad}, graduation events [(ts, mint)], launch times, info), from a copy.
    info: the window's end, its unresolved rule buys, and where each result came from."""
    from memebot.cli import boost_book
    from memebot.config import load_config
    from memebot.portfolio.store import Store

    cfg = load_config(config or str(ROOT / "config.yaml"))
    # the population as the discovery run read it, whatever today's trading settings say (ADDED OCT 19 and OCT 20):
    # the night skip on (00-06 UTC), the small-buy skip off, the slow-market skip off
    b = cfg.strategies.boost
    b.slow_market_max_grads, b.skip_hours_utc, b.min_climb_avg_buy_sol = 0, [0, 1, 2, 3, 4, 5], 0.0
    tmp = Path(tempfile.mkdtemp()) / "journal.db"
    src = sqlite3.connect(Path(db).resolve().as_uri() + "?mode=ro", uri=True)
    dst = sqlite3.connect(str(tmp))
    src.backup(dst)          # a consistent copy while the bot keeps writing
    src.close()
    dst.close()
    store = Store(str(tmp))
    book = boost_book(cfg, store, api=None)
    book.trades = book.all_trades()
    book.policy_once(time.time(), max_n=10**6, persist=False)
    end = max((t.ts for t in book.trades), default=0.0) - SETTLE_S     # 6 h before the journal's newest trade
    rule = [t for t in book.trades if not t.no_entry and not book.rule_skips(t) and start <= buy_time(t) <= end]
    closed = [t for t in rule if t.closed and t.exit_ts is not None]
    key = book.policy_key
    from memebot.strategy.boost import result_source

    src: dict[str, int] = {}
    for t in closed:   # each scoring method counted apart (second review, Oct 19)
        k = result_source(t, key)
        src[k] = src.get(k, 0) + 1
    info = {"end": end, "window": len(rule), "unresolved": len(rule) - len(closed), "sources": src,
            "unresolved_ts": sorted(buy_time(t) for t in rule if not (t.closed and t.exit_ts is not None))}
    from memebot.strategy.boost import PACE_VERSION

    def recorded(t):   # the bot's own count at the replay's buy (pace_once), kept with the trade and never pruned
        f = t.features
        if f.get("pace_v") == PACE_VERSION and f.get("pace_gap_s") is not None:
            return f["pace_g"], f["pace_launches"], float(f["pace_gap_s"])
        return None

    buys = [{"ts": buy_time(t), "day": day_of(buy_time(t)), "ret": book.result(t),
             "grad": t.graduated_at is not None, "mint": t.mint, "pace": recorded(t)} for t in closed]
    c = store.conn
    grads = [(r["ts"], r["mint"]) for r in c.execute("SELECT ts, mint FROM events WHERE kind = 'graduation'")]
    launches = sorted(r["ts"] for r in c.execute("SELECT ts FROM launches WHERE ts IS NOT NULL"))
    c.close()
    shutil.rmtree(tmp.parent, ignore_errors=True)
    return buys, grads, launches, info


def add_pace(buys: list[dict], grads: list[tuple[float, str]], launches: list[float]) -> list[dict]:
    """Each buy with G, L and whether the feed was up its whole hour (no launch gap over MAX_GAP_S)."""
    gts = sorted(grads)
    times = [g[0] for g in gts]
    out = []
    for b in buys:
        if b.get("pace"):   # recorded on the trade: the journal's launches thin out after 30 days (AMENDED OCT 26)
            g, n, gap = b["pace"]
            out.append(dict(b, G=g, L=n, gap=gap, covered=gap <= MAX_GAP_S))
            continue
        a, z = b["ts"] - 3600, b["ts"]
        i, j = bisect.bisect_left(launches, a), bisect.bisect_left(launches, z)
        edges = [a] + launches[i:j] + [z]
        gap = max(y - x for x, y in zip(edges, edges[1:]))
        gi, gj = bisect.bisect_left(times, a), bisect.bisect_left(times, z)
        out.append(dict(b, G=len({m for _, m in gts[gi:gj]}), L=j - i, gap=gap, covered=gap <= MAX_GAP_S))
    return out


def bottom_third(values: list[float]) -> float:
    """The cut: the value at rank ceil(n/3) in ascending order (ties at the cut go with it)."""
    s = sorted(values)
    return s[math.ceil(len(s) / 3) - 1]


def day_block(rows: list[dict], sel, key: str = "ret", draws: int | None = None, seed: int = 11):
    """(difference of means sel minus the rest, its 90% day-block interval, draws kept)."""
    draws = draws or DRAWS
    days: dict[str, list[dict]] = {}
    for r in rows:
        days.setdefault(r["day"], []).append(r)
    names = sorted(days)

    def diff(rs):
        a = [r[key] for r in rs if sel(r)]
        b = [r[key] for r in rs if not sel(r)]
        return None if not a or not b else st.mean(a) - st.mean(b)
    point = diff(rows)
    rng = random.Random(seed)
    ds = []
    for _ in range(draws):
        pick = [r for _ in names for r in days[names[rng.randrange(len(names))]]]
        d = diff(pick)
        if d is not None:
            ds.append(d)
    ds.sort()
    if len(ds) < draws // 2:
        return point, None, len(ds)
    return point, (ds[int(0.05 * len(ds))], ds[int(0.95 * len(ds)) - 1]), len(ds)


def mean_block(rows: list[dict], sel, key: str = "ret", draws: int | None = None, seed: int = 12):
    """The selected buys' mean and its 90% day-block interval (None with no selected buys)."""
    draws = draws or DRAWS
    days: dict[str, list[dict]] = {}
    for r in rows:
        days.setdefault(r["day"], []).append(r)
    names = sorted(days)
    xs = [r[key] for r in rows if sel(r)]
    if not xs:
        return None, None
    rng = random.Random(seed)
    ms = []
    for _ in range(draws):
        pick = [r[key] for _ in names for r in days[names[rng.randrange(len(names))]] if sel(r)]
        if pick:
            ms.append(st.mean(pick))
    ms.sort()
    return st.mean(xs), (ms[int(0.05 * len(ms))], ms[int(0.95 * len(ms)) - 1])


def per_day_trails(rows: list[dict], sel, min_n: int = 3) -> tuple[int, int]:
    """(days where the selected buys' mean trails the rest's, days with min_n+ buys on each side)."""
    days: dict[str, list[dict]] = {}
    for r in rows:
        days.setdefault(r["day"], []).append(r)
    worse = n = 0
    for rs in days.values():
        a = [r["ret"] for r in rs if sel(r)]
        b = [r["ret"] for r in rs if not sel(r)]
        if len(a) >= min_n and len(b) >= min_n:
            n += 1
            worse += st.mean(a) < st.mean(b)
    return worse, n


def gap_text(point: float | None, ci) -> str:
    if point is None:
        return "no split (every buy on one side)"
    return f"{point:+.1f}% " + (f"[{ci[0]:+.1f}, {ci[1]:+.1f}]" if ci else "[n/a]")


def describe(name: str, rs: list[dict]) -> str:
    if not rs:
        return f"{name}: none"
    rets = [r["ret"] for r in rs]
    best = sorted(rets)[:-1]
    return (f"{name}: {len(rs)} buys, mean {st.mean(rets):+.1f}% (median {st.median(rets):+.1f}%, without its best "
            f"buy {st.mean(best) if best else float('nan'):+.1f}%), graduated {sum(r['grad'] for r in rs) / len(rs):.0%}")


def pace_test(rows: list[dict]) -> tuple[str, list[str]]:
    cov = [r for r in rows if r["covered"]]
    out = [f"P (#157): {len(rows)} buys, {len(cov)} with the feed up the whole hour before"]
    if len(cov) < 30 or len({r['day'] for r in cov}) < 5:
        return "NOT ENOUGH DATA", out + ["  needs 30+ covered buys on 5+ days"]
    cut = bottom_third([r["G"] for r in cov])
    slow = lambda r: r["G"] <= cut  # noqa: E731
    s, rest = [r for r in cov if slow(r)], [r for r in cov if not slow(r)]
    if not s or not rest:
        return "NOT ENOUGH DATA", out + [f"  every covered buy has G <= {cut}: no split"]
    point, ci, kept = day_block(cov, slow)
    worse, ndays = per_day_trails(cov, slow)
    out += [f"  SLOW = G <= {cut} graduations in the hour before (G ranges {min(r['G'] for r in cov)}-"
            f"{max(r['G'] for r in cov)}, median {st.median(r['G'] for r in cov):g})",
            "  " + describe("SLOW", s), "  " + describe("REST", rest),
            f"  PRIMARY SLOW - REST: {point:+.1f}% a trade, day-block 90% "
            + (f"[{ci[0]:+.1f}, {ci[1]:+.1f}]" if ci else "n/a") + f" ({kept} of {DRAWS} draws)",
            f"  SLOW trails the same day's REST on {worse} of {ndays} days with 3+ buys each"]
    lead = (ci is not None and ci[1] < 0 and point < 0 and st.mean(r["ret"] for r in s) < 0
            and ndays > 0 and worse > ndays / 2)
    # reported only
    out.append("  reported only:")
    for label, key in (("L (launches in the hour)", "L"), ("G / L", "rate")):
        for r in cov:
            r["rate"] = r["G"] / r["L"] if r["L"] else 0.0
        c = bottom_third([r[key] for r in cov])
        out.append(f"    bottom third of {label} minus the rest: "
                   + gap_text(*day_block(cov, lambda r, c=c, key=key: r[key] <= c)[:2]))
    by_hour: dict[int, list[int]] = {}
    for r in cov:
        by_hour.setdefault(datetime.fromtimestamp(r["ts"], tz=timezone.utc).hour, []).append(r["G"])
    med = {h: st.median(v) for h, v in by_hour.items()}
    for r in cov:
        r["G_rel"] = r["G"] - med[datetime.fromtimestamp(r["ts"], tz=timezone.utc).hour]
    c = bottom_third([r["G_rel"] for r in cov])
    out.append("    slow for its hour of day (G minus that hour's median, bottom third) minus the rest: "
               + gap_text(*day_block(cov, lambda r: r["G_rel"] <= c)[:2]))
    s3 = sorted(r["G"] for r in cov)
    a, b = s3[len(s3) // 3], s3[2 * len(s3) // 3]
    for name, sel in ((f"G < {a}", lambda r: r["G"] < a), (f"{a} <= G < {b}", lambda r: a <= r["G"] < b),
                      (f"G >= {b}", lambda r: r["G"] >= b)):
        out.append("    " + describe(name, [r for r in cov if sel(r)]))
    return ("LEAD: freeze G <= %g and measure it for two weeks" % cut if lead else "NO"), out


def is_weekend(r: dict) -> bool:
    return datetime.strptime(r["day"], "%Y-%m-%d").weekday() >= 5


def weeks(rows: list[dict]) -> dict[str, dict]:
    """ISO week -> {"we": weekend results, "wd": weekday results, "monday": its Monday, "ok": it qualifies (both
    weekend days and MIN_WEEK_WEEKDAYS+ weekdays have buys)}, in order."""
    out: dict[str, dict] = {}
    for r in rows:
        d = datetime.strptime(r["day"], "%Y-%m-%d")
        iso = d.isocalendar()
        w = out.setdefault(f"{iso[0]}-W{iso[1]:02d}", {"we": [], "wd": [], "days": set(),
                                                     "monday": (d.toordinal() - d.weekday())})
        w["we" if is_weekend(r) else "wd"].append(r["ret"])
        w["days"].add(d.weekday())
    for w in out.values():
        w["ok"] = {5, 6} <= w["days"] and len(w["days"] - {5, 6}) >= MIN_WEEK_WEEKDAYS
    return dict(sorted(out.items()))


def week_test(rows: list[dict]) -> tuple[str, list[str]]:
    wk = is_weekend
    days_we = {r["day"] for r in rows if wk(r)}
    days_wd = {r["day"] for r in rows if not wk(r)}
    out = [f"W (#156): {len(rows)} buys on {len(days_we)} weekend days and {len(days_wd)} weekdays"]
    if len(days_we) < MIN_WEEKEND_DAYS or len(days_wd) < MIN_WEEKDAYS:
        return "NOT ENOUGH YET", out + [f"  needs {MIN_WEEKEND_DAYS}+ weekend days and {MIN_WEEKDAYS}+ weekdays"]
    we, wd = [r for r in rows if wk(r)], [r for r in rows if not wk(r)]
    point, ci, kept = day_block(rows, wk)
    # each weekend against the weekdays of its own week (Mon-Fri before it); whole weeks only (Oct 16)
    pairs = [(k, st.mean(v["we"]), st.mean(v["wd"])) for k, v in weeks(rows).items() if v["ok"]]
    if len(pairs) < MIN_WEEKS:
        return "NOT ENOUGH YET", out + [f"  needs {MIN_WEEKS}+ weeks with both weekend days and {MIN_WEEK_WEEKDAYS}+ "
                                        f"weekdays with buys ({len(pairs)} so far)"]
    worse = sum(a < b for _, a, b in pairs)
    out += ["  " + describe("WEEKEND", we), "  " + describe("WEEKDAY", wd),
            f"  PRIMARY WEEKEND - WEEKDAY: {point:+.1f}% a trade, day-block 90% "
            + (f"[{ci[0]:+.1f}, {ci[1]:+.1f}]" if ci else "n/a") + f" ({kept} of {DRAWS} draws)",
            f"  each weekend vs its own week's weekdays: worse on {worse} of {len(pairs)}"]
    out += [f"    {k}: weekend {a:+.1f}%, weekdays {b:+.1f}%" for k, a, b in pairs]
    lead = (ci is not None and ci[1] < 0 and point < 0 and st.mean(r["ret"] for r in we) < 0
            and pairs and worse > len(pairs) / 2)
    return ("LEAD: the next two weekends decide" if lead else "NO"), out


def too_unresolved(rows: list[dict], unresolved_ts, a: float, z: float) -> str | None:
    """The written gate (ADDED OCT 16) on a forward check's own period [a, z) (second review, Oct 19: the forward
    checks skipped it): over MAX_UNRESOLVED of its rule buys without a result and it is NOT ENOUGH DATA."""
    u = sum(a <= x < z for x in unresolved_ts)
    n = u + sum(a <= r["ts"] < z for r in rows)
    if n and u / n > MAX_UNRESOLVED:
        return f"  {u} of {n} buys in {day_of(a)} to {day_of(z - 1)} have no result yet: run it again once they do"
    return None


def confirm_pace(rows: list[dict], cut: float, start: float, end: float, unresolved_ts=()) -> tuple[str, list[str]]:
    """P's forward check (fixed Oct 16; AMENDED OCT 20): the frozen cut on the CONFIRM_DAYS days from `start`."""
    out = [f"P forward check: the frozen cut G <= {cut:g}, the {CONFIRM_DAYS} days from {day_of(start)}"]
    stop = start + CONFIRM_DAYS * 86400
    if end < stop:
        return "NOT YET", out + [f"  the {CONFIRM_DAYS} days end {day_of(stop - 1)}; the journal reaches {day_of(end)}"]
    if (why := too_unresolved(rows, unresolved_ts, start, stop)):
        return "NOT ENOUGH DATA", out + [why]
    cov = [r for r in rows if r["covered"] and start <= r["ts"] < stop]
    s, rest = [r for r in cov if r["G"] <= cut], [r for r in cov if r["G"] > cut]
    if len(cov) < 30 or len(s) < 10 or not rest:
        return "NO", out + [f"  {len(cov)} covered buys, {len(s)} SLOW (30 and 10 needed): NO"]
    # AMENDED OCT 21 (sixth review, finding 3): the day-block intervals need days, not just buys. One day of 10 SLOW
    # and 20 REST buys passed every condition above (its intervals collapse onto that day)
    days_cov = {r["day"] for r in cov}
    both = {r["day"] for r in s} & {r["day"] for r in rest}
    if len(days_cov) < CONFIRM_MIN_DAYS or len(both) < CONFIRM_MIN_BOTH:
        return "NOT ENOUGH DAYS: the skip stays off", out + [
            f"  {len(days_cov)} covered days ({CONFIRM_MIN_DAYS} needed), {len(both)} with both SLOW and REST buys "
            f"({CONFIRM_MIN_BOTH} needed): too few independent days to read, so no skip"]
    def slow(r):
        return r["G"] <= cut
    worse, ndays = per_day_trails(cov, slow)
    ms, mr = st.mean(r["ret"] for r in s), st.mean(r["ret"] for r in rest)
    d, ci, _ = day_block(cov, slow)
    out += ["  " + describe("SLOW", s), "  " + describe("REST", rest),
            f"  SLOW trails the same day's REST on {worse} of {ndays} days with 3+ buys each",
            f"  SLOW - REST {gap_text(d, ci)}"]
    holds = ms < mr and ms < 0 and ndays > 0 and worse > ndays / 2 and ci is not None and ci[1] < 0
    # AMENDED OCT 20 (fifth review, Part B): SLOW trailing REST doesn't show that skipping it pays; the skip's gain is
    # the SLOW buys' own losses, so their mean's day-block interval must be below 0 too
    _, sci = mean_block(cov, slow)
    gain = sci is not None and sci[1] < 0
    out.append(f"  the skip's gain: SLOW's own mean {ms:+.1f}%, day-block 90% interval "
               + (f"[{sci[0]:+.1f}, {sci[1]:+.1f}]" if sci else "-") + (": below 0" if gain else ": not below 0"))
    if holds and not gain:
        return "HOLDS, NO GAIN SHOWN: the skip stays off", out
    return ("HOLDS: a slow-hours skip may be proposed" if holds else "NO"), out


def confirm_week(rows: list[dict], start: float, end: float, unresolved_ts=()) -> tuple[str, list[str]]:
    """W's forward check (fixed Oct 16): the first two qualifying ISO weeks starting on or after `start`, among the
    first CONFIRM_WEEKS weeks that start then (second review, Oct 19: a late run could reach past them)."""
    day0 = datetime.fromtimestamp(start, tz=timezone.utc).date()
    monday0 = day0.toordinal() + (7 - day0.weekday()) % 7          # the first Monday on or after the date
    candidates = [monday0 + 7 * i for i in range(CONFIRM_WEEKS)]
    by_monday = {w["monday"]: (k, w) for k, w in weeks([r for r in rows if r["ts"] >= start]).items()}
    out = [f"W forward check: the first two qualifying weeks of the {CONFIRM_WEEKS} ISO weeks starting on or after "
           f"{day_of(start)}"]
    # the unresolved gate on every candidate week that has ended, before any is chosen (third review, Oct 20: a week
    # left out for unresolved buys could escape the gate)
    ended = [m for m in candidates
             if datetime.fromordinal(m + 7).replace(tzinfo=timezone.utc).timestamp() <= end]
    if ended:
        a = datetime.fromordinal(candidates[0]).replace(tzinfo=timezone.utc).timestamp()
        z = datetime.fromordinal(ended[-1] + 7).replace(tzinfo=timezone.utc).timestamp()
        if (why := too_unresolved(rows, unresolved_ts, a, z)):
            return "NOT ENOUGH DATA", out + [why]
    ok = []
    for m in candidates:
        week_end = datetime.fromordinal(m + 7).replace(tzinfo=timezone.utc).timestamp()
        if week_end > end:
            return "NOT YET", out + [f"  {len(ok)} qualifying weeks so far"]
        k, w = by_monday.get(m, (None, None))
        if w is not None and w["ok"]:
            ok.append((k, w, m))
        if len(ok) == 2:
            break
    if len(ok) < 2:
        return "NO", out + [f"  {len(ok)} qualifying weeks in the {CONFIRM_WEEKS} weeks: NO"]
    out += [f"  {k}: weekend {st.mean(w['we']):+.1f}%, weekdays {st.mean(w['wd']):+.1f}%" for k, w, _ in ok]
    pooled = st.mean([x for _, w, _ in ok for x in w["we"]])
    out.append(f"  the two weekends together: {pooled:+.1f}%")
    holds = all(st.mean(w["we"]) < st.mean(w["wd"]) for _, w, _ in ok) and pooled < 0
    return ("HOLDS: a weekend skip may be proposed" if holds else "NO"), out


def next_day(day: str) -> str:
    """The first UTC midnight after a discovery window that ended on `day` (the forward checks' date)."""
    return (datetime.strptime(day, "%Y-%m-%d") + timedelta(days=1)).strftime("%Y-%m-%d")


def record_cut(entry: dict) -> float | None:
    """P's frozen cut from its discovery record ("cut", or the verdict's "G <= c" for records written before Oct 20)."""
    if entry.get("cut") is not None:
        return float(entry["cut"])
    m = re.search(r"G <= ([0-9.]+)", entry.get("verdict", ""))
    return float(m.group(1)) if m else None


def forward_checks(db: str, config: str | None, first: dict, confirm_from: str | None = None, cut: float | None = None,
                   record: Path | None = None) -> list:
    """(verdict, lines) for each forward check (ADDED OCT 19 and OCT 20, outside reviews): each runs only on its own
    discovery LEAD in the record, from the date and with the cut that record fixes; a command giving another date or
    cut is refused, not followed. Each check's first decisive verdict is kept like the discovery's."""
    checks = []
    for name, check in (("P", "P_confirm"), ("W", "W_confirm")):
        d = first.get(name)
        if not d:
            checks.append(("NO FORWARD CHECK", [f"{name}: no discovery verdict in the record next to the journal "
                                                f"({VERDICT_FILE}): nothing to confirm (recover the record first)"]))
            continue
        if not d["verdict"].startswith("LEAD"):
            checks.append(("NO FORWARD CHECK", [f"{name}: its discovery verdict was {d['verdict']}: nothing to confirm"]))
            continue
        day = next_day(d["end"])
        rcut = record_cut(d) if name == "P" else None
        if name == "P" and ((confirm_from and confirm_from != day) or (cut is not None and cut != rcut)):
            checks.append(("REFUSED", [f"P: asked for {confirm_from or day} with cut {cut if cut is not None else rcut}, "
                                       f"but its discovery record fixes {day} and G <= {rcut}: nothing read"]))
            continue
        if name == "P" and rcut is None:
            checks.append(("REFUSED", ["P: its discovery record has no cut: nothing read"]))
            continue
        kept = first.get(check)
        lines = ([f"THE {check} VERDICT (first decisive run, {kept['run_utc']}): {kept['verdict']}; the numbers below "
                  f"are after it: reported only"] if kept else [])
        start = datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()
        buys, grads, launches, info = load(db, config, start)
        v, out = (confirm_pace(add_pace(buys, grads, launches), rcut, start, info["end"], info["unresolved_ts"])
                  if name == "P" else confirm_week(buys, start, info["end"], info["unresolved_ts"]))
        if not kept and (v.startswith(("HOLDS", "NOT ENOUGH DAYS")) or v == "NO") and record is not None:
            registry.save(record, check, {"verdict": v, "from": day, "cut": rcut, "sources": info["sources"],
                                          "run_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")})
            out.append(f"  written to {record.name}: later runs repeat it")
        checks.append((v + (" (after the verdict: reported only)" if kept else ""), lines + out))
    return checks


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", help="the journal (default: config's storage.db_path)")
    ap.add_argument("--config", help="config.yaml (default: the repo's)")
    ap.add_argument("--confirm", action="store_true", help="the forward checks, dated and cut by the discovery record")
    ap.add_argument("--confirm-from", help="optional check: the date the record should give (refused if it doesn't)")
    ap.add_argument("--cut", type=float, help="optional check: P's cut the record should give (refused if it doesn't)")
    a = ap.parse_args(argv)
    db = a.db
    if not db:
        from memebot.config import load_config
        try:   # fourth review, Oct 20: a missing config gave the defaults' journal and another record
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
    first = registry.read(record)
    if a.confirm or a.confirm_from or a.cut is not None:
        print("forward checks: each from its own discovery record")
        for verdict, lines in forward_checks(db, a.config, first, a.confirm_from, a.cut, record):
            print()
            print("\n".join(lines))
            print(f"  VERDICT: {verdict}")
        return 0
    for k, v in first.items():   # discoveries end on a day, forward checks start on one (fourth review, Oct 20)
        when = f"window to {v['end']}" if "end" in v else f"from {v.get('from', '?')}"
        print(f"THE {k} VERDICT (first decisive run, {v.get('run_utc', '?')}, {when}): {v.get('verdict')}")
    buys, grads, launches, info = load(db, a.config)
    print(f"{len(buys)} buys by today's rule from {day_of(START)} to {day_of(info['end'])} (6 h before the newest trade; "
          f"the forward checks start {day_of(info['end'] - info['end'] % 86400 + 86400)}); {info['unresolved']} of "
          f"{info['window']} unresolved; results: " + ", ".join(f"{k} {v}" for k, v in info["sources"].items()))
    print(f"{len(grads)} graduation events; {len(launches)} launches in the journal"
          + (f" (from {day_of(launches[0])})" if launches else ""))
    if info["window"] and info["unresolved"] / info["window"] > MAX_UNRESOLVED:
        print(f"NOT ENOUGH DATA: over {MAX_UNRESOLVED:.0%} of the window's buys have no result yet; run it again later")
        return 0
    # P's results over buys to date are inside its forward window while its LEAD waits on that check (AMENDED OCT 26).
    # DISPLAY ONLY, Nov 13 (EXPOSURE_LOG): a discovery already read prints its kept verdict above and nothing more.
    # Its "reported only" rerun covered every buy to date, i.e. the blinded window from Oct 17 and the test's own
    # forward window (W's LEAD read on Nov 13 and its weekends from Nov 16 would have printed on every rerun).
    for name in ("P", "W"):
        if name in first:
            print()
            print(f"{name}: read ({first[name].get('verdict')}); its numbers aren't shown again (blinded window). Its "
                  f"forward check: research/pace_week_study.py --confirm (Telegram /research paceconfirm)")
    tests = [(n, f()) for n, f in (("P", lambda: pace_test(add_pace(buys, grads, launches))),
                                   ("W", lambda: week_test(buys))) if n not in first]
    for name, (verdict, lines) in tests:
        print()
        print("\n".join(lines))
        after = name in first
        print(f"  VERDICT: {verdict}" + (" (after the verdict: reported only)" if after else ""))
        if not after and not verdict.startswith("NOT ENOUGH"):
            entry = {"verdict": verdict, "end": day_of(info["end"]), "sources": info["sources"],
                     "run_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")}
            if name == "P":
                entry["cut"] = record_cut(entry)
            registry.save(record, name, entry)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
