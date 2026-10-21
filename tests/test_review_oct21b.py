"""The sixth outside review's Part A (Oct 21, at 193259b): each finding checked and fixed."""

import json
import sys
from pathlib import Path

import pytest

from memebot.config import Config
from memebot.constants import PUMP_GRADUATION_MCAP_SOL, PUMP_TOTAL_SUPPLY_TOKENS
from memebot.data.pool_price import CurvePrice
from memebot.portfolio.store import Store
from memebot.strategy.boost import FILL_MODEL, NIGHT_RECORD, BoostTrigger, ShadowBook, bot_would_buy
from memebot.strategy.certify import (KV_KEY, LEDGER_KEY, LIFETIME_FILE, TEST_DAYS, Cohort, HistoryError, end_of,
                                      ensure_test, final_result, lifetime, lines, policy_fingerprint, settle)

from .test_boost import NOW
from .test_opportunity_ledger_oct20 import engine, ledger
from .test_report_audit_oct11 import shadow

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "research"))


def chain(fracs: dict, problems: dict | None = None, fail: bool = False):
    """A curve reader: each mint at its share of the graduation price, and its mint check's answer."""
    class Chain:
        async def curve_prices(self, mints):
            if fail:
                raise RuntimeError("rpc down")
            return {m: CurvePrice(fracs[m] * PUMP_GRADUATION_MCAP_SOL / PUMP_TOTAL_SUPPLY_TOKENS, 100.0, False)
                    for m in mints if m in fracs}

        async def mint_problems(self, mints):
            return {m: (problems or {}).get(m) for m in mints}
    return Chain()


def trigger(eng, mint, frac=0.88):
    t = BoostTrigger(mint, mint, NOW, frac * PUMP_GRADUATION_MCAP_SOL, frac, 0.0, NOW - 3600, 50.0)
    return t, eng.shadow.record(t, traded=False)


# ---------------------------------------------------------------- finding 1

async def test_an_account_refusal_counts_only_once_the_rule_passed_on_chain():
    """Finding 1: the account's refusals (paused, ...) came before the fresh on-chain read, so a coin the read would
    have refused (back under 85%, graduated, ...) still counted as one the rule buys."""
    eng, _ = engine()
    eng.sol_price = 150.0
    eng.pool_prices = chain({"UNDER": 0.80, "OK": 0.90})
    for mint in ("UNDER", "OK"):
        t, st = trigger(eng, mint)
        assert await eng._boost_buy(t, st, False, "entries paused", NOW) == 0
    under, ok = (next(x for x in eng.shadow.trades if x.mint == m) for m in ("UNDER", "OK"))
    assert under.decision == "back under 85% at the buy" and not bot_would_buy(under)   # the rule's answer first
    assert ok.decision == "paused" and ok.features["rule_check"] == "pass" and bot_would_buy(ok)
    decide = {m: d for m, msg, d in ledger(eng) if msg == "decide"}
    assert decide["UNDER"]["rule"] == "refused" and decide["OK"]["rule"] == "pass"
    assert decide["OK"]["decided_at"] == NOW and decide["OK"]["scan_at"] == NOW


async def test_a_coin_whose_curve_couldnt_be_read_is_unresolved_not_buyable():
    eng, _ = engine()
    eng.sol_price = 150.0
    eng.pool_prices = chain({}, fail=True)
    t, st = trigger(eng, "BLIND")
    await eng._boost_buy(t, st, False, "entries paused", NOW)
    assert st.decision == "paused" and st.features["rule_check"] == "unchecked" and not bot_would_buy(st)
    # and paper's own buy on the list's price (no on-chain reader) doesn't count either: live wouldn't have made it
    eng.pool_prices = None
    t2, st2 = trigger(eng, "LIST")
    assert await eng._boost_buy(t2, st2, True, "", NOW) == 1
    assert st2.decision == "bought" and st2.features["rule_check"] == "unchecked" and not bot_would_buy(st2)


