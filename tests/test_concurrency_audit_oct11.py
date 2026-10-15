"""Concurrency audit of the sell paths and of restarts mid-sale, Oct 11 (after commit 036bcb4).

036bcb4 made each position's fast exit its own task (engine._run_exit_jobs, kept in Engine._bg_tasks): the fast loop
waits for them at most fast_price_interval_s and goes on, so a sale can now outlive its pass, the loop, and run().
Each CONFIRMED BUG test fails on the code as audited; each VERIFIED test passes and pins behaviour that was checked
and found right. Fakes only: no network. The tests that drive Engine.run() wait in real time (tens of milliseconds)."""

import asyncio
import json
import logging
import sqlite3

import pytest

from memebot.config import Config
from memebot.engine import PAPER_TOPUP_KEY, UNKNOWN_OUTCOME, Engine
from memebot.execution.paper import PaperExecutor
from memebot.models import Fill, Position, Side, Stage
from memebot.portfolio.store import Store
from memebot.strategy.boost import GRAD_PRICE_SOL
from memebot.utils.clock import SimClock

from .conftest import make_snapshot
from .test_engine import FakeMarket
from .test_hybrid_audit import SOL_USD, Pools, graduated

PROCEEDS = 0.06   # what the fake chain pays for selling a 0.05 SOL BOOST position (live tests)


def make(store=None, executor=None, wallet_balance=None, clock=None):
    """The engine as `memebot run` builds it for BOOST with the hybrid on (exit_overrides.boost.boost_hybrid_at_s=30):
    paper unless `executor` is given, pool prices only (no indexer quote racing the fast loop for the verdict), the
    fast loop at 10 ms so run() can be driven in real time."""
    cfg = Config()
    cfg.strategies.boost.enabled = False
    cfg.paper.fail_rate = 0.0
    cfg.paper.extra_slippage_bps = 0
    cfg.exit_overrides.boost = {"boost_hybrid_at_s": 30.0}
    cfg.exits.fast_price_interval_s = 0.01
    clock = clock or SimClock()
    market = FakeMarket(clock)

    async def no_indexer(mints, enrich=True):
        return {}

    market.snapshots = no_indexer
    ex = executor or PaperExecutor(cfg.paper, cfg.execution, clock=clock, sleep_for_latency=False)
    eng = Engine(cfg, market, ex, store if store is not None else Store(":memory:"), clock=clock,
                 wallet_balance=wallet_balance)
    eng.sol_price = SOL_USD
    return eng, clock


def at_g31(eng, clock, mint="AAA", px=0.98):
    """A BOOST position 31 s after graduation, its pool at `px` x the graduation price (0.98: the hybrid sells it)."""
    p = graduated(eng, clock, mint, since=31.0)
    p.pair_address = "Pool" + mint
    pools = eng.pool_prices if isinstance(eng.pool_prices, Pools) else Pools({})
    pools.px[mint] = GRAD_PRICE_SOL * px
    eng.pool_prices = pools
    return p


def blocking_sell(eng):
    """Replace the executor's sell with one that waits for `release` (a transaction settling), then fills."""
    release, sells = asyncio.Event(), []
    inner = eng.executor.sell

    async def sell(req):
        sells.append(req.mint)
        await release.wait()
        return await inner(req)

    eng.executor.sell = sell
    return release, sells


async def until(cond, timeout=3.0):
    for _ in range(int(timeout / 0.01)):
        if cond():
            return True
        await asyncio.sleep(0.01)
    return bool(cond())


async def settle(eng):
    """Wait for the background exit tasks, as the next passes would."""
    while eng._bg_tasks:
        await asyncio.gather(*list(eng._bg_tasks), return_exceptions=True)
        await asyncio.sleep(0)


