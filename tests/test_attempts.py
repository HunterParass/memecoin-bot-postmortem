"""Every order attempt recorded step by step (research/STATUS.md section 3, the eleventh review's timings): the
decision, the quote, the build, the simulation, the send, the landing slot and the confirmation, with the quote, the
minimum out, our price floor and what it paid; refusals before sending too. Fakes only: no network, real signing."""

import argparse
import logging
import re
import sqlite3

import pytest
from solders.keypair import Keypair

from memebot.config import ExecutionConfig
from memebot.execution.attempts import (
    EXPIRED,
    FAILED,
    FILLED,
    REFUSED,
    STEPS,
    UNKNOWN,
    Attempt,
    attempt_lines,
    reason_key,
)
from memebot.execution.live import LiveExecutor
from memebot.execution.wallet import Wallet
from memebot.models import Fill, OrderRequest, Position, Side, Stage
from memebot.portfolio.store import SCHEMA, Store
from memebot.utils.clock import SimClock

from .test_boost import NOW
from .test_opportunity_ledger_oct20 import engine, ledger
from .test_review_oct21b import chain, trigger
from .test_route_build import MINT, BuildJupiter, BuildRpc, build_response

SLOT, BLOCK_TIME = 371_000_123, 1_790_000_002
PRIORITY_LAMPORTS = 100_000          # 0.0001 SOL: execution.priority_fee_sol
LANDED = {"confirmationStatus": "confirmed", "err": None, "slot": SLOT}
SLIPPAGE_ERR = {"InstructionError": [3, {"Custom": 6001}]}


@pytest.fixture(autouse=True)
def fast_settling(monkeypatch):
    monkeypatch.setattr(LiveExecutor, "poll_s", 0.0)
    monkeypatch.setattr(LiveExecutor, "meta_wait_s", 0.0)


class ChainRpc(BuildRpc):
    """BuildRpc with what a real node adds, on a simulated clock: each answer takes its time (the route 0.2 s at the
    Jupiter fake, the simulation 0.3 s, the send 0.1 s, a status read 0.5 s), statuses carry the landing slot, and
    the transaction record its slot, block time, signature and compute used. `status`: what getSignatureStatuses
    answers (an Exception is raised); `height`: the block height (a blockhash valid to 123 dies past it)."""

    def __init__(self, clock, status=LANDED, height=0, **kw):
        super().__init__(**kw)
        self.clock, self.status, self.height = clock, status, height

    async def simulate_transaction(self, b64, watch=None):
        self.clock.advance(0.3)
        return await super().simulate_transaction(b64, watch)

    async def send_transaction(self, b64, skip_preflight=True):
        self.clock.advance(0.1)
        return await super().send_transaction(b64)

    async def signature_status(self, sig, search_history=False):
        self.clock.advance(0.5)
        if isinstance(self.status, Exception):
            raise self.status
        return self.status

    async def get_block_height(self):
        return self.height

    async def get_transaction(self, sig):
        tx = await super().get_transaction(sig)
        tx.update(slot=SLOT, blockTime=BLOCK_TIME)
        tx["transaction"]["signatures"] = [sig]
        tx["meta"].update(fee=5_000 + PRIORITY_LAMPORTS, computeUnitsConsumed=61_234,
                          err=(self.status or {}).get("err") if isinstance(self.status, dict) else None)
        return tx


class SlowJupiter(BuildJupiter):
    def __init__(self, clock, response):
        super().__init__(response)
        self.clock = clock

    async def build(self, *a, **kw):
        self.clock.advance(0.2)
        return await super().build(*a, **kw)


def recorder(store):
    return lambda att: store.attempt(att.row())


def live(kp, clock, store=None, **rpc):
    rpc = ChainRpc(clock, **rpc)
    sale = rpc.token_raw > 0
    resp = build_response(kp.pubkey(), out=60_000_000, min_out=54_000_000) if sale else build_response(kp.pubkey())
    ex = LiveExecutor(ExecutionConfig(router="build"), Wallet(kp), rpc, SlowJupiter(clock, resp), pumpportal=None,
                      clock=clock)
    if store is not None:
        ex.on_attempt = recorder(store)
    return ex


