"""Ideas #344, a third BOOST slot: the ONE registered test, written out in full (Oct 22, before any day of its window).

WHY: with 2 slots the bot bought 68-74% of the coins its rule picked on F (Oct 2-16, exploratory), with 3 about 84-88%;
the extra buys averaged the same as the rest, and the totals were noisy (research/STATUS.md). The certification counts
every rule buy whatever the slots, so this is about what paper and live make of the same edge, and their worst case
(three stakes open at once). Two paper accounts aren't needed (the eleventh outside review asked for a paired test):
the shadow book holds every rule buy with its sale time, so both slot counts are replayed on the same buys.

EVERY CHOICE, fixed now:
- DATA: the home PC's journal (config's storage.db_path, or --db), copied first.
- WINDOW: whole UTC days from 2026-10-23 00:00 to 2026-11-20 00:00 (28 days), up to the last UTC day that ended at
  least 6 h before the journal's newest trade. A day counts only if the scanner's own uptime records ("up" events)
  give it 12 h or more; the others are left out and named. Fewer than 20 days that count: the window runs on, day by
  day after Nov 20, until 20 do (or the journal ends: INSUFFICIENT, run it again later). No verdict before the
  window's 28 days have all ended and settled: an earlier run is INSUFFICIENT (made explicit Oct 26 by the code
  audit, before any of the window's data was read: 20 counting days would otherwise have locked a verdict early).
- BUYS: the certification's own (boost.bot_would_buy, strict: a recorded "pass" of the rule's checks), not no_entry,
  bought on a counting day. Each holds its slot from its buy (entry time) until the bot frees it (boost.slot_end): its
  sale (the shadow book's exit time), but a never-graduate to the 2 h curve time stop and a graduate the hybrid sold
  to its g+30 sale. (Amended Oct 26 by the twelfth review, before any of the window's data was read: the shadow
  book's exit time ends a coin that stopped trading at its last candle, up to ~110 min before the bot sells it, as
  for 144 of F's 208 never-graduates, and keeps a hybrid sale to g+300. Ideas #344's F figures held never-graduates
  to the time stop.)
- THE REPLAY: the window's buys in time order through 2 slots and through 3 (boost.slot_replay; a buy finding every
  slot held is skipped; positions carry across midnight). One stake each.
- RESULT: the bot's exits (ShadowBook.result), re-costed at the audited costs (SideCosts.realistic, as
  research/night_test.py); at the book's own costs reported only.
- UNRESOLVED: a buy in the window without a result is left out and counted; over 5% of the window's buys: INSUFFICIENT.
  (Its day is its trigger's until it resolves: an open buy has no entry time yet. The Oct 26 audit: they were
  skipped before the count, which never rose above 0.)
- THE NUMBER: 3 slots minus 2 slots, in stakes, summed over the window; its 95% interval resampling the counting days
  (5,000 draws, seed 344): each day's own difference (the results of the buys each count took that day) drawn with
  replacement.
- VERDICT:
    INSUFFICIENT  under 20 counting days, or too many unresolved: run it again later; nothing changes.
    THIRD SLOT    the interval's lower end above 0: a third slot pays. Paper takes it; live after the first live stage
                  (memebot set strategies.boost.max_positions=3).
    KEEP TWO      the sum is 0 or below: two slots everywhere.
    INCONCLUSIVE  above 0, but the interval reaches 0 or below: live keeps two; paper may keep what it has.
- READ ONCE: the first run that isn't INSUFFICIENT is the verdict, written to slot_test_verdict.json next to the
  journal (research/registry.py); a later run prints it first and its own numbers only as "after the verdict". Until
  then `memebot report` shows the window's extra buys as a count only.
- Reported only, never decided on: buys a day with each, how often all three slots were held, the worst day with 3
  slots, the never-graduates among the extra buys, the result at the book's costs.

  python research/slot_test.py                 # on the home PC (reads config.yaml's journal); /research slots
  python research/slot_test.py --db copy.db    # a copied journal
"""

from __future__ import annotations

import argparse
import json
import random
import shutil
import sqlite3
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import registry  # noqa: E402

