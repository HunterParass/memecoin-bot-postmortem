"""The ninth outside review (Oct 22, at aa4d6ae): its counterexamples, each now handled."""

import pytest

from memebot.config import Config
from memebot.portfolio.store import Store
from memebot.strategy.boost import DECISION_PATH_VERSION, ShadowBook
from memebot.strategy.certify import (KV_KEY, LEDGER_AT_S, LEDGER_KEY, Cohort, HistoryError, day_name, ensure_test,
                                      first_go_day, ledger_problem, lifetime, lines, settle)

from .test_boost import NOW
from .test_certify_history_oct16 import DAY
from .test_report_audit_oct11 import shadow
from .test_review_oct21b import chain, engine, ledger, trigger
from .test_review_oct21c import go_book


def broken_store(eng, fails: int):
    """The journal's next `fails` event writes fail."""
    real = eng.store.event
    left = {"n": fails}

    def event(*a, **k):
        if left["n"] > 0:
            left["n"] -= 1
            raise OSError("locked")
        return real(*a, **k)
    eng.store.event = event


# ---------------------------------------------------------------- watch ends

async def test_two_failed_end_writes_in_a_row_dont_break_the_next_scan():
    """The retry added retried=True; a second failure kept it in the data, and the third try passed it twice."""
    eng, _ = engine()
    eng._opp("watch", "T", NOW - 600)
    t, st = trigger(eng, "T")
    st.ts = NOW - 600
    eng._boost_pending["T"] = (t, st, NOW - 600)
    broken_store(eng, 2)
    eng._drop_pending("T", st, "graduated before 85%")                  # fails
    eng._retry_ends(NOW + 10)                                            # fails again
    eng._retry_ends(NOW + 20)                                            # writes it
    eng._pending_chain_at = 1e18
    await eng._boost_pending_check([], NOW + 30)                         # the scan isn't stopped by it
    ends = [d for m, msg, d in ledger(eng) if m == "T" and msg == "end"]
    assert len(ends) == 1 and ends[0]["retried"] is True and st.features["watch_ended"] == NOW + 20


async def test_an_unreadable_ledger_never_leads_to_a_second_end():
    """An end was written, the trade's mark wasn't, and at the restart the ledger read failed: it read as no end."""
    eng, _ = engine()
    eng._opp("watch", "E", NOW - 3 * 3600)
    eng._opp("end", "E", NOW - 2 * 3600, why="never reached 85%")
    t, st = trigger(eng, "E")
    st.ts, st.decision = NOW - 3 * 3600, "waiting for 85%"
    real = eng.store.query

    def query(sql, args):
        if "message = 'end'" in sql or "IN ('watch', 'end')" in sql:
            raise OSError("locked")
        return real(sql, args)
    eng.store.query = query
    eng._restore_watches(NOW)
    assert "watch_ended" not in st.features and eng._reconcile_due        # can't tell: nothing done, tried again
    eng.store.query = real
    eng._retry_ends(NOW + 60)
    assert sum(1 for m, msg, _ in ledger(eng) if m == "E" and msg == "end") == 1
    assert not eng._reconcile_due


async def test_every_watch_without_an_end_gets_one_not_only_a_mints_latest():
    eng, _ = engine()
    eng._opp("watch", "TWICE", NOW - 5 * 3600)                           # no end: lost
    eng._opp("watch", "TWICE", NOW - 3 * 3600)
    eng._opp("end", "TWICE", NOW - 2 * 3600, why="decided")
    eng._reconcile_ends(NOW)
    ends = [d for m, msg, d in ledger(eng) if m == "TWICE" and msg == "end"]
    assert len(ends) == 2 and ends[1]["lost"] is True


# ---------------------------------------------------------------- the pass and the clocks

