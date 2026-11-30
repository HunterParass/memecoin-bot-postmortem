"""`memebot today` and Telegram /today (Nov 8, memebot/today.py): one screen of 15 lines or fewer, mechanism only,
built from doctor's checks and the registered tests' own counting rules."""

import json
import re
from datetime import datetime, timezone
from pathlib import Path

import pytest

from memebot import today
from memebot.config import Config
from memebot.portfolio.store import Store
from memebot.strategy.boost import ShadowBook

from .test_boost import old_levels, trig

RESEARCH = Path(__file__).resolve().parent.parent / "research"
NOV8 = datetime(2026, 11, 8, 12, tzinfo=timezone.utc).timestamp()   # a Sunday
DAY = 86400.0


def const(file: str, name: str):
    """A script's module-level constant, read from its text (importing the scripts pulls in their data files)."""
    src = (RESEARCH / file).read_text(encoding="utf-8")
    m = re.search(rf"^{name}\s*=\s*(.+?)(?:\s+#.*)?$", src, re.MULTILINE)
    assert m, f"{file} has no {name}"
    return eval(m.group(1), {"datetime": datetime, "timezone": timezone})   # noqa: S307 (our own source)


def test_the_windows_and_bars_match_the_scripts():
    assert (today.NIGHT_START, today.NIGHT_SETTLE_S, today.NIGHT_MIN_SIDE, today.NIGHT_MIN_NIGHTS,
            today.NIGHT_MAX_UNSCORED) == tuple(
        const("night_test.py", k) for k in ("START", "SETTLE_S", "MIN_SIDE", "MIN_NIGHTS", "MAX_UNRESOLVED"))
    assert (today.SLOT_START, today.SLOT_END, today.SLOT_SETTLE_S, today.SLOT_MIN_UP_S, today.SLOT_MIN_DAYS) == tuple(
        const("slot_test.py", k) for k in ("START", "END", "SETTLE_S", "MIN_UP_S", "MIN_DAYS"))
    assert (today.LEVELS_NOT_BEFORE, today.LEVELS_MIN_UP_S) == tuple(
        const("entry_level_test.py", k) for k in ("NOT_BEFORE", "MIN_UP_S"))
    assert (today.LEVELS_MIN_DAYS, today.LEVELS_MIN_TRIGGERS) == const("entry_level_test.py", "MIN_DAYS, MIN_TRIGGERS")
    assert today.LEVELS_SKIP_HOURS == const("entry_level_test.py", "FROZEN_SKIP_HOURS")
    assert (today.GIVEUPS_START, today.GIVEUPS_SETTLE_S, today.GIVEUPS_N) == tuple(
        const("graduates_test.py", k) for k in ("START", "SETTLE_S", "H1_N"))
    assert today.TM_MIN_BUYS == const("nevergrad_entry_study.py", "TM_MIN_BUYS")
    assert today.TM_WINDOW_END_S == const("nevergrad_entry_study.py", "WINDOW_END_S")
    t_after = datetime.strptime(const("nevergrad_entry_study.py", "T_AFTER"), "%Y-%m-%d %H:%M:%S")
    assert today.TM_AFTER == t_after.replace(tzinfo=timezone.utc).timestamp()
    assert (today.E_MIN_VERSION, today.E_MIN_COUNTING, today.E_MAX_READ_S, today.E_MIN_FOUND_PCT) == tuple(
        const("nevergrad_entry_study.py", k) for k in ("E_MIN_VERSION", "E_MIN_COUNTING", "E_MAX_READ_S",
                                                      "E_MIN_FOUND_PCT"))
    assert (today.CROWD_N, today.CROWD_MAX_DAYS) == (const("crowd_test.py", "N_READ, MIN_N, MAX_DAYS")[0],
                                                     const("crowd_test.py", "N_READ, MIN_N, MAX_DAYS")[2])
    for name, (file, test) in today.RECORDS.items():
        script = {"night": "night_test.py", "paceconfirm": "pace_week_study.py", "slots": "slot_test.py",
                  "levels": "entry_level_test.py", "entities": "nevergrad_entry_study.py",
                  "graduates": "graduates_test.py", "crowd": "crowd_test.py", "busy": "busy_test.py",
                  "pattern": "week_pattern_test.py", "l99": "paper_test_read.py", "sd300": "sd300_read.py"}[name]
        assert file in (RESEARCH / script).read_text(encoding="utf-8"), name


# ---------------------------------------------------------------------------------------------- a synthetic journal

