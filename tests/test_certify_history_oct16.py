"""The outside review of the pre-registrations (Oct 16), certification findings 1, 3, 6 and 10: the score runs over the
whole test, from a ledger of settled days that never changes; every rule buy counts whatever the paper bot decided;
the settings that set costs start a new test, the report checks them, and the test count survives a fresh journal;
one buy's worst case comes from the cost model, and a result past it blocks a GO."""

from datetime import datetime, timezone

import pytest

from memebot.config import Config
from memebot.portfolio.store import Store
from memebot.risk.costs import CostModel
from memebot.strategy.boost import FILL_MODEL, ShadowBook
from memebot.strategy.certify import (DEFAULT_RESERVE, KV_KEY, LEDGER_AT_S, LEDGER_KEY, LIFETIME_FILE, TEST_DAYS,
                                      cohorts, eligible, ensure_test, ledger, lines, policy_fingerprint, reserve,
                                      score, scored_days, settle)

from .test_report_audit_oct11 import shadow

DAY = datetime(2026, 10, 20, tzinfo=timezone.utc).timestamp()


def cfg_all_hours():
    cfg = Config()
    cfg.strategies.boost.skip_hours_utc = []
    return cfg


def fill(book, first_day, days, ret_of):
    """Eight buys a day from 08:00 UTC, each closing 400 s later at ret_of(day index)."""
    i = 0
    for d in range(days):
        for k in range(8):
            book.trades.append(shadow(10_000 + i, first_day + d * 86400 + 8 * 3600 + k * 600, ret_of(d)))
            i += 1
    book._persist(book.trades)


def test_the_score_covers_the_whole_test_not_the_30_days_in_memory(tmp_path):
    store = Store(str(tmp_path / "j.db"))
    cfg = cfg_all_hours()
    start = DAY - 60 * 86400                      # Aug 21: the first 30 days lost, the rest won
    fill(ShadowBook(cfg.strategies.boost, store), start, 60, lambda d: -60.0 if d < 30 else 20.0)
    book = ShadowBook(cfg.strategies.boost, store)  # memory keeps only the last 30 days
    assert len(book.trades) < 60 * 8
    test = {"j": 1, "start": start, "policy": "p"}
    now = DAY + 86400
    days, written = scored_days(book, store, test, now)
    assert written == 0 and len([c for c in days if c.n]) == 60
    whole = score(days)
    memory_only = score(cohorts(eligible(book, book.trades), book.result, now, start))
    assert whole < memory_only            # the old losing days still count
    store.kv_set(KV_KEY, test)
    assert f"score {whole:.2f}" in lines(book, store, now)[0]


def test_settled_days_are_written_once_and_never_change(tmp_path):
    store = Store(str(tmp_path / "j.db"))
    cfg = cfg_all_hours()
    book = ShadowBook(cfg.strategies.boost, store)
    fill(book, DAY, 3, lambda d: 10.0)
    test = {"j": 1, "start": DAY, "policy": "p"}
    # day 1 ended at DAY + 86400; it's written LEDGER_AT_S later, not before
    assert settle(store, book, DAY + 86400 + LEDGER_AT_S - 60, test) == 0
    assert settle(store, book, DAY + 3 * 86400 + LEDGER_AT_S, test) == 3
    assert settle(store, book, DAY + 3 * 86400 + LEDGER_AT_S + 600, test) == 0
    before = [c.s for c in ledger(store, test)]
    assert before == [pytest.approx(0.8)] * 3
    for t in book.trades:                 # a later rescoring can't touch a written day
        t.ret_pct = -50.0
    book._persist(book.trades)
    days, written = scored_days(book, store, test, DAY + 10 * 86400)
    assert written == 3 and [c.s for c in days[:3]] == before
    assert all(c.n == 0 for c in days[3:])    # days without buys are days too (score factor 1)
    store.kv_set(KV_KEY, test)
    assert "3 of 9 days written by the bot" in lines(book, store, DAY + 10 * 86400)[0]
    # a new test starts a new ledger
    assert ledger(store, {"j": 2, "start": DAY + 86400 * 5, "policy": "q"}) == []


def test_every_rule_buy_counts_whatever_the_paper_bot_decided(tmp_path):
    book = ShadowBook(cfg_all_hours().strategies.boost)
    won = shadow(1, DAY + 9 * 3600, 30.0)
    lost = shadow(2, DAY + 10 * 3600, 0.0, decision="slots full")   # the paper bot had no free slot
    lost.ret_pct, lost.exit_ts = None, None                          # ...and its outcome never came
    never = shadow(3, DAY + 11 * 3600, 0.0)
    never.ret_pct, never.exit_ts, never.no_entry = None, None, True  # the rule never bought it: not a buy
    late = shadow(4, DAY + 12 * 3600, 50.0, exit_after=30 * 3600)    # closed after the day's deadline
    trades = eligible(book, [won, lost, never, late])
    assert {t.mint for t in trades} == {"M1", "M2", "M4"}
    [c] = cohorts(trades, book.result, DAY + 2 * 86400, DAY)
    assert c.n == 3 and c.unresolved == 2 and c.s == pytest.approx(0.30 - 2 * DEFAULT_RESERVE)