def buy(clock, ref_usd=7.5, **kw):
    """0.05 SOL at $150 a SOL: the route's 1.0 token (1,000,000 raw) is $7.50 a token. Decided a second before."""
    return OrderRequest(mint=MINT, side=Side.BUY, stage=Stage.CURVE, sol_amount=0.05, slippage_bps=1500,
                        sol_price_usd=150.0, reference_price_usd=ref_usd, decided_at=clock.now() - 1.0,
                        position_id="P1", strategy="boost", reason="BOOST: 88% of graduation", **kw)


def sale(clock, pos="P1"):
    return OrderRequest(mint=MINT, side=Side.SELL, stage=Stage.MIGRATED, token_amount=1.0, slippage_bps=1000,
                        sol_price_usd=150.0, reference_price_usd=8.5, decided_at=clock.now(), position_id=pos,
                        strategy="boost", reason="hybrid exit")


def rows(store):
    return store.query("SELECT * FROM order_attempts ORDER BY id")


def stamps_in_order(r) -> list[str]:
    """The steps this attempt reached, checked to be in order on both clocks."""
    seen = [s for s in STEPS if r[f"{s}_at"] is not None]
    walls = [r[f"{s}_at"] for s in seen]
    monos = [r[f"{s}_mono"] for s in seen if r[f"{s}_mono"] is not None]
    assert walls == sorted(walls) and monos == sorted(monos), (seen, walls)
    return seen


# ---------------------------------------------------------------- the outcomes

async def test_a_filled_buy_keeps_every_step_its_amounts_and_its_record():
    kp, clock, store = Keypair(), SimClock(), Store(":memory:")
    req = buy(clock)
    fill = await live(kp, clock, store).buy(req)
    assert fill.success
    [r] = rows(store)
    assert stamps_in_order(r) == list(STEPS)
    assert (r["outcome"], r["side"], r["mint"], r["simulated"], r["router"]) == (FILLED, "buy", MINT, 0, "build")
    assert (r["position_id"], r["strategy"], r["try_no"], r["builds"]) == ("P1", "boost", 1, 1)
    assert r["signature"] == fill.signature and r["landed_slot"] == SLOT and r["block_time"] == BLOCK_TIME
    # the decision a second before the order, the route 0.2 s, the simulation 0.3 s, then the send and a status read
    t0 = r["started_at"]
    assert r["decided_at"] == pytest.approx(t0 - 1.0) and r["quoted_at"] == pytest.approx(t0 + 0.2)
    assert r["sim_at"] == pytest.approx(t0 + 0.5) and r["sent_at"] == pytest.approx(t0 + 0.5)
    assert r["confirmed_at"] == pytest.approx(t0 + 1.1) and r["sim_result"] == "ok"
    # the route's quote and minimum, our floor (7.5 $/token at 15% slippage less REF_TOLERANCE 10%: 0.75 of the
    # expected 1.0 token), what it paid, and the fees and compute its record shows
    assert (r["expected_out"], r["quoted_out"], r["min_out"], r["floor_out"]) == (1_000_000, 1_000_000, 900_000,
                                                                                   750_000)
    assert r["paid_out"] == 1_000_000 and r["sol_change_lamports"] == -50_000_000 and r["in_raw"] == 50_000_000
    assert r["fee_lamports"] == 105_000 and r["priority_fee_lamports"] == PRIORITY_LAMPORTS
    assert r["cu_consumed"] == 61_234 and r["compute_units"] == 300_000 and r["priority_fee_sol"] == 0.0001
    assert r["reference_price_usd"] == 7.5 and r["slippage_bps"] == 1500 and r["size_sol"] == 0.05
    assert r["error"] is None and r["ts"] == r["done_at"]


async def test_an_on_chain_failure_is_failed_with_its_landing_and_fee():
    kp, clock, store = Keypair(), SimClock(), Store(":memory:")
    landed_failed = {"confirmationStatus": "confirmed", "err": SLIPPAGE_ERR, "slot": SLOT}
    fill = await live(kp, clock, store, status=landed_failed).buy(buy(clock))
    assert not fill.success and fill.error.startswith("tx error")
    [r] = rows(store)
    assert r["outcome"] == FAILED and r["signature"] == fill.signature and "sent" in stamps_in_order(r)
    assert r["confirmed_at"] is not None and r["landed_slot"] == SLOT and r["block_time"] == BLOCK_TIME
    assert r["fee_lamports"] == 105_000 and r["paid_out"] is None                 # it paid its fee, nothing else
    assert r["error_key"] == "tx error: {'InstructionError': [3, {'Custom': 6001}]}"


