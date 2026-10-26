"""The books against the wallet (portfolio/books_check.py, Oct 26 round 4): each drift source of
research/RECONCILIATION_OCT26.md that can be simulated, on a fake chain whose balances move the way a real wallet's do
(rent into a new token account, pump.fun's one-time volume account, fees, the close's refund), with the journal written
the way the engine writes it. Fakes only: no network, nothing signed."""

import argparse
import asyncio
import io

import pytest
from rich.console import Console
from solders.keypair import Keypair

from memebot.config import Config, ExecutionConfig
from memebot.constants import LAMPORTS_PER_SOL, TOKEN_2022_PROGRAM, TOKEN_PROGRAM, USDC_MINT
from memebot.engine import BUYS_IN_FLIGHT_KEY, ENTRY_FIXES_KEY, LATE_SALES_KEY, UNKNOWN_OUTCOME, Engine
from memebot.execution.accounts import TokenAccount
from memebot.execution.live import CLOSE_ACCOUNT_FEE_SOL, LiveExecutor
from memebot.execution.wallet import Wallet
from memebot.models import Fill, Position, Side, Stage
from memebot.portfolio import books_check
from memebot.portfolio.books_check import (
    ANCHOR_KEY,
    ANCHOR_QUIET_S,
    SETTLE_S,
    BooksCheck,
    doctor_line,
    reconcile_command,
)
from memebot.portfolio.store import Store
from memebot.utils.clock import SimClock

from .test_engine import FakeMarket, make_engine

L = LAMPORTS_PER_SOL
RENT = 1_513_840            # a Token-2022 account's rent (research/LIVE_PATH_OCT26.md, #13)
SPL_RENT = 2_039_280        # an SPL Token account's
VOLUME = 1_350_000          # pump.fun's volume accumulator, once per wallet and program (#14)
FEE = 105_000               # a /build swap's fee on the fork (0.000105 SOL)
CLOSE_TX = 5_440            # accounts.reclaim_accounts, one account: 5,000 + (10,000 + 12,000) CU x 0.02 lamports
RAW = 1_000_000 * 10**6     # a million tokens of a 6-decimal coin


class FakeChain:
    """A live executor as the books check sees it: the wallet's lamports and its token accounts, moved the way the
    chain moves them, with each trade's fill as live.fill_from_tx books it (close_empty_accounts on)."""
    simulated = False

    def __init__(self, sol=2.0):
        self.lamports = int(sol * L)
        self.accounts: dict[str, TokenAccount] = {}
        self.fail = False
        self.reads = 0
        self.volume_paid = False
        self.during_read = None   # called inside a read (an order starting meanwhile)

    async def wallet_snapshot(self):
        self.reads += 1
        if self.fail:
            raise RuntimeError("rpc down")
        if self.during_read:
            self.during_read()
        return self.lamports, [TokenAccount(**vars(a)) for a in self.accounts.values()]

    def account(self, mint, raw=0, rent=RENT, address=None, program=TOKEN_2022_PROGRAM, decimals=6):
        addr = address or f"ata-{mint}"
        self.accounts[addr] = TokenAccount(addr, mint, program, raw, decimals, "initialized", rent)
        return self.accounts[addr]

    def buy(self, mint, size=0.05, raw=RAW, sig=None, keep_rent=True):
        new = f"ata-{mint}" not in self.accounts
        rent = RENT if new else 0
        volume = 0 if self.volume_paid else VOLUME
        self.volume_paid = True
        spent = int(size * L) + FEE + rent + volume
        self.lamports -= spent
        (self.accounts.get(f"ata-{mint}") or self.account(mint)).amount += raw
        sol = spent / L
        if keep_rent and rent:   # live: the rent comes back at the close, so the buy books the close fee instead
            sol = sol - rent / L + CLOSE_ACCOUNT_FEE_SOL
        return Fill(True, Side.BUY, mint, sol_amount=sol, token_amount=raw / 1e6, fees_sol=max(FEE / L, sol - size),
                    signature=sig or f"buy-{mint}")

    def sell(self, mint, proceeds, raw=None, sig=None):
        acc = self.accounts[f"ata-{mint}"]
        raw = acc.amount if raw is None else raw
        acc.amount -= raw
        got = int(proceeds * L) - FEE
        self.lamports += got
        return Fill(True, Side.SELL, mint, sol_amount=got / L, token_amount=raw / 1e6, fees_sol=FEE / L,
                    signature=sig or f"sell-{mint}")

    def close(self, mint):
        acc = self.accounts.pop(f"ata-{mint}")
        assert acc.amount == 0
        self.lamports += acc.lamports - CLOSE_TX


