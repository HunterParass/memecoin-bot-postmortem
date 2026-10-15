"""research/pace_week_study.py (Ideas #156, #157, pre-registered Oct 15) runs once, on the home PC's journal: check its
plumbing and both verdicts on a made-up journal before the real one is read."""

import importlib.util
from datetime import datetime, timezone
from pathlib import Path

from memebot.config import Config
from memebot.portfolio.store import Store
from memebot.strategy.boost import ShadowBook

from .test_report_audit_oct11 import shadow

spec = importlib.util.spec_from_file_location("pace_week_study",
                                              Path(__file__).resolve().parent.parent / "research" / "pace_week_study.py")
study = importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)
study.DRAWS = 400                                  # the real run uses 5,000

DAY0 = datetime(2026, 10, 3, tzinfo=timezone.utc).timestamp()   # a Saturday
DAYS = 18
SLOW_HOURS = range(8, 14)


def journal(path, weekend_ret=None):
    """18 days: a launch a minute, 3 graduations an hour 08-14 UTC and 15 the rest of the day; two buys an hour 08-23
    (-20% in the slow hours, +10% otherwise, or `weekend_ret` on Sat/Sun) and a night buy the rule skips."""
    store = Store(str(path))
    store.conn.executemany("INSERT INTO launches(mint, creator, ts) VALUES (?,?,?)",
                           [(f"L{i}", "C", DAY0 + i * 60.0) for i in range(DAYS * 1440)])
    events = []
    for h in range(DAYS * 24):
        n = 3 if h % 24 in SLOW_HOURS else 15
        events += [(DAY0 + h * 3600 + (k + 0.5) * 3600 / n, "graduation", f"G{h}-{k}") for k in range(n)]
    store.conn.executemany("INSERT INTO events(ts, kind, mint) VALUES (?,?,?)", events)
    store.event("graduation", mint="G0-0", ts=DAY0 + 1)               # a repeat from the feed counts once
    book = ShadowBook(Config().strategies.boost, store)
    i = 0
    for d in range(DAYS):
        weekend = datetime.fromtimestamp(DAY0 + d * 86400, tz=timezone.utc).weekday() >= 5
        for h in range(8, 24):
            for s in (3540, 3570):
                ret = (weekend_ret if weekend and weekend_ret is not None
                       else -20.0 if h in SLOW_HOURS else 10.0)
                book.trades.append(shadow(i, DAY0 + d * 86400 + h * 3600 + s, ret, grad=ret > 0))
                i += 1
        book.trades.append(shadow(i, DAY0 + d * 86400 + 2 * 3600, -90.0, grad=False))   # 02:00: the night skip
        i += 1
    book._persist(book.trades)
    store.conn.commit()
    store.conn.close()


def test_the_study_reads_a_journal_and_finds_a_real_slow_hour_effect(tmp_path):
    db = tmp_path / "j.db"
    journal(db)
    buys, grads, launches, info = study.load(str(db), str(tmp_path / "none.yaml"))
    assert all(datetime.fromtimestamp(b["ts"], tz=timezone.utc).hour >= 8 for b in buys)     # no night buys
    assert len(launches) == DAYS * 1440
    rows = study.add_pace(buys, grads, launches)
    assert all(r["covered"] for r in rows if r["ts"] > DAY0 + 3600)
    slow = [r for r in rows if datetime.fromtimestamp(r["ts"], tz=timezone.utc).hour in SLOW_HOURS]
    assert {r["G"] for r in slow} <= {3, 4} and min(r["G"] for r in rows if r not in slow) >= 14
    verdict, lines = study.pace_test(rows)
    assert verdict.startswith("LEAD"), lines
    assert any("PRIMARY SLOW - REST: -30.0%" in x for x in lines)
    verdict, lines = study.week_test(buys)
    assert verdict == "NO" and "6 weekend days" in lines[0]


def test_no_pace_effect_and_a_weekend_effect(tmp_path):
    db = tmp_path / "j.db"
    journal(db, weekend_ret=-30.0)
    buys, grads, launches, info = study.load(str(db), str(tmp_path / "none.yaml"))
    for b in buys:                                   # no pace effect: every weekday buy makes the same
        if datetime.fromtimestamp(b["ts"], tz=timezone.utc).weekday() < 5:
            b["ret"] = 10.0
    verdict, lines = study.pace_test(study.add_pace(buys, grads, launches))
    assert verdict == "NO"
    verdict, lines = study.week_test(buys)
    assert verdict.startswith("LEAD"), lines
    assert study.week_test(buys[:200])[0] == "NOT ENOUGH YET"


def test_a_feed_gap_takes_the_hour_out():
    launches = [float(t) for t in range(0, 3600, 30)] + [float(t) for t in range(3900, 7200, 30)]   # 5 min down
    rows = study.add_pace([{"ts": 7200.0, "day": "d", "ret": 0.0, "grad": True},
                           {"ts": 3600.0, "day": "d", "ret": 0.0, "grad": True}], [], launches)
    assert not rows[0]["covered"] and rows[0]["gap"] == 300.0 and rows[1]["covered"]
    assert study.bottom_third([5, 1, 3, 3, 9, 7]) == 3