def test_cost_settings_start_a_new_test_and_the_report_checks_todays_settings(tmp_path):
    cfg = Config()
    fp = policy_fingerprint(cfg, FILL_MODEL)
    for change in (lambda c: setattr(c.execution, "priority_fee_sol", 0.001),
                   lambda c: setattr(c.execution, "close_empty_accounts", False),
                   lambda c: setattr(c.strategies.boost, "entry_frac", 0.5),
                   lambda c: setattr(c.exit_overrides, "boost", {"boost_agent_deadline_s": 320.0})):
        c2 = Config()
        change(c2)
        assert policy_fingerprint(c2, FILL_MODEL) != fp
    store = Store(str(tmp_path / "j.db"))
    book = ShadowBook(cfg_all_hours().strategies.boost, store)
    fill(book, DAY, 20, lambda d: 40.0)
    store.kv_set(KV_KEY, {"j": 1, "start": DAY, "policy": fp})
    now = DAY + 21 * 86400
    settle(store, book, DAY + 5 * 86400, store.kv_get(KV_KEY))      # 4 days written before the change
    out = lines(book, store, now, "other123")
    assert "today's settings (other123) aren't the test's" in out[1] and out[0].endswith("not yet")
    assert "4 of 4 days written" in out[0]                           # the ledger only: no days scored on new settings
    out = lines(book, store, DAY + (TEST_DAYS + 2) * 86400, fp)
    assert any(f"ran its {TEST_DAYS} days" in x for x in out)


def test_the_test_count_survives_a_fresh_journal(tmp_path):
    a = Store(str(tmp_path / "memebot.db"))
    t1 = ensure_test(a, "p1", DAY)
    t2 = ensure_test(a, "p2", DAY + 86400 + 3600)                     # after test 1's first day began
    assert (t1["j"], t2["j"]) == (1, 2) and (tmp_path / LIFETIME_FILE).exists()
    b = Store(str(tmp_path / "memebot-fresh.db"))                     # `memebot new-journal`: same folder
    assert ensure_test(b, "p2", DAY + 7200)["j"] == 3
    # a journal from before the file: its test is recorded the next time the bot starts
    (tmp_path / LIFETIME_FILE).unlink()
    a.kv_set(KV_KEY, {"j": 5, "start": DAY, "policy": "p5"})
    assert ensure_test(a, "p5", DAY + 60)["j"] == 5
    assert ensure_test(b, "p9", DAY + 120)["j"] == 6


def test_one_buys_worst_case_comes_from_the_costs_and_a_result_past_it_blocks_go(tmp_path):
    cfg = cfg_all_hours()
    cfg.strategies.boost.shadow_size_sol = 0.01      # small trades: the fixed fees weigh more
    book = ShadowBook(cfg.strategies.boost, costs=CostModel(cfg.execution))
    worst = reserve(book)
    assert worst == pytest.approx(1 + (book.costs.fixed_pct + book.costs.extra_sell_pct) / 100) and worst > 1.01
    assert reserve(ShadowBook(cfg.strategies.boost)) == DEFAULT_RESERVE
    bad = shadow(1, DAY + 9 * 3600, -(worst * 100) - 5)
    [c] = cohorts([bad], book.result, DAY + 2 * 86400, DAY, res=worst)
    assert c.violations == 1
    store = Store(str(tmp_path / "j.db"))
    book = ShadowBook(cfg.strategies.boost, store, costs=CostModel(cfg.execution))
    fill(book, DAY, 30, lambda d: 60.0)
    book.trades[0].ret_pct = -(worst * 100) - 5
    book._persist(book.trades[:1])
    for d in range(30):                              # enough buys for the count
        for k in range(30):
            book.trades.append(shadow(50_000 + d * 100 + k, DAY + d * 86400 + 12 * 3600 + k * 60, 60.0))
    store.kv_set(KV_KEY, {"j": 1, "start": DAY, "policy": "p"})
    out = lines(book, store, DAY + 31 * 86400)
    assert out[0].endswith("not yet") and any("the loss bound broke" in x for x in out)
    book.trades[0].ret_pct = -90.0
    assert "aren't in the ledger yet" in " ".join(lines(book, store, DAY + 31 * 86400))   # not written: no GO
    settle(store, book, DAY + 31 * 86400, store.kv_get(KV_KEY))
    assert lines(book, store, DAY + 31 * 86400)[0].endswith("GO by this test (the current gate still decides)")


def test_the_engine_writes_the_ledger_after_its_start_grace(tmp_path):
    from .test_boost import boost_engine

    eng = boost_engine([10.0] * 20)
    eng.store = Store(str(tmp_path / "j.db"))
    eng.shadow.store = eng.store
    eng.restore_state()
    test = eng.store.kv_get(KV_KEY)
    assert test["policy"] == policy_fingerprint(eng.cfg, FILL_MODEL) and eng.store.kv_get(LEDGER_KEY) is None
    later = test["start"] + 3 * 86400 + LEDGER_AT_S
    eng._certify_once(later)
    assert [d["day"] for d in eng.store.kv_get(LEDGER_KEY)["days"]] == [
        datetime.fromtimestamp(test["start"] + i * 86400, tz=timezone.utc).strftime("%Y-%m-%d") for i in range(3)]
    eng._certify_after = later + 10**9               # inside the start grace: nothing written
    eng.store.kv_set(LEDGER_KEY, None)
    eng._certify_once(later)
    assert eng.store.kv_get(LEDGER_KEY) is None