def journal(tmp_path):
    db = tmp_path / "j.db"
    store = Store(str(db))
    book = ShadowBook(old_levels(Config()).strategies.boost, store)
    return db, store, book


def buy(book, mint, ts, night=False, closed=False, graduated=False, strict=True):
    """A rule buy at `ts` (counts only matter here: the result is a placeholder, never read by the screen)."""
    t = book.record(trig(mint, ts=ts), traded=True)
    t.entry_ts, t.decision = ts + 20, "bought"
    if strict:
        t.features["rule_check"] = "pass"
    if closed:
        t.exit_ts, t.ret_pct, t.reason = ts + 7000, 0.0, "time stop"
        if graduated:
            t.graduated_at = ts + 3000
    book._persist([t])
    return t


def up(store, day_ts, hours=13.0):
    store.event("opp", "up", data={"from": day_ts + 60, "to": day_ts + 60 + hours * 3600, "ok_s": hours * 3600},
                ts=day_ts + 60)


def test_night_counts_qualifying_nights_and_reads_at_20(tmp_path):
    db, store, book = journal(tmp_path)
    d0 = today.NIGHT_START
    for d in range(21):
        for i in range(3):
            buy(book, f"N{d}_{i}", d0 + d * DAY + 2 * 3600 + i * 600, closed=True)        # 02:00 UTC: night
            buy(book, f"D{d}_{i}", d0 + d * DAY + 14 * 3600 + i * 600, closed=True)       # 14:00 UTC: rest
    buy(book, "LATE", d0 + 22 * DAY)                                           # newest: the window ends before it
    trades = book.all_trades()
    s = today.night_status(trades, max(t.ts for t in trades), d0 + 22 * DAY)
    assert s.state == "READY" and s.note == "21 of 20 qualifying nights" and s.command == "/research night"
    few = [t for t in trades if t.ts < d0 + 5 * DAY or t.mint == "LATE"]
    s = today.night_status(few, max(t.ts for t in few), d0 + 6 * DAY)
    assert s.state == "NOT YET" and s.note.startswith("5 of 20") and s.when.startswith("~")
    s = today.night_status(few, max(t.ts for t in few), d0 + 22 * DAY)   # nothing qualified in 14 days: no pace
    assert s.when == "pace unknown"


def test_night_isnt_ready_while_over_5_percent_of_its_buys_are_unscored(tmp_path):
    """Nov 30: /today said READY (33 nights) while research/night_test.py said INSUFFICIENT (736 of 2,889 unscored):
    the screen counts as the test does, scored buys only, and waits while more than 5% are unscored."""
    db, store, book = journal(tmp_path)
    d0 = today.NIGHT_START
    for d in range(21):
        for i in range(3):
            buy(book, f"N{d}_{i}", d0 + d * DAY + 2 * 3600 + i * 600, closed=True)
            buy(book, f"D{d}_{i}", d0 + d * DAY + 14 * 3600 + i * 600, closed=True)
    for i in range(7):                                                         # 7 of 133 unscored: 5.3%
        buy(book, f"U{i}", d0 + 20 * DAY + 16 * 3600 + i * 60)
    buy(book, "LATE", d0 + 22 * DAY)
    trades = book.all_trades()
    s = today.night_status(trades, max(t.ts for t in trades), d0 + 22 * DAY)
    assert s.state == "NOT YET" and s.when == "when scored" and s.eta > d0 + 22 * DAY
    assert s.note == "21 of 20 qualifying nights; 7 of 133 buys unscored (5% allowed)"
    ok = [t for t in trades if not t.mint.startswith("U") or t.mint == "U0"]   # 1 of 127: under 5%
    assert today.night_status(ok, max(t.ts for t in ok), d0 + 22 * DAY).state == "READY"
    unscored = [t for t in trades if not t.closed]
    assert all(t.mint.startswith("U") or t.mint == "LATE" for t in unscored)


def test_slots_count_days_with_12h_uptime_and_wait_for_the_window(tmp_path):
    db, store, book = journal(tmp_path)
    for d in range(22):
        up(store, today.SLOT_START + d * DAY, hours=13 if d % 7 else 5)      # every 7th day too short
    s = today.slots_status(store, today.SLOT_END + 2 * DAY, today.SLOT_END + 2 * DAY)
    assert s.state == "READY" and s.note == "19 of 20 counting days" or s.state == "NOT YET"
    # before Nov 20 the read waits for the window's end whatever the count
    s = today.slots_status(store, today.SLOT_START + 22 * DAY, today.SLOT_START + 22 * DAY)
    assert s.state == "NOT YET" and s.when == "Nov 20 06:00 UTC" and "of 20 counting days" in s.note


