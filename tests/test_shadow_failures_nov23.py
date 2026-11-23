"""Nov 23 (the owner's doctor: swap-api answers 410 Gone, GeckoTerminal refuses most requests, the chain rescue never
fired): the rescue on persistent failure, swap-api treated as gone, one GeckoTerminal budget with the shadow book first,
the scanner's non-standard curves read once, the stall watcher, the alarm's text. Fakes only."""

import asyncio
import base64
import json
import struct
import time

import httpx
import pytest

from memebot.config import Config
from memebot.constants import PUMP_INITIAL_VIRTUAL_SOL, PUMP_INITIAL_VIRTUAL_TOKENS
from memebot.data import shadow_rescue as sr
from memebot.data.gecko_shadow import FAIL_RESCUE_S, RESCUE_AFTER_S, GeckoShadowApi, ShadowDataFallback
from memebot.data.pool_price import PoolPriceWatcher, bonding_curve_address, nonstandard_curve
from memebot.data.shadow_rescue import ChainRescue, doctor_line
from memebot.portfolio.store import Store
from memebot.risk.costs import CostModel
from memebot.strategy.boost import ShadowBook, lookup_failure
from memebot.utils import gt_budget as gb
from memebot.utils.gt_budget import FOLLOWUP, LOOK, SHADOW, GtBudget, GtBusy
from memebot.utils.http import ApiError

from .test_boost import old_levels, trig
from .test_shadow_data_fallback_oct26 import Clock, FakeGt
from .test_shadow_rescue_nov22 import FakeChain, T, new_mint


class GoneSwapApi:
    """swap-api on Nov 23: its pool record 404s (read as "not graduated") and its candles answer 410 Gone."""

    def __init__(self):
        self.calls = []

    async def graduated_at(self, mint):
        self.calls.append("pool")
        return None

    async def candles(self, mint, created_ms, before_s, **kw):
        self.calls.append("candles")
        raise ApiError("pumpswap-api GET /v2/coins/x/candles -> HTTP 410", status=410)


class FailingGt(FakeGt):
    """GeckoTerminal refusing: every request 429s (after the budget let it out)."""

    def __init__(self, status=429):
        super().__init__()
        self.status = status

    async def pool(self, address, network="solana"):
        self.calls.append(("pool", address))
        raise ApiError(f"geckoterminal GET /pools -> HTTP {self.status}", status=self.status)

    async def ohlcv(self, *a, **k):
        self.calls.append(("ohlcv",))
        raise ApiError(f"geckoterminal GET /ohlcv -> HTTP {self.status}", status=self.status)


def rig(store, trades, primary, gt, day_credits=sr.DAY_CREDITS):
    cfg = old_levels(Config()).strategies.boost
    clock = Clock(min(t.ts for t in trades) + 90)
    gecko = GeckoShadowApi(gt, clock=clock)
    chain = FakeChain({t.mint: t for t in trades})
    rescue = ChainRescue(chain, store, day_credits=day_credits, clock=clock)
    api = ShadowDataFallback(primary, gecko, "fallback", after_s=120.0, clock=clock, tertiary=rescue, store=store)
    book = ShadowBook(cfg, store, api, CostModel(Config().execution))
    rescue.book = book
    return book, api, gecko, rescue, chain, clock


async def passes(book, clock, until, step=600.0):
    while clock.t < until:
        clock.t += step
        await book.resolve_once(clock.t)


# --- c. swap-api gone ------------------------------------------------------------------------------------------------

async def test_a_410_from_swap_api_sends_every_lookup_to_geckoterminal_and_asks_it_again_hourly():
    """Nov 23: its pool record's 404 ("not graduated") answered first and reset the fallback at every lookup, then its
    candles' 410 raised: no trade reached GeckoTerminal. Now one 410 and both calls go to GeckoTerminal."""
    store = Store(":memory:")
    t = trig(new_mint(), ts=T)
    p0 = t.price_sol
    after = [[t.ts + 60 * i, p0, p0 * 1.01, p0 * 0.99, p0, 1.0] for i in range(1, 400)]
    swap = GoneSwapApi()
    gt = FakeGt(candles={bonding_curve_address(t.mint): after})
    book, api, gecko, rescue, chain, clock = rig(store, [t], swap, gt)
    st = book.record(t, traded=False)
    clock.t = T + 90
    await book.resolve_once(clock.t)          # the first lookup learns it's gone (no mixing: this one waits)
    assert swap.calls == ["pool", "candles"] and api.gone_seen and not st.done
    clock.t = T + 1800                        # within the hour: GeckoTerminal only, swap-api not asked
    await book.resolve_once(clock.t)
    assert swap.calls == ["pool", "candles"] and gecko._lookups[t.mint] == 1 and api.source(t.mint) == "gecko"
    clock.t = T + 7 * 3600                    # past the hold; an hour on, its candles are asked once more (to see it
    await book.resolve_once(clock.t)          # come back), never its pool record; GeckoTerminal's candles close it
    assert swap.calls == ["pool", "candles", "candles"]
    assert st.done and st.features["candle_src"] == "gecko"


