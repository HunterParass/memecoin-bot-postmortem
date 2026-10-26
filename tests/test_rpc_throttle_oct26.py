"""The two biggest RPC users, read less often where the read decides nothing (Oct 26; research/RPC_BUDGET_OCT26.md):
watched BOOST coins off the board, and BOOST coins held on the curve far below graduation. Fakes only, no network.
Each change is run against the old pace on the same scripted market: the same decisions, fewer reads."""

import asyncio
import random

import httpx
import pytest

import memebot.engine as engine_mod
from memebot.config import Config
from memebot.constants import PUMP_CURVE_K
from memebot.data.pool_price import CurvePrice
from memebot.data.pumpportal import PumpMigration
from memebot.engine import OPP_GAP_S, Engine
from memebot.execution.paper import PaperExecutor
from memebot.models import MarketSnapshot, Position, Stage
from memebot.portfolio.exits import curve_price_free, decide_exit
from memebot.portfolio.store import Store
from memebot.strategy.boost import GRAD_PRICE_SOL, BoostScanner
from memebot.utils.clock import SimClock

from .test_boost import NOW, FakeScanApi, boost_engine, coin, healthy_book
from .test_engine import FakeMarket


class Chain:
    """The bonding curves on-chain: each mint's share of the graduation price at a time (1.0: graduated)."""

    def __init__(self, clock, paths: dict, fail_at=()):
        self.clock, self.paths, self.fail_at, self.reads = clock, paths, set(fail_at), []

    async def curve_prices(self, mints):
        now = self.clock.now()
        self.reads.append((now, tuple(mints)))
        if now in self.fail_at:
            raise httpx.ConnectError("refused")
        out = {}
        for m in mints:
            f = self.paths[m](now) if m in self.paths else None
            if f is None:
                continue
            price = min(f, 1.0) * GRAD_PRICE_SOL
            out[m] = CurvePrice(price, (PUMP_CURVE_K * price) ** 0.5, f >= 1.0)
        return out

    async def prices(self, items):
        return {}

    def forget(self, mint):
        pass

    def count(self, mint):
        return sum(1 for _, ms in self.reads if mint in ms)


class Refused:
    async def scan_coins(self):
        raise httpx.HTTPStatusError("429", request=httpx.Request("GET", "https://x"), response=httpx.Response(429))


def watch_engine(chain_paths: dict, fail_at=()):
    cfg = Config()
    cfg.strategies.migration.enabled = False
    cfg.paper.fail_rate, cfg.paper.extra_slippage_bps = 0.0, 0
    clock = SimClock(start=NOW)
    eng = Engine(cfg, FakeMarket(clock), PaperExecutor(cfg.paper, cfg.execution, clock=clock, sleep_for_latency=False),
                 Store(":memory:"), clock=clock)
    eng.boost_scanner = BoostScanner(cfg.strategies.boost)
    eng.shadow = healthy_book(NOW)
    eng.shadow.cfg = cfg.strategies.boost
    eng.pool_prices = Chain(clock, chain_paths, fail_at)

    async def nothing(*a, **kw):   # the ledger's and the buy's later price reads: recording only, on real seconds
        pass
    eng._opp_prices = eng._price_after_buy = nothing
    return eng, clock


async def scans(eng, clock, seconds, api=None, every=5.0):
    """A scan every 5 s for `seconds`; the largest age of each watched coin's last sighting meanwhile."""
    if api is not None:
        eng.boost_api = api
    oldest: dict[str, float] = {}
    for _ in range(int(seconds / every)):
        clock.advance(every)
        await eng.boost_once()
        for m, at in eng._boost_seen.items():
            oldest[m] = max(oldest.get(m, 0.0), clock.now() - at)
    return oldest


# ------------------------------------------------------------------------------------------ watched coins off the board

async def test_off_board_coins_far_below_the_buy_level_are_read_once_a_minute_while_the_board_works():
    eng, clock = watch_engine({"DUMP": lambda t: 0.30})
    eng.boost_api = FakeScanApi([coin("DUMP", frac=0.62, now=NOW)])
    assert await eng.boost_once() == 0 and "DUMP" in eng._boost_pending        # watched for 85%
    board = FakeScanApi([coin("OTHER", frac=0.45, now=NOW)])                   # the board works; DUMP fell off it
    oldest = await scans(eng, clock, 600, board)
    assert eng.pool_prices.count("DUMP") == 10                                  # once a minute, not 60 times
    assert oldest["DUMP"] <= 65 < OPP_GAP_S                                     # never near "unobserved"
    # its wait runs out: "never reached", as before (a long gap first: the stale coin is read at the next slot)
    clock.advance(108 * 60)
    oldest = await scans(eng, clock, 180)
    assert oldest["DUMP"] <= 65 or "DUMP" not in eng._boost_pending
    assert next(t for t in eng.shadow.trades if t.mint == "DUMP").decision == "never reached 85%"


