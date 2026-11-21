"""The sixth outside review's Part A (Oct 21, at 193259b): each finding checked and fixed."""

import json
import sys
from pathlib import Path

import pytest

from memebot.config import Config
from memebot.constants import PUMP_GRADUATION_MCAP_SOL, PUMP_TOTAL_SUPPLY_TOKENS
from memebot.data.pool_price import CurvePrice
from memebot.portfolio.store import Store
from memebot.strategy.boost import (
    DECISION_PATH_VERSION,
    FILL_MODEL,
    NIGHT_RECORD,
    BoostTrigger,
    ShadowBook,
    bot_would_buy,
)
from memebot.strategy.certify import (
    KV_KEY,
    LEDGER_KEY,
    LIFETIME_FILE,
    TEST_DAYS,
    Cohort,
    HistoryError,
    end_of,
    ensure_test,
    final_result,
    lifetime,
    lines,
    policy_fingerprint,
    settle,
)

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
    assert decide["OK"]["validated_at"] == NOW and decide["OK"]["scan_at"] == NOW   # the clocks (seventh review, 3)
    assert decide["OK"]["outcome_at"] == NOW and ok.features["rule_passes"] == [NOW]
    assert "rule_passes" not in under.features                           # refused by the rule: never passed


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
    # but live refuses a mint it couldn't read, so the rule's check didn't pass (seventh review, 1)
    assert st.features["mint_check"] == "unread" and st.features["rule_check"] == "unchecked"
    assert not bot_would_buy(st) and "rule_passes" not in st.features


def test_old_trades_without_the_check_keep_their_class():
    t = shadow(1, NOW, 5.0, decision="slots full")
    t.features.pop("rule_check", None)                                   # recorded before the check existed
    assert bot_would_buy(t) and not bot_would_buy(t, strict=True)        # the report reads its class; GO doesn't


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


def test_go_reads_the_calendars_last_days_not_the_last_active_ones(tmp_path):
    from .test_certify_history_oct16 import cfg_all_hours, fill

    cfg = cfg_all_hours()
    store = Store(str(tmp_path / "j.db"))
    book = ShadowBook(cfg.strategies.boost, store)
    fp = policy_fingerprint(cfg, FILL_MODEL)
    day0 = NOW - NOW % 86400
    fill(book, day0, 20, lambda d: 40.0)                                 # 20 good days, then the PC is off
    store.kv_set(KV_KEY, {"j": 1, "start": day0, "policy": fp})
    now = day0 + 50 * 86400                                              # its window (28 days since Oct 26) is empty
    settle(store, book, now, store.kv_get(KV_KEY))
    out = lines(book, store, now, fp)
    assert "the last 28 calendar days +0.0 stakes on 0 days with buys (20 needed)" in out[0]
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
    """Finding 5: a coin waiting for a slot wasn't restored after a restart, and a watch past its wait got no end.
    Seventh review, finding 2: the restored clock is the one the running loop kept, each end is written once even
    across restarts (the ledger is read first), and only watches since the ledger began are touched."""
    eng, clock = engine()
    eng.sol_price = 150.0
    eng._opp("watch", "OLD", NOW - 3 * 3600)                             # the ledger's first record
    t, st = trigger(eng, "SLOT")
    st.decision = "slots full"
    st.features.update(slot_wait_since=NOW - 60, above_at=NOW - 80)
    t, wait = trigger(eng, "WAIT")
    wait.decision = "waiting for 85%"
    wait.features.update(above_at=NOW - 30, look_due=NOW + 45)           # its look moved on by a minute: kept so
    t2, old = trigger(eng, "OLD")
    old.ts = NOW - 3 * 3600
    old.decision = "waiting for 85%"
    t3, pre = trigger(eng, "PRE")                                        # before the ledger: never had a watch there
    pre.ts = NOW - 4 * 3600
    pre.decision = "waiting for 85%"
    eng._restore_watches(NOW)
    assert "SLOT" in eng._boost_pending and eng._boost_slot_wait["SLOT"] == NOW - 60
    assert eng._boost_above["SLOT"] == NOW - 80 and "SLOT" not in eng._boost_check_due   # no look: it waits for a slot
    assert eng._boost_check_due["WAIT"] == NOW + 45                      # exactly the running loop's clock
    rows = {(m, msg): d for m, msg, d in ledger(eng)}
    assert rows[("OLD", "end")]["why"] == "the wait ran out while the bot was down"
    assert old.decision == "wait ran out unobserved" and old.features["watch_ended"] == NOW
    assert rows[("SLOT", "restore")]["slot_wait_since"] == NOW - 60
    assert rows[("WAIT", "restore")]["look_due"] == NOW + 45
    assert ("PRE", "end") not in rows and "PRE" not in eng._boost_pending and pre.decision == "waiting for 85%"
    eng._restore_watches(NOW + 1)                                        # once only
    assert sum(1 for m, msg, _ in ledger(eng) if m == "OLD" and msg == "end") == 1