# --- a. the rescue on persistent failure ---------------------------------------------------------------------------

async def test_a_trade_whose_lookups_keep_failing_goes_to_the_chain_at_7_hours():
    store = Store(":memory:")
    t = trig(new_mint(), ts=T)
    gt = FailingGt(429)
    book, api, gecko, rescue, chain, clock = rig(store, [t], GoneSwapApi(), gt)
    st = book.record(t, traded=True)
    st.decision, st.features["rule_check"] = "bought", "pass"   # the bot's look bought it
    await passes(book, clock, T + RESCUE_AFTER_S - 600)
    assert not rescue.wants and gecko.stuck[t.mint][3] == "failing"   # failing, but not 7 h yet
    _, _, why = book.lookup_failures(T)
    assert why.get("GeckoTerminal refusing (429)", 0) > 0
    await passes(book, clock, T + RESCUE_AFTER_S + 600)
    assert rescue.wants[t.mint].why == "lookups failing"
    assert await rescue.once(clock.t)
    await passes(book, clock, clock.t + 600)
    assert st.done and st.features["candle_src"] == "chain"
    kind, line = doctor_line(store, clock.t)
    assert "1 trades scored (1 the bot's look bought)" in line


async def test_a_lookup_that_worked_lately_keeps_a_trade_off_the_chain_on_one_failure():
    store = Store(":memory:")
    t = trig(new_mint(), ts=T)
    book, api, gecko, rescue, chain, clock = rig(store, [t], GoneSwapApi(), FakeGt())
    now = T + RESCUE_AFTER_S + 60
    gecko.ok_at[t.mint] = now - 600
    api.note_failure(t.mint, "GeckoTerminal refusing (429)", t.ts)
    assert not api._rescue(t.mint, now)                         # worked 10 minutes ago
    assert api._rescue(t.mint, now + FAIL_RESCUE_S)             # nothing since for 2 h
    api.note(t.mint, None, t.ts)                                # a lookup that works and could close it in time
    assert not api._rescue(t.mint, now + FAIL_RESCUE_S)


async def test_the_backlog_left_open_by_the_old_version_goes_to_the_chain_at_the_restart(monkeypatch):
    """The trades open 7+ h when this version starts, with no verdict and no lookup that worked on record, are the
    ones whose lookups kept failing: queued at once (look buys first), GeckoTerminal still asked meanwhile."""
    monkeypatch.setattr(sr, "HOUR_SHARE_X", 24.0)
    store = Store(":memory:")
    trades = [trig(new_mint(), ts=T - (8 + i) * 3600) for i in range(6)] + [trig(new_mint(), ts=T - 3600)]
    old = ShadowBook(old_levels(Config()).strategies.boost, store)
    for i, t in enumerate(trades):
        st = old.record(t, traded=True)
        if i == 4:
            st.features["rule_check"] = "pass"
            old.set_decision(st, "bought")
    book, api, gecko, rescue, chain, clock = rig(store, trades, GoneSwapApi(), FailingGt(429), day_credits=10_000)
    clock.t = T
    api.restore_state(book.trades, clock.t)
    assert sum(1 for t in trades if gecko.stuck.get(t.mint, ("", 0, "", ""))[3] == "failing") == 6
    await book.resolve_once(clock.t)
    assert len(rescue.wants) == 6 and trades[-1].mint not in rescue.wants   # the young one isn't
    assert await rescue.once(clock.t)
    assert chain.read == [trades[4].mint]                                   # the look buy first
    while await rescue.once(clock.t):
        pass
    await passes(book, clock, clock.t + 1200)
    assert sum(t.done for t in book.trades) == 6


# --- b. one GeckoTerminal budget, the shadow book first --------------------------------------------------------------

async def test_the_budget_puts_the_shadow_book_first_and_backs_everything_off_on_a_429():
    clock = Clock(1000.0)
    b = GtBudget(clock=clock, per_min=6.0)
    b.tokens = 2.0
    await b.take(FOLLOWUP)                          # room: a follow-up may go...
    with pytest.raises(GtBusy, match="shadow book's trades first") as e:
        await b.take(FOLLOWUP)                      # ...but never takes the last token
    assert e.value.kind == "budget"
    await b.take(LOOK)                              # the shadow book takes it
    b.refused(retry_after=90)
    assert b.per_min == 3.0 and b.backing_off_s() == 90
    for prio in (LOOK, SHADOW, FOLLOWUP):           # nothing is sent while it backs off
        with pytest.raises(GtBusy, match="refusing") as e:
            await b.take(prio)
        assert e.value.kind == "backoff"
    clock.t += 91
    for _ in range(gb.OK_TO_GROW):
        b.answered()
    assert b.per_min == 4.0 and b.backing_off_s() == 0
    counts = b.take_counts()
    assert counts["sent"] == {"shadow (look buys)": 1, "follow-ups": 1} and counts["refusals"] == 1


