"""The first live stage's automatic pause rules (research/STATUS.md section 3; Oct 26, round 4), read from the order
record: no buy sent on a quote over 2 s old; new buys paused after a decision-to-landing delay over 20 s, 2 of 10
landings in a row over 10 s, execution drag over 2 points above the model from 20 round trips, or an unknown outcome;
held across restarts and cleared only by `memebot reset-kill-switch`; paper only reports them. Fakes only."""

import argparse
import asyncio
import json

import pytest
from solders.keypair import Keypair

from memebot.cli import cmd_reset_kill_switch
from memebot.config import ExecutionConfig, RiskConfig
from memebot.engine import _decision
from memebot.execution.attempts import EXPIRED, FAILED, FILLED, REFUSED, UNKNOWN, Attempt
from memebot.execution.live import LiveExecutor
from memebot.execution.wallet import Wallet
from memebot.models import Fill, OrderRequest, Side, Stage
from memebot.notify.base import Notifier
from memebot.portfolio.store import Store
from memebot.risk import stage
from memebot.risk.manager import RiskManager, utc_day
from memebot.strategy.boost import decision_class
from memebot.utils.clock import SimClock

from .test_attempts import ChainRpc, SlowJupiter, buy, recorder, rows, sale
from .test_boost import NOW
from .test_concurrency_audit_oct11 import make
from .test_opportunity_ledger_oct20 import engine
from .test_review_oct21b import chain, trigger
from .test_route_build import build_response


@pytest.fixture(autouse=True)
def fast_settling(monkeypatch):
    monkeypatch.setattr(LiveExecutor, "poll_s", 0.0)
    monkeypatch.setattr(LiveExecutor, "meta_wait_s", 0.0)


class Notes(Notifier):
    def __init__(self):
        super().__init__()
        self.sent: list[tuple[str, str]] = []

    async def send(self, kind, text):
        self.sent.append((kind, text))


class SlowRpc(ChainRpc):
    """A slow node: the simulation takes `sim_s` (the quote ages that much before the send), the send `send_s`."""

    def __init__(self, clock, sim_s=0.3, send_s=0.1, **kw):
        super().__init__(clock, **kw)
        self.sim_s, self.send_s = sim_s, send_s

    async def simulate_transaction(self, b64, watch=None):
        self.clock.advance(self.sim_s - 0.3)
        return await super().simulate_transaction(b64, watch)

    async def send_transaction(self, b64, skip_preflight=True):
        self.clock.advance(self.send_s - 0.1)
        return await super().send_transaction(b64)


def executor(kp, clock, store=None, **rpc):
    """test_attempts.live() on a SlowRpc: a buy's route, or a sale's when the wallet holds the coin."""
    rpc = SlowRpc(clock, **rpc)
    resp = (build_response(kp.pubkey(), out=60_000_000, min_out=54_000_000) if rpc.token_raw > 0
            else build_response(kp.pubkey()))
    ex = LiveExecutor(ExecutionConfig(router="build"), Wallet(kp), rpc, SlowJupiter(clock, resp), pumpportal=None,
                      clock=clock)
    if store is not None:
        ex.on_attempt = recorder(store)
    return ex


HOLDS = {"token_raw": 1_000_000, "after_tokens": 0, "after_sol": 10.059}   # the wallet holds the coin: a sale


