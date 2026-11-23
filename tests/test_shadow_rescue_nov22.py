"""Nov 22 (the owner's yes): the shadow book's chain rescue at 19 GeckoTerminal lookups (~7 h) when the candles can't
close a trade, the counts kept in the journal across restarts, the chain read in the background at a paced rate with
the bot's look buys first, never on the resolver's pass (data/shadow_rescue.py, data/gecko_shadow.py). Fakes only."""

import asyncio
import time
from datetime import datetime, timezone

import pytest
from solders.keypair import Keypair

from memebot.config import Config
from memebot.data import shadow_rescue as sr
from memebot.data.gecko_shadow import (
    RESCUE_AFTER_LOOKUPS,
    RESCUE_AFTER_S,
    GeckoShadowApi,
    NotDue,
    ShadowDataFallback,
    lookup_ages,
)
from memebot.data.pool_price import bonding_curve_address
from memebot.data.shadow_rescue import ChainRescue, doctor_line
from memebot.portfolio.store import Store
from memebot.risk.costs import CostModel
from memebot.strategy.boost import HOLD_S, ShadowBook, bot_would_buy
from memebot.utils.http import ApiError

from .test_boost import FakeSwapApi, old_levels, trig
from .test_shadow_data_fallback_oct26 import Blocked, Clock, FakeGt

# 23:00 UTC: the rescue's day allowance is all there by then (its pacing runs ahead of the clock)
T = datetime(2026, 11, 20, 23, 0, tzinfo=timezone.utc).timestamp()


def new_mint() -> str:
    return str(Keypair().pubkey())


def before_entry(t) -> list:
    """GeckoTerminal's candles for a trade bought at its trigger that stop before it: nothing after the entry."""
    p0 = t.price_sol
    return [[t.ts - 120 + 60 * i, p0 * 0.97, p0, p0 * 0.95, p0 * 0.99, 1.0] for i in range(2)]


class FakeChain:
    """The chain's two lookups: the coin graduated 2 minutes after its trigger and its pool rose (so the replay sells
    into BOOST); `per_coin` calls a read (1 credit each). `fail`: raised once."""

    def __init__(self, book_trades: dict, per_coin: int = 80, fail: BaseException | None = None,
                 hang: asyncio.Event | None = None):
        self.trades, self.per_coin, self.fail, self.hang = book_trades, per_coin, fail, hang
        self.requests, self.read, self._txs = 0, [], {"sig": {}}

    async def graduated_at(self, mint):
        self.requests += 1
        if self.hang is not None:
            await self.hang.wait()
        if self.fail is not None:
            exc, self.fail = self.fail, None
            raise exc
        return self.trades[mint].ts + 120

    async def candles(self, mint, created_ms, before_s, **_):
        self.requests += self.per_coin - 1
        self.read.append(mint)
        t = self.trades[mint]
        p0, g = t.price_sol, t.ts + 120
        curve = [(t.ts + 60 * i, p0, p0 * 1.1, p0 * 0.99, p0 * 1.1) for i in range(2)]
        pool = [(g + 60 * i, p0 * (1.2 + 0.05 * i), p0 * 1.6, p0 * 1.1, p0 * (1.25 + 0.05 * i)) for i in range(1, 10)]
        return curve + pool


def rig(store, trades, primary=None, chain_kw=None, day_credits=sr.DAY_CREDITS):
    """A book with the bot's wiring (cli._run): GeckoTerminal behind a fallback, the chain's reader as its tertiary."""
    cfg = old_levels(Config()).strategies.boost
    clock = Clock(min(t.ts for t in trades) + 90)
    gt = FakeGt(candles={bonding_curve_address(t.mint): before_entry(t) for t in trades})
    gecko = GeckoShadowApi(gt, clock=clock)
    chain = FakeChain({t.mint: t for t in trades}, **(chain_kw or {}))
    rescue = ChainRescue(chain, store, day_credits=day_credits, clock=clock)
    api = ShadowDataFallback(primary or Blocked(), gecko, "fallback", after_s=0.0, clock=clock, tertiary=rescue,
                             store=store)
    book = ShadowBook(cfg, store, api, CostModel(Config().execution))
    rescue.book = book
    return book, api, gecko, rescue, chain, clock