async def test_a_budget_skip_spends_no_lookup_and_a_follow_up_waits_for_the_next_pass():
    from memebot.strategy.followup import DUE_AFTER_S, followups_once

    class BusyGt(FakeGt):
        async def pool(self, address, network="solana"):
            raise GtBusy("GeckoTerminal budget: the shadow book's trades first", "budget")

    clock = Clock(T)
    gecko = GeckoShadowApi(BusyGt(), clock=clock)
    m = new_mint()
    with pytest.raises(GtBusy):
        await gecko.graduated_at(m)
    assert m not in gecko._lookups and gecko.due_in(m, clock.t) == 0     # nothing counted, still due
    store = Store(":memory:")
    store.graduate_put(m, T - DUE_AFTER_S - 10, {"pool": "P"})
    api = ShadowDataFallback(GoneSwapApi(), gecko, "gecko", clock=clock)
    assert await followups_once(store, api, T) == 0
    [(mint, _, data)] = store.graduates_due(T, T, 10)                   # due again at the next pass, nothing counted
    assert mint == m and "fails" not in data and m not in gecko._lookups


async def test_geckoterminals_429_is_not_retried_inside_the_request_when_budgeted(monkeypatch):
    from memebot.data.geckoterminal import GeckoTerminal

    budget = GtBudget(per_min=600.0)
    monkeypatch.setattr(gb, "GT_BUDGET", budget)
    tries = []

    def handler(request):
        tries.append(request.url.path)
        return httpx.Response(429, headers={"retry-after": "45"})
    gt = GeckoTerminal("https://gt.test/api/v2", rate_per_s=1000.0)
    gt.client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    gt.budget = budget
    t0 = time.monotonic()
    with pytest.raises(ApiError) as e:
        await gt.pool("POOL")
    assert e.value.status == 429 and len(tries) == 1 and time.monotonic() - t0 < 1.0   # no 20-60 s waits
    assert 44 <= budget.backing_off_s() <= 45 and budget.refusals == 1
    with pytest.raises(GtBusy):
        await gt.pool("POOL")                       # the next one isn't sent at all
    assert len(tries) == 1


# --- f. the alarm counts only real failures and says what failed ----------------------------------------------------

def test_lookup_failures_are_told_from_scheduled_skips():
    from memebot.data.gecko_shadow import NotDue

    assert lookup_failure(NotDue("gecko-shadow: x due in 300s")) is None
    assert lookup_failure(GtBusy("budget", "budget")) is None
    assert lookup_failure(GtBusy("GeckoTerminal refusing (429)", "backoff")) == "GeckoTerminal refusing (429)"
    assert lookup_failure(ApiError("pumpswap-api GET /x -> HTTP 410", status=410)) == "swap-api gone (410)"
    assert lookup_failure(ApiError("geckoterminal GET /x -> HTTP 404", status=404)) == "GeckoTerminal HTTP 404"
    assert lookup_failure(ApiError("geckoterminal GET /x failed after retries: timeout")) == \
        "GeckoTerminal not answering (timeouts)"


async def test_the_stuck_alarm_ignores_an_hour_of_scheduled_skips_and_names_real_failures():
    from .test_boost import boost_engine

    eng = boost_engine([10.0] * 20)
    now = eng.clock.now()
    eng.shadow.record(trig("OLD", ts=now - 3 * 3600), traded=False)
    eng._health_started = now - 2 * 3600
    eng.shadow._lookups_seen.extend((now - 60, "skip") for _ in range(30))   # only "not due yet"
    await eng._boost_health(now)
    assert not any("unresolved" in r["message"] for r in eng.store.query("SELECT message FROM events"))
    eng.shadow._lookups_seen.extend((now - 30, "GeckoTerminal refusing (429)") for _ in range(12))
    await eng._boost_health(now + 1)
    [msg] = [r["message"] for r in eng.store.query("SELECT message FROM events") if "unresolved" in r["message"]]
    assert "the last hour's failed: GeckoTerminal refusing (429) 12 (30 more skipped, not due)" in msg


# --- d. the scanner's non-standard curves ----------------------------------------------------------------------------