def chain_engine(tmp_path, sol=2.0, quiet=True, **exe):
    cfg = Config()
    cfg.strategies.boost.enabled = False
    cfg.storage.db_path = str(tmp_path / "journal.db")
    for k, v in exe.items():
        setattr(cfg.execution, k, v)
    clock = SimClock()
    chain = FakeChain(sol)
    eng = Engine(cfg, FakeMarket(clock), chain, Store(cfg.storage.db_path), clock=clock)
    sent = []

    async def send(kind, msg):
        sent.append(msg)
    eng.notifier.send = send
    books = BooksCheck(eng)
    if quiet:
        clock.advance(ANCHOR_QUIET_S)
    return eng, chain, books, clock, sent


def buy(eng, chain, mint, **kw):
    """A settled live buy as try_enter books it: its position and trade in one write."""
    fill = chain.buy(mint, **kw)
    pos = Position(mint=mint, symbol=mint.lower(), strategy="boost", stage=Stage.CURVE, entry_price_usd=1e-5,
                   entry_sol=fill.sol_amount, tokens=fill.token_amount, opened_at=eng.clock.now(),
                   fees_sol=fill.fees_sol)
    pos.entry_sig = fill.signature
    eng.portfolio.positions[mint] = pos
    eng.store.trade(eng.clock.now(), pos.id, pos.symbol, "boost", fill, "test buy", position=pos)
    return pos


def sell(eng, chain, pos, proceeds, close=True):
    """A settled sale as _sell books it, then the token account's close (engine.reclaim_accounts)."""
    fill = chain.sell(pos.mint, proceeds)
    eng.portfolio.apply_sell(pos, fill, eng.clock.now(), "test sale")
    eng.store.trade(eng.clock.now(), pos.id, pos.symbol, "boost", fill, "test sale", position=pos)
    if close:
        chain.close(pos.mint)
    return fill


async def checks(books, clock, n=1, step=60.0):
    out = None
    for _ in range(n):
        clock.advance(step)
        out = await books.check()
    return out


def cli(eng, action="show", **kw):
    args = argparse.Namespace(action=action, sol=kw.get("sol"), usdc=kw.get("usdc"), mint=kw.get("mint"),
                              note=kw.get("note"), db=None)
    buf = io.StringIO()
    code = reconcile_command(eng.cfg, args, Console(file=buf, width=200))
    return code, buf.getvalue()


# ------------------------------------------------------------------------------------------ what adds up
async def test_a_round_trip_with_rent_the_volume_account_and_the_close_leaves_no_drift(tmp_path):
    eng, chain, books, clock, sent = chain_engine(tmp_path)
    first = await books.check()
    assert first["status"] == "anchored" and first["drift_sol"] == 0
    pos = buy(eng, chain, "AAA")          # pays the token account's rent and the one-time volume account
    res = await checks(books, clock)
    assert res["status"] == "ok" and res["unexplained_sol"] == 0 and not res["tokens"]
    # the buy booked the close ahead: the wallet holds that much more until the account is closed
    assert res["drift_sol"] == pytest.approx(CLOSE_ACCOUNT_FEE_SOL, abs=1e-9)
    sell(eng, chain, pos, 0.06)            # the rent comes back with the close
    res = await checks(books, clock)
    assert res["status"] == "ok" and res["unexplained_sol"] == 0
    assert res["drift_sol"] == pytest.approx(CLOSE_ACCOUNT_FEE_SOL - CLOSE_TX / L, abs=1e-9)
    buy(eng, chain, "BBB")                 # the volume account isn't paid twice; a second buy matches too
    res = await checks(books, clock)
    assert res["status"] == "ok" and res["unexplained_sol"] == 0 and not sent
    rows = eng.store.query("SELECT status FROM books_checks ORDER BY id")
    assert [r["status"] for r in rows] == ["anchored", "ok", "ok", "ok"]
    ok, text = doctor_line(eng.store, clock.now(), eng.cfg)
    assert ok is True and "all explained" in text and "tokens match" in text


