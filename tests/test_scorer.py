"""The decision-anchored scorer with a reference account (research/EDGE_TEST.md's twelve steps; memebot/strategy/
scorer.py, research/scorer.py), on synthetic journals only: anchored at the bot's own decision, missed and failed buys
counted, the freeze refusal, the clock's start, the perturbation fixture, the reconciliation, the exit machine, the
missing-evidence and coverage rules, the eight-part table, the written ledger. Oct 26, round 4."""

import importlib.util
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import pytest

from memebot.config import Config
from memebot.engine import OPP_VERSION
from memebot.portfolio.store import Store
from memebot.strategy import certify
from memebot.strategy.boost import DECISION_PATH_VERSION
from memebot.strategy.scorer import (
    COMPONENTS,
    OPP_LAYOUT,
    Contract,
    Coverage,
    Decision,
    Ledger,
    Opportunity,
    eight_part_table,
    paired,
    read_journal,
    run_account,
)

spec = importlib.util.spec_from_file_location("scorer_script",
                                              Path(__file__).resolve().parent.parent / "research" / "scorer.py")
sc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sc)

CFG = Config()
FREEZE = datetime(2026, 11, 20, 12, tzinfo=timezone.utc).timestamp()
START = datetime(2026, 11, 21, tzinfo=timezone.utc).timestamp()
DAY = 86400.0
COSTS = {"buy_pct": 3.33, "sell_amm_pct": 2.31, "sell_curve_pct": 3.33, "fixed_pct": 0.44, "extra_sell_pct": 0.21,
         "buy_fee_pct": 0.21, "sell_fee_pct": 0.21}


def contract(**kw) -> Contract:
    base = dict(freeze=FREEZE, test_j=3, costs=COSTS, latency_s=(7.0,), fail_rate=0.0,
                exits=CFG.exits_for("boost").model_dump(), policy=certify.policy_fingerprint(CFG, 5))
    base.update(kw)
    return Contract(**base)


def path(d, g=None, px_entry=0.90, px_land=None, px_g30=1.0, px_agent=1.05, stop_px=0.5, late=None):
    """A decision path: the entry window at px_entry (px_land from d+5 on: what the landing meets), a graduation
    window at px_g30 to g+290 then px_agent, with the agent buying every 12 s from g+3 (causal from its third buy),
    or a time-stop window at stop_px. `late`: a price to put at g+400 (after every exit: the perturbation)."""
    pl = px_land if px_land is not None else px_entry
    w = {"entry": {"from": d - 60, "to": d + 900, "covered": True, "open": [-90.0, 0.88],
                   "path": [[k, px_entry if k < 5 else pl] for k in range(0, 900, 5)]}}
    if g is not None:
        rows = [[math.floor(g - d) + k, px_g30 if k < 290 else px_agent] for k in range(-60, 420, 2)]
        if late is not None:
            rows.append([math.floor(g - d) + 400, late])
        w["graduation"] = {"from": g - 60, "to": g + 420, "covered": True, "open": [g - 90 - d, 0.99],
                           "path": sorted(rows), "agent_buys_causal": [g + 3 + 12 * k for k in range(2, 30)]}
    else:
        w["stop"] = {"from": d + 7200 - 120, "to": d + 7200 + 180, "covered": True, "open": [7000.0, stop_px],
                     "path": [[7200 - 120 + k, stop_px] for k in range(0, 300, 3)]}
    return {"v": DECISION_PATH_VERSION, "anchor": "validated_at", "decided_at": d, "passes": [d], "graduated_at": g,
            "windows": w, "complete": True}


def opp(store, mint, at, g=None, decision="bought", bought=True, rule="pass", with_path=True, **kw):
    """One watch of the opportunity ledger (watch, decide, end) and the coin's decision path."""
    store.event("opp", "watch", mint, data={"v": 2, "stage": "watch"}, ts=at - 30)
    store.event("opp", "decide", mint, data={"v": 2, "stage": "decide", "rule": rule, "decision": decision,
                                             "bought": bought, "scan_at": at - 1, "validated_at": at,
                                             "outcome_at": at + 1, "fill_frac": 0.91 if bought else None},
                ts=at + 1)
    store.event("opp", "end", mint, data={"v": 2, "stage": "end", "why": "decided"}, ts=at + 2)
    if with_path:
        store.conn.execute("INSERT INTO decision_paths(mint, ts, data) VALUES (?,?,?)",
                           (mint, at, json.dumps(path(at, g, **kw))))
        store.conn.commit()