async def test_a_refusal_under_our_price_floor_is_recorded_unsent():
    """$1 a token is what the decision read: 7.5 tokens expected, a floor of 5.6; the route offers 1.0 (min 0.9)."""
    kp, clock, store = Keypair(), SimClock(), Store(":memory:")
    ex = live(kp, clock, store)
    fill = await ex.buy(buy(clock, ref_usd=1.0))
    assert not fill.success and "under our own price floor" in fill.error and not ex.rpc.sent
    [r] = rows(store)
    assert r["outcome"] == REFUSED and r["sent_at"] is None and r["signature"] is None and r["sim_at"] is None
    assert stamps_in_order(r) == ["decided", "started", "quote_asked", "quoted", "built", "done"]
    assert (r["expected_out"], r["quoted_out"], r["min_out"], r["floor_out"]) == (7_500_000, 1_000_000, 900_000,
                                                                                   5_625_000)
    assert r["error_key"] == "jupiter build: minimum out # under our own price floor # (the route's quote: #)"


async def test_a_simulation_refusal_and_a_preflight_refusal_are_recorded_too():
    kp, clock, store = Keypair(), SimClock(), Store(":memory:")
    ex = live(kp, clock, store, after_tokens=10)          # the tokens wouldn't arrive
    assert not (await ex.buy(buy(clock))).success
    ex.rpc.token_raw = 0
    assert (await ex.sell(sale(clock))).error == "no token balance"
    sim, empty = rows(store)
    assert sim["outcome"] == REFUSED and sim["sim_result"].startswith("simulated buy delivers 10 tokens")
    assert sim["sim_at"] is not None and sim["sent_at"] is None
    assert empty["outcome"] == REFUSED and empty["quote_asked_at"] is None and empty["error"] == "no token balance"


async def test_a_retried_sale_is_try_2_and_the_next_sale_after_a_fill_is_try_1_again():
    kp, clock, store = Keypair(), SimClock(), Store(":memory:")
    failed = {"confirmationStatus": "confirmed", "err": SLIPPAGE_ERR, "slot": SLOT}
    for status in (failed, LANDED, LANDED):     # the slippage failure, its retry, a later sale of the same position
        ex = live(kp, clock, store, status=status, token_raw=1_000_000, after_tokens=0, after_sol=10.059)
        await ex.sell(sale(clock))
        clock.advance(10)
    await live(kp, clock, store, token_raw=1_000_000, after_tokens=0, after_sol=10.059).sell(sale(clock, pos="P2"))
    got = [(r["position_id"], r["outcome"], r["try_no"]) for r in rows(store)]
    assert got == [("P1", FAILED, 1), ("P1", FILLED, 2), ("P1", FILLED, 1), ("P2", FILLED, 1)]
    r = rows(store)[1]
    assert r["paid_out"] == 59_000_000 + 105_000          # the SOL it paid before the transaction's fee
    assert r["min_out"] == 54_000_000 and r["expected_out"] == pytest.approx(56_666_666, abs=1)


async def test_a_route_built_again_after_going_stale_counts_both_builds():
    kp, clock, store = Keypair(), SimClock(), Store(":memory:")
    ex = live(kp, clock, store)
    sims = {"n": 0}
    real = ex.rpc.simulate_transaction

    async def slow_first(b64, watch=None):
        sims["n"] += 1
        if sims["n"] == 1:
            clock.advance(31.0)                           # a slow RPC: the first route is dead by its checks' end
        return await real(b64, watch)
    ex.rpc.simulate_transaction = slow_first
    assert (await ex.buy(buy(clock))).success
    [r] = rows(store)
    assert r["builds"] == 2 and '"stale_route_1_s"' in r["data"]
    assert r["sent_at"] - r["quoted_at"] == pytest.approx(0.3)   # the quote that was sent, not the stale one