async def test_a_paused_account_doesnt_hide_the_night_skip():
    eng, clock = engine()
    eng.sol_price = 150.0
    eng.pool_prices = chain({"N": 0.9})
    eng.cfg.strategies.boost.skip_hours_utc = [int(NOW % 86400 // 3600)]
    eng.manual_pause = True
    ok, why = eng._boost_can_buy(NOW)
    assert not ok and why.startswith("skipped hour")                    # the rule's answer, not the account's
    t, st = trigger(eng, "N")
    await eng._boost_buy(t, st, ok, why, NOW)
    assert st.decision == "skipped hour" and "rule_passes" not in st.features


async def test_a_buy_that_raises_after_its_order_went_out_keeps_its_send_time():
    eng, _ = engine()
    eng.sol_price = 150.0
    eng.pool_prices = chain({"X": 0.9})

    async def sent_then_failed(sig):
        eng._buy_sent_at[sig.mint] = NOW + 1                             # the executor was called
        raise RuntimeError("journal locked after the fill")
    eng.try_enter = sent_then_failed
    t, st = trigger(eng, "X")
    with pytest.raises(RuntimeError):
        await eng._boost_buy(t, st, True, "", NOW)
    [d] = [d for m, msg, d in ledger(eng) if m == "X" and msg == "decide"]
    assert d["submitted_at"] == NOW + 1 and d["decision"].startswith("error")


# ---------------------------------------------------------------- certification identity

def test_a_stale_journal_cant_carry_on_a_spent_test(tmp_path):
    store = Store(str(tmp_path / "memebot.db"))
    t1 = ensure_test(store, "p1", DAY)
    later = DAY + 86400 + 3600                                           # test 1 has started
    ensure_test(store, "p2", later)                                      # test 2; test 1 closed
    store.kv_set(KV_KEY, t1)                                             # an old journal restored over it
    with pytest.raises(HistoryError, match="reached test 2"):
        ensure_test(store, "p1", later + 60)
    assert ensure_test(store, "p3", later + 60)["j"] == 3                # renewing it spends a new number: fine
    out = lines(ShadowBook(Config().strategies.boost, store), store, later + 60)
    assert not out[0].endswith("GO by this test (the current gate still decides)")


def test_a_test_closed_in_the_record_cant_keep_running(tmp_path):
    store = Store(str(tmp_path / "memebot.db"))
    t = ensure_test(store, "p1", DAY)
    import json
    rec = json.loads((tmp_path / "certify_tests.json").read_text())
    rec["tests"][0]["final"] = {"days": 0}
    (tmp_path / "certify_tests.json").write_text(json.dumps(rec))
    (tmp_path / "certify_tests.bak").write_text(json.dumps(rec))
    with pytest.raises(HistoryError, match="closed in the lifetime record"):
        ensure_test(store, "p1", DAY + 60)
    assert t["j"] == 1


def test_a_ledger_of_another_test_or_other_settings_is_a_problem(tmp_path):
    store = Store(str(tmp_path / "memebot.db"))
    test = {"j": 2, "start": DAY, "policy": "p"}
    store.kv_set(LEDGER_KEY, {"j": 2, "start": DAY, "policy": "q", "days": []})
    assert "other settings" in ledger_problem(store, test)
    store.kv_set(LEDGER_KEY, {"j": 3, "start": DAY + 86400, "policy": "p", "days": []})
    assert "test 3's" in ledger_problem(store, test)
    store.kv_set(LEDGER_KEY, {"j": 1, "start": DAY - 90 * 86400, "policy": "p0", "days": []})
    assert ledger_problem(store, test) is None                           # the one before: not yet replaced


def test_go_needs_the_ledger_not_days_only_the_report_computed(tmp_path):
    """With the ledger lost, the report recomputed every day from the trades and could say GO on them."""
    store, book = go_book(tmp_path)
    store.kv_set(KV_KEY, {"j": 1, "start": DAY, "policy": "p"})
    out = lines(book, store, DAY + 33 * 86400)
    assert out[0].endswith("not yet") and any("aren't in the ledger yet" in x for x in out)


def test_the_first_go_day_comes_from_the_ledger_even_after_a_crash(tmp_path):
    store, book = go_book(tmp_path)
    test = {"j": 1, "start": DAY, "policy": "p"}
    store.kv_set(KV_KEY, test)
    settle(store, book, DAY + 30 * 86400 + LEDGER_AT_S, test)
    t = store.kv_get(KV_KEY)
    t.pop("first_go")                                                    # lost: a crash between the two writes
    store.kv_set(KV_KEY, t)
    days = [Cohort(**d) for d in store.kv_get(LEDGER_KEY)["days"]]
    assert first_go_day(days, t) == day_name(DAY + 26 * 86400)
    ensure_test(store, "q", DAY + 31 * 86400)
    [old] = [x for x in lifetime(store) if x["j"] == 1]
    assert old["final"]["first_go"] == day_name(DAY + 26 * 86400)


def test_an_archive_counts_a_gap_inside_the_ledger_as_unsettled(tmp_path):
    store = Store(str(tmp_path / "memebot.db"))
    t = ensure_test(store, "p1", DAY)
    days = [Cohort(day_name(t["start"] + i * 86400), 2, 0.1, 0, 0).__dict__ for i in range(90) if i != 40]
    store.kv_set(LEDGER_KEY, {"j": 1, "start": t["start"], "policy": "p1", "days": days})
    ensure_test(store, "p2", t["start"] + 95 * 86400)
    [old] = [x for x in lifetime(store) if x["j"] == 1]
    f = old["final"]
    assert f["complete"] is False and f["unsettled_days"] == 1
    assert f["unsettled_from"] == day_name(t["start"] + 40 * 86400) and f["ledger_problem"]


# ---------------------------------------------------------------- the collector

async def test_the_shared_reader_isnt_complete_on_a_non_answer_or_an_unreadable_trade():
    from memebot.data.pumpfun import PumpSwapApi

    api = PumpSwapApi()
    for answer in ({}, {"trades": None}, {"trades": [{"timestamp": "bad"}], "pagination": {"hasMore": False}}):
        async def get(path, params=None, _a=answer):
            return _a
        api.get = get
        rows, complete = await api.trades_between("M", None, NOW)
        assert complete is False
    await api.close()


async def test_a_raw_trade_without_its_transaction_isnt_read_as_complete():
    from memebot.strategy.boost import _raw_trades

    class Api:
        async def get(self, *a, **k):
            return {"trades": [{"timestamp": "2026-10-22T00:00:30Z", "slotIndexId": "0004536118590007410000",
                                "type": "buy", "amountSol": "0.5", "baseAmount": "1", "priceSol": "0.00000004"}],
                    "pagination": {"hasMore": False}}
    r = await _raw_trades(Api(), "M", 0, 2e9)
    assert r["covered"] is False and r["skipped"] == 1
    assert (await _raw_trades(type("A", (), {"get": staticmethod(lambda *a, **k: _none())})(), "M", 0, 1))[
        "covered"] is False


async def _none():
    return {"trades": None}


async def test_a_window_with_no_price_isnt_complete_and_old_records_are_collected_again():
    from .test_review_oct21b import _pump_api

    store = Store(":memory:")
    book = ShadowBook(Config().strategies.boost, store)
    t = shadow(1, NOW - 100, 5.0, decision="paused")
    t.no_entry, t.ret_pct, t.graduated_at = True, None, None
    t.features.update(rule_check="pass", rule_passes=[NOW], decision_path=2, decision_path_tries=3)  # an old v2
    book.trades.append(t)
    api = _pump_api(NOW + 400)

    async def empty(mint, since, before, pages):
        return [], True                                                  # "covered", but no price at all
    api.trades_between = empty
    book._record_api = api
    assert await book.decision_paths_once(NOW + 7200 + 720) == 1         # a v2 record is taken again under v3
    p = store.decision_path_get(t.mint)
    assert p["v"] == DECISION_PATH_VERSION and p["complete"] is False


async def test_the_windows_follow_the_bots_own_buy_not_the_replays():
    from .test_review_oct21b import _pump_api

    store = Store(":memory:")
    book = ShadowBook(Config().strategies.boost, store)
    t = shadow(1, NOW - 100, 5.0)
    t.entry_ts = NOW - 50                                                # the replay's entry
    t.graduated_at = None
    t.features.update(rule_check="pass", rule_passes=[NOW], buy_submitted_at=NOW + 600)   # bought after a slot wait
    book.trades.append(t)
    book._record_api = _pump_api(None)
    assert await book.decision_paths_once(NOW + 600 + 7200 + 720) == 1
    p = store.decision_path_get(t.mint)
    assert p["bot_entry_at"] == NOW + 600 and p["replay_entry_ts"] == NOW - 50
    assert p["windows"]["entry"]["to"] == NOW + 600 + 900 and p["windows"]["stop"]["to"] == NOW + 600 + 7200 + 180
    raw = store.decision_raw_get(t.mint)["windows"]
    assert raw["stop"]["from"] == NOW + 600 + 7200 - 30


def test_a_settings_change_before_a_tests_first_day_keeps_its_number(tmp_path):
    """Oct 22 smoke run: changed settings on update day burned test 1 though it had seen nothing (the bar went from
    40 to 120). A test that hasn't started is replaced under the same number; once it has, a new one starts."""
    store = Store(str(tmp_path / "memebot.db"))
    t = ensure_test(store, "p1", DAY + 3600)                            # starts at the next midnight
    t2 = ensure_test(store, "p2", DAY + 7200)
    assert t2["j"] == 1 and t2["policy"] == "p2" and t2["replaced_before_start"] == ["p1"]
    assert [(x["j"], x["policy"]) for x in lifetime(store)] == [(1, "p2")]   # the record agrees: no stale test
    assert ensure_test(store, "p2", DAY + 86400 + 60) == t2             # the same test, running
    assert ensure_test(store, "p3", DAY + 86400 + 120)["j"] == 2        # started: a change spends the next number
    assert t["j"] == 1
