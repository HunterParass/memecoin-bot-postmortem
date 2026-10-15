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

  python research/pace_week_study.py                 # on the home PC (reads config.yaml's journal)
  python research/pace_week_study.py --db copy.db    # a copied journal

RESULTS: not run yet (needs the home PC's journal).
"""

from __future__ import annotations

import argparse
import bisect
import math
import random
import shutil
import sqlite3
import statistics as st
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

START = datetime(2026, 10, 2, tzinfo=timezone.utc).timestamp()
SETTLE_S = 6 * 3600.0
MAX_GAP_S = 120.0
DRAWS = 5000
MIN_WEEKEND_DAYS, MIN_WEEKDAYS = 4, 10


def day_of(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")


def buy_time(t) -> float:
    return t.entry_ts or t.ts


def load(db: str, config: str | None):
    """(the rule's buys as dicts {ts, day, ret, grad}, graduation events [(ts, mint)], launch times), from a copy."""
    from memebot.cli import boost_book
    from memebot.config import load_config
    from memebot.portfolio.store import Store

    cfg = load_config(config or str(ROOT / "config.yaml"))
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
    closed = [t for t in book.trades if t.closed and t.exit_ts is not None]
    newest = max((buy_time(t) for t in closed), default=0.0)
    buys = [{"ts": buy_time(t), "day": day_of(buy_time(t)), "ret": book.result(t),
             "grad": t.graduated_at is not None, "mint": t.mint}
            for t in closed if not book.rule_skips(t) and START <= buy_time(t) <= newest - SETTLE_S]
    c = store.conn
    grads = [(r["ts"], r["mint"]) for r in c.execute("SELECT ts, mint FROM events WHERE kind = 'graduation'")]
    launches = sorted(r["ts"] for r in c.execute("SELECT ts FROM launches WHERE ts IS NOT NULL"))
    c.close()
    shutil.rmtree(tmp.parent, ignore_errors=True)
    return buys, grads, launches


def add_pace(buys: list[dict], grads: list[tuple[float, str]], launches: list[float]) -> list[dict]:
    """Each buy with G, L and whether the feed was up its whole hour (no launch gap over MAX_GAP_S)."""
    gts = sorted(grads)
    times = [g[0] for g in gts]
    out = []
    for b in buys:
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


def week_test(rows: list[dict]) -> tuple[str, list[str]]:
    wk = lambda r: datetime.strptime(r["day"], "%Y-%m-%d").weekday() >= 5  # noqa: E731
    days_we = {r["day"] for r in rows if wk(r)}
    days_wd = {r["day"] for r in rows if not wk(r)}
    out = [f"W (#156): {len(rows)} buys on {len(days_we)} weekend days and {len(days_wd)} weekdays"]
    if len(days_we) < MIN_WEEKEND_DAYS or len(days_wd) < MIN_WEEKDAYS:
        return "NOT ENOUGH YET", out + [f"  needs {MIN_WEEKEND_DAYS}+ weekend days and {MIN_WEEKDAYS}+ weekdays"]
    we, wd = [r for r in rows if wk(r)], [r for r in rows if not wk(r)]
    point, ci, kept = day_block(rows, wk)
    # each weekend against the weekdays of its own week (Mon-Fri before it)
    weeks: dict[str, dict[str, list[float]]] = {}
    for r in rows:
        d = datetime.strptime(r["day"], "%Y-%m-%d")
        iso = d.isocalendar()
        weeks.setdefault(f"{iso[0]}-W{iso[1]:02d}", {"we": [], "wd": []})["we" if wk(r) else "wd"].append(r["ret"])
    pairs = [(k, st.mean(v["we"]), st.mean(v["wd"])) for k, v in sorted(weeks.items()) if v["we"] and v["wd"]]
    worse = sum(a < b for _, a, b in pairs)
    out += ["  " + describe("WEEKEND", we), "  " + describe("WEEKDAY", wd),
            f"  PRIMARY WEEKEND - WEEKDAY: {point:+.1f}% a trade, day-block 90% "
            + (f"[{ci[0]:+.1f}, {ci[1]:+.1f}]" if ci else "n/a") + f" ({kept} of {DRAWS} draws)",
            f"  each weekend vs its own week's weekdays: worse on {worse} of {len(pairs)}"]
    out += [f"    {k}: weekend {a:+.1f}%, weekdays {b:+.1f}%" for k, a, b in pairs]
    lead = (ci is not None and ci[1] < 0 and point < 0 and st.mean(r["ret"] for r in we) < 0
            and pairs and worse > len(pairs) / 2)
    return ("LEAD: the next two weekends decide" if lead else "NO"), out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", help="the journal (default: config's storage.db_path)")
    ap.add_argument("--config", help="config.yaml (default: the repo's)")
    a = ap.parse_args(argv)
    db = a.db
    if not db:
        from memebot.config import load_config
        db = load_config(a.config or str(ROOT / "config.yaml")).storage.db_path
    if not Path(db).exists():
        print(f"no journal at {db}")
        return 1
    buys, grads, launches = load(db, a.config)
    print(f"{len(buys)} buys by today's rule from {day_of(START)}; {len(grads)} graduation events; "
          f"{len(launches)} launches in the journal" + (f" (from {day_of(launches[0])})" if launches else ""))
    for verdict, lines in (pace_test(add_pace(buys, grads, launches)), week_test(buys)):
        print()
        print("\n".join(lines))
        print(f"  VERDICT: {verdict}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