async def drive(book, gecko, clock, mint, lookups):
    """Passes at each lookup's due time until GeckoTerminal has been asked `lookups` times about `mint`."""
    while gecko._lookups.get(mint, 0) < lookups:
        clock.t = max(clock.t + 1, gecko._not_before.get(mint, 0.0), book._next_check.get(mint, 0.0))
        await book.resolve_once(clock.t)


def test_the_schedule_puts_the_19th_lookup_at_7_hours():
    assert lookup_ages(RESCUE_AFTER_LOOKUPS)[-1] == 7 * 3600
    assert RESCUE_AFTER_S == 7 * 3600 + 90


async def test_the_19_lookup_rescue_when_the_candles_end_at_the_entry():
    """GeckoTerminal answers, but nothing after the entry: before, the chain waited for its 40-lookup give-up (~29 h
    of uptime); now it is asked after the 19th, in the background, and the next pass closes the trade on its answer."""
    store = Store(":memory:")
    t = trig(new_mint(), ts=T)
    book, api, gecko, rescue, chain, clock = rig(store, [t])
    st = book.record(t, traded=True)
    await drive(book, gecko, clock, t.mint, RESCUE_AFTER_LOOKUPS - 1)
    assert not st.done and not api._rescue(t.mint) and gecko.stuck[t.mint][0] == "nothing after its entry"
    await drive(book, gecko, clock, t.mint, RESCUE_AFTER_LOOKUPS)
    assert api._rescue(t.mint) and not st.done
    # the pass only asked: queued (GeckoTerminal still asked meanwhile), nothing read, the trade still open
    assert t.mint in rescue.wants and chain.requests == 0 and not st.done
    assert await rescue.once(clock.t)       # the background read
    clock.t += 600                          # the trade's next slow check
    assert await book.resolve_once(clock.t) == 1
    assert st.done and st.reason == "sold into BOOST" and st.features["candle_src"] == "chain"
    assert clock.t - t.ts < 7.5 * 3600      # scored at ~7 h, not ~29 h
    assert t.mint not in rescue.wants and t.mint not in gecko.stuck
    kind, line = doctor_line(store, clock.t)
    assert kind is None and "1 coins read, 1 trades scored" in line and "80 credits (~80 a coin)" in line


async def test_a_trade_whose_candles_can_close_it_is_left_to_them():
    store = Store(":memory:")
    t = trig(new_mint(), ts=T)
    book, api, gecko, rescue, chain, clock = rig(store, [t])
    st = book.record(t, traded=False)
    p0 = t.price_sol
    after = [(t.ts + 60 * i, p0, p0 * 1.01, p0 * 0.99, p0) for i in range(1, 30)]
    assert book.cant_close(st, after, None) is None                       # time closes it on these
    assert book.cant_close(st, [], None) == "no candles"
    assert book.cant_close(st, [tuple(r[:5]) for r in before_entry(t)], None) == "nothing after its entry"
    # the book knows it graduated at +5 min, and the candles stop on the curve before it
    assert book.cant_close(st, after[:4], t.ts + 300) == "no pool candles"
    assert book.cant_close(st, after, t.ts + 300) is None                 # the pool's minutes are there
    assert book.cant_close(st, after[:4], t.ts + HOLD_S + 600) is None    # graduated after the window: not that
    gecko._lookups[t.mint] = RESCUE_AFTER_LOOKUPS
    gecko.answered.add(t.mint)
    assert not api._rescue(t.mint)          # 19 lookups, candles answered, nothing says they can't close it