def test_entities_is_on_hold_until_the_tapes_are_back():
    s = today.entities_status([], NOV8, NOV8, tapes=(52, 61))
    assert s.state == "ON HOLD" and "52 of 61" in s.when and "T, M 0 of 1,200 buys" in s.note
    s = today.entities_status([], NOV8, NOV8, tapes=(60, 61))
    assert s.state == "NOT YET" and s.when == "pace unknown"


def test_giveups_count_time_stopped_rule_buys_only(tmp_path):
    db, store, book = journal(tmp_path)
    d0 = today.GIVEUPS_START + DAY
    buy(book, "G1", d0, closed=True)                        # a give-up
    buy(book, "G2", d0 + 600, closed=True, graduated=True)  # graduated while held: not one
    buy(book, "G3", d0 + 1200, closed=True, strict=False)   # the rule check didn't run: doesn't count
    buy(book, "G4", d0 + 5 * DAY, closed=True)              # too recent to be settled
    trades = book.all_trades()
    s = today.giveups_status(trades, d0 + 5 * DAY, d0 + 5 * DAY)
    assert s.state == "NOT YET" and s.note == "1 of 400 give-ups"


def test_a_kept_verdict_shows_read_and_leaves_do_now(tmp_path):
    db, store, book = journal(tmp_path)
    (tmp_path / "night_test_verdict.json").write_text(json.dumps({"night": {"verdict": "PASS: keep the night skip"}}))
    buy(book, "X", NOV8 - DAY)
    cal = today.tests_calendar(book, store, NOV8, tapes=None)
    by = {s.name: s for s in cal}
    assert by["night"].state == "READ" and by["paceconfirm"].when == "Nov 14 06:00 UTC"
    assert by["crowd"].state == "LATER" and by["crowd"].when == "after entities"
    assert [s.name for s in cal][-1] == "night"            # read ones sort last
    text = "\n".join(today.screen([], cal, NOV8, "paper", "abc1234", alive_ago_s=30.0))
    assert "night READ" in text and "DO NOW: nothing today" in text


# ------------------------------------------------------------------------------------------------------ the screen

def worst_checks():
    fixes = [("Keys", False, f"KEY{i}: not set (something long " + "x" * 120 + ")") for i in range(6)]
    j = "Journal"
    return fixes + [(j, False, "last BOOST trigger 190 min ago"), ("Updates", False, "3 update(s) available: x"),
                    (j, None, "RPC usage: 204k credits this month (100 h metered, peak 3 req/s), on course "
                              "for 1.22M of 1.00M: over budget"),
                    (j, None, "tapes for the rule's buys since 10/30: 52 of 61 (T and M wait until ~90% have one)"),
                    (j, True, "certification: test 3 (settings 1eef0f8e), 5 days written; its identity matches"),
                    (j, True, "BOOST buyback: 40 graduations read in 8 days, the last 12 min ago; over the last "
                              "20 boosted: 17.58 SOL a coin in 29 buys 11.3 s apart, the first 9 s and the "
                              "last 328 s after graduation; 20 of the last 20 SOL graduations boosted"),
                    (j, False, "shadow trades waiting to be scored for 7+ hours: 44 (12 the bot's look bought)"),
                    (j, False, "errors in the last 24 h: boom (3); bang (1)")]


def test_the_screen_never_exceeds_15_lines_in_the_worst_case():
    monday = NOV8 + DAY
    ready = [today.TestStatus(n, "READY", "now", f"{k} of {k}", 0.0) for k, n in
             enumerate(("night", "paceconfirm", "slots", "levels", "graduates"), 20)]
    ready += [today.TestStatus("entities", "ON HOLD", "tapes 52 of 61 (needs ~90%)", "T, M: 900 of 1,200", 1e12),
              today.TestStatus("crowd", "LATER", "after entities", "then 1,200 buys", 2e12)]
    lines = today.screen(worst_checks(), ready, monday, "paper", "abc1234", alive_ago_s=4 * 3600)
    assert len(lines) <= today.MAX_LINES and all(len(x) <= today.LINE_CHARS for x in lines)
    text = "\n".join(lines)
    assert "memebot restart" in text and "DO NOW (" in text and "+7 more: the READY tests below" in text
    assert "BROKEN (10 FIX lines" in text and "+9 more" in text
    assert ("health: BOT SILENT 4.0 h | trigger 190 min ago | RPC on course 1.22M of 1.00M | errors 24 h: boom (3)"
            in text)
    assert "cert test 3: 5 days | buyback 17.58 SOL in 29 buys, last 328 s | unscored 7 h+: 44 | tapes 52 of 61" in text
    # the three soonest tests show with their commands; the rest fold into one line if it fits
    assert text.count("-> /research") == 3 and "later:" in text


