"""Nov 26, the owner's yes (research/NOV30_READINESS.md): the days certification test 3 (5875f66c) wrote while the
shadow book scored nothing, Nov 21-26, are read as void: no buys, no result. The stored ledger stays as written; the
GO check, the verdict and the below-the-plan warning are computed without them; the extension voids the following
written days while they went out with unscored buys, and ends at the first one without. No other test is touched,
and the fingerprint doesn't move."""

import json
from dataclasses import asdict

import pytest

from memebot.config import Config
from memebot.portfolio.store import Store
from memebot.strategy import below_plan as bp
from memebot.strategy import certify, ledger_check
from memebot.strategy.boost import FILL_MODEL
from memebot.today import cert_word, health_lines

DAY = 86400.0
START = certify.day_start("2026-10-31")
TEST = {"j": 3, "start": START, "policy": "5875f66c"}
VOID = [f"2026-11-{d}" for d in range(21, 27)]
RES = 1.0046


def day(name, n=50, s=8.0, unresolved=0, capped=0):
    return certify.Cohort(name, n, s, capped, unresolved)


def dark(name):
    """A day written with every look buy unscored: 7 buys at -reserve, the rest turned away (certify.cohorts)."""
    return certify.Cohort(name, 7, -7 * RES, 33, 7)


def rows(last="2026-11-29", dark_days=VOID, extra=None):
    """Test 3's days Oct 31 to `last`: strong days, the outage's days dark, `extra` {day: Cohort} in place."""
    out, d = [], START
    while d <= certify.day_start(last):
        name = certify.day_name(d)
        out.append((extra or {}).get(name) or (dark(name) if name in dark_days else day(name)))
        d += DAY
    return out


def journal(days, test=TEST, path=":memory:"):
    store = Store(path)
    store.kv_set(certify.KV_KEY, test)
    store.kv_set(certify.LEDGER_KEY, {**test, "days": [asdict(c) for c in days]})
    return store


class Book:
    """A shadow book with no trades left to settle: every day the tests look at is in the ledger already."""

    trades: list = []
    costs = None

    def all_trades(self, since=None):
        return []

    def rule_skips(self, t):
        return False


def test_a_void_day_reads_as_a_day_without_buys():
    store = journal(rows())
    got = {c.day: c for c in certify.ledger(store, TEST)}
    assert len(got) == 30 and certify.voided(store, TEST) == VOID   # Oct 31 - Nov 29
    for name in VOID:
        assert got[name] == certify.Cohort(name, 0, 0.0, 0, 0, 0)
    assert got["2026-11-20"] == day("2026-11-20") and got["2026-11-27"] == day("2026-11-27")
    assert certify.void_note(store, TEST) == "6 days voided (scoring outage: 2026-11-21 to 2026-11-26)"
    assert certify.ledger_problem(store, TEST) is None   # still back to back from the start


def test_a_void_day_keeps_a_broken_bound():
    broken = certify.Cohort("2026-11-22", 7, -7 * RES, 33, 6, violations=1)
    got = {c.day: c for c in certify.ledger(journal(rows(extra={"2026-11-22": broken})), TEST)}
    assert got["2026-11-22"].n == 0 and got["2026-11-22"].violations == 1


def test_the_written_rows_stay_as_written_and_settle_appends_raw_rows():
    days = rows()
    store = journal(days)
    before = json.dumps(store.kv_get(certify.LEDGER_KEY)["days"], sort_keys=True)
    now = certify.day_start("2026-12-01") + certify.LEDGER_AT_S + 60   # Nov 30 is due
    assert certify.settle(store, Book(), now, dict(TEST)) == 1
    led = store.kv_get(certify.LEDGER_KEY)
    assert json.dumps(led["days"][:30], sort_keys=True) == before   # Nov 21-26 still dark, byte for byte
    assert [d["day"] for d in led["days"]][-1] == "2026-11-30" and led["days"][-1]["n"] == 0
    assert {d["day"]: d for d in led["days"]}["2026-11-23"] == asdict(dark("2026-11-23"))


def test_go_and_the_verdict_are_computed_without_them():
    """Strong days around six dark ones: as written they hold the score far under 240; void, it says GO."""
    days = rows()
    at = certify.day_start("2026-11-30") + certify.SETTLE_S + 3600
    assert not certify.go_check(days, TEST, at)[0]                       # the ledger as written
    store = journal(days)
    ok, d = certify.go_check(certify.ledger(store, TEST), TEST, at)
    assert ok and d["buys"] == 24 * 50 and d["active"] == 24 and d["recent_active"] == 22 and d["recent_complete"]
    out = certify.lines(Book(), store, at, fingerprint=TEST["policy"])
    assert cert_word(out) == "GO" and "24 of 14 days, 1200 of 1000 buys" in out[0]
    assert any("6 days voided (scoring outage: 2026-11-21 to 2026-11-26): read as days without buys" in x for x in out)
    # the same journal under another test's settings or number: no void, not GO
    for other in ({**TEST, "policy": "1eef0f8e"}, {**TEST, "j": 4}, {**TEST, "start": START + DAY}):
        o = journal(rows(), test=other)
        assert certify.voided(o, other) == [] and cert_word(certify.lines(Book(), o, at, other["policy"])) != "GO"


