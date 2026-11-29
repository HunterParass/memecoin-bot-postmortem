"""Nov 29 (the owner's /doctor): 74 look buys unscored past 7 h and none in the chain rescue's queue; look-buy lookups
refused by GeckoTerminal's budget while variants and follow-ups were sent; event-loop stalls up to 32.7 s in
shadow_load and query; "up to date" and no void note on the certification line. Fakes and synthetic journals only."""

import argparse
import asyncio
import heapq
import re
import sys
import time
from dataclasses import asdict

import pytest

from memebot.config import Config
from memebot.data.gecko_shadow import BUDGET_SKIP, FAIL_RESCUE_S, OVERDUE_WHY, RESCUE_AFTER_S
from memebot.portfolio.store import Store
from memebot.strategy import certify, ledger_check
from memebot.strategy.boost import FILL_MODEL, KEEP_S, ShadowBook, ShadowTrade, bot_would_buy
from memebot.utils import gt_budget as gb
from memebot.utils.gt_budget import FOLLOWUP, LOOK, NORMAL, SHADOW, VARIANTS, GtBudget, GtBusy

from .test_boost import old_levels, trig
from .test_certify_void_nov26 import START, TEST, journal, rows
from .test_shadow_data_fallback_oct26 import FakeGt
from .test_shadow_failures_nov23 import GoneSwapApi, passes, rig
from .test_shadow_rescue_nov22 import T, new_mint


class BusyGt(FakeGt):
    """GeckoTerminal behind the process's budget, which refuses every request (nothing sent)."""

    async def pool(self, address, network="solana"):
        self.calls.append(("pool", address))
        raise GtBusy("GeckoTerminal budget: 3 a minute in use", "budget")

    async def ohlcv(self, *a, **k):
        self.calls.append(("ohlcv",))
        raise GtBusy("GeckoTerminal budget: 3 a minute in use", "budget")


def look_buy(book, t):
    st = book.record(t, traded=True)
    st.decision, st.features["rule_check"] = "bought", "pass"
    book.set_decision(st, "bought")
    assert bot_would_buy(st, strict=True)
    return st


# --- 1. look buys stuck outside the rescue ---------------------------------------------------------------------------

async def test_a_lookup_the_budget_refused_starts_the_rescues_two_hour_clock():
    """Before: a budget skip was no failure, so a trade whose last lookup that worked was hours ago and whose lookups
    since were all refused by the budget never reached the chain (and it gave its lookup back: no 19th lookup)."""
    store = Store(":memory:")
    t = trig(new_mint(), ts=T)
    book, api, gecko, rescue, chain, clock = rig(store, [t], GoneSwapApi(), BusyGt())
    api.gone_seen, api.gone_until = True, float("inf")   # swap-api gone (the Nov 23 doctor): GeckoTerminal only
    st = book.record(t, traded=False)                    # a plain shadow trade (not a look buy)
    gecko.ok_at[t.mint] = T + 5.5 * 3600                 # its last lookup that worked
    await passes(book, clock, T + 5.5 * 3600 + FAIL_RESCUE_S - 600)
    assert gecko.stuck[t.mint][0] == BUDGET_SKIP and gecko.stuck[t.mint][3] == "failing"
    assert t.mint not in rescue.wants                    # not 2 h without a lookup that worked yet
    await passes(book, clock, T + 5.5 * 3600 + FAIL_RESCUE_S + 600)
    assert rescue.wants[t.mint].why == "lookups failing"
    ok, skipped, why = book.lookup_failures(T)
    assert why == {} and skipped > 0 and ok == 0         # the stuck alarm still counts no budget skip as a failure
    assert gecko._lookups.get(t.mint, 0) == 0            # and no skip spent a lookup
    assert await rescue.once(clock.t)
    await passes(book, clock, clock.t + 600)
    assert st.done and st.features["candle_src"] == "chain"