async def test_paper_is_skipped_and_run_starts_the_check_for_real_money_only(tmp_path, monkeypatch):
    eng, _, _ = make_engine()
    books = BooksCheck(eng)
    assert await books.tick() is None and await books.check() is None
    assert not eng.store.query("SELECT * FROM books_checks")
    assert doctor_line(eng.store, 0.0, eng.cfg) is None   # paper: no line

    made = []

    class Stub:
        def __init__(self, engine):
            made.append(engine)

        async def tick(self):
            return None
    monkeypatch.setattr(books_check, "BooksCheck", Stub)
    for e in (eng, chain_engine(tmp_path)[0]):
        run = asyncio.create_task(e.run())
        await asyncio.sleep(0.05)
        e.stop()
        await asyncio.wait_for(run, 5.0)
    assert len(made) == 1 and not made[0].executor.simulated


async def test_checks_wait_for_orders_and_run_after_each_trade_settles(tmp_path):
    eng, chain, books, clock, sent = chain_engine(tmp_path)
    assert (await books.tick())["status"] == "anchored"
    assert await books.tick() is None and chain.reads == 1          # not due yet
    eng._trade_epoch += 1
    eng._orders_out = 1                                                # an order is out: never read across it
    clock.advance(100)
    assert await books.tick() is None and chain.reads == 1
    eng._orders_out = 0
    eng._trade_epoch += 1                                              # it settled now
    clock.advance(5)
    assert await books.tick() is None                                  # the node catches up first
    eng._unsaved.append(lambda: None)                                  # a settlement the journal hasn't taken yet
    clock.advance(SETTLE_S)
    assert await books.tick() is None
    eng._unsaved.clear()
    assert (await books.tick())["status"] == "ok" and chain.reads == 2
    clock.advance(60)
    assert await books.tick() is None
    clock.advance(eng.cfg.execution.books_check_interval_s)
    assert (await books.tick())["status"] == "ok" and chain.reads == 3
    # an order that starts while the wallet is read: the reads may straddle it, so they don't count
    chain.during_read = lambda: setattr(eng, "_trade_epoch", eng._trade_epoch + 1)
    clock.advance(eng.cfg.execution.books_check_interval_s)
    assert await books.tick() is None
    assert len(eng.store.query("SELECT * FROM books_checks")) == 3


async def test_a_failed_read_is_journaled_and_never_reads_as_an_empty_wallet(tmp_path):
    eng, chain, books, clock, sent = chain_engine(tmp_path)
    chain.fail = True
    assert (await books.check())["status"] == "unread"
    assert eng.store.kv_get(ANCHOR_KEY) is None and not sent
    ok, text = doctor_line(eng.store, clock.now(), eng.cfg)
    assert ok is None and "couldn't read the wallet" in text and "rpc down" in text
    chain.fail = False
    assert (await books.check())["status"] == "anchored"


async def test_no_anchor_until_quiet_after_a_restart_and_the_anchor_survives_one(tmp_path):
    eng, chain, books, clock, sent = chain_engine(tmp_path, quiet=False)
    assert await books.check() is None and eng.store.kv_get(ANCHOR_KEY) is None
    clock.advance(ANCHOR_QUIET_S)
    assert (await books.check())["status"] == "anchored"
    restarted = BooksCheck(eng)            # a restart keeps measuring from the same anchor at once
    assert (await restarted.check())["status"] == "ok"


