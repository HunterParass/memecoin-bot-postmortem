"""`memebot today` and Telegram /today (Nov 8): one screen, 15 lines or fewer, for an owner who reads only this.

What it shows: what to do today, each with the exact command; what doctor marks FIX; which registered test reads
next and when; the bot's health in two lines. Mechanism only: no result, return, win rate or P&L (the registered
tests are blind until they read, research/EXPOSURE_LOG.md). It reuses doctor's checks (memebot.cli.doctor_checks)
and counts each test's window the way its script does, with counts only; the scripts stay the authority
(tests/test_today_screen.py checks the constants below against them).
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

MAX_LINES = 15
LINE_CHARS = 110          # a Windows console is 120 wide; Telegram wraps anyway
DAY = 86400.0
SILENT_S = 10 * 60.0      # the bot writes last_alive once a minute: older than this and it isn't running
STALL_S = 2 * 3600.0      # doctor's own line: no BOOST trigger for 2 h is a stall
WEEKLY_DAY = 0            # Monday (UTC): the runbook's weekly doctor --net and backup copy


def _utc(y: int, m: int, d: int, h: int = 0) -> float:
    return datetime(y, m, d, h, tzinfo=timezone.utc).timestamp()


# The registered tests' windows and bars, as their scripts fix them (research/*.py; the test file checks each).
NIGHT_START, NIGHT_SETTLE_S, NIGHT_MIN_SIDE, NIGHT_MIN_NIGHTS = _utc(2026, 10, 17), 6 * 3600.0, 3, 20
NIGHT_MAX_UNSCORED = 0.05
SLOT_START, SLOT_END, SLOT_SETTLE_S, SLOT_MIN_UP_S, SLOT_MIN_DAYS = (_utc(2026, 10, 23), _utc(2026, 11, 20),
                                                                    6 * 3600.0, 12 * 3600.0, 20)
LEVELS_NOT_BEFORE, LEVELS_MIN_UP_S, LEVELS_MIN_DAYS, LEVELS_MIN_TRIGGERS = _utc(2026, 10, 27), 12 * 3600.0, 28, 6000
LEVELS_SKIP_HOURS = (0, 1, 2, 3, 4, 5)
GIVEUPS_START, GIVEUPS_SETTLE_S, GIVEUPS_N = _utc(2026, 10, 28), 2 * 3600.0, 400
TM_AFTER, TM_WINDOW_END_S, TM_MIN_BUYS = _utc(2026, 10, 16, 22) + 18 * 60 + 24, 8 * 3600.0, 1200
E_MIN_VERSION, E_MIN_COUNTING, E_MAX_READ_S, E_MIN_FOUND_PCT = 3, 800, 10.0, 50.0
TAPE_SHARE = 0.9          # T and M wait until this share of the rule's buys since Oct 30 have their tape (STATUS 6)
PACE_READ_FROM = _utc(2026, 11, 14, 6)   # P's forward check: Oct 17 - Nov 13, read from Nov 14 06:00 UTC
CROWD_N, CROWD_MAX_DAYS = 1200, 60
# test V (research/busy_test.py) and test W (research/week_pattern_test.py): their windows, as the scripts count them
# (tests/test_today_reminders_nov12.py checks these against the scripts)
BUSY_START, BUSY_N, BUSY_MAX_DAYS = _utc(2026, 10, 17), 800, 60
PATTERN_START, PATTERN_LEARN_DAYS, PATTERN_N, PATTERN_MAX_DAYS = _utc(2026, 10, 30), 3, 2000, 75
WINDOW_SETTLE_S = 2 * DAY

# (record file next to the journal, the test's name in it), as the scripts save them
RECORDS = {"night": ("night_test_verdict.json", "night"), "paceconfirm": ("pace_week_verdict.json", "P_confirm"),
           "slots": ("slot_test_verdict.json", "slots"), "levels": ("entry_level_test_verdict.json", "entry_level"),
           "entities": ("entities_verdict.json", "T"), "graduates": ("graduates_test_verdict.json", "graduates_h1"),
           "crowd": ("crowd_test_verdict.json", "C"), "busy": ("busy_test_verdict.json", "V"),
           "pattern": ("week_pattern_verdict.json", "W"), "l99": ("l99_test_verdict.json", "L99"),
           "sd300": ("sd300_test_verdict.json", "SD300")}
COMMANDS = {"night": "/research night", "paceconfirm": "/research paceconfirm", "slots": "/research slots",
            "levels": "/research levels", "entities": "/research entities",
            "graduates": "python research/graduates_test.py", "crowd": "/research crowd", "busy": "/research busy",
            "pattern": "/research pattern", "l99": "/research l99", "sd300": "/research sd300"}
# the registered paper tests (strategy/paper_tests.py, strategy/sd300.py): listed once they have started
PAPER_TESTS = ("l99", "sd300")


@dataclass
class TestStatus:
    name: str
    state: str        # READY, NOT YET, ON HOLD, LATER, READ
    when: str         # "now", "Nov 14 06:00 UTC", "~Nov 20", "after entities"
    note: str         # counts only
    eta: float        # sort key: when it may read (unix seconds; READY 0, READ infinity)

    @property
    def command(self) -> str:
        return COMMANDS[self.name]


def day_of(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")


def _date(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%b %d").replace(" 0", " ")


def _window_end(newest: float, settle_s: float) -> float:
    cut = newest - settle_s
    return cut - cut % DAY


def _eta(now: float, have: int, need: int, per_day: float) -> tuple[str, float]:
    """("~Nov 20", its time) from the current pace, or ("pace unknown", far) when nothing is coming in."""
    if have >= need:
        return "now", 0.0
    if per_day <= 0:
        return "pace unknown", now + 365 * DAY
    at = now + (need - have) / per_day * DAY
    return "~" + _date(at), at


def _pace(stamps: list[float], now: float, days: float = 7.0) -> float:
    """Items a day over the last `days` (counts only)."""
    return sum(1 for s in stamps if s >= now - days * DAY) / days


def uptime_by_day(store) -> dict[str, float]:
    """Seconds the scanner was up each UTC day (its "up" records, as research/slot_test.py reads them)."""
    out: dict[str, float] = {}
    for r in store.query("SELECT data FROM events WHERE kind = 'opp' AND message = 'up'", ()):
        try:
            d = json.loads(r["data"])
            out[day_of(float(d["from"]))] = out.get(day_of(float(d["from"])), 0.0) + float(d.get("ok_s") or 0.0)
        except (TypeError, ValueError, KeyError):
            continue
    return out


# ------------------------------------------------------------------------------------------ the tests' progress

def night_status(trades: list, newest: float, now: float, cut: float = 0.0) -> TestStatus:
    """#285: UTC days from Oct 17 with 3+ scored rule buys at night (00-06) and 3+ in the rest of the day; 20 needed,
    with at most 5% of the window's buys still unscored. Counted as research/night_test.py counts (`cut`: the
    small-buy skip's line). Nov 30: this said READY on 33 nights while the test said INSUFFICIENT (736 of 2,889 buys
    unscored, 31 nights from scored buys)."""
    from .strategy.boost import small_climb

    end = _window_end(newest, NIGHT_SETTLE_S)
    days: dict[str, list[int]] = {}
    total = unscored = 0
    for t in trades:
        at = t.entry_ts or t.ts
        if t.no_entry or not (NIGHT_START <= at < end) or (cut > 0 and small_climb(t, cut)):
            continue
        total += 1
        if not t.closed:
            unscored += 1
            continue
        side = days.setdefault(day_of(at), [0, 0])
        side[datetime.fromtimestamp(at, tz=timezone.utc).hour < 6] += 1
    qual = sorted(d for d, (rest, night) in days.items() if night >= NIGHT_MIN_SIDE and rest >= NIGHT_MIN_SIDE)
    stamps = [_utc(*map(int, d.split("-"))) for d in qual]
    when, eta = _eta(now, len(qual), NIGHT_MIN_NIGHTS, _pace(stamps, now, 14.0) if len(qual) < NIGHT_MIN_NIGHTS else 1)
    note = f"{len(qual)} of {NIGHT_MIN_NIGHTS} qualifying nights"
    if total and unscored > NIGHT_MAX_UNSCORED * total:   # the test would print INSUFFICIENT: not READY yet
        note += f"; {unscored} of {total} buys unscored ({NIGHT_MAX_UNSCORED:.0%} allowed)"
        return TestStatus("night", "NOT YET", "when scored" if eta == 0 else when, note, max(eta, now + DAY))
    return TestStatus("night", "READY" if eta == 0 else "NOT YET", when, note, eta)


def slots_status(store, newest: float, now: float) -> TestStatus:
    """#344: days with the scanner up 12 h+ from Oct 23; 20 needed, and the window's 28 days ended (Nov 20)."""
    up = uptime_by_day(store)
    end = _window_end(newest, SLOT_SETTLE_S)
    days, d = 0, SLOT_START
    while d < end and (d < SLOT_END or days < SLOT_MIN_DAYS):
        days += up.get(day_of(d), 0.0) >= SLOT_MIN_UP_S
        d += DAY
    note = f"{days} of {SLOT_MIN_DAYS} counting days"
    if days >= SLOT_MIN_DAYS and end >= SLOT_END:
        return TestStatus("slots", "READY", "now", note, 0.0)
    fixed = SLOT_END + SLOT_SETTLE_S
    eta = max(fixed, now + max(0, SLOT_MIN_DAYS - days) * DAY)   # a day short of 20 runs the window on a day
    return TestStatus("slots", "NOT YET", _date(fixed) + " 06:00 UTC" if eta == fixed else "~" + _date(eta), note, eta)