def record(store, clock, side="buy", landing=3.0, outcome=FILLED, pos="P1", simulated=False, exp=None, paid=None,
           fee=None, size=0.05, model=None, error=None, quote_age=0.4, priority=0.0001):
    """One attempt in the journal: decided now, quoted 0.2 s later, sent `quote_age` after that, landed `landing` s
    after the decision (filled or failed); then a minute passes."""
    att = Attempt(side=side, mint="MINT1234xyz", clock=clock, simulated=simulated, position_id=pos, size_sol=size,
                  priority_fee_sol=priority)
    t, m = clock.now(), clock.now() - NOW + 1000.0
    att.stamps.update(decided=(t, m), quoted=(t + 0.2, m + 0.2), sent=(t + 0.2 + quote_age, m + 0.2 + quote_age))
    if outcome in (FILLED, FAILED):
        att.stamps["confirmed"] = (t + landing, m + landing)
    if outcome == REFUSED:
        att.stamps.pop("sent")
    att.chain = "expired" if outcome == EXPIRED else None
    att.expected_out, att.paid_out, att.fee_lamports = exp, paid, fee
    if model is not None:
        att.extra["model_cost_pct"] = model
    if outcome == UNKNOWN:
        error = "unknown outcome: " + "5" * 88 + " not seen confirmed after 90 s"
    fill = Fill(outcome == FILLED, Side(side), "MINT1234xyz", error=error or (None if outcome == FILLED else "x"))
    store.attempt(att.finish(fill).row())
    clock.advance(60)


def round_trip(store, clock, pid, model, simulated=False, sold=True):
    """A closed position: a 0.05 SOL buy 2% short of the decision's price, a sale 2% short, 0.000105 SOL of fees each
    (0.42 points of the stake in all): 4.42 points measured against `model`."""
    opened = clock.now()
    record(store, clock, "buy", pos=pid, simulated=simulated, exp=1_000_000, paid=980_000, fee=105_000, model=model)
    if sold:
        record(store, clock, "sell", pos=pid, simulated=simulated, exp=50_000_000, paid=49_000_000, fee=105_000)
    store.conn.execute("INSERT INTO positions(id, mint, symbol, strategy, status, opened_at, closed_at, entry_sol, "
                       "realized_sol, pnl_sol) VALUES (?, 'M', 'M', 'boost', 'closed', ?, ?, 0.05, 0.05, 0.0)",
                       (pid, opened, clock.now()))
    store.conn.commit()


# ---------------------------------------------------------------- the rules on the record

def test_one_landing_over_20_s_breaks_the_rule_and_refusals_or_expiries_never_count():
    store, clock = Store(":memory:"), SimClock(NOW)
    for outcome in (REFUSED, EXPIRED):
        record(store, clock, outcome=outcome, landing=60.0)
    record(store, clock, landing=19.9)
    assert stage.check(store, False, 0.0) is None
    record(store, clock, side="sell", outcome=FAILED, landing=20.5)   # landed with an error: it landed
    found = stage.check(store, False, 0.0)
    assert found["rule"] == "landing over 20 s" and "a sell of MINT1234 took 20.5 s" in found["why"]


def test_two_landings_over_10_s_within_10_in_a_row_break_it_and_further_apart_dont():
    store, clock = Store(":memory:"), SimClock(NOW)
    record(store, clock, landing=11.0)
    for _ in range(9):                        # the next slow one is the 11th landing: never 2 in any 10
        record(store, clock, landing=4.0)
    record(store, clock, landing=12.0)
    assert stage.check(store, False, 0.0) is None
    for _ in range(8):
        record(store, clock, landing=4.0)
    record(store, clock, landing=13.0)        # 12.0 and 13.0 are 9 landings apart: both in the last 10
    found = stage.check(store, False, 0.0)
    assert found["rule"] == "slow landings" and "(12.0, 13.0 s; the limit is 1)" in found["why"]


def test_an_unknown_outcome_breaks_it_and_only_what_came_after_the_reset_counts():
    store, clock = Store(":memory:"), SimClock(NOW)
    record(store, clock, outcome=UNKNOWN)
    record(store, clock, landing=25.0)
    found = stage.check(store, False, 0.0)
    assert found["rule"] == "unknown outcome" and "<sig>" in found["why"]
    assert stage.check(store, False, clock.now()) is None      # the owner's reset: those were diagnosed
    assert stage.check(store, True, 0.0) is None                # paper's rows and live's are apart


