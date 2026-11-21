"""The eighth outside review (Oct 22, at 0a611f3): its counterexamples, each now handled."""

import json

import pytest

from memebot.config import Config
from memebot.portfolio.store import Store
from memebot.strategy.boost import DECISION_PATH_VERSION, FILL_MODEL, ShadowBook
from memebot.strategy.certify import (
    KV_KEY,
    LEDGER_AT_S,
    LEDGER_KEY,
    Cohort,
    day_name,
    ensure_test,
    go_check,
    lifetime,
    lines,
    policy_fingerprint,
    settle,
)

from .test_boost import NOW
from .test_certify_history_oct16 import DAY
from .test_review_oct21b import chain, engine, ledger, trigger
from .test_review_oct21c import go_book

# ---------------------------------------------------------------- 1, 3: the pass and the clocks

async def test_a_rule_refusal_from_the_caller_is_never_recorded_as_a_pass():
    """The small-buy climb, the skipped hours and a slow market reach the order as ok=False; the pass was recorded
    before they were read."""
    eng, _ = engine()
    eng.sol_price = 150.0
    eng.pool_prices = chain({"NIGHT": 0.9, "PAUSE": 0.9})
    t, night = trigger(eng, "NIGHT")
    await eng._boost_buy(t, night, False, "skipped hour (03 UTC)", NOW)
    t, paused = trigger(eng, "PAUSE")
    await eng._boost_buy(t, paused, False, "entries paused", NOW)
    assert night.decision == "skipped hour" and "rule_passes" not in night.features
    assert paused.decision == "paused" and paused.features["rule_passes"] == [NOW]   # an account refusal still counts


async def test_submitted_at_is_the_executors_call_and_only_when_an_order_went_out():
    eng, clock = engine(max_positions=3)
    eng.sol_price = 150.0
    eng.pool_prices = chain({"OUT": 0.9, "HELD": 0.9})
    eng.paused_strategies["boost"] = "test"                              # refused inside try_enter: nothing sent
    t, held = trigger(eng, "HELD")
    assert await eng._boost_buy(t, held, True, "", NOW) == 0
    eng.paused_strategies.pop("boost")
    t, out = trigger(eng, "OUT")
    assert await eng._boost_buy(t, out, True, "", NOW) == 1
    decide = {m: d for m, msg, d in ledger(eng) if msg == "decide"}
    assert "submitted_at" not in decide["HELD"] and "submitted_at" not in held.features["decision_clocks"]
    assert decide["OUT"]["submitted_at"] == NOW and out.features["buy_submitted_at"] == NOW
    c = out.features["decision_clocks"]
    assert c["scan_at"] <= c["validated_at"] <= c["submitted_at"] <= c["outcome_at"]


async def test_an_exception_in_the_order_still_leaves_its_answer_in_the_ledger():
    eng, _ = engine()
    eng.sol_price = 150.0
    eng.pool_prices = chain({"BOOM": 0.9})

    async def boom(sig):
        raise RuntimeError("executor down")
    eng.try_enter = boom
    t, st = trigger(eng, "BOOM")
    with pytest.raises(RuntimeError):
        await eng._boost_buy(t, st, True, "", NOW)
    [d] = [d for m, msg, d in ledger(eng) if m == "BOOM" and msg == "decide"]
    assert d["decision"].startswith("error: RuntimeError") and d["bought"] is False and "outcome_at" in d


async def test_the_clocks_never_run_backwards_when_the_wall_clock_steps_back():
    eng, clock = engine()
    eng.sol_price = 150.0
    eng.pool_prices = chain({"W": 0.9})
    t, st = trigger(eng, "W")
    clock.advance(-30)                                                   # the wall clock stepped back
    await eng._boost_buy(t, st, True, "", NOW)
    c = st.features["decision_clocks"]
    assert c["scan_at"] == NOW and c["validated_at"] >= NOW and c["outcome_at"] >= c["validated_at"]


# ---------------------------------------------------------------- 2: exactly one end