async def test_every_look_buy_past_the_rescues_age_is_queued_at_once_whatever_its_lookups_did():
    """The owner's case: a look buy whose lookups worked a while ago, refused by the budget since, not looked up by
    this pass at all (behind the fewer-checked trades): queued at the rescue's age, read before an older plain trade,
    and scored from the chain at the next pass, before the trades with fewer checks."""
    store = Store(":memory:")
    look_t, plain_t, young_t = trig(new_mint(), ts=T), trig(new_mint(), ts=T - 3600), trig(new_mint(), ts=T + 3 * 3600)
    fresh = [trig(new_mint(), ts=T + 6 * 3600) for _ in range(4)]
    book, api, gecko, rescue, chain, clock = rig(store, [look_t, plain_t, young_t, *fresh], GoneSwapApi(), BusyGt(),
                                                 day_credits=10_000)
    look, plain, young = look_buy(book, look_t), book.record(plain_t, traded=False), look_buy(book, young_t)
    for f in fresh:
        book.record(f, traded=False)
    clock.t = T + RESCUE_AFTER_S + 60
    gecko.ok_at[look.mint] = gecko.ok_at[plain.mint] = clock.t - 1800   # their lookups worked half an hour ago
    look.checks = 500                                     # it waits behind every fresher trade...
    book._next_check[look.mint] = clock.t + 3600          # ...and isn't even due in this pass
    await book.resolve_once(clock.t, max_checks=2)
    assert rescue.wants[look.mint].why == OVERDUE_WHY     # queued anyway
    assert young.mint not in rescue.wants                 # not 7 h old yet
    assert plain.mint not in rescue.wants                 # not a look buy: its own rules (a lookup worked lately)
    rescue.wants[plain.mint] = type(rescue.wants[look.mint])(plain.mint, clock.t - 9 * 3600)   # an older plain one
    assert [w.mint for w, _ in rescue.queue(clock.t)] == [look.mint, plain.mint]                # look buys first
    assert await rescue.once(clock.t) and chain.read == [look.mint]
    del book._next_check[look.mint]
    clock.t += 60
    await book.resolve_once(clock.t, max_checks=1)        # one slot: the trade the chain answered takes it
    assert look.done and look.features["candle_src"] == "chain"
    assert look.mint not in rescue.wants and chain.read == [look.mint]


async def test_a_look_buy_scored_by_geckoterminal_meanwhile_is_not_read_from_the_chain():
    store = Store(":memory:")
    t = trig(new_mint(), ts=T)
    p0 = t.price_sol
    from memebot.data.pool_price import bonding_curve_address

    after = [[t.ts + 60 * i, p0, p0 * 1.01, p0 * 0.99, p0, 1.0] for i in range(1, 400)]
    gt = FakeGt(candles={bonding_curve_address(t.mint): after})
    book, api, gecko, rescue, chain, clock = rig(store, [t], GoneSwapApi(), gt)
    api.gone_seen, api.gone_until = True, float("inf")   # swap-api gone: GeckoTerminal only
    st = look_buy(book, t)
    clock.t = T + RESCUE_AFTER_S + 60
    await book.resolve_once(clock.t)          # queued and looked up in the same pass: GeckoTerminal closes it
    assert st.done and st.features["candle_src"] == "gecko"
    assert not await rescue.once(clock.t) and chain.read == []   # nothing left to read: no credit spent
    await book.resolve_once(clock.t + 60)
    assert api.overdue_looks == set()


def test_the_doctor_counts_the_look_buys_the_chain_rescue_holds(tmp_path, monkeypatch):
    from memebot.cli import doctor_checks
    from memebot.data import shadow_rescue as sr

    db = tmp_path / "j.db"
    cfgf = tmp_path / "config.yaml"
    cfgf.write_text(f"storage:\n  db_path: {db}\n")
    store = Store(str(db))
    book = ShadowBook(old_levels(Config()).strategies.boost, store)
    now = time.time()
    a, b = (look_buy(book, trig(new_mint(), ts=now - h * 3600)) for h in (8, 30))
    book.record(trig(new_mint(), ts=now - 9 * 3600), traded=False)
    store.kv_set(sr.KV_KEY, {"at": now, "hours": {}, "coins": {a.mint: [0, 0.0, 0, 0.0, now]}})
    store.conn.close()
    monkeypatch.setattr("memebot.utils.version.commits_behind", lambda timeout_s=15.0: 0)
    monkeypatch.setattr("memebot.utils.version.installed_commit", lambda timeout_s=10.0: "a1b2c3d, Nov 26")
    checks = doctor_checks(argparse.Namespace(config=str(cfgf), db=None, net=False))
    [text] = [x for _, _, x in checks if x.startswith("shadow trades waiting")]
    assert text.endswith("(2 the bot's look bought: the certification counts those as lost until scored; 1 of them "
                         "with the chain rescue)")
    [upd] = [x for s, _, x in checks if s == "Updates"]
    assert upd == "up to date (a1b2c3d, Nov 26)"                    # 4a: the installed commit, ids only