class Chain:
    """A live executor on a fake chain. A sale lands at once (the wallet's confirmed balance has its proceeds, the
    tokens are gone), then settles (status polls, the transaction record) while `hold` is set, until `settled` is.
    `unknown`: it lands but the executor can't settle it (UNKNOWN_OUTCOME)."""

    simulated = False

    def __init__(self, sol=1.0):
        self.sol, self.tokens, self.landed, self.sent = sol, {}, {}, []
        self.hold, self.settled, self.unknown = False, asyncio.Event(), False

    async def balance(self):
        return self.sol

    async def token_holdings(self):
        return {m: (raw, 6) for m, raw in self.tokens.items() if raw > 0}

    async def token_balance(self, mint):
        return self.tokens.get(mint, 0), 6

    async def landed_sale(self, signature, mint):
        return self.landed.get(signature)

    async def sell(self, req):
        if self.tokens.get(req.mint, 0) <= 0:
            return Fill(False, Side.SELL, req.mint, error="no token balance")
        sig = f"SIG{len(self.sent)}"
        self.sent.append(sig)
        self.tokens[req.mint] = 0
        self.sol += PROCEEDS
        fill = Fill(True, Side.SELL, req.mint, sol_amount=PROCEEDS, token_amount=req.token_amount, fees_sol=0.0001,
                    signature=sig)
        self.landed[sig] = fill
        if self.hold:
            await self.settled.wait()
        if self.unknown:
            return Fill(False, Side.SELL, req.mint, signature=sig, error=f"{UNKNOWN_OUTCOME}: not seen confirmed")
        return fill

    async def close(self):
        return None


def live(chain, store=None, clock=None):
    eng, clock = make(store, executor=chain, wallet_balance=chain.balance, clock=clock)
    eng.portfolio.cash_sol = chain.sol
    return eng, clock


# ------------------------------------------------------------------------------------------------ confirmed bugs


async def test_a_paper_sale_that_finishes_after_stop_is_lost_from_the_book_on_restart(tmp_path):
    """CONFIRMED BUG (engine.py:1718-1730 with 2617-2622; introduced by 036bcb4). run() cancels its loop tasks and
    calls persist_state, but an exit task in self._bg_tasks is neither cancelled nor awaited: cancelling the fast
    loop cancels asyncio.wait, not the tasks it waits on (before 036bcb4 the gather took the sale down with it). The
    sale goes on while run() saves the cash and sends "memebot stopped", and while `memebot run` closes its clients
    (cli.py:372-385); one that finishes there books its proceeds in memory and writes the closed position and its
    trade to the journal, but the cash was saved before it. Sequence: the hybrid's paper sale starts (0.9 s latency),
    /restart or /update stops the bot, the sale fills during the stop message. Cost (paper): the restart restores
    the old cash and no position, so the sale's proceeds (here 0.054 SOL, the whole stake back) vanish from the
    paper bankroll. Fix: in run(), before persist_state, await the exit tasks still in flight (bounded by the
    executor's confirm timeout), or persist the cash wherever a sale is booked."""
    db = tmp_path / "journal.db"
    eng, clock = make(Store(db))
    eng.persist_state()
    eng.store.upsert_position(at_g31(eng, clock))
    release, sells = blocking_sell(eng)
    run = asyncio.create_task(eng.run())
    assert await until(lambda: sells), "the hybrid never sold"
    eng.stop()
    asyncio.get_running_loop().call_later(0.1, release.set)   # the fill arrives 0.1 s into the stop
    await asyncio.wait_for(run, 5.0)
    pending = [t for t in eng._bg_tasks if not t.done()]
    if pending:   # it finishes while `memebot run` closes its clients, before the journal is closed
        await asyncio.wait(pending, timeout=3.0)
    book = eng.portfolio.cash_sol
    eng.store.close()

    eng2, _ = make(Store(db), clock=SimClock(clock.now() + 5))
    eng2.restore_state()
    held = "AAA" in eng2.portfolio.positions
    assert eng2.portfolio.cash_sol == pytest.approx(book), (
        f"the bot booked {book:.4f} SOL of cash; the restart has {eng2.portfolio.cash_sol:.4f} SOL and "
        f"{'the' if held else 'no'} position: {book - eng2.portfolio.cash_sol:.4f} SOL of the sale is lost")
    eng2.store.close()