async def test_a_failed_scan_a_coin_near_the_buy_level_or_a_failed_read_keep_the_10_s_read():
    board = FakeScanApi([coin("OTHER", frac=0.45, now=NOW)])
    for frac, reads in ((0.70, 2), (0.80, 12)):        # last seen 15 points under 85%: slow; 5 points: every 10 s
        eng, clock = watch_engine({"C": lambda t, f=frac: f})
        eng.boost_api = FakeScanApi([coin("C", frac=frac, now=NOW)])
        await eng.boost_once()
        await scans(eng, clock, 120, board)
        assert eng.pool_prices.count("C") == reads, frac
    eng, clock = watch_engine({"C": lambda t: 0.70})
    eng.boost_api = FakeScanApi([coin("C", frac=0.70, now=NOW)])
    await eng.boost_once()
    await scans(eng, clock, 60, Refused())
    assert eng.pool_prices.count("C") == 6                                     # the scan fails: every 10 s, as before

    # a slow read that fails: the coin is read again at the next 10 s slot, not a minute later, so it stays far from
    # the ledger's "unobserved" gap
    eng, clock = watch_engine({"C": lambda t: 0.70}, fail_at={NOW + 65})
    eng.boost_api = FakeScanApi([coin("C", frac=0.70, now=NOW)])
    await eng.boost_once()
    oldest = await scans(eng, clock, 300, board)
    times = [t - NOW for t, ms in eng.pool_prices.reads if "C" in ms]
    assert times[:4] == [5, 65, 75, 135] and oldest["C"] <= 75 < OPP_GAP_S


def scripted_market(seed: int = 5):
    """Coins on the board's fallback list (the old recently-traded list: a coin is on it ~4 scans in 5, and off it
    under 40% of the graduation price or once graduated), their curves on-chain, and the lists of 140 minutes of scans,
    drawn once."""
    rng = random.Random(seed)

    def line(start, *pts):
        def f(t):
            x = t - NOW - start
            if x < 0:
                return None   # not launched yet
            for (a, fa), (b, fb) in zip(pts, pts[1:]):
                if x <= b:
                    return fa + (fb - fa) * (x - a) / (b - a)
            return pts[-1][1]
        return f

    paths = {}
    for i in range(3):
        s = 150 * i
        # climbs past 85% and holds there for a while, then graduates
        paths[f"CLIMB{i}"] = line(s, (0, 0.62), (360, 0.88), (2400, 0.92), (2401, 1.0))
        # spikes past 85% for ~20 s and dies: its look finds it back under, and it sits far below to the wait's end
        paths[f"SPIKE{i}"] = line(s, (0, 0.65), (170, 0.80), (180, 0.88), (190, 0.88), (200, 0.60), (500, 0.30))
        # dumps and never comes back
        paths[f"DUMP{i}"] = line(s, (0, 0.62), (300, 0.45), (900, 0.20))
        # reaches the level and stays: bought, or bought once a slot frees, or graduates still waiting for one
        paths[f"SLOW{i}"] = line(s + 30, (0, 0.70), (240, 0.87), (3000, 0.89), (3001, 1.0))
        # climbs to 84% and graduates from there in one go: off the list, the chain says so
        paths[f"JUMP{i}"] = line(s + 60, (0, 0.66), (200, 0.84), (300, 0.84), (301, 1.0))
    lists = []
    for k in range(int(140 * 60 / 5)):
        t = NOW + 5 * (k + 1)
        rows = []
        for m, f in paths.items():
            frac = f(t)
            if frac is not None and 0.40 <= frac < 1.0 and rng.random() < 0.8:
                rows.append(coin(m, frac=frac, now=NOW))
        lists.append(rows)
    return paths, lists


async def run_market(slow_s: float, monkeypatch):
    monkeypatch.setattr(engine_mod, "PENDING_CHAIN_SLOW_S", slow_s)
    paths, lists = scripted_market()
    eng, clock = watch_engine(paths)
    eng.sol_price = 150.0
    pending = []
    read = eng._boost_pending_onchain

    async def counted(seen, now):
        n = len(eng.pool_prices.reads)
        out = await read(seen, now)
        pending.append(len(eng.pool_prices.reads) - n)
        return out
    eng._boost_pending_onchain = counted
    for rows in lists:
        clock.advance(5)
        eng.boost_api = FakeScanApi(rows)
        await eng.boost_once()
        await eng.fast_exits_once()   # held coins: priced, sold 300 s after graduating or at the 2 h time stop
    decisions = {t.mint: (t.decision, t.features.get("above_at"), t.features.get("held_buy_level_s"),
                          t.features.get("waited_for_slot_s")) for t in eng.shadow.trades if t.mint in paths}
    buys = sorted((r["mint"], r["ts"], r["price_usd"]) for r in eng.store.query(
        "SELECT mint, ts, price_usd FROM trades WHERE side = 'buy'", ()))
    ledger = [(r["message"], r["mint"], r["ts"]) for r in eng.store.query(
        "SELECT message, mint, ts FROM events WHERE kind = 'opp' AND message IN ('watch', 'look', 'decide', 'end') "
        "ORDER BY ts, id", ())]
    return decisions, buys, ledger, sum(pending)


