"""The buy level (the owner, Oct 26: "a better number could be like 87.2%"; Ideas #347): the finer entry-level shadow
variants, what they cost, the certification's fingerprint, and the registered test research/entry_level_test.py on
synthetic data."""

import importlib.util
import json
from dataclasses import asdict
from pathlib import Path

import pytest

from memebot.config import Config, ShadowVariant, _default_variants
from memebot.portfolio.store import Store
from memebot.risk.costs import CostModel
from memebot.strategy.boost import (
    ENTRY_RECORD,
    ENTRY_TEST_LEVELS,
    FILL_MODEL,
    GRAD_PRICE_SOL,
    LEVELS_KEY,
    LEVELS_VERSION,
    ShadowBook,
    records_entry_test,
)
from memebot.strategy.certify import policy_fingerprint

from .test_boost import NOW, FakeSwapApi, trig
from .test_report_audit_oct11 import shadow

spec = importlib.util.spec_from_file_location(
    "entry_level_test", Path(__file__).resolve().parent.parent / "research" / "entry_level_test.py")
etest = importlib.util.module_from_spec(spec)
spec.loader.exec_module(etest)
etest.DRAWS = 400

A87, A90 = "buy at 87.5%", "buy at 90%"
NEW = ("buy at 87.5%", "buy at 92.5%")
DAY = 86400.0
T0 = etest.NOT_BEFORE + 2 * DAY          # Oct 29 00:00 UTC


def side(ret, grad=True, ef=0.88, tg=60.0):
    return {"ret": ret, "entry_frac": ef, "to_grad_s": tg, "grad": grad}


NONE = {"ret": None}


# --- the variants and the certification --------------------------------------------------------------------------

def test_shadow_variants_are_not_in_the_certifications_fingerprint():
    cfg = Config()
    fp = policy_fingerprint(cfg, FILL_MODEL)
    old = {k: v for k, v in _default_variants().items() if k not in NEW}   # the 16 before this update
    for variants in ({}, old, {"buy at 86%": ShadowVariant(entry_frac=0.86)}):
        cfg.strategies.boost.shadow_variants = variants
        assert policy_fingerprint(cfg, FILL_MODEL) == fp                      # same test number with or without them
    cfg.strategies.boost.buy_frac = 0.875                          # what a WINS verdict proposes: a new test
    assert policy_fingerprint(cfg, FILL_MODEL) != fp


def test_the_defaults_record_the_registered_levels_as_registered():
    v = Config().strategies.boost.shadow_variants
    assert v[A87] == ShadowVariant(entry_frac=0.875) and v["buy at 92.5%"] == ShadowVariant(entry_frac=0.925)
    assert v["buy at 80%"] == ShadowVariant(entry_frac=0.8) and v[A90] == ShadowVariant(entry_frac=0.9)
    assert etest.ALTS == ENTRY_TEST_LEVELS and (etest.VERDICT_FILE, etest.TEST) == ENTRY_RECORD
    assert etest.Q_LO == pytest.approx(0.0125) and etest.Q_HI == pytest.approx(0.9875)   # 95% for the two together
    cfg = Config().strategies.boost
    assert records_entry_test(cfg)
    cfg.shadow_variants[A90] = ShadowVariant(entry_frac=0.9, stop_pct=30)    # changed: not the registered level
    assert not records_entry_test(cfg)


def climb():
    """A coin seen at 62% that closes minutes at 86, 88, 92 and 95% and graduates 30 s into the 95% minute."""
    gp = GRAD_PRICE_SOL
    rows = [(NOW + 60, .62 * gp, .80 * gp, .62 * gp, .80 * gp), (NOW + 120, .80 * gp, .87 * gp, .80 * gp, .86 * gp),
            (NOW + 180, .86 * gp, .90 * gp, .86 * gp, .88 * gp), (NOW + 240, .88 * gp, .93 * gp, .88 * gp, .92 * gp),
            (NOW + 300, .92 * gp, .99 * gp, .92 * gp, .95 * gp)]
    rows += [(NOW + 360 + 60 * i, 1.2 * gp, 1.3 * gp, 1.1 * gp, 1.2 * gp) for i in range(15)]
    return FakeSwapApi(grad=NOW + 330, rows=rows)