def test_actions_name_the_exact_commands():
    tests = [today.TestStatus("night", "READY", "now", "21 of 20 qualifying nights", 0.0)]
    acts = today.actions([("Updates", False, "2 update(s) available: send /update")], tests, 30.0, NOV8)
    assert acts == [("memebot update", "2 update(s) available"),
                    ("/research night", "the night test can read (21 of 20 qualifying nights); send Claude what it "
                                        "prints")]
    acts = today.actions([], [], 30.0, NOV8 + DAY)   # Monday
    assert acts[0][0] == "memebot doctor --net"
    assert today.actions([], [], 30.0, NOV8) == []


def test_today_text_reads_no_result_and_the_cli_runs(tmp_path, monkeypatch, capsys):
    """The screen is built while every result reader of the shadow book is a trap."""
    import time

    from memebot.cli import main

    db, store, book = journal(tmp_path)
    now = time.time()   # doctor's own lines read the wall clock
    buy(book, "A", now - 3600, closed=True)
    up(store, now - now % DAY)
    store.kv_set("last_alive", now - 60)
    store.conn.close()
    cfgf = tmp_path / "config.yaml"
    cfgf.write_text(f"storage:\n  db_path: {db}\n")
    monkeypatch.setattr("memebot.utils.version.commits_behind", lambda timeout_s=15.0: 2)
    monkeypatch.setattr("memebot.cli.telegram_checks", lambda cfg, get=None: [])

    def trap(*a, **k):
        raise AssertionError("a result was read")

    for name in ("result", "scorecard", "stats", "scorecard_sets", "gate", "weekly_research"):
        monkeypatch.setattr(ShadowBook, name, trap)
    text = today.today_text(str(cfgf), None)
    lines = text.splitlines()
    assert len(lines) <= today.MAX_LINES
    assert "memebot update  <- 2 update(s) available" in text and "net-check" not in text
    assert "bot alive 1 min ago" in text and "trigger 60 min ago" in text and "night" in text and "paceconfirm" in text
    assert not re.search(r"avg|win rate|P&L|ret |[+-]\d+(\.\d+)?%", text), text
    assert main(["--config", str(cfgf), "today"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("memebot today") and len(out.splitlines()) <= today.MAX_LINES


def test_doctor_still_prints_its_sections(tmp_path, monkeypatch, capsys):
    from memebot.cli import main

    cfgf = tmp_path / "config.yaml"
    cfgf.write_text(f"storage:\n  db_path: {tmp_path / 'none.db'}\n")
    monkeypatch.setattr("memebot.utils.version.commits_behind", lambda timeout_s=15.0: 0)
    monkeypatch.setattr("memebot.cli.telegram_checks", lambda cfg, get=None: [(True, "telegram fine")])
    main(["--config", str(cfgf), "doctor"])
    out = capsys.readouterr().out
    for section in ("Settings", "Keys in .env", "Telegram", "Journal", "Updates"):
        assert section in out
    assert "OK   up to date" in out and "FIX  HEARTBEAT_URL" in out


async def test_telegram_today_answers_with_the_screen(monkeypatch):
    from .test_engine import make_engine
    from .test_telegram_security import FakeTelegram, msg

    monkeypatch.setattr("memebot.today.today_text", lambda config, db=None, now=None: f"memebot today {db}\nDO NOW")
    eng, _, _ = make_engine()
    fake = FakeTelegram([msg("/today"), msg("/help")])
    tg = fake.commander(eng)
    assert await tg.poll_once() == 2
    assert fake.sent[0] == "memebot today None\nDO NOW"        # an in-memory store: the config's journal, if any
    assert "/today - one screen" in fake.sent[1]


@pytest.mark.parametrize("have,need,per_day,want", [(20, 20, 0.0, "now"), (5, 20, 0.0, "pace unknown"),
                                                    (5, 20, 1.0, "~Nov 23")])
def test_eta_from_the_pace(have, need, per_day, want):
    assert today._eta(NOV8, have, need, per_day)[0] == want