async def test_the_slow_off_board_read_changes_no_buy_decision_or_ledger_entry(monkeypatch):
    """The same market at the old 10 s and at the new pace: every coin within reach of the buy level is read on the same
    10 s slots, so each look, buy, wait for a slot, drop and ledger entry lands on the same scan."""
    old = await run_market(engine_mod.PENDING_CHAIN_EVERY_S, monkeypatch)
    new = await run_market(60.0, monkeypatch)
    assert new[0] == old[0] and new[1] == old[1] and new[2] == old[2]
    kinds = {d for d, *_ in old[0].values()}
    assert {"bought", "slots full", "never reached 85%", "graduated before 85%"} <= kinds
    assert any(k.startswith("no look in range") for k in kinds) and any(w for *_, w in old[0].values())
    # fewer reads even here, on the fallback list that misses coins near 85%: those keep theirs (on the board, which
    # holds every coin near graduation, only the ones that dumped off it are left, and they're read once a minute)
    assert new[3] < 0.85 * old[3]


# ----------------------------------------------------------------------------- held coins far below graduation

async def held_engine(path, **exit_overrides):
    """A paper BOOST position on the curve, bought by the engine at NOW and priced from `path` on-chain."""
    eng = boost_engine([10.0] * 20)
    eng.cfg.exit_overrides.boost.update(exit_overrides)
    assert await eng.boost_once() == 1
    [eng.held] = eng.portfolio.open_positions()
    eng.pool_prices = Chain(eng.clock, {"NEW": path})
    eng.sol_price = 150.0
    return eng


async def hold(eng, seconds: float, every: float = 2.0, events=()):
    """Fast exit passes every 2 s (and PumpPortal's migrations at their times); the position's reads and exit."""
    events = sorted(events)
    for _ in range(int(seconds / every)):
        eng.clock.advance(every)
        while events and events[0][0] <= eng.clock.now():
            ts, ev = events.pop(0)
            await eng.on_pump_event(ev)
            for _ in range(3):   # the graduation check it starts runs between passes, as in the running bot
                await asyncio.sleep(0)
        await eng.fast_exits_once()
    return eng.pool_prices.count("NEW"), eng.held


async def test_a_boost_coin_held_far_below_graduation_is_priced_every_10_s_and_every_pass_above_half():
    level = {"f": 0.15}
    eng = await held_engine(lambda t: level["f"])
    reads, pos = await hold(eng, 60)
    assert reads == 6 and pos.stage == Stage.CURVE and pos.is_open              # not 30
    level["f"] = 0.55
    await hold(eng, 20)
    times = [t - NOW for t, _ in eng.pool_prices.reads]
    # 2 s, 12 s ... 52 s at 15%; the next 10 s read finds it at 55%, and from then on it's read at every pass
    assert times == [2, 12, 22, 32, 42, 52, 62, 64, 66, 68, 70, 72, 74, 76, 78, 80]
    # an exit that reads the price on the curve (here the dead-coin exit) keeps every pass
    eng = await held_engine(lambda t: 0.15, dead_coin_pct=50.0, dead_coin_hold_s=300.0)
    reads, _ = await hold(eng, 60)
    assert reads == 30


async def test_one_request_prices_every_curve_coin_so_one_that_can_wait_rides_along_with_one_that_cant():
    eng = await held_engine(lambda t: 0.15)
    p = eng.held
    eng.portfolio.positions["NEAR"] = Position(
        mint="NEAR", symbol="NEAR", strategy="boost", stage=Stage.CURVE, opened_at=p.opened_at,
        entry_price_usd=p.entry_price_usd, entry_sol=p.entry_sol, tokens=p.tokens, remaining_tokens=p.tokens)
    eng.pool_prices.paths["NEAR"] = lambda t: 0.9
    await hold(eng, 20)
    assert [set(ms) for _, ms in eng.pool_prices.reads] == [{"NEW", "NEAR"}] * 10   # no extra request, no gaps