async def test_the_new_levels_cost_no_lookups_and_keep_where_they_bought():
    calls = {}
    for label, variants in (("old", {k: v for k, v in _default_variants().items() if k not in NEW}),
                            ("new", _default_variants())):
        cfg = Config().strategies.boost
        cfg.shadow_variants = variants
        api = climb()
        book = ShadowBook(cfg, Store(":memory:"), api, CostModel(Config().execution), stop_pct=100.0,
                          exit_after_s=300.0, curve_time_stop_s=7200.0)
        st = book.record(trig("L1"), traded=False)
        assert await book.resolve_once(NOW + 3000) == 1
        await book.resolve_once(NOW + 3100)
        calls[label] = api.calls
        assert (st.features.get(LEVELS_KEY) == LEVELS_VERSION) is (label == "new")   # stamped only with both levels
    assert calls["new"] == calls["old"]                       # the same candles serve every variant: no extra requests
    v = st.variants
    assert st.entry_ts == NOW + 180 and st.ret_pct is not None                       # 85%: after the 86% close
    assert v[A87]["entry_frac"] == pytest.approx(0.88) and v[A87]["to_grad_s"] == pytest.approx(90.0)
    assert v[A90]["entry_frac"] == pytest.approx(0.92) and v[A90]["to_grad_s"] == pytest.approx(30.0)
    assert v["buy at 92.5%"]["ret"] is None and "entry_frac" not in v["buy at 92.5%"]   # no minute closed there in time
    assert "entry_frac" not in v["stop -30%"]                                        # other variants as before


def test_the_report_hides_the_two_registered_rows_until_the_test_reads(tmp_path):
    cfg = Config().strategies.boost
    cfg.shadow_variants = {"buy at 80%": ShadowVariant(entry_frac=0.8), A87: ShadowVariant(entry_frac=0.875),
                           A90: ShadowVariant(entry_frac=0.9)}
    book = ShadowBook(cfg, Store(str(tmp_path / "memebot.db")))
    for i in range(60):
        t = shadow(i, T0 + 12 * 3600 + i * 60, 10.0)
        t.variants = {n: {"ret": 12.0, "reason": "sold into BOOST", "grad": True} for n in cfg.shadow_variants}
        book.trades.append(t)
    now = T0 + DAY
    text = "\n".join(book.variant_lines(now))
    assert "buy at 80%" in text and "vs current +2.0" in text                        # the neighbours stay visible
    for n in (A87, A90):
        line = next(x for x in text.splitlines() if n in x)
        assert "hidden until research/entry_level_test.py reads" in line and "vs current" not in line
    (tmp_path / ENTRY_RECORD[0]).write_text(json.dumps({"entry_level": {"verdict": "KEEP 85%", "window": "x",
                                                                         "run_utc": "2026-12-01 10:00"}}))
    assert "hidden" not in "\n".join(book.variant_lines(now))


# --- the registered test ----------------------------------------------------------------------------------------

def test_the_window_starts_after_the_first_stamped_trigger_whatever_the_backfill():
    early = shadow(1, T0 - 5 * DAY, 10.0)          # replayed later under the new variants (backfill): no stamp
    early.variants = {n: {"ret": 1.0} for n in ENTRY_TEST_LEVELS}
    first = shadow(2, T0 + 13 * 3600, 10.0)
    first.features[LEVELS_KEY] = LEVELS_VERSION
    later = shadow(3, T0 + 2 * DAY, 10.0)
    later.features[LEVELS_KEY] = LEVELS_VERSION
    assert etest.window_start([early]) is None
    assert etest.window_start([early, later, first]) == T0 + DAY                   # the next UTC midnight
    old = shadow(4, NOW, 10.0)                                                       # September: never before Oct 27
    old.features[LEVELS_KEY] = LEVELS_VERSION
    assert etest.window_start([old]) == etest.NOT_BEFORE