async def test_counts_are_kept_across_a_restart():
    store = Store(":memory:")
    t = trig(new_mint(), ts=T)
    book, api, gecko, rescue, chain, clock = rig(store, [t])
    book.record(t, traded=False)
    await drive(book, gecko, clock, t.mint, 10)
    saved_first = gecko._first[t.mint]
    clock.t += 1000
    api.save_state(clock.t + 10_000, {t.mint})   # the pass saves every few minutes; forced here
    # the restart: everything in memory is new, the journal is the same
    book2, api2, gecko2, rescue2, chain2, clock2 = rig(store, [t])
    clock2.t = clock.t
    restored, seeded = api2.restore_state(book2.trades, clock2.t)
    assert (restored, seeded) == (1, 0)
    assert gecko2._lookups[t.mint] == 10 and gecko2._first[t.mint] == saved_first
    assert gecko2.stuck[t.mint][0] == "nothing after its entry"
    await drive(book2, gecko2, clock2, t.mint, RESCUE_AFTER_LOOKUPS)
    assert api2._rescue(t.mint)
    assert clock2.t - t.ts <= RESCUE_AFTER_S + 1200   # the 19th at ~7 h, as if no restart had happened
    # the chain reader's tries come back too
    rescue2.wants[t.mint] = sr.Want(t.mint, clock2.t, tries=2, next_at=clock2.t + 99)
    rescue2._save(clock2.t, force=True)
    rescue3 = ChainRescue(chain2, store, clock=clock2)
    rescue3._load()
    w = rescue3.wants[t.mint]
    assert (w.tries, w.next_at, w.retry) == (2, round(clock2.t + 99, 1), True)


async def test_a_backlog_is_cleared_after_a_restart_look_buys_first_within_the_allowance(monkeypatch):
    """30 trades left open by the old version (no counts in the journal), 5 the bot's look bought: seeded from their
    age, asked of GeckoTerminal once more, then read from the chain 10 a day (the allowance), look buys first."""
    monkeypatch.setattr(sr, "HOUR_SHARE_X", 24.0)
    store = Store(":memory:")
    trades = [trig(new_mint(), ts=T - (8 + i) * 3600) for i in range(30)]
    cfg = old_levels(Config()).strategies.boost
    old = ShadowBook(cfg, store)
    for i, t in enumerate(trades):
        st = old.record(t, traded=True)
        if i % 6 == 5:   # the bot's look bought these (the certification's strict reading)
            st.decision, st.features["rule_check"] = "bought", "pass"
            old.set_decision(st, "bought")
    looks = {t.mint for t in old.trades if bot_would_buy(t, strict=True)}
    assert len(looks) == 5
    book, api, gecko, rescue, chain, clock = rig(store, trades, day_credits=800)
    clock.t = T
    assert api.restore_state(book.trades, clock.t) == (0, 30)
    assert all(gecko._lookups[t.mint] == RESCUE_AFTER_LOOKUPS - 1 for t in trades)
    for _ in range(4):                  # 20 trades a pass: the 19th lookup of each, then each one queued
        clock.t += 30
        await book.resolve_once(clock.t)
    assert chain.requests == 0 and len(rescue.wants) == 30 and not any(t.done for t in book.trades)
    days = 0
    while any(not t.done for t in book.trades):
        while await rescue.once(clock.t):
            pass
        assert "credits are spent" in rescue.paused(clock.t)
        clock.t += 120
        await book.resolve_once(clock.t)
        await book.resolve_once(clock.t + 1)
        clock.t += 86400   # the next day's allowance
        days += 1
        assert days <= 4
    assert days == 3 and set(chain.read[:5]) == looks and chain.requests == 30 * 80
    assert all(t.features["candle_src"] == "chain" and t.reason == "sold into BOOST" for t in book.trades)


async def test_the_resolver_never_waits_for_the_chain():
    store = Store(":memory:")
    t = trig(new_mint(), ts=T)
    hang = asyncio.Event()
    book, api, gecko, rescue, chain, clock = rig(store, [t], chain_kw={"hang": hang})
    book.record(t, traded=False)
    gecko.given_up.add(t.mint)
    clock.t = T + 40 * 3600
    await asyncio.wait_for(book.resolve_once(clock.t), 2.0)   # queued at once
    read = asyncio.create_task(rescue.once(clock.t))          # the read itself hangs, on its own task
    await asyncio.sleep(0.05)
    await asyncio.wait_for(book.resolve_once(clock.t + 60), 2.0)
    assert not read.done()
    hang.set()
    assert await read
    await book.resolve_once(clock.t + 120)
    assert book.trades[0].done


