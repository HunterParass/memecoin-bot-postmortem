"""The outside review of the pre-registrations (Oct 16), findings 4, 5, 7, 8 and 9: the export carries the buy's own
time and each variant's graduated-while-held; F reads the buy's hour, a closed window and the skip value over all buys;
V90 compares only triggers settled on both sides; P/W end where written, count whole weeks, and fix their forward
checks and their read-once record."""

import csv
import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from memebot.config import Config
from memebot.portfolio.store import Store
from memebot.strategy.boost import ShadowBook

from .test_report_audit_oct11 import shadow

RESEARCH = Path(__file__).resolve().parent.parent / "research"


def load_module(name):
    spec = importlib.util.spec_from_file_location(name, RESEARCH / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ng = load_module("nevergrad_entry_study")
pw = load_module("pace_week_study")
pw.DRAWS = 400

T0 = datetime(2026, 10, 12, tzinfo=timezone.utc).timestamp()


def stamp(ts):
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def test_the_export_carries_the_buy_time_and_each_variants_own_graduation(tmp_path):
    book = ShadowBook(Config().strategies.boost, Store(":memory:"))
    t = shadow(1, T0 + 5 * 3600 + 50 * 60, 20.0)                  # triggered 05:50, bought 06:10
    t.entry_ts = t.ts + 20 * 60
    t.variants = {"buy at 90%": {"ret": 31.0, "reason": "sold into BOOST", "grad": True}}
    u = shadow(2, T0 + 8 * 3600, 0.0)                             # never bought: no buy time
    u.ret_pct, u.exit_ts, u.no_entry = None, None, True
    u.variants = {"buy at 90%": {"ret": None, "reason": "never reached the entry level on the curve"}}
    book.trades += [t, u]
    out = tmp_path / "x.csv"
    book.export_csv(str(out))
    a, b = list(csv.DictReader(out.open(encoding="utf-8")))
    assert a["time_utc"].endswith("05:50:00") and a["buy_time_utc"].endswith("06:10:00")
    assert a["variant: buy at 90%"] == "31.0" and a["variant graduated: buy at 90%"] == "True"
    assert b["buy_time_utc"] == "" and b["variant: buy at 90%"] == "no trade" and b["variant graduated: buy at 90%"] == ""


def f_csv(path, rows):
    keys = ["mint", "time_utc", "bought_by_rule", "closed", "ret_pct", "graduated", "minutes_to_buy", "buy_time_utc",
            "policy_ret_pct", "hour", "tape_top1_share", "variant: buy at 90%", "variant graduated: buy at 90%"]
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, keys)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in keys})


def f_row(i, ts, ret=10.0, grad=True, bought="True", closed="True", **kw):
    return dict(mint=f"F{i}", time_utc=stamp(ts), bought_by_rule=bought, closed=closed,
                ret_pct="" if closed != "True" else ret, graduated=str(grad), minutes_to_buy=1.0,
                hour=datetime.fromtimestamp(ts, tz=timezone.utc).hour, **kw)


def test_f_reads_the_buy_hour_a_closed_window_and_counts_what_is_unresolved(tmp_path):
    rows = [f_row(i, T0 + i * 3600) for i in range(40)]
    rows[5].update(time_utc=stamp(T0 + 5 * 3600 + 50 * 60), minutes_to_buy=20.0, hour=5)   # bought at 06:10
    rows[3]["mint"] = "IN_S"                                                                 # S's own coin
    rows[7].update(bought_by_rule="", closed="False")                                        # not yet known
    rows[8].update(bought_by_rule="False", closed="False")                                   # never bought: not a buy
    p = tmp_path / "f.csv"
    f_csv(p, rows)
    counts = {}
    got = ng.shadow_rows(p, after=ng.S_LAST, until_end=True, skip_mints={"IN_S"}, counts=counts)
    mints = {r["mint"] for r in got}
    # the window stops 8 h before the newest trigger (row 39): rows 32-39 are out
    assert "F31" in mints and "F32" not in mints and "F3" not in mints and "F8" not in mints
    assert counts == {"window": 30, "unresolved": 1}
    r5 = next(r for r in got if r["mint"] == "F5")
    _, l4 = ng.lead_flag("L4", got)
    assert r5["bh"] == 6 and l4(r5) is False                     # the buy's hour, not the trigger's (05)
    assert ng.buy_hour({"bh": None, "f": {"hour": "3"}}) == 3    # a set without buy times keeps the trigger's
    # over 5% unresolved: F isn't read
    for r in rows[10:14]:
        r.update(closed="False")
    f_csv(p, rows)
    assert ng.run_f(p) == {"F": "not read"}