def curve_b64(v_tok_scale=1.0, quote=None, complete=False):
    raw = bytes(8) + struct.pack("<5Q", int(PUMP_INITIAL_VIRTUAL_TOKENS * v_tok_scale * 1e6),
                                 int(PUMP_INITIAL_VIRTUAL_SOL * 1e9), 0, 0, 0) + bytes([1 if complete else 0])
    if quote is not None:
        raw += bytes(83 - len(raw)) + quote + bytes(8)
    return base64.b64encode(raw).decode()


def test_only_a_whole_curve_off_the_standard_one_is_called_non_standard():
    assert not nonstandard_curve(curve_b64())                        # the standard SOL curve
    assert nonstandard_curve(curve_b64(0.4))                         # another constant product (Mayhem's)
    assert nonstandard_curve(curve_b64(quote=b"\x07" * 32))          # quoted in something else
    assert not nonstandard_curve(curve_b64(0.4, complete=True))      # graduated: no verdict
    assert not nonstandard_curve("not base64!") and not nonstandard_curve(base64.b64encode(b"short").decode())


async def test_the_scanner_reads_a_non_standard_curve_once_a_day_and_a_missing_one_each_minute():
    from memebot.constants import PUMP_GRADUATION_MCAP_SOL, PUMP_PROGRAM
    from memebot.engine import SCAN_CURVE_RETRY_S, SCAN_NONSTD_SKIP_S

    from .test_opportunity_ledger_oct20 import engine

    eng, _ = engine()
    std, odd, gone = new_mint(), new_mint(), new_mint()
    accounts = {bonding_curve_address(std): curve_b64(), bonding_curve_address(odd): curve_b64(0.4)}

    class Rpc:
        async def call(self, method, params):
            assert method == "getMultipleAccounts"
            return {"value": [{"owner": PUMP_PROGRAM, "data": [accounts[a], "base64"]} if a in accounts else None
                              for a in params[0]]}
    eng.pool_prices = PoolPriceWatcher(Rpc())
    now = 1_790_000_000.0
    eng._opp_scan(now, "scans")
    coins = [{"mint": m, "market_cap": 0.9 * PUMP_GRADUATION_MCAP_SOL} for m in (std, odd, gone)]
    await eng._scan_curves(coins, now)
    assert eng._scan_curve_skip[odd] == now + SCAN_NONSTD_SKIP_S        # for good not standard: a day
    assert eng._scan_curve_skip[gone] == now + SCAN_CURVE_RETRY_S       # no account yet: each minute, as before
    assert std not in eng._scan_curve_skip and coins[0]["virtual_sol_reserves"] > 0   # the standard one: as before
    assert eng._opp_up["curve_missing_answered"] == 2


# --- e. the stall watcher ------------------------------------------------------------------------------------------

async def test_a_stall_is_counted_with_where_the_loop_was():
    from memebot.utils.usage import UsageMeter

    m = UsageMeter()
    task = asyncio.create_task(m.watch_loop(every_s=0.05, sample_s=0.3))
    await asyncio.sleep(0.1)

    def blocking_work():
        time.sleep(1.0)   # something holds the event loop
    blocking_work()
    await asyncio.sleep(0.1)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert m.lag_over1 == 0 or m.lag_max >= 0.9
    [(site, n)] = m.stall_sites.items()
    assert "blocking_work" in site and n == 1


def test_the_doctor_shows_the_budget_the_stall_sites_and_the_rescues_reasons():
    from memebot.utils.usage import answer_lines

    store = Store(":memory:")
    now = time.time()
    store.event("usage", "x", data={"from": now - 3600, "to": now - 60, "credits": 1.0,
                                    "status": {"geckoterminal:shadow": {"200": 50, "429": 3}},
                                    "loop": {"max_s": 13.7, "over_1s": 7, "over_5s": 2,
                                             "sites": {"memebot/strategy/boost.py:retrain:2110": 2}},
                                    "gt_budget": {"sent": {"shadow (look buys)": 9, "shadow": 40, "follow-ups": 4},
                                                  "skipped": {"follow-ups: budget": 120}, "refusals": 3,
                                                  "per_min": 4.0}}, ts=now - 60)
    lines = [text for _, text in answer_lines(store, now)]
    assert any(x.startswith("GeckoTerminal's budget in the last 24 h: sent follow-ups 4, shadow 40, shadow (look "
                            "buys) 9; not sent follow-ups: budget 120; 429s 3; its rate now 4 a minute") for x in lines)
    assert any("where it stalled: memebot/strategy/boost.py:retrain:2110 (2)" in x for x in lines)
    store.kv_set(sr.KV_KEY, {"at": now, "hours": {}, "waiting": 5, "waiting_looks": 1,
                             "waiting_why": {"lookups failing": 4, "candles can't close it": 1}, "coins": {}})
    _, line = doctor_line(store, now)
    assert "waiting 5 (1 look buys; 1 candles can't close it; 4 lookups failing)" in line
    json.dumps(lines)