# --- 2. GeckoTerminal's budget: look buys, shadow trades, variants, follow-ups -----------------------------------------

class VirtualTime:
    """A clock and a sleep for several tasks at once: time moves only when every task waits (a discrete event loop)."""

    def __init__(self, t=10_000.0):
        self.t, self._sleepers, self._n = t, [], 0

    def __call__(self):
        return self.t

    async def sleep(self, s):
        fut = asyncio.get_running_loop().create_future()
        self._n += 1
        heapq.heappush(self._sleepers, (self.t + max(0.0, s), self._n, fut))
        await fut

    async def run(self, until):
        while True:
            for _ in range(50):
                await asyncio.sleep(0)
            if not self._sleepers or self._sleepers[0][0] > until:
                return
            at, _, fut = heapq.heappop(self._sleepers)
            self.t = max(self.t, at)
            fut.set_result(None)


def budget_at(vt, per_min):
    b = GtBudget(clock=vt, per_min=per_min)
    b.sleep = vt.sleep
    b.tokens = 0.0
    return b


async def test_a_look_buy_at_the_head_of_the_queue_waits_for_its_token_and_is_sent():
    """Before: at 3 a minute a token takes 20 s, the wait allowed was 20 s, and the head of the queue was refused on a
    rounding (or at once below 3 a minute) while the next class's request went out."""
    for per_min in (gb.MIN_PER_MIN, 3.0, 8.0):
        vt = VirtualTime()
        b = budget_at(vt, per_min)
        task = asyncio.ensure_future(b.take(LOOK))
        await vt.run(vt.t + 120)
        assert task.done() and task.exception() is None and b.sent[LOOK] == 1
        assert vt.t - 10_000.0 == pytest.approx(60.0 / per_min)


async def test_a_waiting_class_holds_every_class_below_it_and_a_refusal_holds_them_for_the_window():
    vt = VirtualTime()
    b = budget_at(vt, 3.0)
    other = asyncio.ensure_future(b.take(NORMAL))          # "other" queues first...
    await vt.run(vt.t + 1)
    look = asyncio.ensure_future(b.take(LOOK))             # ...a look buy comes a second later and goes ahead
    await vt.run(vt.t + 1)
    for prio in (VARIANTS, FOLLOWUP):                      # a class below a waiting one isn't sent, nor queued
        with pytest.raises(GtBusy, match="shadow \\(look buys\\) first") as e:
            await b.take(prio)
        assert e.value.kind == "budget"
    await vt.run(vt.t + 30)
    assert look.done() and not other.done() and b.sent == {LOOK: 1}
    await vt.run(vt.t + 30)
    assert other.done() and other.exception() is None and b.sent[NORMAL] == 1
    # a class refused for budget (its own demand over the rate: tokens far behind after outside requests) holds the
    # classes below it for WINDOW_S, whatever the tokens
    for _ in range(4):
        b.note()
    with pytest.raises(GtBusy):
        await b.take(SHADOW)
    b.tokens = gb.BURST
    for prio in (VARIANTS, NORMAL, FOLLOWUP):
        with pytest.raises(GtBusy, match="shadow first"):
            await b.take(prio)
    await b.take(LOOK)                                     # a better class isn't held
    vt.t += gb.WINDOW_S
    await b.take(VARIANTS)                                 # the window is over


