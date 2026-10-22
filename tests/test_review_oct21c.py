"""The seventh outside review (Oct 21, at 6d6d14f): the fixes its findings 1-4, 13 and 14 asked for, beyond the ones
test_review_oct21b.py's updated tests cover. The certification fails closed end to end: a history it can't trust, a
day still waiting for its scores or a test archived early never reads as GO."""

import json

import pytest

from memebot.config import Config
from memebot.portfolio.store import Store
from memebot.strategy import certify
from memebot.strategy.boost import FILL_MODEL, ShadowBook
from memebot.strategy.certify import (KV_KEY, LEDGER_AT_S, LEDGER_KEY, LIFETIME_FILE, HistoryError, day_name,
                                      ensure_test, lifetime, lines, policy_fingerprint, settle)

from .test_boost import NOW
from .test_certify_history_oct16 import DAY, cfg_all_hours, fill
from .test_report_audit_oct11 import shadow
from .test_review_oct21b import chain, engine, ledger, trigger

GO = "GO by this test (the current gate still decides)"


def go_book(tmp_path, days=30):
    """A book that passes every GO condition: 38 buys a day at +60%."""
    store = Store(str(tmp_path / "memebot.db"))
    book = ShadowBook(cfg_all_hours().strategies.boost, store)
    fill(book, DAY, days, lambda d: 60.0)
    for d in range(days):
        for k in range(30):
            book.trades.append(shadow(50_000 + d * 100 + k, DAY + d * 86400 + 12 * 3600 + k * 60, 60.0))
    book._persist(book.trades)
    return store, book


def test_a_history_it_cant_trust_says_stopped_in_place_of_go(tmp_path):
    store, book = go_book(tmp_path)
    store.kv_set(KV_KEY, {"j": 1, "start": DAY, "policy": "p"})
    now = DAY + 31 * 86400
    settle(store, book, now, store.kv_get(KV_KEY))                       # a GO stands on the written ledger
    assert lines(book, store, now)[0].endswith(GO)
    (tmp_path / LIFETIME_FILE).write_text("{not json")
    (tmp_path / "certify_tests.bak").write_text("{not json either")
    out = lines(book, store, now)
    assert out[0].endswith("STOPPED: the test's history can't be trusted")
    assert any(x.strip().startswith("STOPPED: the lifetime record") for x in out[1:])   # and why


def test_an_old_journal_with_a_bad_test_number_stops_it(tmp_path):
    old = Store(str(tmp_path / "memebot-old-1.db"))
    old.kv_set(KV_KEY, {"j": "four", "start": NOW, "policy": "p4"})
    old.conn.close()
    with pytest.raises(HistoryError, match="test number"):
        ensure_test(Store(str(tmp_path / "memebot.db")), "p1", NOW)


def test_an_old_journal_counts_even_beside_a_readable_lifetime_record(tmp_path):
    """A stale backup restored beside a fresh journal: the record says test 2, an old journal ran test 6."""
    old = Store(str(tmp_path / "memebot-old-1.db"))
    old.kv_set(KV_KEY, {"j": 6, "start": NOW, "policy": "p6"})
    old.conn.close()
    (tmp_path / LIFETIME_FILE).write_text(json.dumps({"tests": [{"j": 2, "start": NOW - 86400, "policy": "p2"}]}))
    assert ensure_test(Store(str(tmp_path / "memebot.db")), "p7", NOW)["j"] == 7


def test_a_day_still_waiting_for_its_scores_keeps_go_back(tmp_path, monkeypatch):
    store, book = go_book(tmp_path)
    store.kv_set(KV_KEY, {"j": 1, "start": DAY, "policy": "p"})
    now = DAY + 31 * 86400
    last = day_name(DAY + 29 * 86400)
    real = certify.scoring_pending
    monkeypatch.setattr(certify, "scoring_pending",
                        lambda b, t: day_name(t.entry_ts or t.ts) == last or real(b, t))
    out = lines(book, store, now)
    assert "some not settled yet" in out[0] and out[0].endswith("not yet")


def test_the_ledger_keeps_the_first_day_it_said_go_and_the_archive_its_whole_verdict(tmp_path):
    store, book = go_book(tmp_path)
    test = {"j": 1, "start": DAY, "policy": "p"}
    store.kv_set(KV_KEY, test)
    for d in range(1, 31):                                   # a day at a time, as the running bot writes them
        settle(store, book, DAY + d * 86400 + LEDGER_AT_S, test)
    assert store.kv_get(KV_KEY)["first_go"] == day_name(DAY + 26 * 86400)   # its 1,000th buy (38 a day)
    t2 = ensure_test(store, "q", DAY + 31 * 86400)           # the settings changed: it stops at day 30 of 90
    assert t2["j"] == 2
    [old] = [x for x in lifetime(store) if x["j"] == 1]
    f = old["final"]
    assert f["first_go"] == day_name(DAY + 26 * 86400) and f["days"] == 30
    assert f["complete"] is False and f["invalid"] is True and f["go_at_end"] is False   # never read as a full test
    assert f["recent_complete"] is False                     # its last 14 days at its end weren't all there