# ------------------------------------------------------------------------------- the owner's own moves
async def test_a_deposit_is_alerted_on_the_second_check_and_accept_clears_it(tmp_path):
    eng, chain, books, clock, sent = chain_engine(tmp_path)
    await books.check()
    chain.lamports += int(0.5 * L)
    res = await checks(books, clock)
    assert res["status"] == "drift" and res["unexplained_sol"] == pytest.approx(0.5) and not sent
    await checks(books, clock)
    [msg] = sent
    assert "0.5000 SOL more" in msg and "memebot reconcile accept" in msg and "Nothing was changed" in msg
    assert eng.store.query("SELECT * FROM events WHERE kind='books_drift'")
    await checks(books, clock, 3)
    assert len(sent) == 1                 # told once at that level
    ok, text = doctor_line(eng.store, clock.now(), eng.cfg)
    assert ok is False and "+0.50000 SOL unexplained" in text and "memebot reconcile" in text
    code, out = cli(eng)
    assert code == 0 and "unexplained" in out and "memebot reconcile accept" in out
    code, out = cli(eng, "accept", note="from the exchange")
    assert code == 0 and "+0.500000 SOL" in out
    res = await checks(books, clock)
    assert res["status"] == "ok" and res["unexplained_sol"] == 0 and res["drift_sol"] == pytest.approx(0)
    assert "from the exchange" in cli(eng)[1]
    assert cli(eng, "accept")[0] == 1     # nothing left to accept


async def test_a_withdrawal_reads_as_less_until_accepted_and_rebase_measures_afresh(tmp_path):
    eng, chain, books, clock, sent = chain_engine(tmp_path)
    await books.check()
    chain.lamports -= int(0.2 * L)
    await checks(books, clock, 2)
    assert len(sent) == 1 and "0.2000 SOL less" in sent[0]
    cli(eng, "accept", sol=-0.2)
    assert (await checks(books, clock))["status"] == "ok"
    chain.lamports += int(0.01 * L)
    assert (await checks(books, clock))["status"] == "drift"
    cli(eng, "rebase")
    res = await checks(books, clock)
    assert res["status"] == "anchored" and res["drift_sol"] == 0
    assert (await checks(books, clock))["status"] == "ok"


# ---------------------------------------------------------------------------------------- fees
async def test_failed_orders_fees_are_booked_and_an_unbooked_fee_stays_explained_while_looked_up(tmp_path):
    eng, chain, books, clock, sent = chain_engine(tmp_path)
    pos = buy(eng, chain, "AAA")
    await books.check()
    # a sale that landed and failed: its fee, from its record, on the failed trade's row (engine._sell)
    chain.lamports -= FEE
    failed = Fill(False, Side.SELL, "AAA", fees_sol=FEE / L, signature="failed-1", error="tx error: 6001")
    eng.store.trade(clock.now(), pos.id, pos.symbol, "boost", failed, "test", position=pos)
    res = await checks(books, clock)
    assert res["status"] == "ok" and res["drift_sol"] == pytest.approx(0, abs=1e-9)
    # a sale of unknown outcome that landed and failed: its urgent fee isn't booked, but it is still looked up
    chain.lamports -= 3 * FEE
    unknown = Fill(False, Side.SELL, "AAA", signature="unknown-1", error=f"{UNKNOWN_OUTCOME}: not seen confirmed")
    eng.store.trade(clock.now(), pos.id, pos.symbol, "boost", unknown, "test", position=pos)
    res = await checks(books, clock)
    assert res["status"] == "ok" and res["unexplained_sol"] == 0
    assert res["drift_sol"] == pytest.approx(-3 * FEE / L, abs=1e-9)
    assert any(b["kind"] == "pending sale" for b in res["bands"])


async def test_a_failed_sweeps_fee_comes_from_its_attempt_record(tmp_path):
    eng, chain, books, clock, sent = chain_engine(tmp_path)
    await books.check()
    chain.lamports -= FEE    # engine._sweep: cash -= fees, an event, no trade row
    eng.store.attempt({"side": "buy", "mint": USDC_MINT, "strategy": "sweep", "simulated": 0, "outcome": "failed",
                       "fee_lamports": FEE, "done_at": clock.now()})
    res = await checks(books, clock)
    assert res["status"] == "ok" and res["drift_sol"] == pytest.approx(0, abs=1e-9)


