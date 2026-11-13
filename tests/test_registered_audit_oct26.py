"""Audit of the pre-registered, read-once tests as a portfolio (Oct 26, at 34d26cd): each test here reproduces one
finding and FAILS on 34d26cd. Synthetic data only (no journal or export of the real windows is opened).

The fixes are proposals: a registered test's rules change only by a logged amendment (research/EXPOSURE_LOG.md), so
the maintainer applies them. research/TEST_CALENDAR_OCT26.md has the findings, the proposed fixes and the calendar.

1. P's forward check (research/pace_week_study.py --confirm) reads "the feed was up the whole hour" from the journal's
   launches table, which the bot prunes after reputation.prune_days (30): a read after Nov 16 loses covered days and
   can lock a decisive NOT ENOUGH DAYS (or read a smaller sample than the one registered).
2. The discovery rerun (`/research paceweek`, the run STATUS asks for W) prints P's SLOW/REST results over every buy
   to date, i.e. inside P's forward window, before the forward check has read it (the report hides them).
3. F2's reader (research/stablecoin_reversion_study.py --forward) has no read-once record and reads every trade up to
   the day it is run, so its verdict changes with the run date between 2027-03-01 and 2027-05-01.
4. research/graduates_test.py prints the late graduations of the give-ups (H1's driver) and the day-after results on
   every INSUFFICIENT run, before its verdict.
5. Interaction: research/entry_level_test.py takes its population, and with it the day its window closes, from the
   skips in the config at read time: switching the night skip off (a NIGHTS PAY verdict) moves the window.
"""

import importlib.util
import json
import re
import sqlite3
import sys
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from memebot.config import Config
from memebot.portfolio.store import Store
from memebot.strategy.boost import LEVELS_KEY, LEVELS_VERSION, ShadowBook

from .test_graduates_prereg import chain
from .test_graduates_prereg import gt as grad
from .test_graduates_prereg import journal as grad_journal
from .test_report_audit_oct11 import shadow

RESEARCH = Path(__file__).resolve().parent.parent / "research"
DAY = 86400.0