async def test_paper_checks_the_mint_too_but_only_a_real_problem_refuses_it():
    eng, _ = engine(max_positions=3)
    eng.sol_price = 150.0
    eng.pool_prices = chain({"BAD": 0.9, "UNREAD": 0.9}, {"BAD": "freeze authority set", "UNREAD": "mint not read"})
    t, st = trigger(eng, "BAD")
    assert await eng._boost_buy(t, st, True, "", NOW) == 0 and st.decision == "unsafe mint"
    t, st = trigger(eng, "UNREAD")
    assert await eng._boost_buy(t, st, True, "", NOW) == 1           # the RPC's state, not the coin's: paper buys
    assert st.features["mint_check"] == "unread" and st.features["rule_check"] == "pass"


def test_old_trades_without_the_check_keep_their_class():
    t = shadow(1, NOW, 5.0, decision="slots full")
    assert "rule_check" not in t.features and bot_would_buy(t)


# ---------------------------------------------------------------- finding 2

def test_a_candle_scored_hybrid_counts_the_lower_of_its_two_scores():
    """Finding 2: the fixed sale stood in for a hybrid scored on candles as if it never flattered; a coin under 1.1x
    at g+30 that recovered by g+300 shows it can."""
    class Book:
        def result(self, t):
            return t.policy_ret_pct

    t = shadow(1, NOW, 30.0)
    t.policy_src, t.policy_ret_pct, t.tick_ret_pct = "candles", -12.0, 30.0
    assert final_result(Book(), t) == -12.0
    t.policy_ret_pct = 45.0
    assert final_result(Book(), t) == 30.0


# ---------------------------------------------------------------- finding 3

def test_p_needs_days_not_just_buys():
    """Finding 3: one day of 10 SLOW buys at -20% and 20 REST at +5% passed every condition."""
    import pace_week_study as pw

    start = 1_793_000_000.0 - 1_793_000_000.0 % 86400
    day = pw.day_of(start + 3600)
    rows = [{"ts": start + 3600 + i, "day": day, "covered": True, "G": 30 if i < 10 else 60,
             "ret": -20.0 if i < 10 else 5.0} for i in range(30)]
    v, out = pw.confirm_pace(rows, 40, start, start + 40 * 86400)
    assert v.startswith("NOT ENOUGH DAYS") and "1 covered days (20 needed), 1 with both" in out[-1]


# ---------------------------------------------------------------- finding 4

def test_a_damaged_lifetime_record_stops_the_test_instead_of_starting_over(tmp_path):
    store = Store(str(tmp_path / "memebot.db"))
    t = ensure_test(store, "p1", NOW)
    assert t["j"] == 1 and (tmp_path / LIFETIME_FILE).exists() and (tmp_path / "certify_tests.bak").exists()
    (tmp_path / LIFETIME_FILE).write_text("{not json")
    assert ensure_test(store, "p1", NOW + 60)["j"] == 1                  # the backup still knows
    (tmp_path / "certify_tests.bak").write_text(json.dumps({"tests": [{"j": None}]}))
    with pytest.raises(HistoryError):
        ensure_test(store, "p2", NOW + 120)
    assert lifetime(store) == []                                         # the report's own read doesn't raise


def test_a_lost_record_is_rebuilt_from_the_old_journals_beside_the_new_one(tmp_path):
    old = Store(str(tmp_path / "memebot.db"))
    old.kv_set(KV_KEY, {"j": 4, "start": NOW, "policy": "p4"})
    old.conn.close()
    (tmp_path / "memebot.db").rename(tmp_path / "memebot-old-20261021-0900.db")   # `memebot new-journal`
    fresh = Store(str(tmp_path / "memebot.db"))
    assert ensure_test(fresh, "p5", NOW)["j"] == 5                       # not test 1 again
    other = tmp_path / "solo"
    other.mkdir()
    assert ensure_test(Store(str(other / "memebot.db")), "p1", NOW)["j"] == 1   # a first install