# ---------------------------------------------------------------------------- unknown outcomes
async def test_a_buy_of_unknown_outcome_is_explained_while_looked_up_and_alerted_if_dropped(tmp_path):
    eng, chain, books, clock, sent = chain_engine(tmp_path)
    await books.check()
    chain.buy("UNK", sig="unk-buy")       # it landed; the executor couldn't say so
    eng.store.kv_set(BUYS_IN_FLIGHT_KEY, {"unk-buy": {"mint": "UNK", "symbol": "unk", "sol": 0.05,
                                                      "ts": clock.now()}})
    eng.store.trade(clock.now(), None, "unk", "boost", Fill(False, Side.BUY, "UNK", signature="unk-buy",
                                                            error=f"{UNKNOWN_OUTCOME}: no record"), "test")
    res = await checks(books, clock)
    assert res["status"] == "ok" and res["drift_sol"] < -0.05
    assert [t["class"] for t in res["tokens"]] == ["pending buy"]
    eng.store.kv_set(BUYS_IN_FLIGHT_KEY, {})        # dropped by mistake (it read empty twice): now nobody looks
    await checks(books, clock, 2)
    [msg] = sent
    assert "less than the journal accounts for" in msg and "no open position" in msg and "UNK" in msg


async def test_an_adopted_buy_of_unknown_outcome_leaves_no_drift(tmp_path):
    eng, chain, books, clock, sent = chain_engine(tmp_path)
    await books.check()
    fill = chain.buy("UNK", sig="unk-buy")
    eng.store.kv_set(BUYS_IN_FLIGHT_KEY, {"unk-buy": {"mint": "UNK", "symbol": "unk", "sol": 0.05,
                                                      "ts": clock.now()}})
    await checks(books, clock)
    pos = eng.portfolio.adopt({"symbol": "unk", "ts": clock.now()}, fill, clock.now())   # engine._adopt_buys
    eng.store.trade(clock.now(), pos.id, pos.symbol, pos.strategy, fill, "adopted", position=pos,
                    kv={BUYS_IN_FLIGHT_KEY: {}})
    res = await checks(books, clock)
    assert res["status"] == "ok" and res["unexplained_sol"] == 0 and not res["tokens"]


async def test_an_order_unresolved_at_the_anchor_never_reads_as_drift(tmp_path):
    """The anchor leaves out every order whose booking may still change: its effect is in the wallet already."""
    eng, chain, books, clock, sent = chain_engine(tmp_path)
    fill = chain.buy("PRE", sig="pre-buy")         # landed while the bot was down (restart mid-trade)
    eng.store.trade_in_flight(clock.now(), None, "PRE", "pre", "boost", "buy", "pre-buy", 0.05, None, "test")
    eng.store.kv_set(BUYS_IN_FLIGHT_KEY, {"pre-buy": {"mint": "PRE", "symbol": "pre", "sol": 0.05,
                                                      "ts": clock.now()}})
    assert (await books.check())["status"] == "anchored"
    pos = eng.portfolio.adopt({"symbol": "pre", "ts": clock.now()}, fill, clock.now())
    eng.store.trade(clock.now(), pos.id, pos.symbol, pos.strategy, fill, "adopted", position=pos,
                    kv={BUYS_IN_FLIGHT_KEY: {}})
    res = await checks(books, clock)
    assert res["status"] == "ok" and res["drift_sol"] == pytest.approx(0, abs=1e-12)


async def test_a_sale_whose_record_never_came_is_explained_while_looked_up_and_alerted_after(tmp_path):
    eng, chain, books, clock, sent = chain_engine(tmp_path)
    pos = buy(eng, chain, "LATE")
    await books.check()
    chain.sell("LATE", 0.08, sig="late-sale")       # it landed; the node never gave its record
    unknown = Fill(False, Side.SELL, "LATE", signature="late-sale", error=f"{UNKNOWN_OUTCOME}: no record yet")
    eng.store.trade(clock.now(), pos.id, pos.symbol, "boost", unknown, "test", position=pos)
    res = await checks(books, clock)
    assert res["status"] == "ok" and res["drift_sol"] > 0.07
    assert [t["class"] for t in res["tokens"]] == ["pending sale"]
    # an hour later the position is written off and the sale kept for a late correction (engine._close_missing)
    eng.portfolio.write_off(pos, clock.now(), "sold or missing on-chain (reconciliation): realised amount unknown")
    eng.store.save(position=pos, kv={LATE_SALES_KEY: {pos.id: {"mint": "LATE", "sigs": ["late-sale"],
                                                                "ts": clock.now()}}})
    res = await checks(books, clock, 2)
    assert res["status"] == "ok" and not res["tokens"] and not sent
    # a week on, nobody looks any more: the proceeds are money the books never saw
    eng.store.kv_set(LATE_SALES_KEY, {})
    await checks(books, clock, 2)
    [msg] = sent
    assert "0.0799 SOL more" in msg and "unbooked sale" in msg