def levels_status(trades: list, store, newest: float, now: float) -> TestStatus:
    """#347: from the first midnight after the first trigger stamped with both alternatives; 28 counting days (the
    scanner up 12 h+) and 6,000 daytime triggers."""
    from .strategy.boost import LEVELS_KEY, LEVELS_VERSION

    first = min((t.ts for t in trades if (t.features or {}).get(LEVELS_KEY) == LEVELS_VERSION), default=None)
    if first is None:
        return TestStatus("levels", "NOT YET", "not before " + _date(LEVELS_NOT_BEFORE),
                          "no trigger recorded with both levels yet", now + 60 * DAY)
    start = max(first - first % DAY + DAY, LEVELS_NOT_BEFORE)
    up, end = uptime_by_day(store), _window_end(newest, SLOT_SETTLE_S)
    per_day: dict[str, int] = {}
    for t in trades:
        if t.ts >= start and datetime.fromtimestamp(t.ts, tz=timezone.utc).hour not in LEVELS_SKIP_HOURS:
            per_day[day_of(t.ts)] = per_day.get(day_of(t.ts), 0) + 1
    days = n = 0
    d = start
    while d + DAY <= end:
        if up.get(day_of(d), 0.0) >= LEVELS_MIN_UP_S:
            days += 1
            n += per_day.get(day_of(d), 0)
            if days >= LEVELS_MIN_DAYS and n >= LEVELS_MIN_TRIGGERS:
                break
        d += DAY
    note = f"{days} of {LEVELS_MIN_DAYS} days, {n:,} of {LEVELS_MIN_TRIGGERS:,} daytime triggers"
    if days >= LEVELS_MIN_DAYS and n >= LEVELS_MIN_TRIGGERS:
        return TestStatus("levels", "READY", "now", note, 0.0)
    recent = [t.ts for t in trades if t.ts >= start]
    w1, e1 = _eta(now, days, LEVELS_MIN_DAYS, 1.0)
    w2, e2 = _eta(now, n, LEVELS_MIN_TRIGGERS, _pace(recent, now))
    return TestStatus("levels", "NOT YET", w1 if e1 >= e2 else w2, note, max(e1, e2))