def test_the_window_closes_at_28_counting_days_and_6000_triggers():
    day = etest.day_of
    up = {day(T0 + i * DAY): DAY for i in range(60)}
    up[day(T0 + 2 * DAY)] = 6 * 3600.0                                               # the PC was off most of a day
    per_day = {day(T0 + i * DAY): 200 for i in range(60)}
    days, out, reached = etest.close_window(T0, up, T0 + 60 * DAY, per_day)
    assert reached and out == [day(T0 + 2 * DAY)] and len(days) == 30               # 6,000 at the 30th counting day
    per_day = {d: 300 for d in per_day}
    days, _, reached = etest.close_window(T0, up, T0 + 60 * DAY, per_day)
    assert reached and len(days) == 28                                               # 28 days at least
    days, _, reached = etest.close_window(T0, up, T0 + 20 * DAY, per_day)
    assert not reached and len(days) == 19                                           # only days that ended


def test_a_buy_the_bots_look_could_not_make_counts_as_no_buy():
    assert etest.could_buy(side(10.0, tg=20.0)) and etest.could_buy(side(10.0, tg=None))   # never graduated: fine
    assert not etest.could_buy(side(10.0, tg=12.0))                                  # graduated during the look
    assert not etest.could_buy(side(10.0, ef=0.98))                                  # past the 97% cap
    assert etest.value(side(50.0, tg=5.0)) == 0.0 and etest.value(side(50.0, tg=5.0), rule=False) == 50.0
    assert etest.value(NONE) == 0.0


def rows_for(alt87, alt90, n_days=28, per_day=10, base=10.0):
    days = [etest.day_of(T0 + i * DAY) for i in range(n_days)]
    rows = []
    for i, d in enumerate(days):
        for j in range(per_day):
            rows.append((d, {etest.BASE: side(base, ef=0.86), A87: alt87(i, j), A90: alt90(i, j)}))
    return rows, days


def test_the_verdicts():
    same = lambda i, j: side(10.0)   # noqa: E731
    rows, days = rows_for(same, lambda i, j: side(30.0, ef=0.92))
    v, lines = etest.entry_test(rows, 0, days, [], True)
    assert v.startswith("90% WINS") and "buy_frac=0.9`" in v and "90% minus 85%: +20.00" in "\n".join(lines)
    rows, days = rows_for(lambda i, j: side(40.0), lambda i, j: side(30.0, ef=0.92))
    assert etest.entry_test(rows, 0, days, [], True)[0].startswith("87.5% WINS")   # both win: the higher mean
    rows, days = rows_for(lambda i, j: side(0.0), lambda i, j: NONE)
    assert etest.entry_test(rows, 0, days, [], True)[0].startswith("KEEP 85%")
    # one jackpot day: the mean is above 0, the interval isn't
    rows, days = rows_for(lambda i, j: side(1010.0 if (i, j) == (0, 0) else 9.0), lambda i, j: side(5.0))
    v, _ = etest.entry_test(rows, 0, days, [], True)
    assert v.startswith("INCONCLUSIVE")
    # a gain made only of coins that graduated during the look isn't one: it counts as no buy
    rows, days = rows_for(same, lambda i, j: side(60.0, ef=0.92, tg=8.0))
    v, lines = etest.entry_test(rows, 0, days, [], True)
    assert v.startswith("KEEP 85%") and "without the look rule +50.00" in "\n".join(lines)


def test_insufficient_until_the_window_closes_and_its_results_are_in():
    rows, days = rows_for(lambda i, j: side(30.0), lambda i, j: side(30.0))
    v, lines = etest.entry_test(rows, 0, days[:20], [], False)
    assert v == "INSUFFICIENT" and "20 counting days of 28" in "\n".join(lines) and "+" not in "\n".join(lines)
    v, _ = etest.entry_test(rows, 20, days, [], True)                               # 20 of 300 unresolved: over 5%
    assert v == "INSUFFICIENT"
    assert etest.entry_test(rows, 10, days, [], True)[0].startswith("87.5% WINS")  # 10 of 290: under 5%


def test_the_bonferroni_bar():
    # a plain 95% interval above 0 isn't enough: the corrected lower end decides
    assert etest.decide({A87: (0.4, -0.01), A90: (-0.3, -1.0)}).startswith("INCONCLUSIVE")
    assert etest.decide({A87: (0.4, 0.01), A90: (-0.3, -1.0)}).startswith("87.5% WINS")
    assert etest.decide({A87: (-0.1, -1.0), A90: (0.0, -1.0)}).startswith("KEEP 85%")