def test_execution_drag_counts_from_20_round_trips_against_the_model_kept_with_each_buy():
    store, clock = Store(":memory:"), SimClock(NOW)
    for i in range(19):
        round_trip(store, clock, f"P{i}", model=1.42)           # 3 points over the model each
    d = stage.drag(store, False, 0.0)
    assert d["n"] == 19 and d["cost"] == pytest.approx(4.42) and d["drag"] == pytest.approx(3.0)
    assert stage.check(store, False, 0.0) is None               # not before 20 round trips
    round_trip(store, clock, "P19", model=1.42)
    found = stage.check(store, False, 0.0)
    assert found["rule"] == "execution drag"
    assert "execution cost 4.4 points a round trip against the model's 1.4 over 20 round trips: +3.0" in found["why"]


def test_drag_skips_what_it_cant_measure_and_adds_the_fees_of_buys_that_failed():
    store, clock = Store(":memory:"), SimClock(NOW)
    for i in range(20):
        round_trip(store, clock, f"P{i}", model=2.52)           # 1.9 points over the model
    round_trip(store, clock, "OLD", model=None)                 # bought before the estimate was kept
    round_trip(store, clock, "GONE", model=1.0, sold=False)     # written off: no sale to measure
    assert stage.drag(store, False, 0.0)["n"] == 20 and stage.check(store, False, 0.0) is None
    for i in range(10):                                         # 10 buys that landed and failed: 0.21 points each
        record(store, clock, "buy", outcome=FAILED, pos=f"F{i}", fee=105_000)
    d = stage.drag(store, False, 0.0)
    assert d["drag"] == pytest.approx(1.9 + 10 * 0.21 / 20)
    assert stage.check(store, False, 0.0)["rule"] == "execution drag"
    # the token account's cost is taken as modeled: 0.00001 SOL is 0.02 points of 0.05 SOL
    assert stage.drag(store, False, 0.0, account_sol=0.00001)["cost"] == pytest.approx(d["cost"] + 0.02)


# ---------------------------------------------------------------- the pause itself

def test_a_stage_pause_stops_new_buys_live_only_and_a_reset_starts_its_evidence_again():
    rm = RiskManager(RiskConfig())
    rm.state.stage_pause = {"rule": "slow landings", "why": "x", "at": NOW}
    ok, why = rm.can_trade(NOW)
    assert not ok and why.startswith("paused by a live stage rule: slow landings")
    assert _decision(why) == "paused" and decision_class("paused") == "account"   # a BOOST refusal's class
    rm.stage_enforced = False                                  # paper, whatever risk.paper_ignores_pauses says
    assert rm.can_trade(NOW) == (True, "") and rm.pause(NOW) == ""
    rm.resume(1.0, now=NOW + 5)
    assert rm.state.stage_pause is None and rm.state.stage_since == NOW + 5
    rm.resume(1.0, now=NOW + 99)                                # nothing to clear: the evidence stays where it was
    assert rm.state.stage_since == NOW + 5


def test_the_rules_are_read_again_only_when_something_new_was_recorded(monkeypatch):
    store, clock, rm = Store(":memory:"), SimClock(NOW), RiskManager(RiskConfig())
    reads = []
    real = stage.check
    monkeypatch.setattr(stage, "check", lambda *a, **k: reads.append(1) or real(*a, **k))
    record(store, clock, landing=4.0)
    assert stage.fire(rm, store, False, NOW) is None and stage.fire(rm, store, False, NOW) is None
    assert len(reads) == 1                                      # the minute's check: nothing new, nothing read
    round_trip(store, clock, "P0", model=4.42)                  # a new attempt and a closed position
    assert stage.fire(rm, store, False, NOW) is None and len(reads) == 2
    record(store, clock, landing=21.0)
    assert stage.fire(rm, store, False, NOW).startswith("LIVE STAGE PAUSE (landing over 20 s)")
    assert rm.state.stage_pause["at"] == NOW and stage.fire(rm, store, False, NOW) is None and len(reads) == 3