def up(store, a, z, ok=None):
    store.event("opp", "up", None, ts=z,
                data={"v": 2, "stage": "up", "from": a, "to": z, "ok_s": z - a if ok is None else ok})


def shadow(store, mint, ts, entry_ts, ret, no_entry=False):
    store.shadow_upsert([{"mint": mint, "symbol": mint, "ts": ts, "price_sol": 1e-7, "frac": 0.86, "created_at": None,
                          "entry_ts": entry_ts, "ret_pct": ret, "no_entry": no_entry, "decision": "bought",
                          "features": {}}])


def run(store, c=None, now=START + 3 * DAY):
    c = c or contract()
    opps, n, cov = read_journal(store, c, now)
    return run_account(opps, c, now, cov, n), opps


# ---------------------------------------------------------------- the anchor, missed and failed buys

def test_the_entry_is_anchored_at_the_bots_decision_not_the_replays():
    """Step 5: the decision's own time (validation done) plus the modelled landing, priced on the coin's own trades
    then; the replay's entry (a minute's open, its own time) never enters."""
    store = Store(":memory:")
    d0 = START + 3600
    opp(store, "A", d0, g=d0 + 300, px_entry=0.86, px_land=0.92)
    shadow(store, "A", d0 - 200, d0 - 100, +50.0)              # the replay bought earlier, at another price
    res, opps = run(store)
    [t] = res.trades
    assert t.decided_at == d0 and t.entry_at == d0 + 7.0 and t.decided_px == 0.86 and t.entry_px == 0.92
    assert opps[0].anchor == d0 and opps[0].replay_entry_ts == d0 - 100
    # move the replay: nothing of the account's trade moves
    store2 = Store(":memory:")
    opp(store2, "A", d0, g=d0 + 300, px_entry=0.86, px_land=0.92)
    shadow(store2, "A", d0 - 200, d0 + 500, -40.0)
    [t2] = run(store2)[0].trades
    assert (t2.entry_at, t2.entry_px, t2.exit_at, t2.exit_px, t2.net) == (t.entry_at, t.entry_px, t.exit_at,
                                                                           t.exit_px, t.net)


def test_missed_and_failed_buys_are_counted_per_assigned_opportunity():
    """The eleventh review: net value per assigned opportunity, missed and failed buys included."""
    store = Store(":memory:")
    d0 = START + 3600
    opp(store, "A", d0, g=d0 + 300)
    opp(store, "B", d0 + 10, g=d0 + 400, px_g30=1.3)
    opp(store, "C", d0 + 20, g=d0 + 500)                        # the third at once finds both slots held
    res, _ = run(store)
    [day, empty] = res.days
    assert day.opportunities == 3 and day.cohort.n == 2 and day.missed == {"slots full": 1, "balance": 0, "budget": 0}
    assert day.per_opportunity == pytest.approx(day.cohort.s / 3)
    assert empty.cohort.n == 0 and empty.cohort.s == 0 and empty.opportunities == 0   # a calendar day without buys
    # every attempt fails: each pays its fee, frees its slot at the landing, so the third coin is tried too
    res, _ = run(store, contract(fail_rate=1.0))
    [day, _] = res.days
    assert day.cohort.n == 3 and day.filled == 0 and day.cohort.s == pytest.approx(-3 * COSTS["buy_fee_pct"] / 100)
    assert all(t.reason == "failed: didn't land" and t.exit_at == t.entry_at for t in res.trades)


def test_a_fill_after_the_graduation_or_past_the_slippage_limit_fails_with_its_fee():
    store = Store(":memory:")
    d0 = START + 3600
    opp(store, "A", d0, g=d0 + 5)                               # the curve completed before the 7 s landing
    opp(store, "B", d0 + 100, g=d0 + 400, px_entry=0.86, px_land=0.95)   # +10.5%: past the 8% limit
    res, _ = run(store)
    a, b = res.trades
    assert a.reason.startswith("failed: the curve completed") and a.net == pytest.approx(-COSTS["buy_fee_pct"] / 100)
    assert b.reason.startswith("failed: the price moved") and not b.filled