def entities_status(trades: list, newest: float, now: float, tapes: tuple[int, int] | None) -> TestStatus:
    """T and M (#323, #327): 1,200 rule buys after F's last trigger; on hold until ~90% of the rule's buys since
    Oct 30 have their tape (STATUS item 6). E (#320): 800 wallet-cluster snapshots that count."""
    buys = [t for t in trades if not t.no_entry and TM_AFTER < (t.entry_ts or t.ts) <= newest - TM_WINDOW_END_S]
    e = sum(1 for t in trades if (t.features or {}).get("ent_v", 0) >= E_MIN_VERSION
            and t.features.get("ent_decided_at") is not None and (t.features.get("ent_seen_s") or 1e9) <= E_MAX_READ_S
            and (t.features.get("ent_found_pct") or 0) >= E_MIN_FOUND_PCT)
    note = f"T, M {len(buys)} of {TM_MIN_BUYS:,} buys; E ~{e} of {E_MIN_COUNTING} snapshots"
    if tapes is not None and tapes[1] and tapes[0] < TAPE_SHARE * tapes[1]:
        return TestStatus("entities", "ON HOLD", f"tapes {tapes[0]} of {tapes[1]} (needs ~90%)", note, now + 30 * DAY)
    when, eta = _eta(now, len(buys), TM_MIN_BUYS, _pace([t.entry_ts or t.ts for t in buys], now))
    return TestStatus("entities", "READY" if eta == 0 else "NOT YET", when, note, eta)