START = datetime(2026, 10, 23, tzinfo=timezone.utc).timestamp()
END = datetime(2026, 11, 20, tzinfo=timezone.utc).timestamp()
SETTLE_S = 6 * 3600.0
MIN_UP_S = 12 * 3600.0
MIN_DAYS = 20
MAX_UNRESOLVED = 0.05
DRAWS = 5000
SEED = 344
VERDICT_FILE = "slot_test_verdict.json"


def day_of(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")


def window_end(newest: float) -> float:
    """The end of the last whole UTC day that ended at least SETTLE_S before the journal's newest trade."""
    cut = newest - SETTLE_S
    return cut - cut % 86400


def uptime_by_day(store) -> dict[str, float]:
    """Seconds the scanner worked each UTC day, from its "up" records (each credited to the day it began in)."""
    out: dict[str, float] = {}
    for r in store.query("SELECT data FROM events WHERE kind = 'opp' AND message = 'up'", ()):
        try:
            d = json.loads(r["data"])
            out[day_of(float(d["from"]))] = out.get(day_of(float(d["from"])), 0.0) + float(d.get("ok_s") or 0.0)
        except (TypeError, ValueError, KeyError):
            continue
    return out


def counting_days(up: dict[str, float], last_end: float) -> tuple[list[str], list[str]]:
    """(the days that count, the days left out): from START, the 28 days to END, run on past END a day at a time until
    MIN_DAYS count, never past `last_end`."""
    days, out = [], []
    d = START
    while d < last_end and (d < END or len(days) < MIN_DAYS):
        (days if up.get(day_of(d), 0.0) >= MIN_UP_S else out).append(day_of(d))
        d += 86400
    return days, out


def rows_from_book(book, days: set[str]) -> tuple[list, int]:
    """(the counting days' resolved buys, as shadow trades, each with .real and .ret_book set; unresolved buys)."""
    from memebot.strategy.boost import bot_would_buy

    real, c0 = book.realistic_costs, book.costs
    rows, unresolved = [], 0
    for t in book.trades:
        if t.no_entry or day_of(t.entry_ts or t.ts) not in days or not bot_would_buy(t, strict=True):
            continue
        if not t.closed or not t.exit_ts or not t.entry_ts:
            unresolved += 1
            continue
        r = book.result(t)
        grad = t.graduated_at is not None
        t.ret_book = r
        t.real = real.renet(c0, r, grad) if real is not None and c0 is not None else r
        rows.append(t)
    return rows, unresolved


def slot_test(rows: list, unresolved: int, days: list[str], left_out: list[str], now: float,
              hold: tuple = ()) -> tuple[str, list[str]]:
    """`hold`: (the curve time stop, the hybrid's call time, the policy key), as boost.slot_end takes them."""
    from memebot.strategy.boost import slot_end, slot_replay

    lines = [f"  counting days: {len(days)}" + (f"; left out (scanner up under 12 h): {', '.join(left_out)}"
                                                 if left_out else "")]
    n = len(rows) + unresolved
    ended, length = len(days) + len(left_out), round((END - START) / 86400)
    if ended < length:
        return "INSUFFICIENT", lines + [f"  the window runs to {day_of(END - 86400)}: {ended} of its {length} days "
                                        f"have ended; run it again after"]
    if len(days) < MIN_DAYS:
        return "INSUFFICIENT", lines + [f"  {len(days)} counting days, {MIN_DAYS} needed: run it again later"]
    if n and unresolved / n > MAX_UNRESOLVED:
        return "INSUFFICIENT", lines + [f"  {unresolved} of {n} buys have no result yet: run it again later"]
    two, three = slot_replay(rows, 2, now, *hold), slot_replay(rows, 3, now, *hold)
    per_day: dict[str, float] = {d: 0.0 for d in days}
    for t in three:
        per_day[day_of(t.entry_ts)] += t.real / 100
    for t in two:
        per_day[day_of(t.entry_ts)] -= t.real / 100
    total = sum(per_day.values())
    rnd = random.Random(SEED)
    vals = list(per_day.values())
    draws = sorted(sum(rnd.choice(vals) for _ in vals) for _ in range(DRAWS))
    lo, hi = draws[int(0.025 * DRAWS)], draws[int(0.975 * DRAWS) - 1]
    in_two = {id(t) for t in two}
    extra = [t for t in three if id(t) not in in_two]
    book_total = (sum(t.ret_book for t in three) - sum(t.ret_book for t in two)) / 100
    worst = min(sum(t.real for t in three if day_of(t.entry_ts) == d) / 100 for d in days)
    full = 0                                       # buys that arrived with all three slots held
    held: list[float] = []
    for t in sorted(rows, key=lambda t: t.entry_ts):
        held = [e for e in held if e > t.entry_ts]
        if len(held) >= 3:
            full += 1
        else:
            held.append(slot_end(t, *hold) or now)
    lines += [f"  {len(rows)} buys ({unresolved} unresolved, left out): 2 slots take {len(two)} "
              f"({len(two) / len(days):.1f} a day), 3 take {len(three)} ({len(three) / len(days):.1f} a day)",
              f"  3 slots minus 2: {total:+.2f} stakes [{lo:+.2f}, {hi:+.2f}] (95%, counting days resampled); at the "
              f"book's costs {book_total:+.2f}",
              f"  reported only: the {len(extra)} extra buys, {sum(t.graduated_at is None for t in extra)} never "
              f"graduated; all three slots held for {full} buys; the worst day with 3 slots {worst:+.2f} stakes"]
    if lo > 0:
        verdict = "THIRD SLOT: memebot set strategies.boost.max_positions=3 (paper now, live after the first live stage)"
    elif total <= 0:
        verdict = "KEEP TWO"
    else:
        verdict = "INCONCLUSIVE: live keeps two slots"
    return verdict, lines


def load(db: str, config: str | None):
    """(rows, unresolved, counting days, days left out, newest trade time, how the bot holds a slot), from a consistent
    copy of the journal."""
    from memebot.cli import boost_book
    from memebot.config import load_config
    from memebot.portfolio.store import Store

    cfg = load_config(config or str(ROOT / "config.yaml"))
    tmp = Path(tempfile.mkdtemp()) / "journal.db"
    src = sqlite3.connect(Path(db).resolve().as_uri() + "?mode=ro", uri=True)
    dst = sqlite3.connect(str(tmp))
    src.backup(dst)
    src.close()
    dst.close()
    store = Store(str(tmp))
    book = boost_book(cfg, store, api=None)
    book.trades = book.all_trades()
    book.policy_once(time.time(), max_n=10**6, persist=False)
    newest = max((t.ts for t in book.trades), default=0.0)
    days, left_out = counting_days(uptime_by_day(store), window_end(newest))
    rows, unresolved = rows_from_book(book, set(days))
    store.conn.close()
    shutil.rmtree(tmp.parent, ignore_errors=True)
    return rows, unresolved, days, left_out, newest, (book.curve_time_stop_s, book.hybrid_at_s, book.policy_key)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", help="the journal (default: config's storage.db_path)")
    ap.add_argument("--config", help="config.yaml (default: the repo's)")
    a = ap.parse_args(argv)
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
    first = registry.first(record, "slots")
    if first:
        print(f"THE VERDICT (first decisive run, {first['run_utc']}, window {first['window']}): {first['verdict']}")
        print("The numbers below are after the verdict: reported only.\n")
    rows, unresolved, days, left_out, newest, hold = load(db, a.config)
    window = f"{days[0]} to {days[-1]}" if days else "no counting day yet"
    print(f"window {window} (whole UTC days from 2026-10-23 with the scanner up 12 h+)")
    verdict, lines = slot_test(rows, unresolved, days, left_out, time.time(), hold)
    print("\n".join(lines))
    print(f"  VERDICT: {verdict}" + (" (after the verdict: not a decision)" if first else ""))
    if not first and not verdict.startswith("INSUFFICIENT"):
        registry.save(record, "slots", {"verdict": verdict, "window": window,
                                        "run_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")})
        print(f"  written to {record}: later runs repeat it")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