@pytest.mark.parametrize("per_min", [gb.MIN_PER_MIN, 3.0])
async def test_over_an_hour_of_contention_no_class_is_refused_while_a_lower_one_is_sent(per_min):
    """The bot's three clients at once, at the doctor's 3 a minute and at the slowest rate: the shadow book's pass (look
    buys, shadow trades, variants, one request after another), the record loop's "other" lookups and the follow-ups.
    Look buys are never refused for budget; no class is refused within WINDOW_S of a lower class's send; the rate is
    unchanged."""
    vt = VirtualTime()
    b = budget_at(vt, per_min)
    log = []

    async def client(pattern, gap):
        i = 0
        while vt.t < 10_000.0 + 3600:
            prio = pattern[i % len(pattern)]
            i += 1
            try:
                await b.take(prio)
                log.append((vt.t, prio, "sent"))
            except GtBusy as e:
                log.append((vt.t, prio, e.kind))
            await vt.sleep(gap)

    tasks = [asyncio.ensure_future(client([LOOK, SHADOW, SHADOW, LOOK, SHADOW, VARIANTS, VARIANTS], 1.0)),
             asyncio.ensure_future(client([NORMAL], 7.0)), asyncio.ensure_future(client([FOLLOWUP, FOLLOWUP], 5.0))]
    await vt.run(10_000.0 + 3700)
    for task in tasks:
        task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)
    sent = [(t, p) for t, p, k in log if k == "sent"]
    refused = [(t, p) for t, p, k in log if k == "budget"]
    assert not [1 for t, p in refused if p == LOOK]
    for t, p in refused:
        assert not [1 for t2, p2 in sent if p2 > p and abs(t2 - t) < gb.WINDOW_S], (t, p)
    assert len(sent) <= per_min * 60 + 1 + gb.BURST
    by = {p: sum(1 for _, q in sent if q == p) for p in (LOOK, SHADOW, VARIANTS, NORMAL, FOLLOWUP)}
    assert by[LOOK] > 0 and by[SHADOW] > 0 and by[VARIANTS] > 0 and by[FOLLOWUP] == 0
    assert by[LOOK] + by[SHADOW] + by[VARIANTS] >= 0.9 * len(sent)   # the book's pass first, the rest from what's left


async def test_a_lookup_whose_last_request_the_budget_refused_after_long_waits_is_given_back():
    """A lookup's requests may now each wait up to MAX_WAIT_S: one refused at its third request, 90 s after the lookup
    began, still spends none of the coin's 40 lookups and leaves it due (the window was 80 s)."""
    from memebot.data.gecko_shadow import GeckoShadowApi
    from memebot.data.pool_price import canonical_pool

    from .test_shadow_data_fallback_oct26 import Clock

    clock = Clock(T)
    mint = new_mint()

    class SlowGt(FakeGt):
        async def pool(self, address, network="solana"):
            clock.t += 45.0
            return await super().pool(address, network)

        async def ohlcv(self, pool, *a, **k):
            clock.t += 45.0
            if pool == canonical_pool(mint):
                raise GtBusy("GeckoTerminal budget: 2 a minute in use", "budget")
            return []
    gecko = GeckoShadowApi(SlowGt(pools={canonical_pool(mint): T - 600}), clock=clock)
    with pytest.raises(GtBusy):
        await gecko.candles(mint, int((T - 3600) * 1000), T)
    assert clock.t - T == 135.0
    assert mint not in gecko._lookups and gecko.due_in(mint, clock.t) == 0


async def test_a_429_still_backs_everything_off_and_halves_the_rate():
    vt = VirtualTime()
    b = budget_at(vt, 8.0)
    b.tokens = 1.0
    b.refused(retry_after=60)
    assert b.per_min == 4.0 and b.backing_off_s() == 60
    for prio in (LOOK, SHADOW, VARIANTS, FOLLOWUP):
        with pytest.raises(GtBusy, match="refusing") as e:
            await b.take(prio)
        assert e.value.kind == "backoff"
    assert b.held_by(VARIANTS) is None                     # a back-off holds no class: nothing was asked of the rate


# --- 3. the event loop ------------------------------------------------------------------------------------------------

def big_journal(path, n_open=4000, n_old=300):
    """A journal with thousands of open shadow trades in the last days (each with a few KB of features and variants,
    as the bot's carry) and some older than the book keeps in memory."""
    from memebot.strategy import boost

    store = Store(str(path))
    now = boost.time.time()   # the book's own clock (pinned by conftest): memory holds its last KEEP_S
    pad = {f"feature_{i}": i * 0.5 for i in range(120)}
    variants = {f"variant {i}": {"ret": None, "reason": "filtered out"} for i in range(40)}
    rows_ = []
    for i in range(n_open + n_old):
        ts = now - (i % 5) * 86400 - i if i < n_open else now - KEEP_S - 86400 - i
        st = ShadowTrade(f"M{i:06d}", f"S{i}", ts, 1e-7, 0.8, ts - 600, i % 10 == 0, features=dict(pad),
                         variants=dict(variants))
        if i % 10 == 0:   # every tenth one the bot's look bought (the certification reads those)
            st.decision, st.features["rule_check"] = "bought", "pass"
        rows_.append(asdict(st))
    store.shadow_upsert(rows_)
    return store, now