async def test_two_closes_close_together_bank_the_same_profit_twice():
    """CONFIRMED BUG (engine.py:1990-2014). _maybe_sweep runs at the end of every closing sale with no lock: it reads
    the vault's pending profit, awaits the SOL->USDC swap (paper 0.9 s, Jupiter 2-5 s live), then deducts. Two exits
    closing while one sweep is in flight both sweep the same pending amount. It already happened for two closes in
    one gathered pass; with 036bcb4 the tasks of different passes overlap too. Sequence: 0.2 SOL of profit is queued,
    two BOOST coins are sold at g+31 in the same pass: two sweeps of ~0.2 SOL. Cost: ~0.2 SOL more than the queued
    profit leaves the trading bankroll for the vault (live: a real swap and its fees; computed from the cash before
    either sweep, the second can take the wallet below risk.reserve_sol), and the risk manager books two
    withdrawals. Fix: one asyncio.Lock around _maybe_sweep, the amount computed inside it (or take it out of
    pending_sol before the swap and put it back if the swap fails)."""
    eng, clock = make()
    at_g31(eng, clock, "AAA")
    at_g31(eng, clock, "BBB")
    eng.start_equity = 4.0                # the bankroll is 1 SOL above where it started
    eng.vault.state.pending_sol = 0.2     # profit queued by earlier wins
    swaps = []
    paper_swap = eng.executor.swap_to_stable

    async def swap(amount, sol_price, mint):
        swaps.append(amount)
        await asyncio.sleep(0.01)         # the swap's latency
        return await paper_swap(amount, sol_price, mint)

    eng.executor.swap_to_stable = swap
    await eng.fast_exits_once()
    await settle(eng)
    assert not eng.portfolio.open_positions()
    queued = 0.2 + sum(max(0.0, p.realized_sol - p.entry_sol) * eng.cfg.profit_sweep.stable_pct / 100
                       for p in eng.portfolio.closed)
    v = eng.vault.state
    assert v.swept_sol + v.pending_sol == pytest.approx(queued), (
        f"{queued:.4f} SOL of profit was queued; the vault banked {v.swept_sol:.4f} SOL in {len(swaps)} sweeps "
        f"({', '.join(f'{s:.4f}' for s in swaps)})")


async def test_the_minute_wallet_read_during_a_settling_sale_books_its_proceeds_twice():
    """CONFIRMED BUG (engine.py:2451-2453 with portfolio.py:85; live only, older than 036bcb4). In live mode
    record_equity_once overwrites cash_sol with the wallet's confirmed balance every minute, and _sell adds each
    sale's proceeds to cash_sol when the executor returns. A sale lands (the confirmed balance has its SOL) 1-3 s
    before the executor returns (status polls 0.8 s, then getTransaction, retried while the node lags); a wallet read
    in that window is booked, then the same SOL is added again. Sequence: the hybrid's sale lands, the minute's
    equity snapshot reads the wallet, the sale settles: cash = wallet + proceeds until the next read. Cost: the
    risk manager's peak equity is ratcheted up by the sale (here 1.12 SOL against a 1.06 SOL wallet), so the
    drawdown kill switch and the day's loss count from a figure that never existed (a one-stake phantom drawdown,
    up to the whole daily limit at large stakes), and the sweep right after the close sees the same double count.
    Fix: in live mode re-read the wallet after each fill instead of adding the fill to a wallet-read cash (or skip
    the minute's wallet read while any exit lock is held or a buy is in flight)."""
    chain = Chain(sol=1.0)
    eng, clock = live(chain)
    a = at_g31(eng, clock)
    chain.tokens["AAA"] = 55_555
    chain.hold = True
    await eng.fast_exits_once()         # the hybrid sells; the pass returns while the sale settles
    assert chain.sent and a.is_open
    await eng.record_equity_once()      # the minute's wallet read has the proceeds in it
    chain.settled.set()
    await settle(eng)
    assert not a.is_open
    assert eng.portfolio.cash_sol == pytest.approx(chain.sol), \
        f"cash {eng.portfolio.cash_sol:.4f} SOL against a wallet of {chain.sol:.4f}: the sale is booked twice"
    assert eng.risk.state.peak_equity <= chain.sol + 1e-9, \
        f"peak equity {eng.risk.state.peak_equity:.4f} SOL, never more than {chain.sol:.4f} in the wallet"


