"""#285, the night skip: the ONE primary test of the Oct 10 rule, written out in full (Oct 16, before any new night is
read; outside review of the pre-registrations, finding 2).

THE RULE (research/hours_study.py, Oct 10): "A rule is justified if, on new nights only, the NIGHT median trails the
same day's REST on most days and the NIGHT mean after costs is below 0 with a day-block interval (10+ nights) below 0."
The skip is on in the bot since the Oct 15 pull; this decides whether it stays. The report's skipped-hours line is a
diagnostic only (it pools means and graduation shares from 15 coins and never decides anything).

EVERY CHOICE, fixed now:
- DATA: the home PC's journal (config's storage.db_path, or --db), copied first. The shadow book follows the night
  coins with the skip on, so they are all there.
- BUYS: every closed shadow trade the rule buys apart from the hour skip: the entry replay bought it (not no_entry),
  and, if the small-buy skip is on, not a small-buy climb. Its hour and day are those of the BUY (entry time, else the
  trigger), as the bot's own skip reads them, never the trigger's.
- WINDOW: whole UTC days from 2026-10-10 00:00 (the rule was written Oct 10 02:58 UTC from data that ended Oct 9 23:27,
  so every night from Oct 10 is new) to the last UTC day that ended at least 6 h before the journal's newest trade.
  AMENDED OCT 21: from 2026-10-17 00:00 (below).
- RESULT: the bot's exits (ShadowBook.result: the 30 s hybrid where it can be scored from the journal's 1-second path
  or candles, scored in memory; else the fixed sale, second by second where replayed, else on candles; the count of
  each is printed), re-costed at the audited costs (the realistic round trip the Oct 10 study used: SideCosts.realistic,
  research/COSTS.md). The same at the book's own, harsher costs is reported only.
- NIGHT = buys 00:00-05:59 UTC, REST = 06:00-23:59 of the same UTC date.
- A QUALIFYING NIGHT: a day in the window with 3+ NIGHT buys and 3+ REST buys.
- UNRESOLVED: a rule buy in the window without a result is left out and counted. If they are over 5% of the window's
  buys the verdict is INSUFFICIENT (the outcomes must be in before the rule is judged).
- VERDICT:
    INSUFFICIENT  fewer than 10 qualifying nights (AMENDED OCT 20: 20), or too many unresolved: run it again later;
                  nothing changes.
    PASS          all three: (a) the NIGHT median is below the same day's REST median on MORE than half of the
                  qualifying nights (a tie counts as not below); (b) the mean of every NIGHT buy on the qualifying
                  nights is below 0; (c) its 90% day-block interval is below 0 (the qualifying days drawn with
                  replacement 5,000 times, all of a drawn day's NIGHT buys along; the 95th percentile of the draws'
                  NIGHT means is below 0). Keep the skip.
    FAIL          enough nights and not PASS. Turn the skip off: memebot set strategies.boost.skip_hours_utc=[]
                  (AMENDED OCT 20, below: three outcomes)
- READ ONCE: the first run that isn't INSUFFICIENT is the verdict. It's written to night_test_verdict.json next to the
  journal with its window; a later run prints that verdict first and its own numbers only as "after the verdict".
- Reported only, never decided on: NIGHT minus REST (pooled, with its day-block interval, as hours_study.py), the
  per-day table, the NIGHT mean without its best buy, the graduation shares, the result at the book's costs.

  python research/night_test.py                 # on the home PC (reads config.yaml's journal)
  python research/night_test.py --db copy.db    # a copied journal

AMENDED OCT 20, BEFORE ANY NIGHT OF THE WINDOW IS READ (B.2 of the fourth outside review; the Oct 16 run printed only
counts, as INSUFFICIENT does): research/power_study.py simulated this test on F's daytime buys of Oct 2-9 (none of this
window's). With the discovery's effect (NIGHT 14.4 points under REST) it passes 50% of the time at 10 nights and 60%
at 20 (72% and 85% if the day itself breaks even); with no night effect 2-12%. A FAIL turns the skip off, so at 10
nights a real effect would be thrown away half the time. MIN_NIGHTS is 20 (was 10); nothing else changes, and the
skip stays on meanwhile.

AMENDED OCT 20 again, BEFORE ANY NIGHT OF THE WINDOW IS READ (fifth outside review, Part B): failing to show that
nights lose is not showing that they pay, and with 20 nights a real night loss fails PASS 40% of the time
(research/power_study.py). FAIL as written turned the skip off on either. Now three outcomes, PASS unchanged:
    PASS          as above: keep the skip.
    NIGHTS PAY    the NIGHT mean's day-block 90% interval (the one in (c)) is ABOVE 0: night buys make money on their
                  own, so skipping them costs money. Turn the skip off: memebot set strategies.boost.skip_hours_utc=[]
    INCONCLUSIVE  neither. The skip stays on (the shadow book keeps every night coin, so nothing is lost for later
                  research) and the test claims nothing either way. It is decisive like the others (kept, read once).

AMENDED OCT 21, BEFORE ANY NIGHT FROM OCT 17 IS READ (fifth outside review, Part A, finding 2): the window starts
Oct 17 00:00 UTC, not Oct 10. The nights of Oct 10-16 were not untouched: the Oct 16 read of F (the home PC's export,
research/nevergrad_entry_study.py, "RESULTS F") reported its night buys as lead L4 (22% never graduated vs 15%, skip
+3.6), and the B.1 study's journal totals (Oct 2-16) included them. F's last trigger was Oct 16 22:18 UTC, so every
night from Oct 17 is new. As of Oct 21 no one who sets or amends these tests (Claude, the outside reviewer) has read
a night result from the bot's journal after Oct 16. One exception, disclosed (seventh outside review, finding 11):
on Oct 21 the non-SOL quote study printed its own replay of the rule on the SOL coins of 03:08-07:04 that day,
about 5 h after this amendment (research/EXPOSURE_LOG.md). That night stays in the test as registered. The bot's
report hides the skipped-hours results until this test has its verdict (ShadowBook.verdict_kept); the dashboard
still lists each coin to the owner, who changes no test. Nothing else
changes: 20 qualifying nights (about Nov 7 at the earliest), the same three outcomes; the skip stays on meanwhile.

RESULTS: Oct 16, the home PC: INSUFFICIENT, 5 qualifying nights (Oct 10-14; the scanner outage took Oct 15-16), 429
  resolved buys, 0 unresolved. Nothing kept; run it again once 20 nights qualify (about Nov 1; 10 were needed then).
"""