async def test_a_late_sale_booked_by_its_correction_closes_the_drift(tmp_path):
    eng, chain, books, clock, sent = chain_engine(tmp_path)
    pos = buy(eng, chain, "LATE")
    await books.check()
    landed = chain.sell("LATE", 0.08, sig="late-sale")
    eng.store.trade(clock.now(), pos.id, pos.symbol, "boost",
                    Fill(False, Side.SELL, "LATE", signature="late-sale", error=f"{UNKNOWN_OUTCOME}: x"), "t")
    eng.portfolio.write_off(pos, clock.now(), "sold or missing on-chain (reconciliation)")
    eng.store.save(position=pos, kv={LATE_SALES_KEY: {pos.id: {"mint": "LATE", "sigs": ["late-sale"],
                                                                "ts": clock.now()}}})
    await checks(books, clock)
    assert eng.store.apply_correction(pos.id, "sale", landed, "late sale", kv={LATE_SALES_KEY: {}}) == "applied"
    res = await checks(books, clock)
    assert res["status"] == "ok" and res["drift_sol"] == pytest.approx(0, abs=1e-9) and not res["bands"]


async def test_a_sale_sent_without_its_journal_row_is_caught(tmp_path):
    """A crash between the send and the journal write (live._before_send sends a sale anyway): the tokens are gone,
    the proceeds arrived, nothing was booked."""
    eng, chain, books, clock, sent = chain_engine(tmp_path)
    pos = buy(eng, chain, "CRASH")
    await books.check()
    chain.sell("CRASH", 0.07)
    res = await checks(books, clock)
    assert res["status"] == "drift" and [t["class"] for t in res["tokens"]] == ["short"] and not sent
    await checks(books, clock)
    [msg] = sent
    assert "0.0699 SOL more" in msg and "the books hold 1,000,000,000,000 raw units, the wallet 0" in msg
    # the engine's reconciliation writes it off ("no sale to look up"): the tokens agree, the proceeds still don't
    eng.portfolio.write_off(pos, clock.now(), "sold or missing on-chain (reconciliation): no sale to look up")
    res = await checks(books, clock)
    assert not res["tokens"] and res["unexplained_sol"] == pytest.approx(0.07 - FEE / L, abs=2e-5)
    assert len(sent) == 1


async def test_an_estimated_buy_cost_is_explained_until_its_record_corrects_it(tmp_path):
    eng, chain, books, clock, sent = chain_engine(tmp_path)
    await books.check()
    real = chain.buy("EST", sig="est-buy")
    estimate = Fill(True, Side.BUY, "EST", sol_amount=0.05 + 0.0001, token_amount=real.token_amount,
                    fees_sol=0.0001, signature="est-buy", estimated=True)   # the order's SOL: no record in time
    pos = Position(mint="EST", symbol="est", strategy="boost", stage=Stage.CURVE, entry_price_usd=1e-5,
                   entry_sol=estimate.sol_amount, tokens=estimate.token_amount, opened_at=clock.now())
    eng.portfolio.positions["EST"] = pos
    eng.store.trade(clock.now(), pos.id, "est", "boost", estimate, "test", position=pos,
                    kv={ENTRY_FIXES_KEY: {pos.id: {"mint": "EST", "sigs": ["est-buy"], "ts": clock.now(),
                                                   "recorded": estimate.sol_amount, "recorded_fees": 0.0001}}})
    res = await checks(books, clock)
    assert res["status"] == "ok" and res["drift_sol"] < -0.001   # the volume account, missing from the estimate
    assert eng.store.apply_correction(pos.id, "entry", real, "corrected", kv={ENTRY_FIXES_KEY: {}},
                                      recorded=estimate.sol_amount, recorded_fees=0.0001) == "applied"
    res = await checks(books, clock)
    assert res["status"] == "ok" and res["drift_sol"] == pytest.approx(CLOSE_ACCOUNT_FEE_SOL, abs=1e-9)