# ---------------------------------------------------------------- the clock and the freeze

def test_a_decision_before_the_clocks_start_is_never_read():
    store = Store(":memory:")
    opp(store, "EARLY", START - 1, g=START + 300)               # validated a second before the clock
    opp(store, "LATE", START + 1, g=START + 400)
    c = contract()
    opps, n, _ = read_journal(store, c, START + 3 * DAY)
    assert [o.mint for o in opps] == ["LATE"] and n == 1
    # and the account refuses one handed to it directly
    early = Opportunity("EARLY", "EARLY", START - 30, [Decision(START - 1, "pass", "bought", True)])
    with pytest.raises(ValueError, match="before the clock"):
        run_account([early], c, START + 3 * DAY)


def test_the_script_refuses_to_run_unless_its_contract_is_frozen(tmp_path, monkeypatch, capsys):
    db = tmp_path / "journal.db"
    Store(str(db)).close()
    cfg = tmp_path / "config.yaml"
    cfg.write_text(f"storage:\n  db_path: {db}\n")
    args = ["--config", str(cfg)]
    now = START + 3 * DAY
    assert sc.main(args, now=now) == 1
    assert "NOT RUN: FREEZE, CONTRACT_HASH, TEST_J, COSTS, LATENCY_S, FAIL_RATE not set" in capsys.readouterr().out
    for name, value in (("FREEZE", FREEZE), ("TEST_J", 3), ("COSTS", COSTS), ("LATENCY_S", (7.0,)),
                        ("FAIL_RATE", 0.04)):
        monkeypatch.setattr(sc, name, value)
    monkeypatch.setattr(sc, "CONTRACT_HASH", "0000000000000000")
    assert sc.main(args, now=now) == 1
    assert "changed after the freeze" in capsys.readouterr().out
    good = sc.build(CFG, FREEZE, 3, COSTS, (7.0,), 0.04).hash()
    monkeypatch.setattr(sc, "CONTRACT_HASH", good)
    assert sc.main(args, now=now) == 0
    out = capsys.readouterr().out
    assert f"contract {good}" in out and "VERDICT: not yet" in out and "the eight-part table" in out
    # a value changed after the freeze (a cost setting here) is another test: refused
    monkeypatch.setattr(sc, "COSTS", {**COSTS, "buy_pct": 3.34})
    assert sc.main(args, now=now) == 1
    assert "changed after the freeze" in capsys.readouterr().out
    # and nothing is computed before the first day has settled
    monkeypatch.setattr(sc, "COSTS", COSTS)
    assert sc.main(args, now=START + 3600) == 1
    assert "NOT YET" in capsys.readouterr().out


def test_the_contract_hash_changes_with_any_value_and_the_layout_is_the_engines():
    base = contract()
    assert OPP_LAYOUT == OPP_VERSION
    seen = {base.hash()}
    for change in (dict(fail_rate=0.05), dict(latency_s=(7.0, 9.0)), dict(slots=3), dict(stake_sol=0.07),
                   dict(costs={**COSTS, "fixed_pct": 0.45}), dict(test_j=4), dict(seed=27),
                   dict(exits={**base.exits, "boost_hybrid_at_s": 15.0})):
        h = contract(**change).hash()
        assert h not in seen
        seen.add(h)
    assert base.clock_start == START and base.test() == {"j": 3, "start": START, "policy": base.hash()}


# ---------------------------------------------------------------- causal clock and reconciliation

def test_a_later_event_never_changes_an_earlier_decision():
    """Step 3, the perturbation fixture: another opportunity added later, and a price changed after every exit of an
    earlier coin, leave the earlier trades exactly as they were (draws keyed by opportunity, not by order)."""
    d0 = START + 3600

    def journal(extra):
        store = Store(":memory:")
        opp(store, "A", d0, g=d0 + 300, late=5.0 if extra else None)
        opp(store, "B", d0 + 10, g=d0 + 400, px_g30=1.3)
        opp(store, "C", d0 + 1000)
        if extra:
            opp(store, "E", d0 + 20000, g=d0 + 20300)
            opp(store, "F", d0 + 30000)
        return store

    c = contract(fail_rate=0.5)                                   # so the draws matter
    one = run(journal(False), c, START + 4 * DAY)[0]
    two = run(journal(True), c, START + 4 * DAY)[0]
    key = lambda t: (t.opp, t.entry_at, t.entry_px, t.exit_at, t.exit_px, t.net, t.reason, t.fees_pct)  # noqa: E731
    assert [key(t) for t in one.trades] == [key(t) for t in two.trades[:len(one.trades)]]
    assert len(two.trades) > len(one.trades)