def pace_status(now: float) -> TestStatus:
    """P's forward check (#157): a fixed window, read from Nov 14 06:00 UTC (its date comes from its own record)."""
    if now >= PACE_READ_FROM:
        return TestStatus("paceconfirm", "READY", "now", "fixed window Oct 17 - Nov 13", 0.0)
    return TestStatus("paceconfirm", "NOT YET", _date(PACE_READ_FROM) + " 06:00 UTC", "fixed window Oct 17 - Nov 13",
                      PACE_READ_FROM)


def giveups_status(trades: list, newest: float, now: float) -> TestStatus:
    """#351: rule buys from Oct 28 given up at the time stop (not graduated while held), 2 days settled; 400 needed."""
    from .strategy.boost import bot_would_buy

    stamps = []
    for t in trades:
        buy = t.entry_ts or t.ts
        if t.no_entry or not t.closed or not t.exit_ts or buy < GIVEUPS_START or not bot_would_buy(t, strict=True):
            continue
        if t.graduated_at is not None and t.graduated_at <= t.exit_ts:
            continue
        if newest >= buy + 2 * DAY + GIVEUPS_SETTLE_S:
            stamps.append(buy)
    when, eta = _eta(now, len(stamps), GIVEUPS_N, _pace([s + 2 * DAY for s in stamps], now))
    return TestStatus("graduates", "READY" if eta == 0 else "NOT YET", when, f"{len(stamps)} of {GIVEUPS_N} give-ups",
                      eta)


def crowd_status(entities_read: bool, now: float) -> TestStatus:
    """Test C (#368): starts the midnight after T and M read; 1,200 scored buys or 60 days."""
    if not entities_read:
        return TestStatus("crowd", "LATER", "after entities", f"then {CROWD_N:,} buys or {CROWD_MAX_DAYS} days",
                          now + 90 * DAY)
    return TestStatus("crowd", "NOT YET", "counts: run it", f"{CROWD_N:,} buys or {CROWD_MAX_DAYS} days",
                      now + 40 * DAY)


def _closed(t) -> bool:
    return bool(t.closed and t.ret_pct is not None)