def write_journal(tmp_path, n_days=28, per_day=3, stamped=True):
    """A journal with stamped triggers from Oct 28 and the scanner up all day, and a config that points at it."""
    db = tmp_path / "memebot.db"
    store = Store(str(db))
    trades, k = [], 0
    first = shadow(k, etest.NOT_BEFORE + 13 * 3600, 10.0)     # Oct 27: stamps the start (Oct 28)
    trades.append(first)
    for i in range(1, n_days + 2):
        for j in range(per_day):
            k += 1
            t = shadow(k, etest.NOT_BEFORE + i * DAY + 12 * 3600 + j * 600, 10.0)
            t.variants = {A87: {"ret": 10.0, "reason": "sold into BOOST", "grad": True, "entry_frac": 0.88,
                                "to_grad_s": 60.0},
                          A90: {"ret": 25.0, "reason": "sold into BOOST", "grad": True, "entry_frac": 0.92,
                                "to_grad_s": 40.0}}
            trades.append(t)
    for t in trades:
        if stamped:
            t.features[LEVELS_KEY] = LEVELS_VERSION
    trades.append(shadow(k + 1, etest.NOT_BEFORE + (n_days + 3) * DAY, 10.0))   # the newest: the last days settled
    store.shadow_upsert([asdict(t) for t in trades])
    for i in range(n_days + 3):
        store.event("opp", "up", None, data={"from": etest.NOT_BEFORE + i * DAY, "ok_s": DAY},
                    ts=etest.NOT_BEFORE + i * DAY)
    store.conn.close()
    cfg = tmp_path / "config.yaml"
    cfg.write_text(f"storage:\n  db_path: {db.as_posix()}\n")
    return db, cfg


def test_read_once_on_a_journal(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(etest, "MIN_TRIGGERS", 60)
    _, cfg = write_journal(tmp_path, stamped=False)
    assert etest.main(["--config", str(cfg)]) == 0
    assert "no trigger recorded with the entry-level variants yet" in capsys.readouterr().out
    assert not (tmp_path / etest.VERDICT_FILE).exists()
    _, cfg = write_journal(tmp_path / "b")
    assert etest.main(["--config", str(cfg)]) == 0
    out = capsys.readouterr().out
    assert "window 2026-10-28 to 2026-11-24" in out and "90% WINS" in out and "84 triggers (0 unresolved" in out
    assert (tmp_path / "b" / etest.VERDICT_FILE).exists()
    assert etest.main(["--config", str(cfg)]) == 0
    assert capsys.readouterr().out.startswith("THE VERDICT (first decisive run")


def test_f_is_read_only_to_oct_16(tmp_path, capsys):
    cols = ["time_utc", "buy_time_utc", "reason", "ret_pct", "graduated", *etest.F_LEVELS.values()]
    lines = [",".join(cols)]
    for d in range(2, 17):
        for h in (8, 12, 16):
            lines.append(",".join([f"2026-10-{d:02d} {h:02d}:00:00", "", "sold into BOOST", "10.0", "True",
                                   "5.0", "6.0", "8.0", "12.0" if d % 2 else "no trade"]))
    lines.append(",".join(["2026-10-01 12:00:00", "", "sold into BOOST", "999.0", "True", "1", "1", "1", "1"]))
    lines.append(",".join(["2026-10-17 00:00:00", "", "sold into BOOST", "999.0", "True", "1", "1", "1", "1"]))
    path = tmp_path / "f.csv"
    path.write_text("\n".join(lines) + "\n")
    assert etest.explore_f(str(path)) == 0
    out = capsys.readouterr().out
    assert "(1 on or after 2026-10-17 left unread)" in out and "45 triggers on 15 days" in out   # Oct 2-16 only
    assert "90% minus 85%: -4.40 a trigger" in out and "80% minus 85%: -2.00 a trigger" in out   # (7 x 2 - 8 x 10) / 15
    assert "power:" in out