def test_the_skip_value_is_over_all_buys_and_fisher_over_the_ones_with_the_feature():
    rows = []
    for i in range(40):
        f = {"tape_top1_share": "0.2" if i < 10 else "0.01"} if i < 20 else {}
        rows.append({"ng": i < 5, "ret": -80.0 if i < 5 else 20.0, "ret_h": 0.0, "f": f, "bh": None})
    x = ng.read_lead("L1", rows, "X")
    assert x["n"] == 20 and x["a"] == 5 and x["b"] == 5                       # Fisher: the 20 with the feature
    assert x["v"] == pytest.approx(-(5 * -80.0 + 5 * 20.0) / 40)               # skip value: over all 40 buys


def test_v90_compares_only_triggers_settled_on_both_sides(tmp_path, capsys):
    rows = []
    for d in range(4):
        base = T0 + d * 86400 + 9 * 3600
        rows += [f_row(10 * d, base, ret=10.0, **{"variant: buy at 90%": 30.0, "variant graduated: buy at 90%": "True"}),
                 f_row(10 * d + 1, base + 600, bought="False", closed="False", **{"variant: buy at 90%": "no trade"}),
                 f_row(10 * d + 2, base + 1200, ret=-50.0, grad=False, **{"variant: buy at 90%": "no trade"}),
                 # the rule's result isn't in: left out, whatever the variant made
                 f_row(10 * d + 3, base + 1800, bought="", closed="False", **{"variant: buy at 90%": 500.0}),
                 # the variant isn't settled: left out, whatever the rule made
                 f_row(10 * d + 4, base + 2400, ret=-90.0, grad=False)]
    p = tmp_path / "v.csv"
    f_csv(p, rows)
    call = ng.variant_vs_rule(p, None, "F")
    out = capsys.readouterr().out
    assert "12 triggers with both sides settled, 8 left out" in out and call == "not read"   # 40% unresolved
    call = ng.variant_vs_rule(p, None, "S")
    out = capsys.readouterr().out
    # per day: rule +10 - 50 = -40, the variant +30: the difference +70 every day
    assert "rule 8 buys avg -20.0 sum -160" in out and "buy at 90% 4 buys avg +30.0 sum +120" in out
    assert "never graduated while held 0% of the 4 with the variant's own record" in out and "+70 points" in out


def pw_journal(path, days, unresolved=0, newest_open=False):
    store = Store(str(path))
    cfg = Config()
    cfg.strategies.boost.skip_hours_utc = []
    book = ShadowBook(cfg.strategies.boost, store)
    d0 = datetime(2026, 10, 5, tzinfo=timezone.utc).timestamp()   # a Monday
    i = 0
    for d in range(days):
        for h in (9, 13, 17, 21):
            wkend = datetime.fromtimestamp(d0 + d * 86400, tz=timezone.utc).weekday() >= 5
            book.trades.append(shadow(i, d0 + d * 86400 + h * 3600, -30.0 if wkend else 10.0))
            i += 1
    for k in range(unresolved):
        t = shadow(i + k, d0 + 86400 + 10 * 3600 + k * 60, 0.0)
        t.ret_pct, t.exit_ts = None, None
        book.trades.append(t)
    if newest_open:                                   # the journal's newest trade is still open
        t = shadow(10**6, d0 + days * 86400 + 20 * 3600, 0.0)
        t.ret_pct, t.exit_ts = None, None
        book.trades.append(t)
    book._persist(book.trades)
    store.conn.commit()
    store.conn.close()
    return d0


def test_pw_ends_6h_before_the_newest_trade_and_counts_the_unresolved(tmp_path):
    db = tmp_path / "j.db"
    d0 = pw_journal(db, 14, newest_open=True)
    buys, grads, launches, info = pw.load(str(db), str(tmp_path / "none.yaml"))
    # the newest trade (day 14, 20:00, open) sets the end: day 14 14:00, so all 14 days' closed buys are in
    assert info["end"] == pytest.approx(d0 + 14 * 86400 + 14 * 3600) and len(buys) == 14 * 4
    assert sum(info["sources"].values()) == len(buys) and info["unresolved"] == 0
    db2 = tmp_path / "k.db"
    pw_journal(db2, 14, unresolved=5)
    *_, info2 = pw.load(str(db2), str(tmp_path / "none.yaml"))
    assert info2["unresolved"] == 5