def first_n_status(name: str, buys: list, n: float, end: float, now: float, what: str) -> TestStatus:
    """A test that reads when its first `n` buys (in buy order, before `end`) are all closed, or WINDOW_SETTLE_S
    after `end` on what closed (V and W). Counts only."""
    first = sorted(buys, key=lambda t: t.entry_ts or t.ts)[:n]
    done = sum(_closed(t) for t in first)
    note = f"{done} of {n:,} {what} closed"
    fixed = end + WINDOW_SETTLE_S
    if (len(first) == n and done == n) or now >= fixed:
        return TestStatus(name, "READY", "now", note, 0.0)
    when, eta = _eta(now, len(first), n, _pace([t.entry_ts or t.ts for t in buys], now))
    if eta == 0:   # all n bought, some still open: within the day
        when, eta = "~" + _date(now + DAY), now + DAY
    if eta >= fixed:
        when, eta = _date(fixed) + " (its last day)", fixed
    return TestStatus(name, "NOT YET", when, note, eta)


def busy_status(eligible: list, now: float) -> TestStatus:
    """Test V: the rule's eligible buys from Oct 17 with a 5-minute volume; the first 800 closed or day 60."""
    end = BUSY_START + BUSY_MAX_DAYS * DAY
    buys = [t for t in eligible if t.ts >= BUSY_START and (t.entry_ts or t.ts) < end
            and (t.features or {}).get("tape_vol_5m_sol") is not None]
    return first_n_status("busy", buys, BUSY_N, end, now, "buys with a volume")


def pattern_status(eligible: list, now: float) -> TestStatus:
    """Test W: the use-day buys (from Oct 30 plus the first 3 learning days); the first 2,000 closed or day 75."""
    end = PATTERN_START + PATTERN_MAX_DAYS * DAY
    buys = [t for t in eligible if PATTERN_START + PATTERN_LEARN_DAYS * DAY <= (t.entry_ts or t.ts) < end]
    return first_n_status("pattern", buys, PATTERN_N, end, now, "use-day buys")


def paper_statuses(store, now: float) -> list[TestStatus]:
    """The registered paper tests that have started (Nov 15): closed trades and days, counts only."""
    from .strategy import paper_tests as pt

    out = []
    for name in PAPER_TESTS:
        try:
            book = pt.Book(store, name)
            start = book.started()
            if start is None:
                continue
            if name == "sd300":   # a flag on BOOST's buys: its count is the shadow book's closed rule buys
                from .strategy import sd300

                out.append(TestStatus(name, *sd300.status(book.rows(), store.shadow_load(start - DAY), start, now)))
                continue
            out.append(TestStatus(name, *pt.status(name, book.rows(), start, now)))
        except Exception:   # a journal without the table (a test's fake store): left off the list
            continue
    return out


def tests_calendar(book, store, now: float, tapes: tuple[int, int] | None) -> list[TestStatus]:
    """Every registered test the home PC runs, soonest first; a read one says READ."""
    trades = book.all_trades()
    newest = max((t.ts for t in trades), default=now)
    kept = {name: book.verdict_kept(rec) for name, rec in RECORDS.items()}
    tm_read = bool(kept["entities"]) and bool(book.verdict_kept((RECORDS["entities"][0], "M")))
    cut = getattr(getattr(book, "cfg", None), "min_climb_avg_buy_sol", 0.0) or 0.0
    out = [night_status(trades, newest, now, cut), pace_status(now), slots_status(store, newest, now),
           entities_status(trades, newest, now, tapes), levels_status(trades, store, newest, now),
           giveups_status(trades, newest, now), crowd_status(tm_read, now)]
    try:
        from .strategy.certify import eligible

        ok = eligible(book, trades)
        out += [busy_status(ok, now), pattern_status(ok, now)]
    except Exception:   # a book without the rule's settings (a test's fake): V and W are left off the list
        pass
    out += paper_statuses(store, now)
    for s in out:
        if kept.get(s.name):
            s.state, s.when, s.note, s.eta = "READ", "done", "send Claude its printout if you haven't", float("inf")
    return sorted(out, key=lambda s: s.eta)