async def test_an_end_already_in_the_ledger_isnt_written_again_after_a_lost_trade_update():
    """Seventh review, finding 2: the end was written but the trade's own "ended" mark was lost (a crash between the
    two); the next restart finds the end in the ledger and only marks the trade."""
    eng, clock = engine()
    eng._opp("watch", "X", NOW - 3 * 3600)
    eng._opp("end", "X", NOW - 3600, why="never reached 85%")
    t, x = trigger(eng, "X")
    x.ts, x.decision = NOW - 3 * 3600, "waiting for 85%"
    eng._restore_watches(NOW)
    assert sum(1 for m, msg, _ in ledger(eng) if m == "X" and msg == "end") == 1 and x.features["watch_ended"] == NOW


async def test_a_failed_end_write_leaves_the_watch_open_for_the_next_restart():
    """A failed end write isn't marked ended: it is tried again at the next scan, and (eighth review) a real restart,
    which keeps nothing in memory, finds it from the ledger itself."""
    for restart in (False, True):
        eng, clock = engine()
        eng._opp("watch", "Y", NOW - 3 * 3600)
        t, y = trigger(eng, "Y")
        y.ts, y.decision = NOW - 3 * 3600, "waiting for 85%"
        real = eng.store.event

        def broken(*a, **k):
            raise OSError("disk full")
        eng.store.event = broken
        eng._restore_watches(NOW)
        assert "watch_ended" not in y.features and eng._opp_failed == 1      # not marked ended: no end on record
        eng.store.event = real
        if restart:
            eng._ends_unwritten.clear()                                      # a new process remembers nothing
            eng._restore_watches(NOW + 60)
        else:
            eng._retry_ends(NOW + 60)                                        # the next scan
        assert y.features["watch_ended"] == NOW + 60
        assert sum(1 for m, msg, _ in ledger(eng) if m == "Y" and msg == "end") == 1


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

def _pump_api(g, covered=True):
    """trades_between gives one trade at the window's start and the agent's buys; get pages pump.fun's raw trades."""
    from datetime import datetime, timezone

    from memebot.strategy.boost import GRAD_PRICE_SOL

    class Api:
        calls = []

        async def graduated_at(self, mint):
            return g

        async def trades_between(self, mint, since, before, pages):
            self.calls.append((mint, since, before))
            rows = [[since - 30, "w0", True, 1.0, 1e6, 0.88 * GRAD_PRICE_SOL],      # the price standing at its start
                    [since + 5, "w1", True, 1.0, 1e6, 0.9 * GRAD_PRICE_SOL]]
            if g is not None and since < g < before:                     # the agent, every 12 s from g+3
                rows += [[g + 3 + 12 * k, "AGENT", True, 0.5, 1e6, 1.02 * GRAD_PRICE_SOL] for k in range(6)]
            return rows, covered

        async def get(self, path, params):
            z = int(params["cursor"].split("-")[1]) / 1000
            iso = lambda ts: datetime.fromtimestamp(ts, timezone.utc).isoformat().replace("+00:00", "Z")   # noqa: E731
            return {"trades": [{"timestamp": iso(ts), "slotIndexId": f"{int(ts * 2.5):012d}0000070000", "type": "buy",
                                "amountSol": "0.5", "baseAmount": "1000000", "priceSol": "0.00000004",
                                "fillPriceSol": "0.00000004", "program": "pump", "userAddress": "W",
                                "tx": f"tx{ts:.0f}"}
                               for ts in (z - 5, z - 200)],                # newest first, as pump.fun pages
                    "pagination": {"hasMore": True, "nextCursor": "next"}}
    return Api()


