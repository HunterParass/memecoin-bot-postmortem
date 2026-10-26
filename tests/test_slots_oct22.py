"""The coins a third BOOST slot would take (the owner's question, Oct 22; Ideas #344): the report's slot line, and the
registered 2-vs-3 replay, research/slot_test.py."""

import importlib.util
import json
from pathlib import Path

from memebot.config import Config
from memebot.portfolio.store import Store
from memebot.strategy.boost import SLOT_RECORD, SLOT_WINDOW_START, ShadowBook, slot_replay

from .test_report_audit_oct11 import shadow

spec = importlib.util.spec_from_file_location("slot_test",
                                              Path(__file__).resolve().parent.parent / "research" / "slot_test.py")
stest = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stest)
stest.DRAWS = 400


def buy(i, at, hold, ret=10.0, grad=True):
    t = shadow(i, at, ret, grad=grad, exit_after=hold)
    t.entry_ts = at
    t.real, t.ret_book = ret, ret
    return t


def test_each_buy_holds_its_slot_from_its_buy_to_its_sale():
    a, b, c, d = buy(1, 0, 100), buy(2, 10, 40), buy(3, 20, 10), buy(4, 60, 10)
    names = {n: [t.mint for t in slot_replay([d, c, b, a], n, 1e9)] for n in (1, 2, 3, None)}
    assert names[1] == ["M1"]                                  # a holds its slot to 100
    assert names[2] == ["M1", "M2", "M4"]                      # c finds both held at 20; d comes after b sold at 50
    assert names[3] == ["M1", "M2", "M3", "M4"] == names[None]


def test_the_report_shows_the_counts_and_hides_the_windows_extra_buys_until_the_test_reads(tmp_path):
    store = Store(str(tmp_path / "memebot.db"))
    book = ShadowBook(Config().strategies.boost, store)
    t0 = SLOT_WINDOW_START + 86400
    book.trades = [buy(1, t0, 3000), buy(2, t0 + 10, 3000), buy(3, t0 + 20, 3000, ret=-70.0, grad=False)]
    now = t0 + 4000
    line = book.slot_line(now)
    assert "bought a day with 1 1.0, 2 (now) 2.0, 3 3.0, no limit 3.0" in line   # under a day of data: one day
    assert "a third slot adds 1" in line and "results hidden until it reads them" in line and "avg" not in line
    (tmp_path / SLOT_RECORD[0]).write_text(json.dumps({"slots": {"verdict": "KEEP TWO", "window": "x",
                                                                 "run_utc": "2026-11-20 10:00"}}))
    line = book.slot_line(now)
    assert "hidden" not in line and "avg -70.0%" in line and "1 never graduated" in line


def test_the_counting_days_need_12_hours_of_scanning_and_run_on_to_20():
    day = stest.day_of
    up = {day(stest.START + i * 86400): 86400.0 for i in range(40)}
    up[day(stest.START + 3 * 86400)] = 6 * 3600.0                     # down most of the day
    days, out = stest.counting_days(up, stest.START + 40 * 86400)
    assert len(days) == 27 and out == [day(stest.START + 3 * 86400)]  # the 28 days to Nov 20, one left out
    for i in range(10):
        up[day(stest.START + i * 86400)] = 0.0                       # the PC was off for the first ten days
    days, out = stest.counting_days(up, stest.START + 40 * 86400)
    assert len(days) == 20 and days[-1] == day(stest.START + 29 * 86400)   # runs on past Nov 20 to 20 days


def test_the_verdicts():
    days = [stest.day_of(stest.START + i * 86400) for i in range(20)]
    rest = [stest.day_of(stest.START + i * 86400) for i in range(20, 28)]   # left out: the PC was down

    def rows(extra_ret):
        out = []
        for i, d in enumerate(days):
            at = stest.START + i * 86400 + 3600
            out += [buy(10 * i, at, 3000), buy(10 * i + 1, at + 10, 3000), buy(10 * i + 2, at + 20, 3000,
                                                                            ret=extra_ret(i))]
        return out
    v, lines = stest.slot_test(rows(lambda i: 30.0), 0, days, rest, stest.START + 30 * 86400)
    assert v.startswith("THIRD SLOT") and "3 slots minus 2: +6.00 stakes" in "\n".join(lines)
    v, _ = stest.slot_test(rows(lambda i: -10.0), 0, days, rest, stest.START + 30 * 86400)
    assert v == "KEEP TWO"
    v, _ = stest.slot_test(rows(lambda i: 400.0 if i == 0 else -5.0), 0, days, rest, stest.START + 30 * 86400)
    assert v.startswith("INCONCLUSIVE")                              # one big day: positive, interval through 0
    v, _ = stest.slot_test(rows(lambda i: 30.0), 0, days[:19], rest + days[19:], stest.START + 30 * 86400)
    assert v == "INSUFFICIENT"
    v, _ = stest.slot_test(rows(lambda i: 30.0), 10, days, rest, stest.START + 30 * 86400)
    assert v == "INSUFFICIENT"                                       # 10 of 70 buys without a result
    v, lines = stest.slot_test(rows(lambda i: 30.0), 0, days, [], stest.START + 30 * 86400)
    assert v == "INSUFFICIENT" and "20 of its 28 days" in "\n".join(lines)   # 20 counting days, the window not over
