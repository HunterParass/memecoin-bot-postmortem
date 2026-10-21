"""research/night_test.py (#285's one pre-registered test, written out Oct 16): its plumbing and every verdict on a
made-up journal before the real one is read."""

import importlib.util
import json
from pathlib import Path

from memebot.config import Config
from memebot.portfolio.store import Store
from memebot.strategy.boost import ShadowBook

from .test_report_audit_oct11 import shadow

spec = importlib.util.spec_from_file_location("night_test",
                                              Path(__file__).resolve().parent.parent / "research" / "night_test.py")
nt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(nt)
nt.DRAWS = 400

DAY0 = nt.START - 86400   # a day before the window: never read


def journal(path, days, night_ret, rest_ret=10.0, unresolved=0):
    store = Store(str(path))
    book = ShadowBook(Config().strategies.boost, store)
    i = 0
    for d in range(days + 1):
        for h in (1, 2, 3, 4, 9, 12, 15, 18):
            ret = night_ret(d, h) if h < 6 else rest_ret
            book.trades.append(shadow(i, DAY0 + d * 86400 + h * 3600, ret, grad=ret > 0))
            i += 1
    for k in range(unresolved):                         # rule buys whose outcome never came
        t = shadow(i + k, DAY0 + 86400 + 7 * 3600 + k * 60, 0.0)
        t.ret_pct, t.exit_ts = None, None
        book.trades.append(t)
    book.trades.append(shadow(10**6, DAY0 + (days + 1) * 86400 + 7 * 3600, 5.0))   # the newest trade
    book._persist(book.trades)
    store.conn.commit()
    store.conn.close()


def run(tmp_path, *a, **kw):
    db = tmp_path / "j.db"
    journal(db, *a, **kw)
    rows, unresolved, src, newest = nt.load(str(db), str(tmp_path / "none.yaml"))
    assert all(r["ts"] >= nt.START for r in rows)          # the day before isn't a new night
    return nt.night_test(rows, unresolved), src


def test_losing_nights_pass_and_the_window_is_whole_new_days(tmp_path):
    (verdict, lines), src = run(tmp_path, 22, lambda d, h: -30.0)
    assert verdict.startswith("PASS"), lines
    assert "22 qualifying nights" in lines[0] and "on 22 of 22 nights" in lines[1]
    assert sum(src.values()) == 22 * 8


def test_only_nights_shown_to_pay_turn_the_skip_off_and_the_rest_is_inconclusive(tmp_path):
    """AMENDED OCT 20 (fifth review, Part B): FAIL turned the skip off whenever PASS failed, though not showing that
    nights lose isn't showing that they pay. Three outcomes now."""
    (verdict, lines), _ = run(tmp_path, 22, lambda d, h: 10.0)
    assert verdict.startswith("NIGHTS PAY") and "skip_hours_utc=[]" in verdict
    # medians below on most nights and a negative mean, but four jackpot nights put the interval across 0: that
    # used to FAIL and turn the skip off
    (verdict, lines), _ = run(tmp_path / "b", 22, lambda d, h: 300.0 if d in (3, 8, 13, 18) and h == 1 else -20.0)
    assert verdict.startswith("INCONCLUSIVE: the night skip stays on"), lines
    assert lines[1].endswith(": yes") and lines[2].endswith(": below 0") and lines[3].endswith(": not below 0")
    # nights that swing around 0 (a losing night, then a winning one): not a reason to drop the skip either
    (verdict, lines), _ = run(tmp_path / "c", 22, lambda d, h: -25.0 if d % 2 else 20.0)
    assert verdict.startswith("INCONCLUSIVE"), lines


def test_too_few_nights_or_missing_outcomes_are_insufficient_not_a_fail(tmp_path):
    (verdict, lines), _ = run(tmp_path, 18, lambda d, h: -30.0)
    assert verdict == "INSUFFICIENT" and "18 qualifying nights" in lines[0] and "20 needed" in lines[0]
    (verdict, lines), _ = run(tmp_path / "u", 22, lambda d, h: -30.0, unresolved=10)
    assert verdict == "INSUFFICIENT" and "have no result yet" in lines[-1]


def test_the_first_decisive_run_is_the_verdict(tmp_path, capsys):
    db = tmp_path / "j.db"
    journal(db, 6, lambda d, h: -30.0)
    args = ["--db", str(db), "--config", str(tmp_path / "none.yaml")]
    assert nt.main(args) == 0 and not (tmp_path / nt.VERDICT_FILE).exists()       # insufficient: nothing kept
    db.unlink()
    journal(db, 22, lambda d, h: -30.0)
    nt.main(args)
    first = json.loads((tmp_path / nt.VERDICT_FILE).read_text())["night"]   # the shared registry (Oct 20)
    assert first["verdict"].startswith("PASS") and first["window"] == "2026-10-17 to 2026-11-07"
    capsys.readouterr()
    nt.main(args)
    out = capsys.readouterr().out
    assert out.startswith("THE VERDICT (first decisive run") and "(after the verdict: not a decision)" in out


def test_the_window_starts_oct_17_after_every_night_f_had_read():
    """AMENDED OCT 21 (fifth review, Part A, finding 2): the Oct 16 read of F reported its nights through Oct 16."""
    assert nt.day_of(nt.START) == "2026-10-17"