def _load(name: str, file: str):
    if str(RESEARCH) not in sys.path:
        sys.path.insert(0, str(RESEARCH))
    spec = importlib.util.spec_from_file_location(name, RESEARCH / file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


pace = _load("pace_week_audit_oct26", "pace_week_study.py")
pace.DRAWS = 400
etest = _load("entry_level_audit_oct26", "entry_level_test.py")
etest.DRAWS = 400
sr = _load("stablecoin_reversion_audit_oct26", "stablecoin_reversion_study.py")


def utc(*a) -> float:
    return datetime(*a, tzinfo=timezone.utc).timestamp()


# ------------------------------------------------------------------------------------------------ P (#157)
SLOW_HOURS = range(8, 14)
P_LEAD = {"verdict": "LEAD: freeze G <= 5 and measure it for two weeks", "end": "2026-10-16", "cut": 5.0,
          "sources": {}, "run_utc": "2026-10-16 20:00"}


def pace_journal(path, day0: float, up_days, ret) -> None:
    """The scanner and the feeds up on `up_days` (day numbers from `day0`): a launch every 90 s (every 100th one
    graduates), 3 graduations an hour 08-14 UTC and 15 the rest; two buys an hour 08-23 at ret(day, hour). Each buy's
    pace is also recorded on the trade as the bot does (ShadowBook.pace_once, pace_v 2)."""
    store = Store(str(path))
    launches, events = [], []
    for d in up_days:
        a = day0 + d * DAY
        for i in range(960):
            ts = a + i * 90.0
            launches.append((f"L{d}-{i}", "C", ts, ts + 600.0 if i % 100 == 0 else None))
        for h in range(24):
            n = 3 if h in SLOW_HOURS else 15
            events += [(a + h * 3600 + (k + 0.5) * 3600 / n, "graduation", f"G{d}-{h}-{k}") for k in range(n)]
    store.conn.executemany("INSERT INTO launches(mint, creator, ts, graduated_at) VALUES (?,?,?,?)", launches)
    store.conn.executemany("INSERT INTO events(ts, kind, mint) VALUES (?,?,?)", events)
    store.conn.commit()
    book = ShadowBook(Config().strategies.boost, store)
    i = 0
    for d in up_days:
        for h in range(8, 24):
            for s in (3540, 3570):
                r = ret(d, h)
                book.trades.append(shadow(i, day0 + d * DAY + h * 3600 + s, r, grad=r > 0))
                i += 1
    book.pace_once(day0 + (max(up_days) + 2) * DAY, max_n=10**6)
    book._persist(book.trades)
    store.conn.commit()
    store.conn.close()


def _kept(v: str) -> bool:
    """A forward-check verdict pace_week_study keeps in the read-once record (forward_checks)."""
    return v.startswith(("HOLDS", "NOT ENOUGH DAYS")) or v == "NO"


def test_p_forward_check_isnt_decided_on_launches_the_bot_has_pruned(tmp_path):
    """pace_week_study.py:200-204 reads the launches table and add_pace (:210-222) calls an hour covered only with no
    launch gap over 120 s. The bot deletes every launch older than reputation.prune_days (30) that neither graduated
    nor was labelled a rug (analysis/reputation.py:203, daily at 00:00 UTC; with only BOOST on nothing is labelled),
    so a launch every few seconds thins to one every ~100 min. P's period is Oct 17 - Nov 13, read from Nov 14: from
    the Nov 17 prune its first days read as uncovered, and confirm_pace (:421-426) returns NOT ENOUGH DAYS, a verdict
    forward_checks keeps (:528). Here: up Oct 17-21, down Oct 22-27 (the home PC), up from Oct 28; read on Nov 20."""
    db, cfg = tmp_path / "j.db", str(tmp_path / "none.yaml")
    day0 = utc(2026, 10, 17)
    up = list(range(0, 5)) + list(range(11, 34))                      # Oct 17-21, Oct 28 - Nov 19
    pace_journal(db, day0, up, lambda d, h: -20.0 if h in SLOW_HOURS else 10.0)
    before, lines = pace.forward_checks(str(db), cfg, {"P": P_LEAD})[0]
    assert before.startswith("HOLDS"), lines                         # 22 covered days: read on time, it holds
    con = sqlite3.connect(db)                                         # the bot's own prune on Nov 20, 00:00 UTC
    con.execute("DELETE FROM launches WHERE ts < ? AND graduated_at IS NULL AND rugged = 0",
                (utc(2026, 11, 20) - 30 * DAY,))
    con.commit()
    con.close()
    after, lines = pace.forward_checks(str(db), cfg, {"P": P_LEAD})[0]
    assert after == before or not _kept(after), (
        f"read 3 days late, P's forward check says {after!r} (was {before!r}): the feed was up, the journal forgot it")


def test_the_discovery_rerun_doesnt_print_ps_results_inside_its_forward_window(tmp_path, capsys):
    """pace_week_study.py:585-589 prints P's pace_test over every buy from Oct 2 to the journal's end on any run
    without --confirm (Telegram's /research paceweek; STATUS asks for that run for W), "reported only" after P's kept
    LEAD. Once the journal passes Oct 17 that is P's forward window, Oct 17 - Nov 13, which the report keeps hidden
    until P's forward check has read it (ShadowBook._pace_lines). Here P's LEAD is kept, P_confirm isn't, the journal
    runs Oct 2 - Nov 5: the printout must not cover a buy from Oct 17 on."""
    db = tmp_path / "j.db"
    day0 = utc(2026, 10, 2)
    pace_journal(db, day0, range(35), lambda d, h: -20.0 if d >= 15 and h in SLOW_HOURS else 10.0)
    pace.registry.save(tmp_path / pace.VERDICT_FILE, "P", P_LEAD)
    assert pace.main(["--db", str(db), "--config", str(tmp_path / "none.yaml")]) == 0
    out = capsys.readouterr().out
    before_window = 15 * 32                                           # Oct 2-16: 15 days, 32 buys a day
    shown = [int(m.group(1)) for m in re.finditer(r"P \(#157\): (\d+) buys", out)]
    assert all(n <= before_window for n in shown), (
        f"P's results printed over {shown} buys, {max(shown) - before_window} of them inside its blind forward window")


# ------------------------------------------------------------------------------------------------ F2
def stables(path) -> None:
    """USDT quoted once an hour (10 min past) Oct 25, 2026 - May 2, 2027 at a mid of 1.0000 (ask 1.00001, bid
    0.99999). Dips to ask 0.999 every 2 days Nov 10 - Feb 27 recover the next hour (+9.4 bps a trade); from Mar 5
    every 3 days a dip is followed by a wide quote whose mid is back at 1 but whose bid is 0.990 (-90.6 bps)."""
    def q(t, ask, bid):
        return {"k": "stab", "sym": "USDT", "t": t, "buy": {"in": 10**9, "out": round(1000 / ask * 1e6)},
                "sell": {"in": 10**9, "out": round(bid * 1000 * 1e6)}}

    t0, t1 = utc(2026, 10, 25), utc(2027, 5, 2)
    wins = {utc(2026, 11, 10, 12) + 2 * DAY * k for k in range(55)}
    losses = {utc(2027, 3, 5, 12) + 3 * DAY * k for k in range(19)}
    rows, t, wide = [], t0 + 600, False
    while t < t1:
        hour = t - 600
        if hour in wins or hour in losses:
            rows.append(q(t, 0.999, 0.9988))
            wide = hour in losses
        elif wide:
            rows.append(q(t, 1.011, 0.990))
            wide = False
        else:
            rows.append(q(t, 1.00001, 0.99999))
        t += 3600
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n")


def test_f2_is_read_once_at_its_registered_moment(tmp_path, capsys):
    """research/BEYOND_MEMECOINS_OCT26.md, F2: "Read once ... at the later of 2027-03-01 and 40 closed trades, or on
    2027-05-01 regardless". forward_f2 (stablecoin_reversion_study.py:279, :302, :313) reads every entry up to the
    run's own `now` and keeps nothing, so each run after Mar 1 is a new decisive read on more data. Here the read
    moment is Mar 1 (55 trades, all +9.4 bps: EDGE); a run on Apr 30 must give that verdict, not a new one."""
    path = tmp_path / "stables_20261025_0000.jsonl"
    stables(path)
    sr.forward_f2([str(path)], now=utc(2027, 3, 2))
    first = capsys.readouterr().out
    assert "55 closed trades" in first and "-> EDGE;" in first, first
    sr.forward_f2([str(path)], now=utc(2027, 4, 30))
    later = capsys.readouterr().out
    said = re.findall(r"NO EDGE|EDGE", later)
    assert said and said[0] == "EDGE", f"read again on Apr 30 the registered EDGE became {said[:1]}: {later}"


# ------------------------------------------------------------------------------------------------ graduates (#351)
def test_graduates_test_shows_no_outcome_before_its_verdict(tmp_path):
    """graduates_test.py:186-191 builds its first line (how many give-ups graduated within 24 h, how many curves read
    at 24 h) before the N check, and run_test (:375) adds the day-after lines on the window's graduations whatever
    the verdict, so every INSUFFICIENT run on the way to 400 shows the late-graduation share, H1's driver (F: 6.8%).
    The night, slot and entry-level tests print counts only until they read. Two journals of 100 give-ups, one with
    13 late graduates and one with none, must print the same INSUFFICIENT run."""
    out = []
    for late_every in (0, 8):
        sub = tmp_path / f"late{late_every}"
        sub.mkdir()
        grad_journal(sub / "j.db", 100, late_every=late_every, x5m=1.0)
        d = grad.load(str(sub / "j.db"), str(sub / "none.yaml"))
        verdict, lines = grad.run_test(d, chain())
        assert verdict == "INSUFFICIENT"
        out.append(lines)
    changed = [b for a, b in zip(out[0], out[1]) if a != b] + out[1][len(out[0]):]
    assert out[0] == out[1], f"an INSUFFICIENT run shows the outcome: {changed[:3]}"


# ------------------------------------------------------------------------------------------------ interactions
def level_journal(tmp_path, n_days=45):
    """Stamped triggers from Oct 28 (3 a day at noon, 1 at 02:00 UTC inside the night skip's hours), every level
    resolved, the scanner up all day; a config pointing at it with the night skip on (the default) and one with it
    switched off (what a NIGHTS PAY verdict proposes)."""
    db = tmp_path / "memebot.db"
    store = Store(str(db))
    var = {"buy at 87.5%": {"ret": 10.0, "reason": "sold into BOOST", "grad": True, "entry_frac": 0.88,
                            "to_grad_s": 60.0},
           "buy at 90%": {"ret": 12.0, "reason": "sold into BOOST", "grad": True, "entry_frac": 0.92,
                          "to_grad_s": 40.0}}
    trades, k = [shadow(0, etest.NOT_BEFORE + 13 * 3600, 10.0)], 0
    for i in range(1, n_days + 2):
        day = etest.NOT_BEFORE + i * DAY
        for at in [day + 2 * 3600] + [day + 12 * 3600 + j * 600 for j in range(3)]:
            k += 1
            t = shadow(k, at, 10.0)
            t.variants = {n: dict(v) for n, v in var.items()}
            trades.append(t)
    for t in trades:
        t.features[LEVELS_KEY] = LEVELS_VERSION
    trades.append(shadow(k + 1, etest.NOT_BEFORE + (n_days + 3) * DAY, 10.0))
    store.shadow_upsert([asdict(t) for t in trades])
    for i in range(n_days + 3):
        store.event("opp", "up", None, data={"from": etest.NOT_BEFORE + i * DAY, "ok_s": DAY},
                    ts=etest.NOT_BEFORE + i * DAY)
    store.conn.close()
    on, off = tmp_path / "on.yaml", tmp_path / "off.yaml"
    on.write_text(f"storage:\n  db_path: {db.as_posix()}\n")
    off.write_text(f"strategies:\n  boost:\n    skip_hours_utc: []\nstorage:\n  db_path: {db.as_posix()}\n")
    return db, on, off


def test_the_entry_level_window_doesnt_move_when_the_night_skip_is_switched_off(tmp_path, monkeypatch):
    """entry_level_test.py:220 and :356 take the triggers through ShadowBook.rule_skips with the config at read time,
    so switching the night skip off (NIGHTS PAY, expected about Nov 11-12, while this window runs to about Nov 28)
    puts every night trigger of the window, before the switch too, into the population and the stopping rule: the
    window closes on another day and reads other triggers. pace_week_study.load freezes its population as
    registered; this test doesn't. (The docstring says "today's rule": an interaction, not a code slip; an
    amendment before the window opens fixes it.) Scaled down: 120 triggers in place of 6,000."""
    monkeypatch.setattr(etest, "MIN_TRIGGERS", 120)
    db, on, off = level_journal(tmp_path)
    _, _, days_on, _, reached_on, _, _ = etest.load(str(db), str(on))
    _, _, days_off, _, reached_off, _, _ = etest.load(str(db), str(off))
    assert reached_on and reached_off
    assert days_on == days_off, (f"the same journal's window is {days_on[0]} to {days_on[-1]} with the night skip "
                                 f"on and {days_off[0]} to {days_off[-1]} once it is switched off")


def test_a_read_discovery_prints_only_its_verdict_nov13(tmp_path, capsys):
    """Nov 13 (EXPOSURE_LOG): W's discovery read on a journal running into the blinded window; reruns printed its
    "reported only" numbers over every buy to date (its own forward weekends included). A read discovery now prints
    its kept verdict and nothing else; one not read yet still runs."""
    db = tmp_path / "j.db"
    pace_journal(db, utc(2026, 10, 2), range(35), lambda d, h: 10.0)
    pace.registry.save(tmp_path / pace.VERDICT_FILE, "P", P_LEAD)
    pace.registry.save(tmp_path / pace.VERDICT_FILE, "W", {"verdict": "LEAD: the next two weekends decide",
                                                           "end": "2026-11-05", "run_utc": "2026-11-13 17:28"})
    assert pace.main(["--db", str(db), "--config", str(tmp_path / "none.yaml")]) == 0
    out = capsys.readouterr().out
    assert "W (#156):" not in out and "WEEKEND:" not in out and "P (#157):" not in out
    assert "W: read (LEAD: the next two weekends decide)" in out and "/research paceconfirm" in out