def test_an_old_journal_that_cant_be_read_stops_it(tmp_path):
    (tmp_path / "memebot-old.db").write_text("not a database")
    with pytest.raises(HistoryError):
        ensure_test(Store(str(tmp_path / "memebot.db")), "p1", NOW)


# ---------------------------------------------------------------- finding 7

def test_a_test_at_its_end_waits_for_its_last_days_then_hands_on(tmp_path):
    """Finding 7: renewing at day 90 dropped the days still settling."""
    store = Store(str(tmp_path / "memebot.db"))
    t = ensure_test(store, "p1", NOW)
    end = end_of(t)
    days = [Cohort(f"d{i}", 3, 0.5, 0, 0) for i in range(TEST_DAYS - 1)]
    store.kv_set(LEDGER_KEY, {"j": 1, "start": t["start"], "policy": "p1",
                              "days": [{**c.__dict__, "day": f"2026-{i // 28 + 1:02d}-{i % 28 + 1:02d}"}
                                       for i, c in enumerate(days)]})
    assert ensure_test(store, "p1", end + 3600) == t                     # its last day hasn't settled: still test 1
    t2 = ensure_test(store, "p1", end + 60 * 3600)                       # waited as long as a day can be held
    assert t2["j"] == 2 and t2["start"] == end                           # back to back, from the old test's end
    assert store.kv_get(f"{LEDGER_KEY}_1")["j"] == 1                     # the old ledger kept
    [old] = [x for x in lifetime(store) if x["j"] == 1]
    assert old["final"]["days"] == TEST_DAYS - 1 and old["final"]["complete"] is False


def test_go_reads_the_calendars_last_14_days_not_the_last_active_ones(tmp_path):
    from .test_certify_history_oct16 import cfg_all_hours, fill

    cfg = cfg_all_hours()
    store = Store(str(tmp_path / "j.db"))
    book = ShadowBook(cfg.strategies.boost, store)
    fp = policy_fingerprint(cfg, FILL_MODEL)
    day0 = NOW - NOW % 86400
    fill(book, day0, 20, lambda d: 40.0)                                 # 20 good days, then the PC is off
    store.kv_set(KV_KEY, {"j": 1, "start": day0, "policy": fp})
    now = day0 + 40 * 86400
    settle(store, book, now, store.kv_get(KV_KEY))
    out = lines(book, store, now, fp)
    assert "the last 14 calendar days +0.0 stakes on 0 days with buys (10 needed)" in out[0]
    assert out[0].endswith("not yet")


# ---------------------------------------------------------------- finding 8

def test_a_null_verdict_isnt_read_as_unread(tmp_path):
    import registry

    rec = tmp_path / "night_test_verdict.json"
    rec.write_text(json.dumps({"night": None}))
    with pytest.raises(registry.RegistryError):
        registry.first(rec, "night")
    rec.unlink()
    rec.with_suffix(".log").write_text(json.dumps({"night": {"verdict": "x"}}) + "\n")   # not [test, entry]
    with pytest.raises(registry.RegistryError):
        registry.read(rec)
    rec.with_suffix(".log").write_text(json.dumps(["night", None]) + "\n")
    with pytest.raises(registry.RegistryError):
        registry.read(rec)
    # the report keeps the night's coins hidden while the record is broken
    store = Store(str(tmp_path / "j.db"))
    book = ShadowBook(Config().strategies.boost, store)
    (tmp_path / NIGHT_RECORD[0]).write_text(json.dumps({"night": None}))
    assert book.verdict_kept(NIGHT_RECORD) is False


# ---------------------------------------------------------------- finding 5