async def test_a_landed_sale_of_unknown_outcome_is_booked_on_top_of_a_wallet_read_that_has_it():
    """CONFIRMED BUG (engine.py:2106 with 2453; live only, older than 036bcb4). A sale whose outcome is unknown
    (UNKNOWN_OUTCOME) but which landed keeps the position open until a retry reads no tokens (or reconciliation
    does, two sweeps later) and _close_missing books the sale from its record. Every minute meanwhile, the wallet
    read has put its SOL into cash_sol already; _close_missing's apply_sell adds it again. Unlike the settling
    window above this happens every time: the retry comes >= 10 s after the 90 s confirm loop gave up. Cost: as
    above (cash, the peak equity behind the kill switch, the day's loss and the sweep all count the sale twice
    until the next wallet read; the peak keeps it). Fix: the same one (in live mode, re-read the wallet when a
    sale is booked, not add it to a wallet-read balance)."""
    chain = Chain(sol=1.0)
    chain.unknown = True
    eng, clock = live(chain)
    a = at_g31(eng, clock)
    chain.tokens["AAA"] = 55_555
    await eng.fast_exits_once()         # the hybrid's sale lands; the executor can't settle it
    await settle(eng)
    assert a.is_open and chain.sent == ["SIG0"] and eng.portfolio.cash_sol == pytest.approx(1.0)
    await eng.record_equity_once()      # the wallet read has its SOL
    clock.advance(10)                   # the BOOST retry reads no tokens: not proof yet (live-path audit Oct 15, #3)
    await eng.fast_exits_once()
    await settle(eng)
    assert a.is_open
    clock.advance(31)                   # still none 30 s later: the landed sale is found and booked
    await eng.fast_exits_once()
    await settle(eng)
    assert not a.is_open and a.realized_sol == pytest.approx(PROCEEDS)
    assert eng.portfolio.cash_sol == pytest.approx(chain.sol), \
        f"cash {eng.portfolio.cash_sol:.4f} SOL against a wallet of {chain.sol:.4f}: the landed sale is booked twice"


async def test_a_live_sale_settling_at_stop_is_written_off_as_a_total_loss_after_the_restart(tmp_path):
    """CONFIRMED BUG (engine.py:1718-1730 with 2617-2622, cli.py:372-385; live, older than 036bcb4 in another
    form). A sale sent before a stop is still settling (2-4 s when it lands) when run() returns: nothing awaits
    it, `memebot run` closes its clients and the journal, and asyncio.run cancels it. Its trade (with the
    signature) is never journaled. (Before 036bcb4 the stop cancelled it at once: the same result.) The restart
    restores the position, the next sale finds no tokens, and _close_missing has no unknown-outcome signature to
    look up: the position is written off as "realised amount unknown". Cost: the wallet is right (live cash comes
    from it), but the trade is booked at -100% of its stake (here 0.05 SOL that sold for 0.06): the report, the
    strategy review's profit factor (which can pause the strategy) and the loss-streak cooldown all see a total
    loss. Fix: in run(), await the exit tasks still in flight before persist_state (bounded by the confirm
    timeout); belt and braces, journal a sale's signature before it is broadcast so a crash leaves it to look up."""
    db = tmp_path / "journal.db"
    chain = Chain(sol=1.0)
    eng, clock = live(chain, Store(db))
    eng.store.upsert_position(at_g31(eng, clock))
    chain.tokens["AAA"] = 55_555
    chain.hold = True
    run = asyncio.create_task(eng.run())
    assert await until(lambda: chain.sent), "the hybrid never sold"
    eng.stop()
    asyncio.get_running_loop().call_later(0.2, chain.settled.set)   # it would settle 0.2 s into the stop
    await asyncio.wait_for(run, 5.0)
    for t in [t for t in eng._bg_tasks if not t.done()]:   # what asyncio.run does after `memebot run` returns
        t.cancel()
    await asyncio.gather(*list(eng._bg_tasks), return_exceptions=True)
    eng.store.close()

    chain.hold = False
    eng2, _ = live(chain, Store(db), clock=SimClock(clock.now() + 5))
    eng2.pool_prices = Pools({"AAA": GRAD_PRICE_SOL * 0.98})
    eng2.restore_state()
    await eng2.fast_exits_once()        # a restored position is sold again and found empty
    await settle(eng2)
    [row] = eng2.store.query("SELECT realized_sol, exit_reason FROM positions WHERE mint='AAA'")
    assert chain.sent == ["SIG0"]
    assert row["realized_sol"] == pytest.approx(PROCEEDS), \
        f"a sale that landed for {PROCEEDS} SOL is booked at {row['realized_sol']} SOL: {row['exit_reason']}"
    eng2.store.close()