def ready_tests(cfg, db_path: str, now: float) -> list[TestStatus]:
    """The calendar from its own journal connection (the engine calls it off its loop: memebot/engine.py
    tests_ready_once), with the tapes count doctor gives T and M."""
    from .portfolio.store import Store
    from .strategy.boost import ShadowBook

    store = Store(db_path)
    try:
        book = ShadowBook(cfg.strategies.boost, store)
        m = re.search(r": (\d+) of (\d+)", book.tape_coverage_line(now) or "")
        tapes = (int(m.group(1)), int(m.group(2))) if m else None
        return tests_calendar(book, store, now, tapes)
    finally:
        store.conn.close()


# ------------------------------------------------------------------------------- the verdicts alone (Nov 16)

VERDICTS_KV = "verdicts"   # the engine's verdicts_once writes it; /today reads it


def cert_word(lines: list[str]) -> str:
    """The certification's verdict from its report line's end (certify.lines), nothing else of it."""
    first = lines[0] if lines else ""
    return ("GO" if "-> GO" in first else "STOPPED" if "-> STOPPED" in first else "not yet" if "-> not yet" in first
            else "not started")


def warning_word(lines: list[str]) -> str:
    """The below-the-plan warning's verdict from its report lines (below_plan.lines), nothing else of them."""
    for line in lines:
        m = re.match(r"\s*BELOW THE PLAN since ([^\s:]+)", line)
        if m:
            return f"FIRED since {m.group(1)}"
    if not lines or "starts with" in lines[0]:
        return "not started"
    return "not shown (other costs)" if "not shown" in lines[0] else "not fired"


def verdict_words(cfg, db_path: str, now: float) -> dict:
    """Nov 16 (the owner's yes; research/DECISION_PLAYBOOK_NOV15.md): the certification's and the warning's verdicts
    ALONE, computed exactly as `memebot report` computes them (its book, its functions) on the journal's own connection.
    Only the words leave this function: never a score, a mean or a result. The bot runs it in a separate process
    (`memebot verdicts`) so the report's work never holds up trading."""
    from .cli import boost_book
    from .portfolio.store import Store
    from .strategy.below_plan import lines as below_plan_lines
    from .strategy.boost import FILL_MODEL
    from .strategy.certify import KV_KEY, policy_fingerprint
    from .strategy.certify import lines as certify_lines

    store = Store(db_path)
    try:
        test = store.kv_get(KV_KEY) or {}
        book = boost_book(cfg, store)
        cert = cert_word(certify_lines(book, store, now, policy_fingerprint(cfg, FILL_MODEL)))
        warning = warning_word(below_plan_lines(book, store, now))
    finally:
        store.conn.close()
    return {"cert": cert, "test": test.get("j"), "warning": warning, "at": now}


def verdict_line(v: dict | None) -> str | None:
    if not v:
        return None
    return (f"verdict: certification {v.get('cert', '?')}" + (f" (test {v['test']})" if v.get("test") else "")
            + f", warning {v.get('warning', '?')}")


def verdict_message(old: dict | None, new: dict) -> str | None:
    """The one message the day either verdict turns; None when there is nothing new to say."""
    old = old or {}
    j = f" (test {new['test']})" if new.get("test") else ""
    out = []
    if new.get("cert") != old.get("cert"):
        if new.get("cert") == "GO":
            out.append(f"Certification says GO{j}. Don't change any settings. Tell Claude \"certification GO\". "
                       "No real money yet: the live checklist comes first (docs/RUNBOOK.md section 6).")
        elif new.get("cert") == "STOPPED":
            out.append(f"Certification STOPPED{j}: its history can't be trusted. Send `memebot doctor` to Claude.")
        elif old.get("cert") == "GO":
            out.append(f"Certification's GO is withdrawn{j}: back to \"{new.get('cert')}\". Tell Claude.")
    if str(new.get("warning", "")).startswith("FIRED") and not str(old.get("warning", "")).startswith("FIRED"):
        out.append("The below-the-plan warning fired: the edge is probably under +3% a buy. No live money; paper keeps "
                   "running. Tell Claude \"warning fired\".")
    return " ".join(out) or None