def test_the_certification_reads_no_trade_from_the_journal_that_memory_holds(tmp_path, monkeypatch):
    """Before: each settle (twice every 30 s while a day waits for its scores) read and decoded every trade since the
    day before last from the journal, though memory holds them all and wins over them: seconds on a 1.2 GB journal."""
    store, now = big_journal(tmp_path / "big.db")
    book = ShadowBook(old_levels(Config()).strategies.boost, store)
    assert len(book.trades) == 4000
    fetched = []
    real_get, real_load = store.shadow_get, store.shadow_load
    monkeypatch.setattr(store, "shadow_get", lambda mints: fetched.extend(mints) or real_get(mints))
    monkeypatch.setattr(store, "shadow_load", lambda since=0.0: fetched.append("all") or real_load(since))
    test = {"j": 1, "start": certify.day_start(certify.day_name(now - 3 * 86400)), "policy": "x"}
    t0 = time.perf_counter()
    assert certify.settle(store, book, now, test) >= 1    # a day written: it read the book
    got = book.all_trades(since=now - 4 * 86400)
    took = time.perf_counter() - t0
    assert fetched == [] and took < 1.0                   # no trade's row read or decoded; a budget for both calls
    assert [t.mint for t in got] == [t.mint for t in sorted(book.trades, key=lambda t: t.ts) if t.ts >= now - 4 * 86400]
    assert all(g is m for g, m in zip(got, sorted((t for t in book.trades if t.ts >= now - 4 * 86400),
                                                  key=lambda t: t.ts)))   # memory's own trades, fresher than the rows


def test_all_trades_gives_the_same_trades_in_the_same_order_as_before(tmp_path):
    store, now = big_journal(tmp_path / "big.db", n_open=600, n_old=200)
    book = ShadowBook(old_levels(Config()).strategies.boost, store)
    book.trades[3].reason = "changed in memory, not written yet"
    gone = book.trades.pop(10)                            # in the journal only (e.g. dropped from memory)

    def before(since):   # the old reading: every row, then memory over it
        by = {}
        for d in store.shadow_load(since):
            by[d["mint"]] = ShadowTrade(**d)
        by.update({t.mint: t for t in book.trades if t.ts >= since})
        return sorted(by.values(), key=lambda t: t.ts)

    for since in (0.0, now - KEEP_S - 10 * 86400, now - 2 * 86400, now + 1):
        old, new = before(since), book.all_trades(since=since)
        assert [asdict(t) for t in new] == [asdict(t) for t in old]
    assert any(t.mint == gone.mint for t in book.all_trades(since=0.0))
    assert next(t for t in book.all_trades(since=now - 5 * 86400) if t.mint == book.trades[3].mint).reason == \
        "changed in memory, not written yet"


async def test_the_weekly_refit_reads_and_fits_in_a_worker_thread(tmp_path, monkeypatch):
    store, now = big_journal(tmp_path / "big.db", n_open=200, n_old=50)
    book = ShadowBook(old_levels(Config()).strategies.boost, store)
    threads, seen = [], {}

    async def to_thread(fn, *a):
        threads.append(fn.__name__)
        return fn(*a)

    def fit(trades, at):
        seen["n"], seen["thread"] = len(trades), sys._getframe(1).f_code.co_name
        return None   # too few to fit: tried again tomorrow
    monkeypatch.setattr("asyncio.to_thread", to_thread)
    monkeypatch.setattr("memebot.analysis.grad_model.fit_model", fit)
    assert await book.retrain_async(now) is None
    assert threads == ["_fit_from"] and seen == {"n": 250, "thread": "_fit_from"}
    assert book._model_retry_at == now + 86400 and await book.retrain_async(now + 60) is None and len(threads) == 1
    mem = ShadowBook(old_levels(Config()).strategies.boost, Store(":memory:"))
    assert await mem.retrain_async(now) is None and len(threads) == 1   # an in-memory journal fits on the loop