async def test_an_unknown_outcome_and_an_expired_one_are_told_apart():
    kp, clock, store = Keypair(), SimClock(), Store(":memory:")
    fill = await live(kp, clock, store, status=RuntimeError("429")).buy(buy(clock))
    assert not fill.success and fill.error.startswith("unknown outcome")
    fill = await live(kp, clock, store, status=None, height=10**6).buy(buy(clock))
    assert not fill.success and "blockhash expired" in fill.error
    unknown, expired = rows(store)
    assert unknown["outcome"] == UNKNOWN and unknown["sent_at"] is not None and unknown["confirmed_at"] is None
    assert len(unknown["signature"]) > 60 and '"chain":"unknown"' in unknown["data"]   # its own, to look up later
    assert expired["outcome"] == EXPIRED and expired["confirmed_at"] is None and expired["landed_slot"] is None
    assert '"rebroadcasts":' in unknown["data"]                 # re-sent every 2 s while it waited


async def test_a_journal_write_that_fails_never_touches_the_trade(caplog, monkeypatch):
    kp, clock = Keypair(), SimClock()
    ex = live(kp, clock)

    def locked(att):
        raise sqlite3.OperationalError("database is locked")
    ex.on_attempt = locked
    with caplog.at_level(logging.WARNING, logger="memebot.execution.attempts"):
        fill = await ex.buy(buy(clock))
    assert fill.success and ex.rpc.sent and "couldn't record the buy attempt" in caplog.text
    # nor a record that can't even start, or a step that can't be noted: the order goes on without them
    monkeypatch.setattr(Attempt, "begin", classmethod(lambda cls, *a: 1 / 0))
    ex = live(kp, clock)
    req = buy(clock)
    assert (await ex.buy(req)).success and req.attempt is None
    monkeypatch.undo()
    monkeypatch.setattr(Attempt, "note", lambda self, *a, **k: 1 / 0)
    ex, store = live(kp, clock), Store(":memory:")
    ex.on_attempt = recorder(store)
    assert (await ex.buy(buy(clock))).success
    [r] = rows(store)
    assert r["outcome"] == FILLED and r["sent_at"] is None    # the notes were lost; the outcome wasn't


async def test_a_stop_mid_order_is_recorded_as_far_as_it_got():
    import asyncio

    kp, clock, store = Keypair(), SimClock(), Store(":memory:")
    ex = live(kp, clock, store)

    async def stopped(sig, search_history=False):
        raise asyncio.CancelledError
    ex.rpc.signature_status = stopped
    with pytest.raises(asyncio.CancelledError):
        await ex.buy(buy(clock))
    [r] = rows(store)
    assert r["outcome"] == UNKNOWN and r["sent_at"] is not None and r["error"].startswith("CancelledError")


# ---------------------------------------------------------------- the journal

def test_an_old_journal_gets_the_table_and_keeps_its_rows(tmp_path):
    db = tmp_path / "old.db"
    old = re.sub(r"CREATE TABLE IF NOT EXISTS order_attempts \(.*?\);\n", "", SCHEMA, flags=re.S)
    old = "\n".join(line for line in old.splitlines() if "idx_attempts" not in line)
    assert "order_attempts" not in old
    conn = sqlite3.connect(db)
    conn.executescript(old)
    conn.execute("INSERT INTO trades(ts, mint, side, success) VALUES (1.0, 'OLD', 'buy', 1)")
    conn.commit()
    conn.close()
    assert attempt_lines(Store.reader(db), NOW) == []          # read-only, before the upgrade: nothing, no error
    store = Store(db)                                            # the new code opens it
    assert store.query("SELECT mint FROM trades")[0]["mint"] == "OLD"
    att = Attempt(side="sell", mint="M", clock=SimClock(NOW), position_id="P9")
    att.mark("started")
    store.attempt(att.finish(Fill(False, Side.SELL, "M", error="no token balance")).row())
    [r] = rows(store)
    assert (r["outcome"], r["try_no"], r["position_id"], r["ts"]) == (REFUSED, 1, "P9", NOW)
    Store(db)                                                    # opened again: nothing changes
    assert len(rows(Store(db))) == 1