# ------------------------------------------------------------------------------ tokens and rent
async def test_an_airdropped_token_is_alerted_once_its_rent_explained_and_accept_silences_it(tmp_path):
    eng, chain, books, clock, sent = chain_engine(tmp_path)
    await books.check()
    chain.account("SPAM", raw=10**9, rent=SPL_RENT, address="spam-acc", program=TOKEN_PROGRAM)
    chain.account("POISON", raw=0, rent=SPL_RENT, address="poison-acc", program=TOKEN_PROGRAM)   # an empty one
    res = await checks(books, clock)
    assert res["unexplained_sol"] == 0 and res["drift_sol"] == pytest.approx(2 * SPL_RENT / L)
    assert [t["class"] for t in res["tokens"]] == ["airdrop"] and res["foreign_accounts"] == 2
    await checks(books, clock, 3)
    [msg] = sent
    assert "never traded" in msg and "don't open its links" in msg and "--mint SPAM" in msg
    # the daily reclaim closes the empty one: its rent (someone else's money) moves into the wallet
    chain.accounts.pop("poison-acc")
    chain.lamports += SPL_RENT - CLOSE_TX
    res = await checks(books, clock)
    assert res["unexplained_sol"] == pytest.approx(-CLOSE_TX / L) and res["status"] == "drift"   # tokens still
    cli(eng, "accept", mint=["SPAM"])
    res = await checks(books, clock)
    assert res["status"] == "ok" and [t["class"] for t in res["tokens"]] == ["accepted"] and len(sent) == 1


async def test_dust_is_explained_and_a_real_shortfall_is_alerted(tmp_path):
    """A Token-2022 transfer fee withheld from a held coin (mint_problem refuses such mints, so it shouldn't happen)
    reads as a shortfall; a rounding remainder as dust."""
    eng, chain, books, clock, sent = chain_engine(tmp_path)
    buy(eng, chain, "AAA")
    await books.check()
    chain.accounts["ata-AAA"].amount -= RAW // 1000           # 0.1%: dust
    res = await checks(books, clock, 2)
    assert [t["class"] for t in res["tokens"]] == ["dust"] and res["status"] == "ok" and not sent
    chain.accounts["ata-AAA"].amount -= RAW // 20             # 5% more gone
    await checks(books, clock, 2)
    [msg] = sent
    assert "aaa: the books hold 1,000,000,000,000 raw units, the wallet 949,000,000,000" in msg


async def test_a_written_off_coin_still_in_the_wallet_is_explained(tmp_path):
    eng, chain, books, clock, sent = chain_engine(tmp_path)
    pos = buy(eng, chain, "STUCK")
    eng.portfolio.write_off(pos, clock.now(), "unsellable: 12 sell attempts failed over 30 min (no route)")
    eng.store.upsert_position(pos)
    await books.check()
    res = await checks(books, clock, 2)
    assert [t["class"] for t in res["tokens"]] == ["written off"] and not sent


async def test_rent_booked_as_spent_is_explained_when_accounts_are_kept(tmp_path):
    eng, chain, books, clock, sent = chain_engine(tmp_path, close_empty_accounts=False)
    await books.check()
    fill = chain.buy("KEEP", keep_rent=False)   # live: without the close, the rent is part of the buy's cost
    pos = Position(mint="KEEP", symbol="keep", strategy="boost", stage=Stage.CURVE, entry_price_usd=1e-5,
                   entry_sol=fill.sol_amount, tokens=fill.token_amount, opened_at=clock.now())
    eng.portfolio.positions["KEEP"] = pos
    eng.store.trade(clock.now(), pos.id, "keep", "boost", fill, "test", position=pos)
    res = await checks(books, clock)
    assert res["status"] == "ok" and res["drift_sol"] == pytest.approx(RENT / L)
    assert any(b["kind"] == "rent kept" for b in res["bands"])