def test_cash_and_tokens_reconcile_after_every_event_and_a_broken_book_raises():
    store = Store(":memory:")
    d0 = START + 3600
    for i in range(6):
        opp(store, f"M{i}", d0 + i * 800, g=d0 + i * 800 + 300, px_g30=1.3 if i % 2 else 1.0)
    res, _ = run(store)
    c = res.contract
    realized = sum(t.net for t in res.trades)
    assert res.trades and abs(sum(1 for t in res.trades if t.net is None)) == 0
    book = Ledger(c)
    for t in res.trades:
        book.settle_to(t.decided_at)
        book.admit(t, t.decided_at)
    book.settle_to(START + 3 * DAY)
    assert book.cash == pytest.approx(c.balance_sol + c.stake_sol * realized) and not book.pending
    book.cash += 0.001
    with pytest.raises(AssertionError, match="don't reconcile"):
        book._check(0.0)


# ---------------------------------------------------------------- the exit machine

def test_the_exit_machine_is_the_engines_own_decision():
    """Step 8: the g+30 hybrid on what was known then, the agent-timed sale, the 2 h stop from the entry."""
    store = Store(":memory:")
    d0 = START + 3600
    opp(store, "A", d0, g=d0 + 300)                              # 1.00x at g+30: under 1.1x, sold
    opp(store, "B", d0 + 10, g=d0 + 400, px_g30=1.3)             # held past 30 s, sold into the agent's buy
    opp(store, "D", d0 + 5000)                                   # never graduates: the time stop
    res, _ = run(store)
    a, b, d = res.trades
    assert a.reason.startswith("hybrid exit") and a.exit_at == d0 + 300 + 30 + 2.0 and a.exit_px == 1.0
    assert "after the agent's buy" in b.reason and b.exit_at == d0 + 400 + 304 + 2.0 and b.exit_px == 1.05
    assert d.reason.startswith("time stop") and d.exit_at == d.entry_at + 7200 + 2.0 and d.exit_px == 0.5
    assert a.net == pytest.approx((1.0 / 0.9 * (1 - 0.0333) * (1 - 0.0231) - 0.0044 - 1))
    assert d.net == pytest.approx((0.5 / 0.9 * (1 - 0.0333) * (1 - 0.0333) - 0.0044 - 1))


def test_a_failed_sale_pays_its_fee_and_is_tried_again_as_the_engine_does():
    store = Store(":memory:")
    d0 = START + 3600
    opp(store, "A", d0, g=d0 + 300)
    ok = run(store, contract(fail_rate=0.0))[0].trades[0]
    # a first sale that fails: the hybrid's call stands (retried), the fee is charged, the fill comes 10 s later
    import memebot.strategy.scorer as lib

    c = contract(fail_rate=0.5)
    draws = iter([0.0, 1.0])                                     # the first sale's draw fails, the second lands
    real = lib._draw

    def fake(contract, opp_id, what):
        class R:
            def random(self_):
                return next(draws) if what.startswith("sell") else 1.0

            def choice(self_, xs):
                return real(contract, opp_id, what).choice(xs)
        return R()

    lib._draw = fake
    try:
        t = run(store, c)[0].trades[0]
    finally:
        lib._draw = real
    assert t.sale_tries == 2 and t.fees_pct == pytest.approx(COSTS["sell_fee_pct"])
    assert t.exit_at == ok.exit_at + 10.0 and t.reason.startswith("hybrid exit (retry")
    assert t.net == pytest.approx(ok.net - COSTS["sell_fee_pct"] / 100)