def reminder_text(s: TestStatus) -> str:
    return (f"Test ready: {s.name}. Send {s.command} here (or run it on the PC). It prints its one answer: paste it "
            f"to Claude. ({s.note})")


# ------------------------------------------------------------------------------------------------ the screen

def _plain(text: str) -> str:
    """Doctor's text without rich markup or its escapes (the stage line escapes brackets)."""
    from rich.text import Text

    return Text.from_markup(text).plain


def _find(checks: list, prefix: str) -> str | None:
    for _, _, text in checks:
        if text.startswith(prefix):
            return text
    return None


def _tapes(checks: list) -> tuple[int, int] | None:
    m = re.search(r"tapes for the rule's buys since \S+: (\d+) of (\d+)", _find(checks, "tapes for") or "")
    return (int(m.group(1)), int(m.group(2))) if m else None


def health_lines(checks: list, alive_ago_s: float | None, verdict: str | None = None) -> list[str]:
    """Two lines of mechanics: alive, trigger, backup, RPC, errors; the verdicts alone (Nov 16), certification days,
    buyback timing, unscored."""
    bits = []
    if alive_ago_s is not None:
        bits.append(f"bot alive {alive_ago_s / 60:,.0f} min ago" if alive_ago_s < SILENT_S
                    else f"BOT SILENT {alive_ago_s / 3600:,.1f} h")
    for prefix, pattern, fmt in (("last BOOST trigger", r"trigger (\S+ min ago)", "trigger {}"),
                                 ("newest backup", r", (\d+) h old", "backup {} h old"),
                                 ("RPC usage", r"on course for ([\d.,]+[kM]?) of ([\d.,]+[kM]?)",
                                  "RPC on course {} of {}"),
                                 ("errors in the last 24 h", r"24 h: (none|.*?\(\d+\))", "errors 24 h: {}")):
        if (text := _find(checks, prefix)) and (m := re.search(pattern, text)):
            bits.append(fmt.format(*m.groups()))
    second = [verdict] if verdict else []
    for prefix, pattern, fmt in (("certification: test", r"test (\d+) .*?(\d+) days written", "cert test {}: {} days"),
                                 ("BOOST buyback:",
                                  r"([\d.]+)\D{0,6}a coin in ([\d.]+) buys .*?the last ([\d.]+ ?s) after",
                                  "buyback {} SOL in {} buys, last {}"),
                                 ("shadow trades waiting", r"hours: (\d+)", "unscored 7 h+: {}"),
                                 ("tapes for", r": (\d+ of \d+)", "tapes {}")):
        if (text := _find(checks, prefix)) and (m := re.search(pattern, text)):
            bit = fmt.format(*m.groups())
            # Nov 26 (the owner's amendment): the written days read as void (doctor names the scoring outage)
            if prefix == "certification: test" and (v := re.search(r"(\d+) days? voided", text)):
                bit += f", {v.group(1)} voided"
            second.append(bit)
    return ["health: " + (" | ".join(bits) or "no journal yet"), "        " + (" | ".join(second) or "(no BOOST data)")]


def actions(checks: list, tests: list[TestStatus], alive_ago_s: float | None, now: float) -> list[tuple[str, str]]:
    """(command, why) for today, most urgent first."""
    out = []
    if alive_ago_s is not None and alive_ago_s >= SILENT_S:
        out.append(("memebot restart  (or double-click start-memebot.bat)",
                    f"the bot isn't running: last alive {alive_ago_s / 3600:,.1f} h ago"))
    if (text := _find(checks, "last BOOST trigger")) and (m := re.search(r"([\d,]+) min ago", text)) \
            and int(m.group(1).replace(",", "")) * 60 >= STALL_S:
        out.append(("memebot net-check  (all reachable: memebot restart)", f"no BOOST trigger for {m.group(1)} min"))
    for section, ok, text in checks:
        if section == "Updates" and ok is False:
            out.append(("memebot update", text.split(":")[0]))
    for s in tests:
        if s.state == "READY":
            out.append((s.command, f"the {s.name} test can read ({s.note}); send Claude what it prints"))
    if datetime.fromtimestamp(now, tz=timezone.utc).weekday() == WEEKLY_DAY:
        out.append(("memebot doctor --net", "Monday: send its output to Claude; copy data\\backups to the USB stick"))
    return out