from __future__ import annotations

import argparse
import json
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
sys.path.insert(0, str(Path(__file__).resolve().parent))
import registry  # noqa: E402

START = datetime(2026, 10, 17, tzinfo=timezone.utc).timestamp()   # AMENDED OCT 21 (was Oct 10): see the docstring
SETTLE_S = 6 * 3600.0
NIGHT_HOURS = range(0, 6)
MIN_SIDE = 3
MIN_NIGHTS = 20          # AMENDED OCT 20 (was 10): research/power_study.py
MAX_UNRESOLVED = 0.05
DRAWS = 5000
SEED = 285
VERDICT_FILE = "night_test_verdict.json"


def day_of(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")


def is_night(ts: float) -> bool:
    return datetime.fromtimestamp(ts, tz=timezone.utc).hour in NIGHT_HOURS


def window_end(newest: float) -> float:
    """The end of the last whole UTC day that ended at least SETTLE_S before the journal's newest trade."""
    cut = newest - SETTLE_S
    return cut - cut % 86400


def rows_from_book(book, newest: float) -> tuple[list[dict], int, dict]:
    """(the window's resolved buys as {ts, day, night, ret, ret_book, grad}, unresolved buys, result sources)."""
    from memebot.strategy.boost import result_source, small_climb

    end = window_end(newest)
    cut = book.cfg.min_climb_avg_buy_sol
    real, c0 = book.realistic_costs, book.costs
    rows, unresolved, src = [], 0, {}
    key = book.policy_key
    for t in book.trades:
        at = t.entry_ts or t.ts
        if t.no_entry or not (START <= at < end) or (cut > 0 and small_climb(t, cut)):
            continue
        if not t.closed:
            unresolved += 1
            continue
        r = book.result(t)
        k = result_source(t, key)   # each scoring method counted apart (second review, Oct 19)
        src[k] = src.get(k, 0) + 1
        grad = t.graduated_at is not None
        rows.append({"ts": at, "day": day_of(at), "night": is_night(at), "grad": grad, "ret_book": r,
                     "ret": real.renet(c0, r, grad) if real is not None and c0 is not None else r})
    return rows, unresolved, src


def load(db: str, config: str | None):
    """(rows, unresolved, sources, newest trade time, the window), from a consistent copy of the journal."""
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
    out = rows_from_book(book, newest)
    store.conn.close()
    shutil.rmtree(tmp.parent, ignore_errors=True)
    return (*out, newest)


def by_day(rows: list[dict]) -> dict[str, dict[str, list[dict]]]:
    days: dict[str, dict[str, list[dict]]] = {}
    for r in rows:
        days.setdefault(r["day"], {"night": [], "rest": []})["night" if r["night"] else "rest"].append(r)
    return days


def night_ci(qual: dict[str, dict[str, list[dict]]], key: str = "ret", draws: int | None = None) -> tuple | None:
    """The 90% day-block interval of the NIGHT mean over the qualifying days."""
    draws = draws or DRAWS
    names = sorted(qual)
    rng = random.Random(SEED)
    ms = []
    for _ in range(draws):
        xs = [r[key] for _ in names for r in qual[names[rng.randrange(len(names))]]["night"]]
        ms.append(st.mean(xs))
    ms.sort()
    return ms[int(0.05 * draws)], ms[int(0.95 * draws) - 1]


def diff_ci(qual: dict[str, dict[str, list[dict]]], draws: int | None = None) -> tuple[float, tuple]:
    """Reported only: pooled NIGHT minus REST mean on the qualifying days, with its day-block 90% interval."""
    draws = draws or DRAWS
    names = sorted(qual)

    def d(ns):
        a = [r["ret"] for n in ns for r in qual[n]["night"]]
        b = [r["ret"] for n in ns for r in qual[n]["rest"]]
        return st.mean(a) - st.mean(b)
    rng = random.Random(SEED + 1)
    ds = sorted(d([names[rng.randrange(len(names))] for _ in names]) for _ in range(draws))
    return d(names), (ds[int(0.05 * draws)], ds[int(0.95 * draws) - 1])


def night_test(rows: list[dict], unresolved: int) -> tuple[str, list[str]]:
    days = by_day(rows)
    qual = {d: v for d, v in sorted(days.items()) if len(v["night"]) >= MIN_SIDE and len(v["rest"]) >= MIN_SIDE}
    total = len(rows) + unresolved
    out = [f"#285 night test: {len(rows)} resolved buys on {len(days)} days from {day_of(START)}; "
           f"{len(qual)} qualifying nights ({MIN_SIDE}+ buys each side; {MIN_NIGHTS} needed); {unresolved} unresolved"]
    if total and unresolved / total > MAX_UNRESOLVED:
        return "INSUFFICIENT", out + [f"  {unresolved} of {total} buys have no result yet (over {MAX_UNRESOLVED:.0%})"]
    if len(qual) < MIN_NIGHTS:
        return "INSUFFICIENT", out + ["  not enough qualifying nights yet: run it again later"]
    below = sum(st.median(r["ret"] for r in v["night"]) < st.median(r["ret"] for r in v["rest"])
                for v in qual.values())
    night = [r["ret"] for v in qual.values() for r in v["night"]]
    mean = st.mean(night)
    lo, hi = night_ci(qual)
    a, b, c = below > len(qual) / 2, mean < 0, hi < 0
    out += [f"  (a) NIGHT median below the same day's REST median on {below} of {len(qual)} nights "
            f"(more than half needed): {'yes' if a else 'no'}",
            f"  (b) NIGHT mean, audited costs: {mean:+.1f}% over {len(night)} buys: {'below 0' if b else 'not below 0'}",
            f"  (c) its day-block 90% interval [{lo:+.1f}, {hi:+.1f}]: {'below 0' if c else 'not below 0'}"]
    d, (dlo, dhi) = diff_ci(qual)
    rest = [r["ret"] for v in qual.values() for r in v["rest"]]
    best = sorted(night)[:-1]
    out += ["  reported only:",
            f"    REST mean {st.mean(rest):+.1f}% over {len(rest)} buys; NIGHT - REST {d:+.1f}% [{dlo:+.1f}, {dhi:+.1f}]",
            f"    NIGHT without its best buy {st.mean(best) if best else float('nan'):+.1f}%; graduated NIGHT "
            f"{sum(r['grad'] for v in qual.values() for r in v['night']) / len(night):.0%}, REST "
            f"{sum(r['grad'] for v in qual.values() for r in v['rest']) / len(rest):.0%}",
            f"    at the book's own costs: NIGHT {st.mean(r['ret_book'] for v in qual.values() for r in v['night']):+.1f}%, "
            f"REST {st.mean(r['ret_book'] for v in qual.values() for r in v['rest']):+.1f}%"]
    out += [f"    {k}: NIGHT {len(v['night'])} median {st.median(r['ret'] for r in v['night']):+.1f}% mean "
            f"{st.mean(r['ret'] for r in v['night']):+.1f}% | REST {len(v['rest'])} median "
            f"{st.median(r['ret'] for r in v['rest']):+.1f}% mean {st.mean(r['ret'] for r in v['rest']):+.1f}%"
            for k, v in qual.items()]
    if a and b and c:
        return "PASS: keep the night skip", out
    if lo > 0:   # AMENDED OCT 20 (fifth review, Part B): only nights shown to pay turn the skip off
        return "NIGHTS PAY: turn the night skip off (memebot set strategies.boost.skip_hours_utc=[])", out
    return "INCONCLUSIVE: the night skip stays on; nothing is claimed either way", out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", help="the journal (default: config's storage.db_path)")
    ap.add_argument("--config", help="config.yaml (default: the repo's)")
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
    first = registry.first(record, "night")
    if first is None and record.exists():   # written before Oct 20: the whole file was the verdict
        old = json.loads(record.read_text(encoding="utf-8"))
        first = old if "verdict" in old else None
    if first:
        print(f"THE VERDICT (first decisive run, {first['run_utc']}, window {first['window']}): {first['verdict']}")
        print("The numbers below are after the verdict: reported only.\n")
    rows, unresolved, src, newest = load(db, a.config)
    window = f"{day_of(START)} to {day_of(window_end(newest) - 1)}"
    print(f"window {window} (whole UTC days ending 6 h before the newest trade); results: "
          + ", ".join(f"{k} {v}" for k, v in src.items()))
    verdict, lines = night_test(rows, unresolved)
    print("\n".join(lines))
    print(f"  VERDICT: {verdict}" + (" (after the verdict: not a decision)" if first else ""))
    if not first and not verdict.startswith("INSUFFICIENT"):
        registry.save(record, "night", {"verdict": verdict, "window": window, "sources": src,
                                        "run_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")})
        print(f"  written to {record}: later runs repeat it")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