def test_the_scanners_gap_holds_the_position_until_it_is_back():
    """Coverage: while the bot was down nothing is read; a hybrid call missed by over 30 s is the late case (held to
    the normal sale), as the engine does."""
    store = Store(":memory:")
    d0 = START + 3600
    g = d0 + 300
    opp(store, "A", d0, g=g)
    up(store, START, g + 25)
    up(store, g + 70, START + DAY)
    res, _ = run(store)
    [t] = res.trades
    assert "BOOST buyback" in t.reason and t.exit_at >= g + 294 and not t.reason.startswith("hybrid")
    # a bot that never came back inside the evidence: the position can't be sold on evidence, so it's unresolved
    store2 = Store(":memory:")
    opp(store2, "A", d0, g=g)
    up(store2, START, g + 25)
    [t2] = run(store2)[0].trades
    assert t2.unresolved and "scanner was down" in t2.unresolved and t2.net is None


# ---------------------------------------------------------------- missing evidence, coverage, eligibility

def test_missing_evidence_is_charged_the_reserve_and_blocks_go_only_when_it_could_change_a_later_slot():
    d0 = START + 3600

    def journal(second):
        store = Store(":memory:")
        opp(store, "A", d0, with_path=False)                     # no decision path (yet)
        if second:
            opp(store, "B", d0 + 100, g=d0 + 400)
        up(store, START, START + DAY)
        return store

    c = contract(slots=1)
    res, _ = run(journal(False), c, START + DAY + 7 * 3600)
    [t] = res.trades
    assert t.unresolved == "no decision path yet" and t.waiting and t.net is None
    [day] = res.days
    assert day.cohort.s == pytest.approx(-c.reserve) and day.cohort.unresolved == 1 and not day.final
    assert not res.blocking and not res.problems
    assert run(journal(False), c, START + DAY + 49 * 3600)[0].days[0].final   # final after the evidence wait
    # the unresolved position held the only slot while B was turned away: resolving it could admit B, so no GO
    res, _ = run(journal(True), c, START + DAY + 7 * 3600)
    assert len(res.blocking) == 1 and any("turned away" in p for p in res.problems) and not res.go(START + 9 * DAY)[0]
    # with a second slot B is admitted: the missing evidence changes nothing but its own charge
    res, _ = run(journal(True), contract(slots=2), START + DAY + 7 * 3600)
    assert not res.blocking and not res.problems


def test_an_incomplete_path_or_an_uncovered_window_leaves_the_trade_unresolved_not_guessed():
    store = Store(":memory:")
    d0 = START + 3600
    opp(store, "A", d0, g=d0 + 300)
    store.conn.execute("UPDATE decision_paths SET data = ? WHERE mint = 'A'", (json.dumps(
        {"v": DECISION_PATH_VERSION, "decided_at": d0, "passes": [d0], "windows": {}, "complete": False,
         "failed": "429"}),))
    # B graduates after its entry window ends, and its graduation window's pages never reached the start: the sale
    # moment has no evidence (the entry window's own trades would be evidence for a graduation inside it)
    p = path(d0 + 100, g=d0 + 1600)
    p["windows"]["graduation"]["covered"] = False
    opp(store, "B", d0 + 100, g=d0 + 1600)
    store.conn.execute("UPDATE decision_paths SET data = ? WHERE mint = 'B'", (json.dumps(p),))
    store.conn.commit()
    res, _ = run(store)
    a, b = res.trades
    assert a.unresolved == "the decision path holds no usable price" and not a.waiting
    # (Nov 21, the v4 review: the first moment the exit acts on without evidence, the hybrid's call, says so)
    assert b.filled and b.unresolved == "no price evidence at a moment the exit acts on" and b.net is None


def test_unresolved_rule_checks_and_short_coverage_block_go():
    store = Store(":memory:")
    d0 = START + 3600
    opp(store, "A", d0, g=d0 + 300)
    opp(store, "U", d0 + 100, g=d0 + 400, rule="unchecked", decision="slots full", bought=False)
    opp(store, "R", d0 + 200, rule="refused", decision="creator fee too high", bought=False)
    up(store, START, START + 3600)                               # one hour up on the first day
    res, opps = run(store)
    assert [o.eligibility for o in opps] == ["pass", "unresolved", "refused"]
    assert res.unresolved_eligibility == 1 and res.decisions == 3
    assert any("unresolved rule check" in p for p in res.problems)
    assert res.days[0].up_s == 3600.0 and res.days[0].refused == 1 and res.days[0].unresolved_eligibility == 1
    # coverage past its limit is no GO, never a shorter test
    res, _ = run(store, contract(max_short_days=0))
    assert any("coverage past its limit" in p for p in res.problems)
    assert len(res.days) == 2 and not res.go(START + 3 * DAY)[0]