async def test_a_watch_the_ledger_already_ended_isnt_restored_after_a_crash():
    """The end was written, then the process died before the decision was saved: the watch still reads waiting."""
    eng, _ = engine()
    eng._opp("watch", "GONE", NOW - 600)
    eng._opp("end", "GONE", NOW - 300, why="graduated before 85%")
    t, st = trigger(eng, "GONE")
    st.ts, st.decision = NOW - 600, "waiting for 85%"
    eng._restore_watches(NOW)
    assert "GONE" not in eng._boost_pending and st.decision == "graduated before 85%"
    assert sum(1 for m, msg, _ in ledger(eng) if m == "GONE" and msg == "end") == 1


async def test_a_terminal_decision_whose_end_failed_gets_it_next_scan_or_at_the_restart():
    for restart in (False, True):
        eng, _ = engine()
        eng._opp("watch", "T", NOW - 600)
        t, st = trigger(eng, "T")
        st.ts = NOW - 600
        eng._boost_pending["T"] = (t, st, NOW - 600)
        real = eng.store.event

        def broken(*a, **k):
            raise OSError("disk full")
        eng.store.event = broken
        eng._drop_pending("T", st, "graduated before 85%")              # the end write fails; the decision is set
        eng.store.event = real
        assert st.decision == "graduated before 85%" and "watch_ended" not in st.features
        if restart:
            eng._ends_unwritten.clear()
            eng._restore_watches(NOW + 60)
        else:
            eng._retry_ends(NOW + 60)
        ends = [d for m, msg, d in ledger(eng) if m == "T" and msg == "end"]
        assert len(ends) == 1 and st.features["watch_ended"] == NOW + 60
        assert ends[0]["why"] == ("the watch's end was lost (graduated before 85%)" if restart
                                  else "graduated before 85%")


async def test_a_watch_whose_trade_is_no_longer_in_memory_still_gets_its_end():
    eng, _ = engine()
    eng._opp("watch", "OLDER", NOW - 40 * 86400)                         # past the shadow book's 30 days
    eng._restore_watches(NOW)
    [end] = [d for m, msg, d in ledger(eng) if m == "OLDER" and msg == "end"]
    assert end["why"] == "the watch's end was lost" and end["lost"] is True
    eng._restore_watches(NOW + 60)
    assert sum(1 for m, msg, _ in ledger(eng) if m == "OLDER" and msg == "end") == 1


async def test_a_slot_waits_next_look_survives_a_restart_and_a_passed_look_leaves_none():
    """The running loop schedules a slot-waiting coin's next look when a scan finds it out of range; a restart used
    to drop that and look at once, so it could buy earlier than the bot that never stopped."""
    eng, _ = engine()
    t, st = trigger(eng, "S")
    st.decision = "slots full"
    st.features.update(slot_wait_since=NOW - 120, above_at=NOW - 200)
    eng._set_due("S", st, NOW + 40)                                      # the running loop's own schedule
    assert st.features["look_due"] == NOW + 40
    eng._restore_watches(NOW)
    assert eng._boost_check_due["S"] == NOW + 40 and eng._boost_slot_wait["S"] == NOW - 120
    eng2, _ = engine()
    t, st2 = trigger(eng2, "P")
    st2.decision = "waiting for 85%"
    st2.features.update(above_at=NOW - 30)
    eng2._set_due("P", st2, NOW + 30)
    eng2._clear_due("P", st2)                                            # the look passed
    eng2._restore_watches(NOW)
    assert st2.features["look_due"] is None and "P" not in eng2._boost_check_due


async def test_a_watch_exactly_at_its_wait_is_still_watched_as_the_running_loop_does():
    eng, _ = engine()
    eng._opp("watch", "EDGE", NOW - 7200)
    t, st = trigger(eng, "EDGE")
    st.ts, st.decision = NOW - eng.cfg.strategies.boost.buy_wait_minutes * 60, "waiting for 85%"
    eng._restore_watches(NOW)                                            # the loop ends a watch only past its wait
    assert "EDGE" in eng._boost_pending


# ---------------------------------------------------------------- 4: certification