async def test_a_hybrid_sell_verdict_is_not_saved_until_its_sale_settles():
    """CONFIRMED BUG (exits.py:162 with engine.py:1814-1827; older than 036bcb4). The hybrid's verdict is saved so a
    restart retries a sale instead of judging the coin again on a later price (audit Oct 10), but it is only
    written by the upsert at the end of _manage_position, after the sale settles. A process that dies while the
    sale is in flight (the supervisor killing a stalled bot, a crash, a power cut; and a /restart today, since the
    sale task is then cancelled unsaved) restarts with no verdict. Sequence: g+31 at 0.98x, the hybrid sells, the
    bot dies; back at g+40 a buy has lifted the coin to 1.12x: it is judged again and held to the 300 s sale (past
    g+60 it would be left to the 300 s sale as well). Cost: the slider the research sells at g+30 rides into the
    dump (the hybrid's whole edge on that trade). Fix: upsert the position when decide_exit sets hybrid_sell or
    hybrid_held, before the sale is sent (as _mark_graduated does for the graduation)."""
    eng, clock = make()
    a = at_g31(eng, clock)
    release, sells = blocking_sell(eng)
    try:
        await eng.fast_exits_once()     # g+31: under 1.1x, sold; the pass returns with the sale in flight
        assert sells == ["AAA"] and a.hybrid_sell and a.is_open
        [row] = eng.store.open_positions()
        saved = json.loads(row["data"])
        # the process dies here: what the journal holds is what the restart gets
        eng2 = Engine(eng.cfg, eng.market, PaperExecutor(eng.cfg.paper, eng.cfg.execution, clock=clock,
                                                         sleep_for_latency=False), eng.store, clock=clock)
        eng2.sol_price = SOL_USD
        eng2.restore_state()
        b = eng2.portfolio.positions["AAA"]
        clock.advance(9)
        eng2.pool_prices = Pools({"AAA": GRAD_PRICE_SOL * 1.12})
        await eng2.fast_exits_once()
        await settle(eng2)
        assert not b.is_open, (f"the journal held hybrid_sell={saved['hybrid_sell']} while the sale was in flight: "
                               f"the restart judged it again at 1.12x and kept it (hybrid_held={b.hybrid_held})")
    finally:
        for t in list(eng._bg_tasks):
            t.cancel()
        await asyncio.gather(*list(eng._bg_tasks), return_exceptions=True)


async def test_the_positions_loop_still_waits_for_every_sale_in_its_pass():
    """CONFIRMED BUG (engine.py:1004; the half of the Oct 10 freeze 036bcb4 left). manage_positions_once still
    gathers every position's exit and the loop waits for all of them, so one slow sale stops it pricing and judging
    every coin it alone prices: pools the on-chain reader can't price (not PumpSwap-style), a graduated coin whose
    pool isn't known yet (the hybrid then judges it on the indexer, test_hybrid_audit), a curve coin after 30 s
    without a curve read. Sequence: coin A hits its stop and its sale settles slowly (live: 2-4 s landing, ~30 s
    dropped, up to 90 s on a route without lastValidBlockHeight); coin B falls through its stop meanwhile and is
    not sold until A's sale is done. Cost: B's exit is late by A's settle time (a BOOST sale ~1.2 points of the
    stake a second, research/cost_audit_study.py; a hybrid judgement past g+60 not made). Fix: run the jobs with
    self._run_exit_jobs as the fast loop does (the per-mint lock already keeps a second decision off a coin)."""
    eng, clock = make()
    prices = {"AAA": 0.8, "BBB": 1.0}

    async def indexer(mints, enrich=True):
        return {m: make_snapshot(m, now=clock.now(), price_usd=prices[m], price_sol=prices[m] / SOL_USD,
                                 sources=["dexscreener"]) for m in mints if m in prices}

    eng.market.snapshots = indexer
    for m in prices:
        eng.portfolio.positions[m] = Position(
            mint=m, symbol=m, strategy="momentum", stage=Stage.ESTABLISHED, entry_price_usd=1.0, entry_sol=0.1,
            tokens=0.1 * SOL_USD, opened_at=clock.now(), last_price_usd=1.0, last_update=clock.now(),
            entry_liquidity_usd=80_000)
    release, sells = blocking_sell(eng)
    loop = asyncio.create_task(eng._loop("positions", eng.manage_positions_once, 0.01))
    try:
        assert await until(lambda: sells == ["AAA"])     # A: -20%, through momentum's 15% stop; settling
        prices["BBB"] = 0.8                              # B falls through its stop while A's sale is in flight
        clock.advance(5)
        assert await until(lambda: "BBB" in sells, 0.5), "coin B's stop waited for coin A's sale to settle"
    finally:
        release.set()
        eng.stop()
        await asyncio.wait_for(loop, 5.0)
        await settle(eng)