# ---------------------------------------------------------------- the score, the tables, the record

def test_the_score_is_certifys_mixture_on_whole_days_and_go_carries_its_conditions():
    store = Store(":memory:")
    d0 = START + 3600
    opp(store, "A", d0, g=d0 + 300)
    res, _ = run(store)
    assert certify.score(res.cohorts()) == pytest.approx(res.go(START + 3 * DAY)[1]["score"], abs=1e-4)
    ok, d = res.go(START + 3 * DAY)
    assert not ok and d["needed"] == round(1 / certify.alpha(3), 1) and d["problems"] == []
    assert set(d) >= {"score", "active", "buys", "recent_mean", "test_mean", "violations", "recent_complete"}


def test_the_eight_part_table_names_each_component_its_check_and_what_this_run_found():
    store = Store(":memory:")
    d0 = START + 3600
    opp(store, "A", d0, g=d0 + 300)
    opp(store, "P", d0 + 100, g=d0 + 400, decision="slots full", bought=False)   # paper refused, the account admits
    res, _ = run(store)
    rows = eight_part_table(res)
    assert [r[0] for r in rows] == list(COMPONENTS) and all(len(r) == 4 and r[3] for r in rows)
    assert rows[0][3].startswith("2 trades on 2 opportunities, ids unique: ok")
    assert rows[3][3].startswith("NOT YET: no measured landing time")
    k, alarms = paired(res)
    assert k["the account admits, paper doesn't"] == 1 and alarms == []   # paper's reason is its own account's
    store.event("opp", "decide", "X", data={"v": 2, "stage": "decide", "rule": "pass", "decision": "unsafe mint",
                                            "bought": False, "validated_at": d0 + 2000}, ts=d0 + 2001)
    store.conn.execute("INSERT INTO decision_paths(mint, ts, data) VALUES (?,?,?)",
                       ("X", d0 + 2000, json.dumps(path(d0 + 2000, d0 + 2300))))
    store.conn.commit()
    k, alarms = paired(run(store)[0])
    assert k["the account admits, paper doesn't"] == 2 and alarms and "implementation disagreement" in alarms[0]


def test_the_written_ledger_is_never_rewritten_and_a_changed_day_stops_the_test(tmp_path, monkeypatch, capsys):
    db = tmp_path / "journal.db"
    store = Store(str(db))
    d0 = START + 3600
    opp(store, "A", d0, g=d0 + 300)
    up(store, START, START + DAY)
    store.close()
    cfg = tmp_path / "config.yaml"
    cfg.write_text(f"storage:\n  db_path: {db}\n")
    for name, value in (("FREEZE", FREEZE), ("TEST_J", 3), ("COSTS", COSTS), ("LATENCY_S", (7.0,)),
                        ("FAIL_RATE", 0.0)):
        monkeypatch.setattr(sc, name, value)
    monkeypatch.setattr(sc, "CONTRACT_HASH", sc.build(CFG, FREEZE, 3, COSTS, (7.0,), 0.0).hash())
    args = ["--config", str(cfg)]
    assert sc.main(args, now=START + 3 * DAY) == 0
    led = json.loads((tmp_path / sc.LEDGER_FILE).read_text())
    assert [d["day"] for d in led["days"]] == ["2026-11-21", "2026-11-22"] and led["days"][0]["n"] == 1
    assert "written" in capsys.readouterr().out
    # another day later: appended, the first untouched
    assert sc.main(args, now=START + 4 * DAY) == 0
    led2 = json.loads((tmp_path / sc.LEDGER_FILE).read_text())
    assert led2["days"][:2] == led["days"] and len(led2["days"]) == 3
    # the evidence behind a written day changes: STOPPED, no GO
    store = Store(str(db))
    store.conn.execute("UPDATE decision_paths SET data = ? WHERE mint = 'A'",
                       (json.dumps(path(d0, d0 + 300, px_g30=1.3)),))
    store.conn.commit()
    store.close()
    assert sc.main(args, now=START + 4 * DAY) == 0
    out = capsys.readouterr().out
    assert "STOPPED: day 2026-11-21 as written" in out and "VERDICT: STOPPED" in out
    assert json.loads((tmp_path / sc.LEDGER_FILE).read_text()) == led2