async def test_a_restart_restores_a_slot_wait_and_ends_a_watch_that_ran_out():
    """Finding 5: a coin waiting for a slot wasn't restored after a restart, and a watch past its wait got no end."""
    eng, clock = engine()
    eng.sol_price = 150.0
    t, st = trigger(eng, "SLOT")
    st.decision = "slots full"
    st.features.update(slot_wait_since=NOW - 60, above_at=NOW - 80)
    t2, old = trigger(eng, "OLD")
    old.ts = NOW - 3 * 3600
    old.decision = "waiting for 85%"
    eng._restore_watches(NOW)
    assert "SLOT" in eng._boost_pending and eng._boost_slot_wait["SLOT"] == NOW - 60
    assert eng._boost_above["SLOT"] == NOW - 80 and eng._boost_check_due["SLOT"] == NOW - 80 + 15 + 120   # the 60-s looks: -65, -5, +55
    rows = {(m, msg): d for m, msg, d in ledger(eng)}
    assert rows[("OLD", "end")]["why"] == "the wait ran out while the bot was down"
    assert old.decision == "wait ran out unobserved" and old.features["watch_ended"] == NOW
    assert rows[("SLOT", "restore")]["slot_wait_since"] == NOW - 60
    eng._restore_watches(NOW + 1)                                        # once only
    assert sum(1 for m, msg, _ in ledger(eng) if m == "OLD" and msg == "end") == 1


async def test_the_buy_records_its_delay_from_the_trigger_and_its_own_time():
    eng, clock = engine()
    eng.sol_price = 150.0
    eng.pool_prices = chain({"W": 0.9})
    t, st = trigger(eng, "W")
    st.ts = NOW - 300                                                    # watched for five minutes
    live = BoostTrigger("W", "W", NOW, 0.9 * PUMP_GRADUATION_MCAP_SOL, 0.9, 0.0, NOW - 3600, 50.0)
    assert await eng._boost_buy(live, st, True, "", NOW) == 1
    assert st.features["buy_delay_s"] == 300.0 and st.features["buy_decided_at"] == NOW


# ---------------------------------------------------------------- Part B, 1b

async def test_every_coin_the_rule_passed_gets_its_decision_path_bought_or_not():
    """Part B, 1b: a scorer anchored at the decision needs prices for every coin the rule passed; paths were kept only
    for the replay's buys."""
    from memebot.strategy.boost import GRAD_PRICE_SOL

    store = Store(":memory:")
    book = ShadowBook(Config().strategies.boost, store)
    d, g = NOW, NOW + 400
    kept = shadow(1, d - 100, 5.0, decision="paused")                    # refused by the account: counted
    kept.no_entry, kept.ret_pct, kept.graduated_at = True, None, None    # and the replay never bought it
    kept.features.update(rule_check="pass", decided_at=d)
    other = shadow(2, d - 100, 5.0, decision="creator fee too high")     # refused by the rule: not counted
    other.features.update(decided_at=d)
    book.trades += [kept, other]

    class Api:
        calls = []

        async def graduated_at(self, mint):
            return g

        async def trades_between(self, mint, since, before, pages):
            self.calls.append((mint, since, before))
            rows = [[since + 5, "w1", True, 1.0, 1e6, 0.9 * GRAD_PRICE_SOL]]
            if since < g < before:                                       # the agent, every 12 s from g+3
                rows += [[g + 3 + 12 * k, "AGENT", True, 0.5, 1e6, 1.02 * GRAD_PRICE_SOL] for k in range(6)]
            return rows, True
    book._record_api = Api()
    assert await book.decision_paths_once(d + 7200) == 0                 # its longest hold isn't over yet
    assert await book.decision_paths_once(d + 7200 + 500, max_n=5) == 1
    p = store.decision_path_get(kept.mint)
    assert p["decided_at"] == d and p["graduated_at"] == g and set(p["windows"]) == {"entry", "graduation"}
    assert p["windows"]["entry"]["path"][0] == [-55, 0.9] and p["windows"]["entry"]["covered"] is True
    assert p["windows"]["graduation"]["agent_buys"] == [g + 3 + 12 * k for k in range(6)]
    assert store.decision_path_get(other.mint) is None and kept.features["decision_path"] == 1