def test_the_start_doesnt_renew_an_expired_test_before_its_last_days_are_written(tmp_path):
    from .test_boost import boost_engine

    eng = boost_engine([10.0] * 20)
    eng.store = Store(str(tmp_path / "j.db"))
    eng.shadow.store = eng.store
    fp = policy_fingerprint(eng.cfg, FILL_MODEL)
    t = ensure_test(eng.store, fp, DAY)
    late = t["start"] + 100 * 86400                                      # long downtime past the 90 days and the wait
    eng._certify_once(late, write=False)                                 # what restore_state does at the start
    assert eng.store.kv_get(KV_KEY)["j"] == t["j"]                       # not renewed before settling
    eng._certify_after = late - 1
    eng._certify_once(late)                                              # the first pass that settles: then renewed
    assert eng.store.kv_get(KV_KEY)["j"] == t["j"] + 1
    [old] = [x for x in lifetime(eng.store) if x["j"] == t["j"]]
    assert old["final"]["days"] == 90 and old["final"]["complete"] is True   # every day settled first


def test_the_first_go_day_is_found_inside_a_catch_up(tmp_path):
    store, book = go_book(tmp_path)
    test = {"j": 1, "start": DAY, "policy": "p"}
    store.kv_set(KV_KEY, test)
    settle(store, book, DAY + 30 * 86400 + LEDGER_AT_S, test)          # thirty days written in one batch
    assert store.kv_get(KV_KEY)["first_go"] == day_name(DAY + 26 * 86400)   # not the batch's last day


def test_a_ledger_with_a_gap_stops_go(tmp_path):
    store, book = go_book(tmp_path)
    test = {"j": 1, "start": DAY, "policy": "p"}
    store.kv_set(KV_KEY, test)
    settle(store, book, DAY + 30 * 86400 + LEDGER_AT_S, test)
    assert lines(book, store, DAY + 31 * 86400)[0].endswith("GO by this test (the current gate still decides)")
    led = store.kv_get(LEDGER_KEY)
    del led["days"][5]                                                   # a day missing from the middle
    store.kv_set(LEDGER_KEY, led)
    out = lines(book, store, DAY + 31 * 86400)
    assert out[0].endswith("STOPPED: the test's history can't be trusted")
    assert any("where" in x and "was due" in x for x in out)


def test_a_day_past_the_budget_is_a_broken_bound():
    t = {"j": 1, "start": DAY}
    days = [Cohort(f"2026-10-{20 + i:02d}", 3, 0.5, 0, 0) for i in range(5)] + [Cohort("2026-10-25", 3, -9.0, 0, 0)]
    assert go_check(days, t, DAY + 7 * 86400)[1]["violations"] == 1


def test_every_exit_setting_is_in_the_fingerprint():
    a = Config()
    b = Config()
    b.exit_overrides.boost = {"sell_when_boost_done": False}
    c = Config()
    c.exit_overrides.boost = {"max_hold_hours": 12.0}
    fps = {policy_fingerprint(x, FILL_MODEL) for x in (a, b, c)}
    assert len(fps) == 3


def test_a_test_stopped_by_new_settings_names_the_days_it_never_settled(tmp_path):
    store = Store(str(tmp_path / "memebot.db"))
    t = ensure_test(store, "p1", DAY)
    store.kv_set(LEDGER_KEY, {"j": 1, "start": t["start"], "policy": "p1",
                              "days": [{**Cohort(day_name(t["start"] + i * 86400), 2, 0.1, 0, 0).__dict__}
                                       for i in range(10)]})
    ensure_test(store, "p2", t["start"] + 12 * 86400)
    [old] = [x for x in lifetime(store) if x["j"] == 1]
    f = old["final"]
    assert f["invalid"] is True and f["unsettled_from"] == day_name(t["start"] + 10 * 86400)
    assert f["unsettled_days"] == 80 and f["ledger_problem"] is None


# ---------------------------------------------------------------- 5: one verdict rule