async def test_every_coin_the_rule_passed_gets_its_decision_path_bought_or_not():
    """Part B, 1b: a scorer anchored at the decision needs prices for every coin the rule passed; paths were kept only
    for the replay's buys. Seventh review, finding 6: chosen by the rule's passes (kept when they happen, so a coin
    that passed and was refused later still counts), windows to g+420, each window's opening price, the agent as a
    scorer could know it, and the raw trades around each exit moment."""
    store = Store(":memory:")
    book = ShadowBook(Config().strategies.boost, store)
    d, g = NOW, NOW + 400
    kept = shadow(1, d - 100, 5.0, decision="paused")                    # refused by the account: counted
    kept.no_entry, kept.ret_pct, kept.graduated_at = True, None, None    # and the replay never bought it
    kept.features.update(rule_check="pass", rule_passes=[d, d + 60])
    later = shadow(3, d - 100, 5.0, decision="back under 85% at the buy")   # passed, then refused at a later look
    later.no_entry, later.ret_pct, later.graduated_at = True, None, None
    later.features.update(rule_passes=[d])
    other = shadow(2, d - 100, 5.0, decision="creator fee too high")     # refused by the rule: not counted
    other.features.pop("rule_check", None)
    book.trades += [kept, later, other]
    book._record_api = _pump_api(g)
    assert await book.decision_paths_once(d + 7200 + 600) == 0           # its longest hold isn't over yet
    assert await book.decision_paths_once(d + 7200 + 720, max_n=5) == 1  # `later`; `kept` passed again at d+60
    assert await book.decision_paths_once(d + 7200 + 780, max_n=5) == 1  # (eighth review: the last pass counts)
    p = store.decision_path_get(kept.mint)
    assert p["decided_at"] == d and p["passes"] == [d, d + 60] and p["anchor"] == "validated_at"
    assert p["graduated_at"] == g and set(p["windows"]) == {"entry", "graduation"} and p["complete"] is True
    e, gw = p["windows"]["entry"], p["windows"]["graduation"]
    assert (e["from"], e["to"]) == (d - 60, d + 60 + 900)              # first pass to the last pass + 15 min
    assert e["path"][0] == [-55, 0.9] and e["covered"] is True and e["open"] == [-90.0, 0.88]
    assert (gw["from"], gw["to"]) == (g - 60, g + 420)
    assert gw["agent_buys"] == [g + 3 + 12 * k for k in range(6)]
    assert gw["agent_buys_causal"] == [g + 3 + 12 * k for k in range(2, 6)]   # known from its third buy on
    raw = store.decision_raw_get(kept.mint)["windows"]
    assert set(raw) == {"entry", "hybrid", "sale"} and all(w["covered"] for w in raw.values())
    [tr] = raw["sale"]["trades"]
    assert tr[2] == pytest.approx(g + 355) and tr[10] == f"tx{g + 355:.0f}" and tr[0] == int((g + 355) * 2.5)
    assert store.decision_path_get(later.mint) is not None and store.decision_path_get(other.mint) is None
    assert kept.features["decision_path"] == DECISION_PATH_VERSION


async def test_a_coin_near_the_time_stop_gets_both_windows():
    store = Store(":memory:")
    book = ShadowBook(Config().strategies.boost, store)
    d = NOW
    g = d + 7200 - 60                                                    # graduated a minute before the stop
    t = shadow(1, d - 100, 5.0, decision="paused")
    t.no_entry, t.ret_pct, t.graduated_at = True, None, None
    t.features.update(rule_check="pass", rule_passes=[d])
    book.trades.append(t)
    book._record_api = _pump_api(g)
    assert await book.decision_paths_once(d + 7200 + 720) == 1
    assert set(store.decision_path_get(t.mint)["windows"]) == {"entry", "graduation", "stop"}
    assert set(store.decision_raw_get(t.mint)["windows"]) == {"entry", "hybrid", "sale", "stop"}


async def test_a_window_that_didnt_reach_its_start_is_tried_again_then_kept_as_incomplete():
    from memebot.strategy.boost import RETRY_AFTER_S, TAPE_TRIES

    store = Store(":memory:")
    book = ShadowBook(Config().strategies.boost, store)
    d = NOW
    t = shadow(1, d - 100, 5.0, decision="paused")
    t.no_entry, t.ret_pct, t.graduated_at = True, None, None
    t.features.update(rule_check="pass", rule_passes=[d])
    book.trades.append(t)
    book._record_api = _pump_api(d + 400, covered=False)
    now = d + 7200 + 720
    for k in range(TAPE_TRIES):
        assert await book.decision_paths_once(now) == 1
        assert store.decision_path_get(t.mint)["complete"] is False
        assert ("decision_path" in t.features) == (k == TAPE_TRIES - 1)  # final only on the last try
        now += RETRY_AFTER_S
    assert await book.decision_paths_once(now) == 0
