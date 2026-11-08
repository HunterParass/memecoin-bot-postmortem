"""Where every registered test stands, in COUNTS ONLY, and when it will read at the journal's own recent pace (Nov 8,
round 6, TEST_CALENDAR; research/TEST_CALENDAR_NOV08.md). Safe to run on the home PC while the tests are blind: it
prints how many buys, days, nights, tapes or snapshots each test has against what it needs, the unscored shadow trades
that hold the tests back, and a projected read date from the last 7 full UTC days' rate. It never prints a result (no
return, no graduation share, no verdict), reads a consistent copy of the journal, and writes nothing next to it.

  python research/test_calendar_check.py                 # the journal in config.yaml
  python research/test_calendar_check.py --db copy.db    # a copied journal

One line a test. "never at this rate" means the count isn't growing; "INSUFFICIENT at this share" means the test's 5%
unresolved gate would refuse a read today, which doesn't resolve by itself when GeckoTerminal has given a coin up.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sqlite3
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

DAY = 86400.0
RATE_DAYS = 7
UNSCORED_AFTER_S = 48 * 3600.0      # the certification writes a day at most this long after it ends (SCORING_WAIT_S)


def utc(y: int, m: int, d: int) -> float:
    return datetime(y, m, d, tzinfo=timezone.utc).timestamp()


NIGHT_START = utc(2026, 10, 17)
P_START, P_END = utc(2026, 10, 17), utc(2026, 11, 14)
P_CUT = 40                            # P's frozen cut (research/pace_week_study.py RESULTS)
SLOT_START, SLOT_END = utc(2026, 10, 23), utc(2026, 11, 20)
GIVEUP_START = utc(2026, 10, 28)
T_AFTER = datetime(2026, 10, 16, 22, 18, 24, tzinfo=timezone.utc).timestamp()
TAPE_SINCE = datetime(2026, 10, 30, tzinfo=timezone.utc).timestamp()
NEEDS = {"night": 20, "slot_days": 20, "level_days": 28, "level_triggers": 6000, "giveups": 400, "tm": 1200,
         "e": 800, "c": 1200, "cert_buys": 1000}


def day_of(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")


def day_start(ts: float) -> float:
    return ts - ts % DAY


def when(have: float, need: float, rate: float, now: float, settle_s: float = 6 * 3600.0) -> str:
    """The date a count reaches `need` at `rate` a day, from `now`."""
    if have >= need:
        return "reached"
    if rate <= 0:
        return "never at this rate"
    return day_of(now + (need - have) / rate * DAY + settle_s)


def rate_of(times: list[float], now: float, days: int = RATE_DAYS) -> float:
    """How many of `times` fall in the last `days` full UTC days, a day."""
    end = day_start(now)
    return sum(end - days * DAY <= x < end for x in times) / days


def entry_time(t) -> float:
    return t.entry_ts or t.ts


def load(db: str, config: str | None):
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
    return cfg, store, book, tmp


def uptime_by_day(store) -> dict[str, float]:
    out: dict[str, float] = {}
    for r in store.query("SELECT data FROM events WHERE kind = 'opp' AND message = 'up'", ()):
        try:
            d = json.loads(r["data"])
            out[day_of(float(d["from"]))] = out.get(day_of(float(d["from"])), 0.0) + float(d.get("ok_s") or 0.0)
        except (TypeError, ValueError, KeyError):
            continue
    return out


def lines(cfg, store, book, now: float) -> list[str]:
    """The calendar's lines: counts, shares and projected dates only."""
    from memebot.strategy import certify
    from memebot.strategy.boost import LEVELS_KEY, LEVELS_VERSION, bot_would_buy, hour_skipped, small_climb
    from memebot.strategy.certify import eligible

    trades = book.trades
    if not trades:
        return ["no shadow trade in the journal yet"]
    newest = max(t.ts for t in trades)
    settled_end = day_start(newest - 6 * 3600.0)        # the tests' window end: whole days ending 6 h before the newest
    out = [f"the registered tests in counts only, {day_of(now)} UTC; the journal's newest trigger {day_of(newest)}, "
           f"{len(trades)} shadow trades"]
    elig = eligible(book, trades)
    elig_ts = [entry_time(t) for t in elig]
    elig_rate = rate_of(elig_ts, now)
    bought = [t for t in trades if not t.no_entry]       # the rule's buys, every hour (the shadow book follows them)

    # --- unscored shadow trades (GeckoTerminal never answered): what holds every test back
    overdue = [t for t in trades if not t.done and now - t.ts > 7 * 3600]
    stuck = [t for t in trades if not t.done and now - t.ts > UNSCORED_AFTER_S]
    stuck_elig = [t for t in stuck if bot_would_buy(t, strict=True)]
    recent_elig = [t for t in trades if bot_would_buy(t, strict=True) and TAPE_SINCE <= t.ts < now - UNSCORED_AFTER_S]
    share = len([t for t in recent_elig if not t.done]) / len(recent_elig) if recent_elig else 0.0
    out.append(f"UNSCORED: {len(overdue)} shadow trades open 7+ h, {len(stuck)} open 48+ h (the certification has "
               f"written their days: those stay unscored), {len(stuck_elig)} of them the bot's look bought; since "
               f"{day_of(TAPE_SINCE)} {share:.1%} of the look's buys are unscored after 48 h "
               f"({rate_of([entry_time(t) for t in stuck_elig], now):.1f} a day in the last {RATE_DAYS} days)")

    # --- the night test (#285)
    days: dict[str, list[int]] = {}
    unres = 0
    for t in bought:
        at = entry_time(t)
        if not NIGHT_START <= at < settled_end or small_climb(t, cfg.strategies.boost.min_climb_avg_buy_sol):
            continue
        if not t.closed:
            unres += 1
            continue
        d = days.setdefault(day_of(at), [0, 0])
        d[0 if datetime.fromtimestamp(at, tz=timezone.utc).hour < 6 else 1] += 1
    qual = [d for d, (n, r) in days.items() if n >= 3 and r >= 3]
    total = sum(sum(v) for v in days.values()) + unres
    qual_rate = rate_of([datetime.strptime(d, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp() for d in qual],
                        settled_end)
    ushare = unres / total if total else 0.0
    out.append(f"NIGHT (#285): {len(qual)} qualifying nights of {NEEDS['night']} (3+ night and 3+ day buys closed), "
               f"{len(days)} days with buys; unresolved {unres} of {total} ({ushare:.1%}"
               + (", INSUFFICIENT at this share: over 5%" if ushare > 0.05 else "") + f"); reads about "
               f"{when(len(qual), NEEDS['night'], qual_rate, settled_end, DAY + 6 * 3600)}")

    # --- P's forward check (#157), the fixed period Oct 17 - Nov 13
    cov_days, both, slow_days, p_unres, p_n, no_pace = set(), set(), set(), 0, 0, 0
    for t in bought:
        at = entry_time(t)
        if not P_START <= at < min(P_END, settled_end) or hour_skipped(t, [0, 1, 2, 3, 4, 5]):
            continue
        p_n += 1
        if not t.closed:
            p_unres += 1
            continue
        f = t.features
        if f.get("pace_gap_s") is None:
            no_pace += 1
            continue
        if float(f["pace_gap_s"]) <= 120.0:
            cov_days.add(day_of(at))
            (slow_days if f.get("pace_g", 10**9) <= P_CUT else both).add(day_of(at))
    with_both = slow_days & both
    out.append(f"P FORWARD (#157, Oct 17 - Nov 13, read from Nov 14): {len(cov_days)} covered days of 20 needed, "
               f"{len(with_both)} with both SLOW (G <= {P_CUT}) and REST buys of 10 needed ({len(slow_days)} days "
               f"have a SLOW buy); {p_unres} of {p_n} buys unresolved" + (", INSUFFICIENT at this share" if p_n and
                                                                   p_unres / p_n > 0.05 else "")
               + f"; {no_pace} closed buys without a pace record")

    # --- the slot test (#344)
    up = uptime_by_day(store)
    counting, d = [], SLOT_START
    while d < settled_end and (d < SLOT_END or len(counting) < NEEDS["slot_days"]):
        if up.get(day_of(d), 0.0) >= 12 * 3600.0:
            counting.append(day_of(d))
        d += DAY
    in_window = [t for t in elig if day_of(entry_time(t)) in set(counting)]
    s_unres = sum(1 for t in in_window if not t.closed)
    count_rate = rate_of([datetime.strptime(x, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()
                          for x in counting], settled_end)
    out.append(f"SLOTS (#344): {len(counting)} counting days of {NEEDS['slot_days']} (scanner up 12 h+, from Oct 23); "
               f"{len(in_window)} eligible buys in them, {s_unres} unresolved"
               + (" (INSUFFICIENT at this share)" if in_window and s_unres / len(in_window) > 0.05 else "")
               + f"; the window's 28 days end Nov 19; the 20th counting day about "
               f"{when(len(counting), NEEDS['slot_days'], count_rate, settled_end, DAY + 6 * 3600)}")

    # --- the entry-level test (#347): the population as registered (the night skip 00-05, the other skips off)
    first = min((t.ts for t in trades if (t.features or {}).get(LEVELS_KEY) == LEVELS_VERSION), default=None)
    if first is None:
        out.append("LEVELS (#347): no trigger stamped with the two alternatives yet")
    else:
        start = max(day_start(first) + DAY, datetime(2026, 10, 27, tzinfo=timezone.utc).timestamp())
        pop = [t for t in trades if t.ts >= start and not hour_skipped(t, [0, 1, 2, 3, 4, 5])]
        ldays, lout, n, d = [], [], 0, start
        while d + DAY <= settled_end:
            (ldays if up.get(day_of(d), 0.0) >= 12 * 3600.0 else lout).append(day_of(d))
            d += DAY
        in_days = [t for t in pop if day_of(t.ts) in set(ldays)]
        n = len(in_days)

        def unresolved(t) -> bool:
            if not t.done:
                return True
            return any(not isinstance((t.variants or {}).get(k), dict) or "ret" not in t.variants[k]
                       for k in ("buy at 87.5%", "buy at 90%"))
        l_unres = sum(1 for t in in_days if unresolved(t))
        trig_rate = rate_of([t.ts for t in pop], settled_end)
        need_days = when(len(ldays), NEEDS["level_days"], rate_of(
            [datetime.strptime(x, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp() for x in ldays], settled_end),
            settled_end, DAY + 6 * 3600)
        need_trig = when(n, NEEDS["level_triggers"], trig_rate, settled_end, DAY + 6 * 3600)
        out.append(f"LEVELS (#347): window from {day_of(start)}; {len(ldays)} counting days of {NEEDS['level_days']}"
                   + (f" ({len(lout)} left out)" if lout else "") + f", {n} daytime triggers of "
                   f"{NEEDS['level_triggers']} ({trig_rate:.0f} a day); {l_unres} without every level's result "
                   f"({l_unres / n:.1%}" + (", INSUFFICIENT at this share" if n and l_unres / n > 0.05 else "")
                   + f"); closes at the later of {need_days} (days) and {need_trig} (triggers)" if n else
                   f"LEVELS (#347): window from {day_of(start)}; no counting day yet")

    # --- park the give-ups (#351): closed eligible buys sold without a graduation, 2 d 2 h settled
    rows = store.query("SELECT MIN(ts) AS t0 FROM graduates", ())
    t0 = rows[0]["t0"] if rows and rows[0]["t0"] is not None else None
    g_start = max(GIVEUP_START, float(t0)) if t0 is not None else None
    if g_start is None:
        out.append("GIVE-UPS (#351): no graduates table yet (the Oct 22 update isn't running)")
    else:
        due = [t for t in elig if entry_time(t) >= g_start and now >= entry_time(t) + 2 * DAY + 2 * 3600]
        giveups = [t for t in due if t.closed and t.exit_ts and (t.graduated_at is None or t.graduated_at > t.exit_ts)]
        g_unres = sum(1 for t in due if not t.closed)
        g_rate = rate_of([entry_time(t) for t in giveups], now - 2 * DAY - 2 * 3600)
        out.append(f"GIVE-UPS (#351): {len(giveups)} give-ups of {NEEDS['giveups']} from {day_of(g_start)} "
                   f"({g_rate:.1f} a day); {g_unres} eligible buys unscored (dropped without a count by the test); "
                   f"reads about {when(len(giveups), NEEDS['giveups'], g_rate, now, 2 * DAY + 2 * 3600)}")

    # --- T and M (#323, #327): rule buys after F's last trigger, with their tape; E's counting snapshots
    tm = [t for t in bought if T_AFTER < t.ts <= newest - 8 * 3600]
    tm_closed = [t for t in tm if t.closed]
    tapes = sum(1 for t in tm if t.features.get("tape_n_trades"))
    since = [t for t in tm if t.ts >= TAPE_SINCE]
    since_tapes = sum(1 for t in since if t.features.get("tape_n_trades"))
    tm_unres = len(tm) - len(tm_closed)
    out.append(f"T AND M (#323, #327): {len(tm_closed)} closed rule buys of {NEEDS['tm']} since Oct 16 22:18 "
               f"({rate_of([t.ts for t in tm_closed], newest - 8 * 3600):.0f} a day); {tm_unres} unresolved "
               f"({tm_unres / len(tm):.1%}" + (", INSUFFICIENT at this share" if tm and tm_unres / len(tm) > 0.05
                                             else "") + f"); tapes {tapes} of {len(tm)}, since Oct 30 "
               f"{since_tapes} of {len(since)}" + (" (T and M can read)" if since and since_tapes >= 0.9 * len(since)
                                                   else " (on hold until ~90%)") if tm else
               "T AND M (#323, #327): no rule buy after Oct 16 22:18 yet")

    def e_counts(t) -> bool:
        f = t.features
        try:
            if float(f.get("ent_v") or 0) < 3:
                return False
            dec, seen, found = float(f["ent_decided_at"]), float(f["ent_seen_s"]), float(f["ent_found_pct"])
        except (KeyError, TypeError, ValueError):
            return False
        b = entry_time(t)
        return seen <= 10.0 and dec + seen <= b + 10.0 and dec + seen >= b - 60.0 and found >= 50.0
    e_rows = [t for t in bought if t.closed and float(t.features.get("ent_v") or 0) >= 3]
    e_ok = [t for t in e_rows if e_counts(t)]
    e_when = when(len(e_ok), NEEDS["e"], rate_of([t.ts for t in e_ok], now), now)
    out.append(f"E (#320): {len(e_ok)} snapshots that count of {NEEDS['e']} ({len(e_rows)} closed buys with the "
               f"method-3 recording); reads about {e_when}")

    # --- test C (#368): what it will have a day once it starts (after T and M read)
    c_rows = [t for t in elig if t.ts >= TAPE_SINCE and all(t.features.get(k) is not None
                                                             for k in ("tape_buyers", "crowd_buyers", "farm_share"))]
    c_since = [t for t in elig if t.ts >= TAPE_SINCE]
    out.append(f"C (#368): not started (it starts the midnight after T and M read); since Oct 30 {len(c_rows)} of "
               f"{len(c_since)} eligible buys carry its three features ({rate_of([t.ts for t in c_rows], now):.0f} "
               f"a day: {NEEDS['c']} in about {NEEDS['c'] / max(0.01, rate_of([t.ts for t in c_rows], now)):.0f} days)")

    # --- the certification and the below-the-plan warning
    test = store.kv_get(certify.KV_KEY)
    if test:
        led = certify.ledger(store, test)
        buys, active = sum(c.n for c in led), sum(1 for c in led if c.n)
        unresolved_led = sum(c.unresolved for c in led)
        start_day = day_of(test["start"])
        day28 = day_of(test["start"] + 28 * DAY + 7 * 3600)
        out.append(f"CERTIFICATION test {test['j']} (bar {1 / certify.alpha(test['j']):.0f}): {len(led)} days written "
                   f"from {start_day}, {active} active, {buys} buys of {NEEDS['cert_buys']} ({elig_rate:.0f} "
                   f"eligible a day), {unresolved_led} counted as total losses for good; 1,000 buys about "
                   f"{when(buys, NEEDS['cert_buys'], elig_rate, now, 31 * 3600)}, the 28-day window complete "
                   f"{day28}: GO possible from the later of the two")
        bp_days = [c for c in led if c.day >= max("2026-11-08", start_day)]
        out.append(f"BELOW THE PLAN: {len(bp_days)} written days from {max('2026-11-08', start_day)} (report only)")
    else:
        out.append("CERTIFICATION: no test started yet")
    return out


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
    cfg, store, book, tmp = load(db, a.config)
    try:
        print("\n".join(lines(cfg, store, book, time.time())))
    finally:
        store.conn.close()
        shutil.rmtree(tmp.parent, ignore_errors=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