async def test_a_paper_topup_picked_up_while_a_sweep_is_in_flight_comes_up_short():
    """CONFIRMED BUG (engine.py:2427-2443 with 2014; paper, older than 036bcb4). `memebot paper-topup` is applied
    once no position is open, but the last position's exit task goes on after the close: _maybe_sweep awaits the
    swap (paper 0.9 s). A top-up picked up by the minute's equity snapshot in that window sets cash to the
    requested amount; then the sweep, sized on the old bankroll, is taken out of the new cash. Sequence: the last
    coin closes, its sweep of the queued 0.2 SOL starts, the minute's snapshot applies a top-up to 8 SOL, the
    sweep lands: cash 7.80. Cost (paper): the topped-up bankroll is short by one sweep (rare: a manual command
    inside a ~1 s window). Fix: apply the top-up only when no exit or sweep is in flight either (no position lock
    held, no sweep running)."""
    eng, clock = make()
    at_g31(eng, clock)
    eng.start_equity = 4.0
    eng.vault.state.pending_sol = 0.2
    started, release = asyncio.Event(), asyncio.Event()
    paper_swap = eng.executor.swap_to_stable

    async def swap(amount, sol_price, mint):
        started.set()
        await release.wait()
        return await paper_swap(amount, sol_price, mint)

    eng.executor.swap_to_stable = swap
    await eng.fast_exits_once()               # the last coin closes; its task goes on to the sweep
    await asyncio.wait_for(started.wait(), 2.0)
    assert not eng.portfolio.open_positions()
    eng.store.kv_set(PAPER_TOPUP_KEY, {"to": 8.0, "at": clock.now()})
    await eng.record_equity_once()            # the minute's snapshot, while the sweep is in flight
    release.set()
    await settle(eng)
    clock.advance(60)
    await eng.record_equity_once()            # and the next one
    assert eng.store.kv_get(PAPER_TOPUP_KEY) is None    # the request was applied
    assert eng.portfolio.cash_sol == pytest.approx(8.0), \
        f"topped up to 8 SOL, left with {eng.portfolio.cash_sol:.4f}: the sweep in flight came out of the top-up"


async def test_a_restart_forgets_when_a_run_of_failed_sales_began():
    """CONFIRMED BUG (engine.py:302-322; older than 036bcb4). A position is written off as unsellable after
    risk.unsellable_min_attempts (12) failed sales over unsellable_after_minutes (30). Both are journaled with the
    position, but restore_state reads failed_sells back and not first_failed_sell_at, so a restart starts the 30
    minutes again while the count carries on. Sequence: a dead coin's sales fail for 29 minutes (11 attempts), the
    bot restarts (/update, a crash), the 12th failure a minute later doesn't write it off: that takes 30 more
    minutes, and a bot restarted more often than every 30 minutes never writes it off. Cost: the slot stays taken
    (BOOST holds few at a time) and the sale keeps retrying. Fix: restore first_failed_sell_at with failed_sells."""
    eng, clock = make()
    p = Position(mint="STUCK", symbol="STUCK", strategy="momentum", stage=Stage.ESTABLISHED, entry_price_usd=1.0,
                 entry_sol=0.1, tokens=100.0, opened_at=clock.now() - 3600)
    p.failed_sells, p.first_failed_sell_at = 11, clock.now() - 29 * 60
    eng.store.upsert_position(p)
    eng.restore_state()
    q = eng.portfolio.positions["STUCK"]
    clock.advance(61)

    async def fails(req):
        return Fill(False, Side.SELL, req.mint, error="simulated: tx failed to land", simulated=True)

    eng.executor.sell = fails
    await eng._sell(q, 1.0, "stop loss", False, clock.now(), 0.5)
    assert q.failed_sells == 12
    assert not q.is_open, (f"12 failed sales over 30 min, not written off: the restart reset the run's start "
                           f"(first_failed_sell_at restored as None, now {q.first_failed_sell_at})")


# ------------------------------------------------------------------------------------------------ verified