def test_w_counts_whole_weeks_only_and_its_forward_check_is_fixed(tmp_path):
    rows = []
    d0 = datetime(2026, 10, 5, tzinfo=timezone.utc).timestamp()   # Monday
    for d in range(21):
        ts = d0 + d * 86400 + 12 * 3600
        day = datetime.fromtimestamp(ts, tz=timezone.utc)
        if d < 7 and day.weekday() == 6:
            continue                                  # week 1 has no Sunday buys: not a whole week
        rows += [{"ts": ts, "day": day.strftime("%Y-%m-%d"), "ret": -30.0 if day.weekday() >= 5 else 10.0,
                  "grad": True}] * 3
    ws = pw.weeks(rows)
    assert [w["ok"] for w in ws.values()] == [False, True, True]
    verdict, lines = pw.week_test(rows)
    assert "worse on 2 of 2" in lines[-3] and verdict.startswith("NOT ENOUGH YET") is False
    # the forward check: the first two whole weeks from the date
    v, lines = pw.confirm_week(rows, d0 + 7 * 86400, d0 + 21 * 86400)
    assert v.startswith("HOLDS") and "the two weekends together: -30.0%" in lines[-1]
    assert pw.confirm_week(rows, d0 + 7 * 86400, d0 + 15 * 86400)[0] == "NOT YET"
    assert pw.confirm_week(rows[:0], d0, d0 + 29 * 86400)[0] == "NO"


def test_p_forward_check_reads_28_days_and_needs_its_interval_below_0():
    """AMENDED OCT 20 (research/power_study.py): one period of 28 days, and HOLDS also needs SLOW - REST's day-block
    90% interval below 0 (as written it held about a third of the time with no effect at all)."""
    start = datetime(2026, 11, 2, tzinfo=timezone.utc).timestamp()

    def rows(slow_ret, slow_days=range(28)):
        out = []
        for d in range(28):
            for h in (8, 11, 14, 17):
                out.append({"ts": start + d * 86400 + h * 3600, "day": f"d{d}", "covered": True, "G": 12,
                            "ret": 5.0, "grad": True})
            if d in slow_days:
                for h in (9, 10, 12):
                    out.append({"ts": start + d * 86400 + h * 3600, "day": f"d{d}", "covered": True, "G": 2,
                                "ret": slow_ret(d), "grad": True})
        return out
    v, lines = pw.confirm_pace(rows(lambda d: -20.0), 3, start, start + 40 * 86400)
    assert v.startswith("HOLDS") and "the 28 days from" in lines[0] and "trails the same day's REST on 28 of 28" in lines[3]
    assert pw.confirm_pace(rows(lambda d: -20.0), 3, start, start + 20 * 86400)[0] == "NOT YET"
    # worse on most days and on average, below 0: what used to hold. Two big days put the interval across 0: NO
    v, lines = pw.confirm_pace(rows(lambda d: 300.0 if d in (5, 19) else -30.0), 3, start, start + 40 * 86400)
    assert v == "NO" and "trails the same day's REST on 26 of 28" in lines[3], lines
    # AMENDED OCT 20 again (fifth review, Part B): SLOW trails REST everywhere, but on its own it doesn't lose
    # enough to show the skip pays (REST +5, SLOW about 0): HOLDS, no gain shown, the skip stays off
    v, lines = pw.confirm_pace(rows(lambda d: (-30.0, 0.0, 30.0)[d % 3] - 3.0), 3, start, start + 40 * 86400)
    assert v == "HOLDS, NO GAIN SHOWN: the skip stays off", lines
    assert "the skip's gain: SLOW's own mean -4.1%" in lines[-1] and lines[-1].endswith(": not below 0")
    # too few SLOW buys in the 28 days: NO, never a longer period
    v, lines = pw.confirm_pace(rows(lambda d: -20.0, slow_days=(0, 9, 18)), 3, start, start + 60 * 86400)
    assert v == "NO" and "9 SLOW (30 and 10 needed)" in lines[-1]


def test_pw_writes_each_verdict_once(tmp_path, capsys):
    db = tmp_path / "j.db"
    pw_journal(db, 8)
    args = ["--db", str(db), "--config", str(tmp_path / "none.yaml")]
    pw.main(args)
    assert not (tmp_path / pw.VERDICT_FILE).exists()  # neither decided yet: nothing kept, run again later
    db.unlink()
    pw_journal(db, 22)
    pw.main(args)
    rec = json.loads((tmp_path / pw.VERDICT_FILE).read_text())
    assert "W" in rec
    capsys.readouterr()
    pw.main(args)
    out = capsys.readouterr().out
    assert "THE W VERDICT (first decisive run" in out
    # Nov 13 (display only, EXPOSURE_LOG): a read discovery isn't printed again, "reported only" or otherwise
    assert "W: read (" in out and "W (#156):" not in out