def test_the_engine_doesnt_write_an_old_tests_days_under_new_settings(tmp_path):
    from .test_boost import boost_engine

    eng = boost_engine([10.0] * 20)
    eng.store = Store(str(tmp_path / "j.db"))
    eng.shadow.store = eng.store
    start = DAY
    eng.store.kv_set(KV_KEY, {"j": 1, "start": start, "policy": "the old settings"})
    eng._certify_once(start + 3 * 86400 + LEDGER_AT_S)
    led = eng.store.kv_get(LEDGER_KEY)
    assert led is None or led["j"] != 1                      # test 1 stopped at its written days (none)
    assert eng.store.kv_get(KV_KEY)["j"] == 2
    assert eng.store.kv_get(KV_KEY)["policy"] == policy_fingerprint(eng.cfg, FILL_MODEL)


async def test_a_watch_seen_at_the_level_without_a_look_in_range_isnt_never_reached():
    """Finding 2: a coin at 85% whose looks all found it out of range (a spike, a fall back) did reach the level."""
    eng, clock = engine()
    eng.sol_price = 150.0
    eng._boost_pending_restored = True
    for mint, above in (("SPIKE", NOW - 300), ("LOW", None)):
        t, st = trigger(eng, mint, frac=0.80)
        st.decision = "waiting for 85%"
        eng._boost_pending[mint] = (t, st, NOW - 2 * 3600 - 1)
        eng._boost_seen[mint] = NOW - 10
        if above is not None:
            eng._boost_above[mint] = above
    await eng._boost_pending_check([], NOW)
    got = {t.mint: t.decision for t in eng.shadow.trades}
    assert got["SPIKE"] == "no look in range before the wait ran out" and got["LOW"] == "never reached 85%"
    from memebot.strategy.boost import decision_class

    assert decision_class(got["SPIKE"]) == "look"           # a coin the rule's look turned down, not a gate refusal


async def test_the_buy_keeps_each_of_its_clocks():
    """Finding 3: one decision time stood for the scan, the fresh read and the order."""
    eng, clock = engine()
    eng.sol_price = 150.0
    eng.pool_prices = chain({"C": 0.9})
    t, st = trigger(eng, "C")
    assert await eng._boost_buy(t, st, True, "", NOW) == 1
    f = st.features
    assert f["buy_decided_at"] == NOW and f["buy_submitted_at"] >= f["buy_decided_at"]
    [d] = [d for m, msg, d in ledger(eng) if m == "C" and msg == "decide"]
    assert d["scan_at"] <= d["validated_at"] <= d["submitted_at"] <= d["outcome_at"]


def test_an_empty_verdict_isnt_an_entry(tmp_path):
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "research"))
    import registry

    rec = tmp_path / "night_test_verdict.json"
    for bad in ({"night": {"verdict": ""}}, {"night": {"verdict": "  "}}, {"night": {"calls": []}}):
        rec.write_text(json.dumps(bad))
        with pytest.raises(registry.RegistryError):
            registry.first(rec, "night")
    rec.write_text(json.dumps({"night": {"verdict": "NO EDGE"}}))
    assert registry.first(rec, "night")["verdict"] == "NO EDGE"


def test_an_uptime_record_with_a_backwards_span_counts_nothing():
    """A clock stepped back wrote an "up" record ending before it began: no negative time off the window's total."""
    store = Store(":memory:")
    book = ShadowBook(Config().strategies.boost, store)
    now = NOW
    store.event("opp", "up", None, data={"v": 2, "stage": "up", "from": now - 600, "to": now, "ok_s": 600, "scans": 60},
                ts=now - 1)
    store.event("opp", "up", None, data={"v": 2, "stage": "up", "from": now - 100, "to": now - 700, "ok_s": 0,
                                         "scans": 0}, ts=now - 1)
    store.event("opp", "watch", "A", data={"v": 2, "stage": "watch"}, ts=now - 50)
    line = book.opportunity_line(now, days=600 / 86400)
    assert "scanner running 100% of the window, seeing coins 100%" in line


async def test_the_last_uptime_interval_is_written_at_a_clean_stop_and_failed_curve_reads_are_counted():
    """Finding 5: the interval since the last "up" record was lost at a stop, and a good list scan whose on-chain
    curve reads then failed counted as seeing coins with nothing said."""
    from memebot.constants import PUMP_GRADUATION_MCAP_SOL

    eng, clock = engine()
    eng.pool_prices = chain({}, fail=True)
    eng._opp_scan(NOW, "scans")
    eng._opp_scan(NOW + 10, "scans")
    await eng._scan_curves([{"mint": "NEW", "market_cap": 0.9 * PUMP_GRADUATION_MCAP_SOL}], NOW + 10)
    eng._opp_flush(NOW + 12)
    [up] = [d for m, msg, d in ledger(eng) if msg == "up"]
    assert (up["from"], up["to"], up["ok_s"], up["scans"], up["curve_failed"]) == (NOW, NOW + 10, 10.0, 2, 1)
    eng._opp_flush(NOW + 13)                                 # nothing since: nothing written
    assert sum(1 for _, msg, _ in ledger(eng) if msg == "up") == 1