def test_attempts_are_kept_when_the_journal_is_pruned():
    store = Store(":memory:")
    att = Attempt(side="buy", mint="M", clock=SimClock(NOW - 400 * 86400))
    store.attempt(att.finish(Fill(False, Side.BUY, "M", error="insufficient SOL (0.0100)")).row())
    store.prune(NOW)
    store.prune_raw(NOW)
    assert len(rows(store)) == 1


def test_the_summary_shows_landing_times_quote_ages_and_reasons():
    store = Store(":memory:")
    clock = SimClock(NOW - 3600)

    def attempt(landing_s, outcome=FILLED, error=None, quote_age=0.4, mono=True):
        att = Attempt(side="buy", mint="M", clock=clock, position_id=None)
        t, m = clock.now(), 1000.0
        att.stamps.update(decided=(t, m if mono else None), quoted=(t + 1, m + 1), sent=(t + 1 + quote_age, None))
        if outcome in (FILLED, FAILED):
            att.stamps["confirmed"] = (t + landing_s, m + landing_s if mono else None)
        if outcome == REFUSED:
            att.stamps.pop("sent")
        fill = Fill(outcome == FILLED, Side.BUY, "M", error=error)
        att.chain = "expired" if outcome == EXPIRED else None
        store.attempt(att.finish(fill).row())
        clock.advance(60)
    for s in (2, 3, 4, 5, 6, 7, 8, 9, 11, 12):
        attempt(s)
    attempt(25.0, mono=False)                                   # by the wall clock when there's no monotonic pair
    attempt(3.0, outcome=FAILED, error="tx error: {'InstructionError': [3, {'Custom': 6001}]}")
    attempt(0, outcome=REFUSED, error="jupiter build: minimum out 812345 under our own price floor 900000 (x)")
    attempt(0, outcome=REFUSED, error="jupiter build: minimum out 712345 under our own price floor 800000 (x)")
    attempt(0, outcome=EXPIRED, error="not confirmed before its blockhash expired (it can't land now)", quote_age=2.5)
    lines = attempt_lines(store, NOW, days=7)
    # one coin, no position: the four not filled after the last fill are its tries 1-4 (3 retries)
    assert lines[0] == ("Order attempts, last 7 days (live): 15 (15 buys, 0 sales, 3 retries): 11 filled, 1 failed, "
                        "1 expired unlanded, 2 refused unsent, 0 unknown")
    assert lines[1] == ("  decision -> landing: median 7.0 s, p90 12.0 s, max 25.0 s over 12 landed; over 20 s: 1; "
                        "over 10 s among the last 10: 3")
    assert "quote age at the send: median 0.4 s" in lines[2] and "(over 2 s: 1)" in lines[2]
    assert lines[3].startswith("  not filled, by reason: refused: jupiter build: minimum out # under our own price "
                               "floor # (x) (2); ")
    assert "expired: not confirmed before its blockhash expired" in lines[3]
    assert attempt_lines(store, NOW + 30 * 86400, days=7) == []   # nothing in the window


def test_reason_keys_group_amounts_but_keep_error_codes():
    assert reason_key("simulated sell pays +0.00012 SOL, the route promised at least 0.05400") == \
        "simulated sell pays # SOL, the route promised at least #"
    assert reason_key("tx error: {'InstructionError': [3, {'Custom': 6001}]}") == \
        "tx error: {'InstructionError': [3, {'Custom': 6001}]}"
    assert reason_key(f"unknown outcome: {'5' * 88} not seen confirmed after 90 s") == \
        "unknown outcome: <sig> not seen confirmed after 90 s"
    assert reason_key(None) is None
    from memebot.execution import attempts
    from memebot.execution import live as live_module

    assert attempts.UNKNOWN_PREFIX == live_module.UNKNOWN_OUTCOME


# ---------------------------------------------------------------- the engine and paper