async def test_a_slow_live_buy_pauses_the_next_buys_until_the_owners_reset_and_a_restart_keeps_it(tmp_path):
    kp, clock, db = Keypair(), SimClock(NOW), tmp_path / "live.db"
    ex = executor(kp, clock, send_s=21.0)                       # a congested node: 21 s to send
    eng, _ = make(Store(db), executor=ex, clock=clock)
    eng.notifier = Notes()
    assert eng.risk.stage_enforced and eng.risk.can_trade(clock.now())[0]
    assert (await ex.buy(buy(clock))).success                   # recorded by the engine; the buy itself stands
    ok, why = eng.risk.can_trade(clock.now())
    assert not ok and "landing over 20 s" in why
    for _ in range(3):
        await asyncio.sleep(0)                                  # the message goes out beside the order
    [(kind, text)] = eng.notifier.sent
    assert kind == "halt" and text.startswith("LIVE STAGE PAUSE (landing over 20 s): a buy of ")
    assert "took 23.0 s from the decision" in text and "still managed and sold" in text
    assert "`memebot reset-kill-switch`" in text
    assert eng.store.kv_get("risk_state")["stage_pause"]["rule"] == "landing over 20 s"   # saved as it fired
    # a sale still goes out and is recorded: the pause holds new buys only, and says nothing twice
    seller = executor(kp, clock, **HOLDS)
    seller.on_attempt = eng._record_attempt
    assert (await seller.sell(sale(clock))).success
    await asyncio.sleep(0)
    assert len(eng.notifier.sent) == 1 and rows(eng.store)[-1]["side"] == "sell"
    # a restart keeps it
    eng2, _ = make(Store(db), executor=executor(kp, clock), clock=clock)
    eng2.notifier = Notes()
    eng2.restore_state()
    assert not eng2.risk.can_trade(clock.now())[0] and eng2._stage_check() is None
    # only the owner's command clears it (run while the bot runs: picked up within a minute)
    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text(f"storage:\n  db_path: {db.as_posix()}\n")
    assert cmd_reset_kill_switch(argparse.Namespace(config=str(cfg_path))) == 0
    eng2._pick_up_manual_reset(1.0)
    assert eng2.risk.can_trade(clock.now())[0] and eng2.risk.state.stage_since > clock.now()
    assert eng2._stage_check() is None                          # the diagnosed attempt doesn't pause it again
    [reset] = eng2.store.query("SELECT message FROM events WHERE kind = 'kill_switch_reset'")
    assert "live stage rule (landing over 20 s" in reset["message"]


async def test_paper_reports_what_real_money_would_have_done_and_trades_on():
    eng, clock = make()
    eng.notifier = Notes()
    assert not eng.risk.stage_enforced
    record(eng.store, clock, outcome=UNKNOWN, simulated=True)
    msg = eng._stage_check()
    assert msg.startswith("Live stage rule on paper's simulated steps (unknown outcome)")
    assert "Real money would pause new buys here" in msg and "paper keeps trading" in msg
    # what paper does and how it labels its buys don't change: the risk gates don't see it
    assert eng.risk.can_trade(clock.now()) == (True, "") and eng.risk.pause(clock.now()) == ""
    assert eng.store.query("SELECT COUNT(*) FROM events WHERE kind = 'halt'")[0][0] == 1
    assert eng._stage_check() is None                           # said once
    report = eng.daily_report(utc_day(clock.now())).splitlines()
    assert any(line.startswith("Real money would have paused new buys on ") for line in report)


async def test_a_buy_keeps_the_models_round_trip_estimate_with_its_attempt():
    eng, _ = engine()
    eng.sol_price = 150.0
    eng.pool_prices = chain({"OK": 0.90})
    t, st = trigger(eng, "OK")
    assert await eng._boost_buy(t, st, True, "", NOW) == 1
    [r] = rows(eng.store)
    assert 4.5 < json.loads(r["data"])["model_cost_pct"] < 10.0   # the curve's 1.25% each way, its 2% pads and more


# ---------------------------------------------------------------- no entry on a stale quote