def test_the_dry_run_refuses_rows_on_or_after_the_blinding_cut(tmp_path, capsys):
    cols = ["mint", "symbol", "time_utc", "decision", "bought_by_rule", "buy_time_utc", "policy_ret_pct",
            "tick_ret_pct", "ret_pct", "graduated", "minutes_to_graduation", "reason"]
    rows = [["M1", "S1", "2026-10-10 10:00:00", "bought", "True", "2026-10-10 10:01:00", "12.5", "", "", "True", "4.0",
             "sold into BOOST"],
            ["M2", "S2", "2026-10-10 11:00:00", "slots full", "True", "2026-10-10 11:01:00", "-40.0", "", "", "False",
             "", "time stop"],
            ["M3", "S3", "2026-10-10 12:00:00", "never reached 85%", "False", "", "", "", "", "False", "", ""]]

    def csv_at(name, extra=()):
        p = tmp_path / name
        p.write_text("\n".join(",".join(r) for r in [cols] + rows + list(extra)) + "\n")
        return p

    cfg = tmp_path / "config.yaml"
    cfg.write_text("storage:\n  db_path: none.db\n")
    ok = csv_at("f.csv")
    assert sc.main(["--config", str(cfg), "--dry-run-csv", str(ok)]) == 0
    out = capsys.readouterr().out
    assert out.startswith("DRY RUN") and "never a verdict" in out and "2 rule buys" in out and "VERDICT: STOPPED" in out
    assert "2026-10-10" in out and "+12.50%" not in out      # re-costed from the book at 0.07 to the stake's
    late = csv_at("late.csv", [["M4", "S4", "2026-10-17 00:00:00", "bought", "True", "2026-10-17 00:01:00", "5",
                                "", "", "True", "3", "x"]])
    assert sc.main(["--config", str(cfg), "--dry-run-csv", str(late)]) == 1
    assert "REFUSED" in capsys.readouterr().out


def test_the_audits_primary_costs_raise_the_books_per_component():
    book = sc.book_costs(CFG, 0.05)
    same = sc.with_audit(book, {})
    assert same == {k: round(v, 4) for k, v in book.items()}
    primary = {"buy fee": 1.25, "buy router": 0.0, "buy drift": 3.0, "buy impact": 0.08, "buy network": 0.21,
               "sale fee (pool)": 1.25, "sale impact (pool)": 0.1, "sale drift (pool)": 1.0, "sale router": 0.0,
               "sale network": 0.21, "sale rent": 0.01, "sale failed": 0.05}
    raised = sc.with_audit(book, primary)
    assert raised["buy_pct"] == pytest.approx(4.33, abs=1e-3) and raised["buy_pct"] > book["buy_pct"]   # its drift
    assert raised["sell_curve_pct"] == same["sell_curve_pct"]                          # no curve sale read: the book's
    assert raised["fixed_pct"] == pytest.approx(max(book["fixed_pct"], 0.48), abs=1e-3)
    assert raised["sell_amm_pct"] == pytest.approx(max(book["sell_amm_pct"], 2.35), abs=1e-3)


def test_coverage_reads_the_up_records_and_an_unknown_scanner_state_is_no_gap():
    cov = Coverage([{"from": 0.0, "to": 600.0, "ok_s": 590.0}, {"from": 600.0, "to": 1200.0, "ok_s": 100.0}])
    assert cov.up_at(300.0) and not cov.up_at(900.0) and cov.next_up(900.0) is None and cov.next_up(100.0) == 100.0
    assert cov.by_day[certify.day_name(0.0)] == 690.0
    none = Coverage([])
    assert not none.known and none.up_at(1e9) and none.next_up(5.0) == 5.0