async def test_a_boost_buy_links_its_decision_its_attempt_and_its_position():
    """Paper records the same shape (simulated=1); the decision is the rule's checks done (validated_at), and the
    opportunity ledger's "decide" names the position id the order carried and the position took."""
    eng, _ = engine()
    eng.sol_price = 150.0
    eng.pool_prices = chain({"OK": 0.90})
    t, st = trigger(eng, "OK")
    assert await eng._boost_buy(t, st, True, "", NOW) == 1
    [pos] = eng.portfolio.open_positions()
    [d] = [d for m, msg, d in ledger(eng) if m == "OK" and msg == "decide"]
    [r] = rows(eng.store)
    assert d["position_id"] == pos.id == r["position_id"]
    assert r["simulated"] == 1 and r["router"] == "paper" and r["outcome"] == FILLED and r["strategy"] == "boost"
    assert r["decided_at"] == d["validated_at"] == NOW and r["decided_mono"] is not None
    assert stamps_in_order(r) == ["decided", "started", "quote_asked", "quoted", "built", "sent", "confirmed", "done"]
    assert r["signature"] == pos.entry_sig and r["paid_out"] > 0 and r["quoted_out"] > 0
    assert r["floor_out"] < r["min_out"] <= r["quoted_out"] <= r["expected_out"]
    assert attempt_lines(eng.store, NOW + 60)[0].startswith("Order attempts, last 7 days (paper, simulated steps): "
                                                            "1 (1 buys, 0 sales, 0 retries): 1 filled")
    # a refused buy is still answered by the ledger, without a position id: nothing was sent
    t2, st2 = trigger(eng, "LATE")
    eng.pool_prices = chain({"LATE": 0.70})
    assert await eng._boost_buy(t2, st2, True, "", NOW) == 0
    [d2] = [d for m, msg, d in ledger(eng) if m == "LATE" and msg == "decide"]
    assert "position_id" not in d2 and len(rows(eng.store)) == 1


async def test_paper_refuses_under_the_floor_unsent_as_live_does():
    eng, _ = engine()
    eng.sol_price = 150.0
    eng.pool_prices = chain({"DROP": 0.90})
    t, st = trigger(eng, "DROP")

    async def spiked(req):
        return req.reference_price_usd * 2.0   # the coin doubled between the decision and the build: half the tokens
    eng.executor.requote = spiked
    assert await eng._boost_buy(t, st, True, "", NOW) == 0
    [r] = rows(eng.store)
    assert r["outcome"] == REFUSED and r["sent_at"] is None and r["confirmed_at"] is None and r["simulated"] == 1
    assert r["min_out"] < r["floor_out"] and "under our price floor" in r["error"]


async def test_a_live_sale_from_the_engine_carries_its_decision_and_position(tmp_path):
    from .test_concurrency_audit_oct11 import make

    kp = Keypair()
    clock = SimClock(NOW)
    ex = live(kp, clock, token_raw=1_000_000, after_tokens=500_000, after_sol=10.059)
    eng, _ = make(Store(tmp_path / "j.db"), executor=ex, clock=clock)
    # graduated a minute ago: the BOOST sale's 10% slippage, which the route's minimum (54 of 60) clears
    pos = Position(mint=MINT, symbol="M", strategy="boost", stage=Stage.MIGRATED, entry_price_usd=7.5, entry_sol=0.05,
                   tokens=1.0, opened_at=NOW - 300, migrated_at=NOW - 60)
    eng.portfolio.positions[MINT] = pos
    assert await eng._sell(pos, 0.5, "take profit", False, NOW, 8.5)
    [r] = rows(eng.store)
    assert (r["position_id"], r["side"], r["outcome"], r["decided_at"], r["strategy"]) == (pos.id, "sell", FILLED,
                                                                                           NOW, "boost")
    assert r["decided_mono"] is None and r["size_tokens"] == 0.5 and r["in_raw"] == 500_000
    [trade] = eng.store.query("SELECT signature FROM trades WHERE side='sell'")
    assert trade["signature"] == r["signature"]


async def test_the_report_prints_the_attempt_lines(tmp_path, capsys):
    from memebot.cli import cmd_report

    db = tmp_path / "j.db"
    kp, clock = Keypair(), SimClock(__import__("time").time() - 600)
    store = Store(db)
    await live(kp, clock, store).buy(buy(clock))
    store.close()
    cmd_report(argparse.Namespace(config="does-not-exist.yaml", db=str(db), since=None))
    out = " ".join(capsys.readouterr().out.split())
    assert "Order attempts, last 7 days (live): 1 (1 buys, 0 sales, 0 retries): 1 filled" in out
    assert "decision -> landing: median 2.1 s" in out