@pytest.mark.parametrize("path, migrate_at", [
    # sinks to 15% and sits there to the 2 h time stop (the buys that never graduate)
    (lambda t: max(0.15, 0.61 - (t - NOW) / 600), None),
    # sinks, comes back over 50% and graduates; PumpPortal reports it
    (lambda t: 0.2 if t < NOW + 3000 else 0.6 if t < NOW + 3300 else 1.0, NOW + 3301),
    # sinks, then a whale takes it from 20% to graduation in one go, and the stream reports it
    (lambda t: 0.2 if t < NOW + 3001 else 1.0, NOW + 3001),
])
async def test_exits_land_on_the_same_pass_as_at_the_old_pace(path, migrate_at, monkeypatch):
    """The time stop and the graduation's clock as before: same exit time, reason and proceeds."""
    out = []
    for every in (0.0, engine_mod.CURVE_LOW_EVERY_S):   # 0: read at every pass (the old pace)
        monkeypatch.setattr(engine_mod, "CURVE_LOW_EVERY_S", every)
        eng = await held_engine(path)
        events = [(migrate_at, PumpMigration("NEW", "POOL", "sig", migrate_at))] if migrate_at else []
        reads, pos = await hold(eng, 7300, events=events)
        out.append((reads, pos.migrated_at, pos.closed_at, pos.exit_reason, round(pos.realized_sol, 12)))
    (old_reads, *old), (new_reads, *new) = out
    assert new == old and new_reads < old_reads / 2
    if migrate_at is None:
        assert new[1] == pytest.approx(NOW + 7200, abs=2.0) and new[2].startswith("time stop")


async def test_a_jump_to_graduation_from_far_below_is_caught_by_the_stream_at_once_or_the_next_slow_read(monkeypatch):
    """A whale takes the coin from 20% to graduation between two slow reads (3005 s, off their 10 s grid)."""
    jump = NOW + 3005
    for stream in (True, False):
        for every in (0.0, engine_mod.CURVE_LOW_EVERY_S):
            monkeypatch.setattr(engine_mod, "CURVE_LOW_EVERY_S", every)
            eng = await held_engine(lambda t: 0.2 if t < jump else 1.0)
            events = [(jump, PumpMigration("NEW", "POOL", "sig", jump))] if stream else []
            _, pos = await hold(eng, 3100, events=events)
            late = pos.migrated_at - jump
            if stream:   # PumpPortal's word, confirmed on the curve (_confirm_graduation), whatever the read pace
                assert pos.stage == Stage.MIGRATED and late == 0
            else:        # the stream down: the next pass's read (1 s late), or the next 10 s read (7 s late)
                assert pos.stage == Stage.MIGRATED and late == (1.0 if every == 0 else 7.0)


def test_boosts_curve_exits_act_on_the_clock_only():
    ex = Config().exits_for("boost")
    pos = Position(mint="M", symbol="M", strategy="boost", stage=Stage.CURVE, opened_at=NOW, entry_price_usd=1.0,
                   entry_sol=0.07, tokens=100.0, remaining_tokens=100.0, high_price_usd=1.2, entry_liquidity_usd=9e9,
                   creator="DEV")
    assert curve_price_free(pos, ex)
    for price in (1e-9, 0.01, 0.15, 0.5, 0.99, 1.17):
        for prev in (None, 1.17, 1e3):
            snap = MarketSnapshot(mint="M", ts=NOW, price_usd=price, liquidity_usd=1e-6)
            assert decide_exit(pos, price, ex, NOW + 7199, snap, prev, creator_sold=True) is None
    assert "time stop" in decide_exit(pos, 0.15, ex, NOW + 7200).reason
    # each exit that could act on a curve price turns the slow read off
    for change in ({"stop_loss_pct": 30.0}, {"emergency_price_crash_pct": 45.0}, {"exit_on_creator_sell": True},
                   {"emergency_liquidity_drop_pct": 100.0}, {"dead_coin_pct": 50.0}, {"trailing_activate_pct": 40.0},
                   {"take_profits": [{"gain_pct": 100, "sell_fraction": 0.5}]}):
        cfg = Config()
        cfg.exit_overrides.boost.update(change)
        assert not curve_price_free(pos, cfg.exits_for("boost")), change
    cfg = Config()
    cfg.exit_overrides.boost.update(breakeven_after_first_tp=True)
    assert curve_price_free(pos, cfg.exits_for("boost"))
    pos.tp_levels_hit = [0]
    assert not curve_price_free(pos, cfg.exits_for("boost"))


def test_the_slow_reads_are_not_settings_and_leave_the_certification_alone():
    from memebot.strategy.boost import FILL_MODEL
    from memebot.strategy.certify import policy_fingerprint

    cfg = Config()
    before = policy_fingerprint(cfg, FILL_MODEL)
    assert not {"curve_low", "pending_chain"} & {k[:k.rfind("_")] for k in cfg.exits.model_dump()}
    assert policy_fingerprint(Config(), FILL_MODEL) == before
