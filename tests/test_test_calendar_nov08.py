"""research/test_calendar_check.py (Nov 8): the counts-only calendar on a made-up journal, and the Nov 8 power script's
pieces. Nothing here opens the home PC's journal."""

import importlib.util
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from memebot.config import Config
from memebot.portfolio.store import Store
from memebot.strategy.boost import LEVELS_KEY, LEVELS_VERSION, ShadowBook

from .test_report_audit_oct11 import shadow

RESEARCH = Path(__file__).resolve().parent.parent / "research"
DAY = 86400.0


def _load(name: str, file: str):
    spec = importlib.util.spec_from_file_location(name, RESEARCH / file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


cal = _load("test_calendar_check_nov08", "test_calendar_check.py")
power = _load("test_calendar_power_nov08", "test_calendar_power_nov08.py")

START = datetime(2026, 10, 31, tzinfo=timezone.utc).timestamp()   # the chain era's first full day
NOW = START + 9 * DAY + 12 * 3600                                    # Nov 9, noon


def journal(path, days=9, a_day=8, nights=3, unscored_a_day=1):
    """`days` days from Oct 31 with the scanner up all day: `a_day` eligible daytime buys closed, `nights` night buys
    closed, `unscored_a_day` eligible buys that never got a result, every trigger stamped for the entry-level test with
    both alternatives settled, a pace record on each buy, the graduates table started, a certification test running."""
    store = Store(str(path))
    book = ShadowBook(Config().strategies.boost, store)
    i = 0
    for d in range(days):
        day0 = START + d * DAY
        store.conn.execute("INSERT INTO events(ts, kind, mint, message, data) VALUES (?,?,?,?,?)",
                           (day0, "opp", None, "up", json.dumps({"from": day0, "to": day0 + DAY, "ok_s": DAY - 60})))
        for k in range(a_day):
            t = shadow(i, day0 + 7 * 3600 + k * 1800, 5.0)
            t.entry_ts = t.ts + 60
            t.features.update({LEVELS_KEY: LEVELS_VERSION, "pace_v": 2, "pace_g": 30 if k % 2 else 60,
                               "pace_launches": 100, "pace_gap_s": 30.0, "tape_n_trades": 300, "tape_buyers": 150,
                               "crowd_buyers": 60, "farm_share": 2.0})
            t.variants = {"buy at 87.5%": {"ret": 1.0, "entry_frac": 0.875}, "buy at 90%": {"ret": None}}
            book.trades.append(t)
            i += 1
        for k in range(nights):
            t = shadow(i, day0 + 2 * 3600 + k * 600, -5.0, grad=False)
            t.entry_ts = t.ts + 60
            t.features.update({LEVELS_KEY: LEVELS_VERSION})
            t.variants = {"buy at 87.5%": {"ret": None}, "buy at 90%": {"ret": None}}
            book.trades.append(t)
            i += 1
        for k in range(unscored_a_day):                          # GeckoTerminal never answered: open for good
            t = shadow(i, day0 + 12 * 3600 + k * 60, 0.0)
            t.ret_pct, t.exit_ts, t.entry_ts = None, None, None
            t.features.update({LEVELS_KEY: LEVELS_VERSION})
            book.trades.append(t)
            i += 1
    book.trades.append(shadow(10**6, NOW - 3600, 1.0))            # the newest trigger
    book._persist(book.trades)
    store.graduate_put("G0", START + 3600, {"pool": "P"})
    store.kv_set("certify_test", {"j": 3, "start": START + 2 * DAY, "policy": "x"})
    store.kv_set("certify_ledger", {"j": 3, "start": START + 2 * DAY, "policy": "x", "days": [
        {"day": cal.day_of(START + (2 + n) * DAY), "n": a_day, "s": 0.1, "capped": 0, "unresolved": 1, "violations": 0}
        for n in range(5)]})
    store.conn.commit()
    store.conn.close()


def test_the_calendar_prints_counts_and_dates_but_no_result(tmp_path):
    db = tmp_path / "j.db"
    journal(db)
    cfg, store, book, tmp = cal.load(str(db), str(tmp_path / "none.yaml"))
    try:
        out = cal.lines(cfg, store, book, NOW)
    finally:
        store.conn.close()
    text = "\n".join(out)
    # no result anywhere: no signed percentage, no "a buy" average, no verdict word
    assert not re.search(r"[+-]\d+(\.\d+)?%", text), text
    assert not re.search(r"(PASS|HOLDS|WINS|THIRD SLOT|PARK|VERDICT|KEEP TWO)", text), text
    by = {line.split(":")[0].split(" (")[0]: line for line in out}
    # 9 days Oct 31 - Nov 8 settled; one never-scored eligible buy a day, the last two days' not yet 48 h old
    assert "9 shadow trades open 7+ h, 7 open 48+ h" in by["UNSCORED"]
    assert "7 of them the bot's look bought" in by["UNSCORED"]
    assert "9 qualifying nights of 20" in by["NIGHT"] and "reads about 2026-11-2" in by["NIGHT"]
    assert "unresolved 9 of 108 (8.3%, INSUFFICIENT at this share" in by["NIGHT"]
    assert "9 covered days of 20" in by["P FORWARD"] and "9 with both SLOW" in by["P FORWARD"]
    assert "9 counting days of 20" in by["SLOTS"] and "81 eligible buys in them, 9 unresolved" in by["SLOTS"]
    assert "8 counting days of 28" in by["LEVELS"] and "72 daytime triggers of 6000" in by["LEVELS"]
    assert "INSUFFICIENT at this share" in by["LEVELS"]          # 1 of 9 daytime triggers a day never scored: 11%
    assert "0 give-ups of 400 from 2026-10-31" in by["GIVE-UPS"] and "7 eligible buys unscored" in by["GIVE-UPS"]
    assert "99 closed rule buys of 1200" in by["T AND M"] and "tapes 72 of 108" in by["T AND M"]
    assert "(on hold until ~90%)" in by["T AND M"]                # the night buys carry no tape in this journal
    assert "72 of 82 eligible buys carry its three features" in by["C"]
    assert "5 days written from 2026-11-02, 5 active, 40 buys of 1000" in by["CERTIFICATION test 3"]
    assert "5 counted as total losses for good" in by["CERTIFICATION test 3"]


def test_the_unresolved_share_flags_insufficient_only_over_5_percent(tmp_path):
    db = tmp_path / "j.db"
    journal(db, unscored_a_day=0)
    cfg, store, book, tmp = cal.load(str(db), str(tmp_path / "none.yaml"))
    try:
        text = "\n".join(cal.lines(cfg, store, book, NOW))
    finally:
        store.conn.close()
    assert "INSUFFICIENT at this share" not in text
    assert "0 shadow trades open 7+ h" in text


def test_when_projects_from_the_rate():
    now = datetime(2026, 11, 9, 12, tzinfo=timezone.utc).timestamp()
    assert cal.when(10, 20, 2.0, now, 0) == "2026-11-14"
    assert cal.when(20, 20, 0.0, now) == "reached"
    assert cal.when(1, 20, 0.0, now) == "never at this rate"
    times = [now - k * 3600 for k in range(1, 24 * 8)]          # every hour of the last 8 days
    assert cal.rate_of(times, now) == 24.0                      # the last 7 full days hold 168 of them


def test_unscored_buys_bias_the_below_plan_warning_toward_firing():
    """An eligible buy never scored counts -1.0046 stakes for good: at one a day of average coins the warning fires
    inside four months with the plan true (it promises at most 5% ever), at one a day of dead coins it doesn't."""
    bias, day, g = power.unscored(61, 1.0, 0.0)
    assert abs(bias - 1.0046) < 1e-9 and day is not None and day < 120
    _, day_dead, _ = power.unscored(61, 1.0, -0.8)
    assert day_dead is None or day_dead > 365
    assert power.unscored(61, 0.0, 0.0)[1] is None                # no bias, no false warning on the mean path


def test_the_slot_window_reads_like_the_slot_test():
    import random

    pool = [{"tod": 8 * 3600 + k * 600, "hold": 1800.0, "grad_after": 600.0, "ret": 10.0, "grad": True}
            for k in range(60)]
    rng = random.Random(1)
    # every buy makes +10%: a third slot's extra buys are all gains, so the window reads THIRD SLOT
    assert power.slot_window(pool, 20, 61, 0.0, rng, 200) == "THIRD SLOT"
    # every buy loses: KEEP TWO
    assert power.slot_window(pool, 20, 61, -20.0, rng, 200) == "KEEP TWO"