def test_a_stall_in_the_store_names_who_asked():
    from memebot.risk import stage
    from memebot.utils.usage import stall_site

    store = Store(":memory:")
    caught = {}

    class Conn:
        def execute(self, sql, params=()):
            caught["frame"] = sys._getframe(1)   # Store.query, called by the stage's rules
            return self

        def fetchall(self):
            return []
    store.conn = Conn()
    stage._attempts(store, True, 0.0)
    site = stall_site(caught["frame"])
    assert re.fullmatch(r"memebot/risk/stage\.py:_attempts:\d+ > memebot/portfolio/store\.py:query:\d+", site), site


# --- 4. the doctor's diagnostics ---------------------------------------------------------------------------------------

def test_the_installed_commit_is_named_by_its_short_hash_and_date():
    from memebot.utils.version import installed_commit

    got = installed_commit()
    assert got is None or re.match(r"^[0-9a-f]{7,12}, [A-Z][a-z]{2} \d{2}(; |$)", got), got


def certification_text(store):
    ok, text = ledger_check.certification(store, None, START + 40 * 86400)
    return ok, text


@pytest.mark.parametrize("test, ledger_extra, want", [
    (TEST, {}, None),
    ({**TEST, "start": certify.day_start("2026-11-03")}, {},
     "void not applied: ledger start 2026-11-03 / settings 5875f66c vs the void's 2026-11-02 / 5875f66c"),
    ({**TEST, "policy": "1eef0f8e"}, {},
     "void not applied: ledger start 2026-11-02 / settings 1eef0f8e vs the void's 2026-11-02 / 5875f66c"),
])
def test_the_certification_line_says_why_a_void_for_its_test_doesnt_apply(test, ledger_extra, want):
    days = rows(last="2026-11-28")
    if test["start"] != START:
        days = [c for c in days if c.day >= "2026-11-03"]
    store = journal(days, test=test)
    ok, text = certification_text(store)
    assert ok is True and "days written; its identity matches" in text
    if want is None:
        assert text.endswith("; 6 days voided (scoring outage: 2026-11-21 to 2026-11-26)") and "not applied" not in text
    else:
        assert text.endswith("; " + want) and "voided" not in text
        assert certify.voided(store, test) == []          # nothing changes what is voided


def test_the_void_diagnostic_names_ids_and_missing_fields_only():
    store = Store(":memory:")
    store.kv_set(certify.KV_KEY, TEST)
    assert certify.void_problem(store, TEST) == "void not applied: no ledger written yet (the void's 2026-11-02 / " \
                                                "5875f66c)"
    store.kv_set(certify.LEDGER_KEY, {"j": 3, "start": START, "days": [asdict(c) for c in rows(last="2026-11-25")]})
    assert certify.void_problem(store, TEST) == "void not applied: the ledger lacks its policy field (the void's " \
                                                "2026-11-02 / 5875f66c)"
    store.kv_set(certify.LEDGER_KEY, {"j": "3", "start": START, "policy": "5875f66c", "days": []})
    assert certify.void_problem(store, TEST) == "void not applied: the ledger is test '3' from 2026-11-02, the " \
                                                "running test 3 from 2026-11-02"
    early = journal(rows(last="2026-11-12"))
    assert certify.void_problem(early, TEST) == "void not applied yet: none of its days (2026-11-21 to 2026-11-26) " \
                                                "is written"
    assert certify.void_problem(journal(rows()), TEST) is None
    assert certify.void_problem(journal(rows(), test={**TEST, "j": 4}), {**TEST, "j": 4}) is None   # no void for 4
    # ids only: dates, settings hashes, test numbers; never a count of buys, a score or a day's value
    later = {**TEST, "start": certify.day_start("2026-11-03")}
    for test, days in (({**TEST, "policy": "1eef0f8e"}, rows()), (later, [c for c in rows() if c.day >= "2026-11-03"])):
        text = certify.void_problem(journal(days, test=test), test)
        assert text.startswith("void not applied: ledger start 2026-11-0")
        assert not re.search(r"\d", re.sub(r"\d{4}-\d{2}-\d{2}|[0-9a-f]{8}", "", text)), text


def test_the_fingerprint_does_not_move():
    assert certify.policy_fingerprint(Config(), FILL_MODEL) == "1eef0f8e"