async def test_a_refused_read_waits_without_spending_a_try_and_a_coin_problem_spends_one():
    store = Store(":memory:")
    t = trig(new_mint(), ts=T)
    book, api, gecko, rescue, chain, clock = rig(store, [t], chain_kw={"fail": ApiError("rpc -> HTTP 429",
                                                                                         status=429)})
    book.record(t, traded=False)
    gecko.given_up.add(t.mint)
    clock.t = T + 40 * 3600
    await book.resolve_once(clock.t)
    assert await rescue.once(clock.t)
    w = rescue.wants[t.mint]
    assert w.tries == 0 and "refused" in rescue.paused(clock.t)
    assert not await rescue.once(clock.t + 10)                # held
    chain.fail = ValueError("an answer that doesn't decode")
    assert await rescue.once(clock.t + sr.HOLD_S + 1)
    assert w.tries == 1 and w.next_at > clock.t + sr.HOLD_S   # a try spent, the next 6 h on
    assert await rescue.once(w.next_at + 1)                   # the second try reads it
    await book.resolve_once(w.next_at + 60)
    assert book.trades[0].done


async def test_only_open_shadow_trades_are_read_from_the_chain():
    store = Store(":memory:")
    t = trig(new_mint(), ts=T)
    book, api, gecko, rescue, chain, clock = rig(store, [t])
    with pytest.raises(NotDue, match="no open shadow trade"):
        await rescue.candles(new_mint(), 0, T)                # a graduation's 24 h follow-up: never read here
    assert not rescue.wants


async def test_a_trade_pump_funs_candles_cant_close_goes_to_the_chain_at_7_hours():
    """swap-api answering again: before, GeckoTerminal and the chain were asked only while it failed, so a trade its
    candles couldn't close waited for ever."""
    store = Store(":memory:")
    t = trig(new_mint(), ts=T)
    primary = FakeSwapApi(grad=None, rows=[tuple(r[:5]) for r in before_entry(t)])
    book, api, gecko, rescue, chain, clock = rig(store, [t], primary=primary)
    st = book.record(t, traded=False)
    while clock.t < T + RESCUE_AFTER_S + 600:
        clock.t += 600
        await book.resolve_once(clock.t)
    assert t.mint in rescue.wants and gecko.stuck[t.mint][2] == "pumpfun" and not gecko._lookups
    assert await rescue.once(clock.t)
    await book.resolve_once(clock.t + 600)
    assert st.done and st.features["candle_src"] == "chain"


def test_the_fingerprint_is_unchanged():
    from memebot.strategy import boost
    from memebot.strategy.certify import policy_fingerprint

    assert policy_fingerprint(Config(), boost.FILL_MODEL) == "1eef0f8e"


def test_the_doctor_line_reads_counts_only():
    store = Store(":memory:")
    assert doctor_line(store, T) is None
    now = time.time()
    store.kv_set(sr.KV_KEY, {"at": now, "day": "2026-11-22", "credits": 900.0, "allowance": 8000,
                             "hours": {str(int(now // 3600 * 3600)): {"asked": 10, "credits": 900, "scored": 7,
                                                                      "scored_looks": 2, "failed": 1}},
                             "waiting": 40, "waiting_looks": 3, "coins": {"m": [3, 0, 1, 0, 0]}})
    kind, line = doctor_line(store, now)
    assert kind is None
    assert line.startswith("shadow rescue from the chain, last 24 h: 10 coins read, 7 trades scored (2 the bot's "
                           "look bought), 1 reads failed or refused, 900 credits (~90 a coin); waiting 40 (3 look "
                           "buys), 1 given up after 3 reads; today (2026-11-22) 900 of 8,000 credits")