def _cut(line: str) -> str:
    return line if len(line) <= LINE_CHARS else line[:LINE_CHARS - 1] + "…"


def screen(checks: list, tests: list[TestStatus], now: float, mode: str, version: str,
           alive_ago_s: float | None, verdict: str | None = None) -> list[str]:
    """The screen's lines, MAX_LINES at most."""
    stamp = datetime.fromtimestamp(now, tz=timezone.utc).strftime("%a %b %d, %H:%M UTC")
    lines = [f"memebot today  {stamp}  {mode}  code {version}"]
    todo = actions(checks, tests, alive_ago_s, now)
    if not todo:
        lines.append("DO NOW: nothing today")
    else:
        lines.append(f"DO NOW ({len(todo)})")
        shown = todo if len(todo) <= 3 else todo[:2]
        lines += [f"  {i}. {cmd}  <- {why}" for i, (cmd, why) in enumerate(shown, 1)]
        if len(todo) > 3:
            lines.append(f"  +{len(todo) - 2} more: the READY tests below; memebot doctor for the rest")
    fixes = [_plain(t) for _, ok, t in checks if ok is False]
    if not fixes:
        lines.append("BROKEN: nothing (doctor has no FIX line)")
    else:
        lines.append(f"BROKEN ({len(fixes)} FIX line{'s' if len(fixes) > 1 else ''}; memebot doctor has the detail)")
        shown_f = fixes if len(fixes) <= 2 else fixes[:1]
        lines += [f"  - {f}" for f in shown_f]
        if len(fixes) > 2:
            lines.append(f"  +{len(fixes) - 1} more")
    lines.append("NEXT TESTS (run one only when READY; never open results before a test reads)")
    pending = [s for s in tests if s.state != "READ"]
    if not tests:
        lines.append("  no journal yet: the tests count the bot's own trades")
    for s in pending[:3]:   # the command before the note: a long note is cut, the command never
        lines.append(f"  {s.name:<12}{s.state:<8} {s.when:<18} -> {s.command}  ({s.note})")
    health = health_lines(checks, alive_ago_s, verdict)
    # Nov 12: read ones first (their printout may still be owed); a long list loses its farthest tests, not those
    later = [f"{s.name} READ" for s in tests if s.state == "READ"] + [f"{s.name} {s.when}" for s in pending[3:]]
    if later and len(lines) + len(health) < MAX_LINES:
        lines.append("  later: " + " | ".join(later))
    lines += health
    return [_cut(x) for x in lines[:MAX_LINES]]


def today_text(config: str = "config.yaml", db: str | None = None, now: float | None = None) -> str:
    """The whole screen for `memebot today` and Telegram /today."""
    import argparse

    from .cli import doctor_checks, load_config
    from .utils.version import code_version

    now = time.time() if now is None else now
    cfg = load_config(config)
    checks = doctor_checks(argparse.Namespace(config=config, db=db, net=False))
    path = Path(db or cfg.storage.db_path)
    tests, alive, verdict = [], None, None
    if path.exists():
        from .portfolio.store import Store
        from .strategy.boost import ShadowBook

        store = Store(path)
        try:
            alive_at = store.kv_get("last_alive")
            verdict = verdict_line(store.kv_get(VERDICTS_KV))   # written by the bot (verdicts_once): words only
            alive = max(0.0, now - float(alive_at)) if alive_at else None
            book = ShadowBook(cfg.strategies.boost, store)
            tests = tests_calendar(book, store, now, _tapes(checks))
        finally:
            store.conn.close()
    return "\n".join(screen(checks, tests, now, cfg.mode, code_version(), alive, verdict))