def test_the_report_and_the_registry_read_records_by_the_same_rule(tmp_path):
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "research"))
    import registry

    from memebot.strategy.boost import NIGHT_RECORD

    store = Store(str(tmp_path / "j.db"))
    book = ShadowBook(Config().strategies.boost, store)
    rec = tmp_path / NIGHT_RECORD[0]
    for bad in ({"night": {"verdict": "NIGHTS PAY"}, "": {"verdict": "x"}},           # an entry with no test name
                {"night": {"verdict": "NIGHTS PAY"}, "E": {"calls": {"lead": ""}}},   # a call that says nothing
                {"night": {"verdict": "NIGHTS PAY"}, "M": {"calls": ["x"]}}):         # calls that aren't a dict
        rec.write_text(json.dumps(bad))
        assert book.verdict_kept(NIGHT_RECORD) is False
        with pytest.raises(registry.RegistryError):
            registry.read(rec)
    rec.write_text(json.dumps({"night": {"verdict": "NIGHTS PAY"}, "E": {"calls": {"lead": "no"}}}))
    assert book.verdict_kept(NIGHT_RECORD) is True and registry.first(rec, "E")["calls"] == {"lead": "no"}


# ---------------------------------------------------------------- 5, 6: uptime and the collector

async def test_an_uptime_record_whose_write_failed_is_written_at_the_next_flush():
    eng, _ = engine()
    eng._opp_scan(NOW, "scans")
    eng._opp_scan(NOW + 10, "scans")
    real = eng.store.event

    def broken(*a, **k):
        raise OSError("locked")
    eng.store.event = broken
    eng._opp_flush(NOW + 12)
    eng.store.event = real
    eng._opp_scan(NOW + 700, "scans")
    eng._opp_flush(NOW + 701)
    ups = [d for _, msg, d in ledger(eng) if msg == "up"]
    assert [(u["from"], u["to"]) for u in ups] == [(NOW, NOW + 10), (NOW + 700, NOW + 700)]


async def test_every_curve_that_didnt_answer_is_counted():
    from memebot.constants import PUMP_GRADUATION_MCAP_SOL

    eng, _ = engine()
    eng.pool_prices = chain({"A": 0.9})                                  # B and C don't come back
    eng._opp_scan(NOW, "scans")
    await eng._scan_curves([{"mint": m, "market_cap": 0.9 * PUMP_GRADUATION_MCAP_SOL} for m in "ABC"], NOW)
    assert eng._opp_up["curve_missing"] == 2 and "curve_failed" not in eng._opp_up


async def test_a_decision_path_that_keeps_failing_ends_as_an_explicit_incomplete_record():
    from memebot.strategy.boost import RETRY_AFTER_S, TAPE_TRIES

    from .test_report_audit_oct11 import shadow

    store = Store(":memory:")
    book = ShadowBook(Config().strategies.boost, store)
    t = shadow(1, NOW - 100, 5.0, decision="paused")
    t.no_entry, t.ret_pct, t.graduated_at = True, None, None
    t.features.update(rule_check="pass", rule_passes=[NOW])
    book.trades.append(t)

    class Api:
        async def graduated_at(self, mint):
            raise RuntimeError("429")

        async def trades_between(self, *a):
            return [], True

        async def get(self, *a, **k):
            return {}
    book._record_api = Api()
    now = NOW + 7200 + 720
    for _ in range(TAPE_TRIES):
        await book.decision_paths_once(now)
        now += RETRY_AFTER_S
    p = store.decision_path_get(t.mint)
    assert p["complete"] is False and "429" in p["failed"] and t.features["decision_path"] == DECISION_PATH_VERSION


async def test_a_raw_window_isnt_covered_by_a_non_answer_or_an_unreadable_trade():
    from memebot.strategy.boost import _raw_trades

    class Api:
        def __init__(self, d):
            self.d = d

        async def get(self, *a, **k):
            return self.d
    assert (await _raw_trades(Api({}), "M", NOW, NOW + 60))["covered"] is False          # no trades list at all
    assert (await _raw_trades(Api({"trades": []}), "M", NOW, NOW + 60))["covered"] is True   # an empty list is one
    bad = {"trades": [{"timestamp": "not a time"}], "pagination": {"hasMore": False}}
    r = await _raw_trades(Api(bad), "M", NOW, NOW + 60)
    assert r["covered"] is False and r["skipped"] == 1