async def test_verified_no_path_sells_a_coin_whose_background_sale_is_in_flight():
    """VERIFIED. Every sale of a position goes through _sell under the coin's lock: the fast loop and the positions
    loop skip a locked coin (_manage_locked), swing_once skips it, reconciliation skips it before counting, and
    Telegram's /sell and /sellall, the insider alarm and a copied wallet's sell wait for it and then find the coin
    sold. Orphan sales only sell mints without a position. So a sale outliving its pass never gets a twin."""
    eng, clock = make()
    a = at_g31(eng, clock)
    release, sells = blocking_sell(eng)

    async def pool_quote(mints, enrich=True):   # the slower loop has an indexer price too
        px = GRAD_PRICE_SOL * 0.98
        return {m: make_snapshot(m, now=clock.now(), price_usd=px * SOL_USD, price_sol=px, dex_id="pumpswap",
                                 sources=["dexscreener"]) for m in mints}

    eng.market.snapshots = pool_quote
    await eng.fast_exits_once()                         # the hybrid's sale, in flight past the pass
    assert sells == ["AAA"] and eng._pos_locks["AAA"].locked()
    clock.advance(2)
    await eng.fast_exits_once()                         # the next fast pass
    eng._fast_price_at.clear()
    await eng.manage_positions_once()                   # the positions loop, as if the pool price had lapsed
    assert await eng._reconcile_missing({}, clock.now()) == 0 and a.is_open   # reconciliation leaves it alone
    manual = asyncio.create_task(eng.sell_position("AAA", "manual sell (Telegram)"))
    await asyncio.sleep(0.02)
    assert not manual.done() and sells == ["AAA"]       # /sell waits for the sale in flight
    release.set()
    assert await asyncio.wait_for(manual, 2.0) == "AAA was already sold."
    await settle(eng)
    assert sells == ["AAA"] and not a.is_open and len(eng.store.query("SELECT * FROM trades")) == 1


async def test_verified_an_exception_in_a_background_exit_is_logged_and_the_coin_stays_manageable(caplog):
    """VERIFIED. _manage_locked catches and logs whatever escapes an exit (here the journal locked by a report in
    another window, in _sell's failure path), so the task ends without an exception to retrieve (no "exception was
    never retrieved" warning), leaves self._bg_tasks, which holds it while it runs (no garbage collection mid-sale),
    and releases the lock: the next pass retries the sale."""
    eng, clock = make()
    a = at_g31(eng, clock)
    release, tries = asyncio.Event(), []
    paper_sell = eng.executor.sell

    async def sell(req):
        tries.append(req.reason)
        await release.wait()
        if len(tries) == 1:
            return Fill(False, Side.SELL, req.mint, error="simulated: tx failed to land", simulated=True)
        return await paper_sell(req)

    eng.executor.sell = sell
    real_event = eng.store.event

    def locked(*args, **kw):
        raise sqlite3.OperationalError("database is locked")

    eng.store.event = locked
    with caplog.at_level(logging.ERROR, logger="memebot.engine"):
        await eng.fast_exits_once()
        [task] = list(eng._bg_tasks)                    # held while it runs
        release.set()
        await asyncio.wait_for(task, 2.0)
        await asyncio.sleep(0)
    assert task.exception() is None and not eng._bg_tasks
    assert "position management failed for AAA" in caplog.text
    assert a.is_open and not eng._pos_locks["AAA"].locked()
    eng.store.event = real_event
    await eng.fast_exits_once()
    await settle(eng)
    assert not a.is_open and len(tries) == 2 and "hybrid exit (retry" in (a.exit_reason or "")


async def test_verified_the_hybrid_judges_once_while_its_sale_outlives_the_pass_and_retries_a_drop_after_g60():
    """VERIFIED. The verdict is set under the coin's lock when the sale starts, and every later pass skips the coin
    until it settles, so a coin that rises over 1.1x meanwhile is not judged again; a sale dropped at ~g+61 (a
    blockhash living ~30 s at 200 ms slots) is retried at once as the hybrid's sale (hybrid_sell is checked before
    the HYBRID_LATE_S cut-off), not left to the 300 s sale. Other coins keep their g+30 judgement meanwhile
    (test_live_audit_oct10). The snapshot a task judges on is built in the same pass, just before it starts."""
    eng, clock = make()
    a = at_g31(eng, clock)
    release, tries = asyncio.Event(), []
    paper_sell = eng.executor.sell

    async def sell(req):
        tries.append(req.reason)
        if len(tries) == 1:
            await release.wait()
            return Fill(False, Side.SELL, req.mint, error="expired: not confirmed before its blockhash expired")
        return await paper_sell(req)

    eng.executor.sell = sell
    await eng.fast_exits_once()                         # g+31, 0.98x: sold
    for _ in range(15):                                 # 30 s of passes, the coin at 1.12x, the sale pending
        clock.advance(2)
        eng.pool_prices.px["AAA"] = GRAD_PRICE_SOL * 1.12
        await eng.fast_exits_once()
    assert len(tries) == 1 and a.hybrid_sell and not a.hybrid_held
    release.set()
    await settle(eng)
    assert a.is_open                                    # dropped
    await eng.fast_exits_once()                         # g+61
    await settle(eng)
    assert len(tries) == 2 and not a.is_open and "hybrid exit (retry" in (a.exit_reason or "")