# ------------------------------------------------------------------------------------------- vault
async def test_the_vault_matches_after_a_sweep_and_a_usdc_withdrawal_is_alerted_until_accepted(tmp_path):
    eng, chain, books, clock, sent = chain_engine(tmp_path)
    await books.check()
    # a sweep (engine._sweep): 0.1 SOL -> $12.34, its USDC account opened on the way (rent stays in the wallet)
    chain.lamports -= int(0.1 * L) + FEE + SPL_RENT
    chain.account(USDC_MINT, raw=12_340_000, rent=SPL_RENT, program=TOKEN_PROGRAM)
    eng.vault.record_sweep(0.1, 12.34, clock.now(), "sweep-1", False)
    eng.store.attempt({"side": "buy", "mint": USDC_MINT, "strategy": "sweep", "simulated": 0, "outcome": "filled",
                       "fee_lamports": FEE, "signature": "sweep-1", "done_at": clock.now()})
    res = await checks(books, clock)
    assert res["status"] == "ok" and res["drift_sol"] == pytest.approx(0, abs=1e-9)
    assert res["vault"]["wallet_usd"] == pytest.approx(12.34) and not res["vault"]["unexplained"]
    chain.accounts[f"ata-{USDC_MINT}"].amount -= 10_000_000   # the owner moves $10 out, as SECURITY.md advises
    await checks(books, clock, 2)
    [msg] = sent
    assert "$2.34" in msg and "--usdc -10.00" in msg
    cli(eng, "accept", usdc=-10.0)
    res = await checks(books, clock)
    assert res["status"] == "ok" and not res["vault"]["unexplained"]


# ------------------------------------------------------------------------------------- the executor
async def test_the_live_executor_reads_the_wallet_and_both_token_programs():
    class Rpc:
        async def get_token_accounts(self, owner):
            return [TokenAccount("a1", "M1", TOKEN_PROGRAM, 5, 6, "initialized", SPL_RENT),
                    TokenAccount("a2", "M2", TOKEN_2022_PROGRAM, 0, 6, "initialized", RENT)]

        async def get_balance_sol(self, owner):
            return 1.234567891

    ex = LiveExecutor(ExecutionConfig(), Wallet(Keypair()), Rpc(), None, None)
    lamports, accounts = await ex.wallet_snapshot()
    assert lamports == 1_234_567_891 and [a.address for a in accounts] == ["a1", "a2"]


# ---------------------------------------------------------------------------------------- cold sweeps (merge, Oct 26)
async def test_cold_sweeps_are_booked_moves_not_drift(tmp_path):
    """A landed cold sweep (execution/cold_sweep.py) is SOL or vault USDC moved out on purpose: the books check counts
    it, with its fee, and the cold wallet's USDC account's rent once; one still being looked up is a range."""
    from memebot.execution.cold_sweep import TABLE

    eng, chain, books, clock, sent = chain_engine(tmp_path)
    eng.store.conn.execute(TABLE)
    eng.vault.state.stable_usd = 50.0
    chain.account(USDC_MINT, raw=50_000_000, rent=SPL_RENT, program=TOKEN_PROGRAM)
    await books.check()

    def sweep(asset, amount, status, fee=0.000105, sig=None):
        eng.store.conn.execute("INSERT INTO cold_sweeps(ts, asset, amount, raw, destination, signature, status, "
                               "fee_sol) VALUES (?,?,?,?,?,?,?,?)", (clock.now(), asset, amount, 0, "COLD", sig,
                                                                       status, fee if status != "sent" else None))
        eng.store.conn.commit()

    chain.lamports -= int(0.5 * L) + FEE   # 0.5 SOL to the cold wallet, landed
    sweep("SOL", 0.5, "landed", FEE / L, "c1")
    res = await checks(books, clock)
    assert res["status"] == "ok" and res["drift_sol"] == pytest.approx(0, abs=1e-9)
    # the vault's $50 to the cold wallet, opening its USDC account (our rent, once)
    chain.accounts[f"ata-{USDC_MINT}"].amount = 0
    chain.lamports -= FEE + SPL_RENT
    sweep("USDC", 50.0, "landed", FEE / L, "c2")
    res = await checks(books, clock)
    assert res["status"] == "ok" and not res["vault"]["unexplained"] and res["unexplained_sol"] == 0
    # one sent and not settled yet: whether it left or not, nothing is unexplained
    chain.lamports -= int(0.3 * L) + FEE
    sweep("SOL", 0.3, "sent", sig="c3")
    res = await checks(books, clock, 2)
    assert res["status"] == "ok" and res["unexplained_sol"] == 0 and not sent