async def test_a_buy_whose_quote_is_over_2_s_old_at_the_send_isnt_sent():
    kp, clock, store = Keypair(), SimClock(NOW), Store(":memory:")
    ex = executor(kp, clock, store, sim_s=2.5)
    fill = await ex.buy(buy(clock))
    assert not fill.success and fill.error.startswith(stage.STALE_QUOTE) and not ex.rpc.sent
    assert "2.5 s old at the send (the first live stage's limit is 2 s)" in fill.error
    [r] = rows(store)
    assert r["outcome"] == REFUSED and r["sent_at"] is None and json.loads(r["data"])["quote_age_s"] == 2.5
    ex = executor(kp, clock, store, sim_s=1.5)                  # within the limit: sent
    assert (await ex.buy(buy(clock))).success and ex.rpc.sent


async def test_a_sale_and_a_sweep_go_out_on_an_old_quote():
    kp, clock = Keypair(), SimClock(NOW)
    ex = executor(kp, clock, sim_s=5.0, **HOLDS)
    assert (await ex.sell(sale(clock))).success and ex.rpc.sent
    sweep = OrderRequest(mint="USDC", side=Side.BUY, stage=Stage.ESTABLISHED, sol_amount=0.1, strategy="sweep")
    assert ex._stale_quote(sweep, clock.now() - 30) is None
    urgent = sale(clock)
    urgent.urgent = True
    assert ex._stale_quote(urgent, clock.now() - 30) is None


# ---------------------------------------------------------------- what the owner reads

def test_the_report_and_doctor_lines_show_the_stage_its_rules_and_the_pause():
    store, clock = Store(":memory:"), SimClock(NOW)
    assert stage.stage_lines(store, NOW, {}, False) == [] and stage.doctor_line(store, NOW, {}, False) is None
    round_trip(store, clock, "P0", model=3.42)
    record(store, clock, landing=12.0, priority=0.00002)
    record(store, clock, outcome=REFUSED, error=f"{stage.STALE_QUOTE}, 2.4 s old at the send")
    lines = stage.stage_lines(store, clock.now(), {}, False)
    assert lines[0].startswith("Live stage (research/STATUS.md section 3): 1 round trips of 100, day 1 of 14")
    assert "landing max 12.0 s (pause over 20 s), 1 of the last 3 over 10 s (pause at 2 of 10)" in lines[1]
    assert "execution drag +1.0 points a round trip over the model (4.4 against 3.4) on 1" in lines[1]
    assert "buys refused on a quote over 2 s old 1" in lines[1]
    assert lines[2] == ("  buys by priority fee (Ideas #272): 0.0001 SOL: 1 sent, 0 not filled, landing median 3.0 s; "
                        "0.00002 SOL: 1 sent, 0 not filled, landing median 12.0 s")
    assert lines[3] == "  no rule broken: new buys allowed"
    assert stage.doctor_line(store, NOW, {}, False) == (True, "live stage rules (landing, execution drag, unknown "
                                                              "outcomes): none broken")
    rs = {"stage_pause": {"rule": "slow landings", "why": "2 of 10", "at": NOW}, "stage_since": NOW + 1}
    lines = stage.stage_lines(store, clock.now(), rs, False)
    assert "rules since the last reset" in lines[1] and lines[-1].startswith("  New buys PAUSED by the live stage rule")
    ok, text = stage.doctor_line(store, NOW, rs, False)
    assert ok is False and "reset-kill-switch" in text
    paper = Store(":memory:")
    record(paper, clock, simulated=True, quote_age=2.5)
    lines = stage.stage_lines(paper, clock.now(), {}, True)
    assert lines[0].startswith("Live stage rules on paper's simulated steps (real money only enforces them)")
    assert "buys whose quote was over 2 s old at the send 1 (live refuses them)" in lines[0]
    assert lines[1] == "  real money would not have paused on them"
    assert stage.doctor_line(paper, NOW, rs, True)[0] is None