def test_the_warning_is_computed_without_them_and_so_is_an_archived_copy(monkeypatch):
    monkeypatch.setattr(bp, "G_TABLE", tuple(float(i) / 100 for i in range(121)))
    days = rows()
    kept = [c for c in days if c.day not in VOID and c.day >= bp.START]
    store = journal(days)
    voided, _ = bp.carried(store, TEST)
    assert bp.path([c for c in voided if c.day >= bp.START], RES)[0] == pytest.approx(bp.path(kept, RES)[0])
    assert bp.path([c for c in days if c.day >= bp.START], RES)[0] != pytest.approx(bp.path(kept, RES)[0])
    # test 4 under the same settings carries test 3's archived days into the warning (W2): voided there too
    t4 = {"j": 4, "start": certify.day_start("2026-11-30"), "policy": "5875f66c"}
    store.kv_set(f"{certify.LEDGER_KEY}_3", store.kv_get(certify.LEDGER_KEY))
    store.kv_set(certify.KV_KEY, t4)
    store.kv_set(certify.LEDGER_KEY, {**t4, "days": []})
    carried, start = bp.carried(store, t4)
    assert start == START and [c.n for c in carried if c.day in VOID] == [0] * 6


def test_the_extension_runs_while_written_days_had_unscored_buys_and_ends_for_good():
    unscored = {"2026-11-27": day("2026-11-27", unresolved=2), "2026-11-28": day("2026-11-28", unresolved=1),
                "2026-11-29": day("2026-11-29"), "2026-11-30": day("2026-11-30", unresolved=3)}
    store = journal(rows(last="2026-11-30", extra=unscored))
    assert certify.voided(store, TEST) == VOID + ["2026-11-27", "2026-11-28"]   # Nov 29 clean: over, Nov 30 counts
    got = {c.day: c for c in certify.ledger(store, TEST)}
    assert got["2026-11-28"].n == 0 and got["2026-11-30"] == unscored["2026-11-30"]
    assert certify.void_note(store, TEST) == "8 days voided (scoring outage: 2026-11-21 to 2026-11-28)"
    # a clean Nov 27 ends it at once; an unscored buy before Nov 27 (Nov 20) is no extension
    clean = journal(rows(extra={"2026-11-20": day("2026-11-20", unresolved=4)}))
    assert certify.voided(clean, TEST) == VOID
    # before Nov 26 is written, only the written days count
    assert certify.voided(journal(rows(last="2026-11-24")), TEST) == VOID[:4]


def test_a_straggler_every_day_stops_voiding_after_dec_3_and_the_days_after_it_count():
    """One trade still open at every write is ordinary (before the outage, doctor showed a few open at any time): the
    extension may not void test 3's days for ever. No day after 2026-12-03 is voided, whatever its row says."""
    straggler = {certify.day_name(certify.day_start("2026-11-27") + i * DAY):
                 day(certify.day_name(certify.day_start("2026-11-27") + i * DAY), unresolved=1) for i in range(14)}
    store = journal(rows(last="2026-12-10", extra=straggler))
    extended = [f"2026-11-{d}" for d in range(27, 31)] + [f"2026-12-0{d}" for d in range(1, 4)]
    assert certify.voided(store, TEST) == VOID + extended                  # Nov 27 - Dec 3: 7 days, then no more
    got = {c.day: c for c in certify.ledger(store, TEST)}
    assert got["2026-12-03"].n == 0
    for name in ("2026-12-04", "2026-12-05", "2026-12-10"):
        assert got[name] == straggler[name] and got[name].n == 50         # counted as written
    assert certify.void_note(store, TEST) == "13 days voided (scoring outage: 2026-11-21 to 2026-12-03)"
    at = certify.day_start("2026-12-11") + certify.SETTLE_S + 3600
    _, d = certify.go_check(certify.ledger(store, TEST), TEST, at)
    assert d["active"] == 41 - 13 and d["buys"] == 28 * 50                  # the test accrues days again


def test_doctor_and_today_say_how_many_days_are_voided_and_the_identity_still_matches(tmp_path):
    store = journal(rows(last="2026-11-26"), path=str(tmp_path / "memebot.db"))
    certify._write_lifetime(certify._lifetime_path(store), [dict(TEST, journal="memebot.db")])
    assert certify.lifetime(store, strict=True)[0]["policy"] == "5875f66c"
    ok, text = ledger_check.certification(store, TEST["policy"], START + 30 * DAY)
    assert ok is True and "27 days written; its identity matches the lifetime record" in text
    assert text.endswith("; 6 days voided (scoring outage: 2026-11-21 to 2026-11-26)")
    second = health_lines([(None, ok, text)], 60.0, "verdict: certification not yet (test 3), warning not fired")[1]
    assert "| cert test 3: 27 days, 6 voided" in second and len(second) <= 110
    # a test without voids reads as before
    plain = journal(rows(last="2026-11-10"), test={**TEST, "policy": "1eef0f8e"})
    ok, text = ledger_check.certification(plain, "1eef0f8e", START + 30 * DAY)
    assert "voided" not in text and "cert test 3: 11 days |" in health_lines([(None, ok, text)], 60.0)[1] + " |"


def test_the_fingerprint_does_not_move():
    assert certify.policy_fingerprint(Config(), FILL_MODEL) == "1eef0f8e"