async def test_verified_a_journaled_sale_of_unknown_outcome_that_landed_is_booked_after_a_restart(tmp_path):
    """VERIFIED. A sale that came back UNKNOWN_OUTCOME before a stop is journaled with its signature; the restart
    restores the position with its verdict (hybrid_sell), the retry reads no tokens (no second transaction), and
    _close_missing finds the landed sale and books what it paid instead of writing the position off. (A sale
    still settling at the stop isn't journaled: see the written-off test above.)"""
    db = tmp_path / "journal.db"
    chain = Chain(sol=1.0)
    chain.unknown = True
    eng, clock = live(chain, Store(db))
    at_g31(eng, clock)
    chain.tokens["AAA"] = 55_555
    await eng.fast_exits_once()
    await settle(eng)
    assert "AAA" in eng.portfolio.positions and chain.sent == ["SIG0"]
    eng.persist_state()
    eng.store.close()
    chain.unknown = False
    eng2, _ = live(chain, Store(db), clock=SimClock(clock.now() + 20))
    eng2.pool_prices = Pools({"AAA": GRAD_PRICE_SOL * 0.98})
    eng2.restore_state()
    b = eng2.portfolio.positions["AAA"]
    assert b.hybrid_sell and b.failed_sells == 1
    await eng2.fast_exits_once()
    await settle(eng2)
    eng2.clock.advance(31)              # the zero read confirmed 30 s on (live-path audit Oct 15, finding 3)
    await eng2.fast_exits_once()
    await settle(eng2)
    assert chain.sent == ["SIG0"]
    assert not b.is_open and b.realized_sol == pytest.approx(PROCEEDS)
    eng2.store.close()


async def test_verified_each_failed_sale_books_its_fee_once_across_background_retries():
    """VERIFIED. A landed, failed sale's Fill now carries its fee (036bcb4); _sell books `cash_sol -= fees_sol` once
    per Fill on every failure path (the executor's Fill is the only source; _close_missing and the unsellable
    write-off book none), each attempt in its own task under the lock, and a slippage failure (Jupiter's 6001)
    widens the next attempt once. Three failed BOOST retries then a fill: exactly three fees."""
    eng, clock = make()
    a = at_g31(eng, clock)
    fee, tries = 0.0002, []
    paper_sell = eng.executor.sell

    async def sell(req):
        tries.append(req.slippage_bps)
        await asyncio.sleep(0)
        if len(tries) <= 3:
            return Fill(False, Side.SELL, req.mint, fees_sol=fee,
                        error="tx error: {'InstructionError': [3, {'Custom': 6001}]}")
        return await paper_sell(req)

    eng.executor.sell = sell
    cash0 = eng.portfolio.cash_sol
    for _ in range(4):
        await eng.fast_exits_once()
        await settle(eng)
        clock.advance(10)
    assert len(tries) == 4 and not a.is_open
    # the three failed attempts' fees are the position's cost too (live-path audit Oct 15, finding 9): its result
    # and the cash agree, and its fees count them
    proceeds = eng.store.query("SELECT sol_amount FROM trades WHERE success=1 AND side='sell'")[0]["sol_amount"]
    assert a.realized_sol == pytest.approx(proceeds - 3 * fee) and a.fees_sol >= 3 * fee
    assert eng.portfolio.cash_sol == pytest.approx(cash0 + a.realized_sol)
    assert tries[1] > tries[0] and eng._slip_fails.get("AAA") is None
    failed = eng.store.query("SELECT fees_sol FROM trades WHERE success=0")
    assert [r["fees_sol"] for r in failed] == [fee] * 3
