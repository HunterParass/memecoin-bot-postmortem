"""Exit speed: on-chain pool prices, the fast exit loop, parallel exits, no double sells, timing."""

import asyncio

import pytest
from solders.keypair import Keypair

from memebot.constants import PUMP_AMM_PROGRAM, PUMP_PROGRAM, SOL_MINT, TOKEN_PROGRAM
from memebot.data.pool_price import NULL_RETRY_S, NULL_SLOW_RETRY_S, NULL_TRIES, PoolPrice, PoolPriceWatcher
from memebot.data.solana_rpc import derive_ata

from .conftest import make_candidate
from .test_engine import make_engine


RAYDIUM_AMM = "675kPX9MHTjS2zt1qfr1NYHuzeLXfQM9H24wFSUt1Mp8"


def pk():
    return str(Keypair().pubkey())


def token_acc(mint, owner, ui):
    return {"data": {"parsed": {"info": {"mint": mint, "owner": owner, "tokenAmount": {"uiAmount": ui}}}}}


class PoolRpc:
    """Serves PumpSwap-style pools: the pool account and its associated token accounts."""

    def __init__(self):
        self.pools = {}      # pool -> (mint, base_ui, quote_ui)
        self.other = {}      # address -> account (pools of other programs, ...)
        self.calls = 0
        self.asked = []      # the addresses of every call

    async def get_multiple_accounts_parsed(self, addrs):
        self.calls += 1
        self.asked.append(list(addrs))
        index = dict(self.other)
        for pool, (mint, base, quote) in self.pools.items():
            index[pool] = pumpswap_pool_account(0.0)
            index[derive_ata(pool, mint, TOKEN_PROGRAM)] = token_acc(mint, pool, base)
            index[derive_ata(pool, SOL_MINT, TOKEN_PROGRAM)] = token_acc(SOL_MINT, pool, quote)
        return [index.get(a) for a in addrs]


async def test_pool_price_from_reserves_and_unsupported_pools():
    rpc = PoolRpc()
    mint, pool, other_mint, raydium = pk(), pk(), pk(), pk()
    rpc.pools[pool] = (mint, 1_000_000.0, 50.0)
    rpc.other[raydium] = {"owner": RAYDIUM_AMM, "data": ["", "base64"]}
    w = PoolPriceWatcher(rpc)
    got = await w.prices([(mint, pool), (other_mint, raydium)])
    assert got[mint].price_sol == pytest.approx(50 / 1_000_000) and got[mint].quote_sol == 50
    assert other_mint not in got and w.unsupported[other_mint] == raydium   # not a PumpSwap-style pool
    calls = rpc.calls
    rpc.pools[pool] = (mint, 1_200_000.0, 40.0)                         # someone sold into the pool
    got = await w.prices([(mint, pool), (other_mint, raydium)])
    assert rpc.calls == calls + 1                                       # one call re-prices every held pool
    assert got[mint].price_sol == pytest.approx(40 / 1_200_000)


def pumpswap_pool_account(virtual_sol: float) -> dict:
    """A PumpSwap Pool account as getMultipleAccounts returns it (jsonParsed falls back to base64)."""
    import base64

    from memebot.constants import PUMP_AMM_PROGRAM

    raw = bytearray(301)
    raw[245:261] = int(virtual_sol * 1e9).to_bytes(16, "little", signed=True)
    return {"owner": PUMP_AMM_PROGRAM, "data": [base64.b64encode(bytes(raw)).decode(), "base64"]}


async def test_pumpswap_virtual_sol_counts_in_the_price():
    # the numbers of a real pool on Sept 30 2026: 6.517 SOL in the account, 17.585 virtual, trading at 0.0793
    # of the graduation price
    rpc = PoolRpc()
    mint, pool = pk(), pk()
    rpc.pools[pool] = (mint, 583_900_000.0, 6.517)
    accounts = rpc.get_multiple_accounts_parsed

    async def with_pool(addrs):
        got = await accounts(addrs)
        return [pumpswap_pool_account(17.585) if a == pool else g for a, g in zip(addrs, got)]

    rpc.get_multiple_accounts_parsed = with_pool
    got = (await PoolPriceWatcher(rpc).prices([(mint, pool)]))[mint]
    assert got.virtual_quote_sol == pytest.approx(17.585)
    assert got.price_sol == pytest.approx((6.517 + 17.585) / 583_900_000.0)       # not 6.517 / ...: 3.7x higher
    assert got.quote_sol == pytest.approx(6.517 + 17.585)


class Clock:
    def __init__(self, t=1000.0):
        self.t = t

    def __call__(self):
        return self.t


async def test_a_pool_that_reads_empty_is_looked_up_again():
    # an RPC node a slot behind just after the migration: the new pool's accounts read null at first
    rpc, clock = PoolRpc(), Clock()
    mint, pool = pk(), pk()
    w = PoolPriceWatcher(rpc, clock)
    assert await w.prices([(mint, pool)]) == {} and mint not in w.unsupported
    rpc.pools[pool] = (mint, 1_000_000.0, 50.0)                              # the node catches up
    clock.t += NULL_RETRY_S / 2
    calls = rpc.calls
    assert await w.prices([(mint, pool)]) == {} and rpc.calls == calls      # not looked up again this soon
    clock.t += NULL_RETRY_S / 2
    assert (await w.prices([(mint, pool)]))[mint].price_sol == pytest.approx(50 / 1_000_000)


async def test_a_pool_that_never_shows_up_is_looked_up_a_few_times_then_slowly():
    rpc, clock = PoolRpc(), Clock()
    mint, pool = pk(), pk()
    w = PoolPriceWatcher(rpc, clock)
    for _ in range(NULL_TRIES):
        assert await w.prices([(mint, pool)]) == {}
        clock.t += NULL_RETRY_S
    assert rpc.calls == NULL_TRIES and mint not in w.unsupported
    # Nov 15: not given up for good (a late migration left a held coin without a price until it was written off):
    # one lookup every NULL_SLOW_RETRY_S from then on, never every pass
    for _ in range(int(10 * NULL_SLOW_RETRY_S / 2)):
        assert await w.prices([(mint, pool)]) == {}
        clock.t += 2.0
    assert rpc.calls - NULL_TRIES in (9, 10)
    rpc.pools[pool] = (mint, 1_000_000.0, 50.0)                              # the migration lands at last
    clock.t += NULL_SLOW_RETRY_S
    assert (await w.prices([(mint, pool)]))[mint].price_sol == pytest.approx(50 / 1_000_000)


async def test_a_pool_whose_accounts_are_not_its_vaults_is_settled_at_once():
    # a PumpSwap pool quoted in USDC: the coin's account is there, a SOL one isn't
    rpc, clock = PoolRpc(), Clock()
    mint, pool = pk(), pk()
    rpc.other[pool] = pumpswap_pool_account(0.0)
    rpc.other[derive_ata(pool, mint, TOKEN_PROGRAM)] = token_acc(mint, pool, 1_000_000.0)
    w = PoolPriceWatcher(rpc, clock)
    assert await w.prices([(mint, pool)]) == {} and w.unsupported[mint] == pool
    clock.t += 10 * NULL_RETRY_S
    await w.prices([(mint, pool)])
    assert rpc.calls == 1


async def test_a_new_pool_address_is_looked_up_again():
    # the pair first given for a coin can be its bonding curve: not a pool, so no on-chain price for it
    rpc = PoolRpc()
    mint, curve, pool = pk(), pk(), pk()
    rpc.other[curve] = {"owner": PUMP_PROGRAM, "data": ["", "base64"]}
    rpc.pools[pool] = (mint, 1_000_000.0, 50.0)
    w = PoolPriceWatcher(rpc)
    assert await w.prices([(mint, curve)]) == {} and w.unsupported[mint] == curve
    assert await w.prices([(mint, curve)]) == {} and rpc.calls == 1         # settled for that address
    got = await w.prices([(mint, pool)])                                    # then the PumpSwap pool turns up
    assert got[mint].price_sol == pytest.approx(50 / 1_000_000) and mint not in w.unsupported
    # and the old pool's vaults are not used for a newer address that reads empty
    newer = pk()
    assert await w.prices([(mint, newer)]) == {} and mint not in w.vaults


async def test_no_pool_price_without_a_readable_pool_account():
    # without the pool account its virtual SOL is unknown: no price beats one 17-60% too low
    import base64

    rpc = PoolRpc()
    mint, pool = pk(), pk()
    rpc.pools[pool] = (mint, 583_900_000.0, 6.517)
    w = PoolPriceWatcher(rpc)
    assert mint in await w.prices([(mint, pool)])
    accounts = rpc.get_multiple_accounts_parsed
    pool_acc = None

    async def with_pool(addrs):
        got = await accounts(addrs)
        return [pool_acc if a == pool else g for a, g in zip(addrs, got)]

    rpc.get_multiple_accounts_parsed = with_pool
    short = {"owner": PUMP_AMM_PROGRAM, "data": [base64.b64encode(bytes(200)).decode(), "base64"]}
    for bad in (None, short, {"owner": PUMP_AMM_PROGRAM, "data": ["!!", "base64"]},
                {"owner": PUMP_AMM_PROGRAM, "data": {"parsed": {}}}):
        pool_acc = bad
        assert await w.prices([(mint, pool)]) == {}
    pool_acc = pumpswap_pool_account(0.0)                  # a genuine 0 virtual reserve is priced
    got = (await w.prices([(mint, pool)]))[mint]
    assert got.virtual_quote_sol == 0 and got.price_sol == pytest.approx(6.517 / 583_900_000.0)



async def test_negative_virtual_sol_lowers_the_price():
    # pump.fun since Sept 30 2026: virtual_quote_reserves is a signed i128 and can be negative; the price is the SOL
    # account plus it (the old code read a negative value as 0 and priced the coin too high)
    rpc = PoolRpc()
    mint, pool = pk(), pk()
    rpc.pools[pool] = (mint, 583_900_000.0, 6.517)
    accounts = rpc.get_multiple_accounts_parsed
    virtual = -2.5

    async def with_pool(addrs):
        got = await accounts(addrs)
        return [pumpswap_pool_account(virtual) if a == pool else g for a, g in zip(addrs, got)]

    rpc.get_multiple_accounts_parsed = with_pool
    w = PoolPriceWatcher(rpc)
    got = (await w.prices([(mint, pool)]))[mint]
    assert got.virtual_quote_sol == pytest.approx(-2.5)
    assert got.price_sol == pytest.approx((6.517 - 2.5) / 583_900_000.0)
    assert got.quote_sol == pytest.approx(6.517 - 2.5)
    virtual = -6.517                                     # a sum at zero can't be right: no price rather than 0
    assert await w.prices([(mint, pool)]) == {}

async def open_position(eng, clock, mint="GOOD"):
    await eng.add_candidate(make_candidate(mint))
    await eng.evaluate_once()
    clock.advance(25)
    await eng.evaluate_once()
    return eng.portfolio.positions[mint]


class FakePoolPrices:
    def __init__(self):
        self.price_sol = {}

    async def prices(self, items):
        return {m: PoolPrice(self.price_sol[m], 300.0, 1.0) for m, _ in items if m in self.price_sol}

    def forget(self, mint):
        self.price_sol.pop(mint, None)


async def test_fast_loop_exits_on_chain_moves_and_takes_over_from_the_indexer():
    eng, market, clock = make_engine()
    p = await open_position(eng, clock)
    p.pair_address = "PoolOfGood"
    fast = FakePoolPrices()
    eng.pool_prices = fast
    entry_sol_price = p.entry_price_usd / eng.sol_price
    fast.price_sol[p.mint] = entry_sol_price * 0.95
    assert await eng.fast_exits_once() == 1 and p.is_open
    seen = []
    real = market.snapshots

    async def spy(mints, enrich=True):
        seen.extend(mints)
        return await real(mints, enrich)

    market.snapshots = spy
    await eng.manage_positions_once()
    assert p.mint not in seen                                   # the live on-chain price is in charge
    fast.price_sol[p.mint] = entry_sol_price * 0.6              # -40% on-chain
    await eng.fast_exits_once()
    assert not p.is_open and "stop loss" in p.exit_reason
    rows = eng.store.query("SELECT latency_ms FROM trades WHERE side='sell'")
    assert rows and rows[0]["latency_ms"] is not None and eng.store.sell_speed()[0] == 1


async def test_one_slow_sell_does_not_hold_up_another_and_nothing_sells_twice():
    eng, market, clock = make_engine()
    a = await open_position(eng, clock, "AAA")
    b = await open_position(eng, clock, "BBB")
    release = asyncio.Event()
    sells = []
    paper_sell = eng.executor.sell

    async def sell(req):
        sells.append(req.mint)
        if req.mint == "AAA":
            await release.wait()                  # a stuck transaction
        return await paper_sell(req)

    eng.executor.sell = sell
    market.price *= 0.5                           # both hit their stop
    first = asyncio.create_task(eng.manage_positions_once())
    for _ in range(50):
        await asyncio.sleep(0)
        if not b.is_open:
            break
    assert not b.is_open and a.is_open            # B got out while A's sell was still in flight
    await eng.manage_positions_once()             # a second pass while A is locked
    assert sells.count("AAA") == 1                # never a second sell for the same position
    release.set()
    await first
    assert not a.is_open


async def test_pool_reads_carry_the_mint_supply_the_buyback_agent_burns():
    # Ideas #263: the agent burns what it buys, so the mint's supply (read in the same call) falls at each of its buys
    rpc = PoolRpc()
    mint, pool = pk(), pk()
    rpc.pools[pool] = (mint, 583_900_000.0, 24.0)
    accounts = rpc.get_multiple_accounts_parsed
    supply = 999_000_000_000_000

    async def with_mint(addrs):
        got = await accounts(addrs)
        return [{"data": {"parsed": {"info": {"supply": str(supply), "decimals": 6}}}} if a == mint else g
                for a, g in zip(addrs, got)]

    rpc.get_multiple_accounts_parsed = with_mint
    w = PoolPriceWatcher(rpc)
    assert (await w.prices([(mint, pool)]))[mint].supply_raw == 999_000_000_000_000
    rpc.get_multiple_accounts_parsed = accounts                      # a node without the mint: still a price
    got = (await w.prices([(mint, pool)]))[mint]
    assert got.supply_raw is None and got.price_sol > 0


async def test_fast_reads_note_when_the_buyback_agent_buys():
    eng, market, clock = make_engine()
    p = await open_position(eng, clock)
    p.pair_address = "PoolOfGood"
    price = p.entry_price_usd / eng.sol_price
    supply = {"v": 1_000_000_000, "pool": 200.0}    # raw supply (6 decimals) and the pool's tokens

    class SupplyPrices(FakePoolPrices):
        async def prices(self, items):
            return {m: PoolPrice(price, 300.0, supply["pool"], supply_raw=supply["v"]) for m, _ in items}

    eng.pool_prices = SupplyPrices()
    await eng.fast_exits_once()
    assert p.agent_buy_at is None                   # the first read only sets the baseline
    clock.advance(2)
    await eng.fast_exits_once()
    assert p.agent_buy_at is None                   # unchanged supply: no buy
    clock.advance(2)
    supply["v"] -= 10_000_000                       # a holder burned 10 of their own tokens: the pool kept its own
    await eng.fast_exits_once()
    assert p.agent_buy_at is None                   # fourth review, Oct 20: not the agent
    clock.advance(2)
    supply["v"] -= 10_000_000                       # the agent bought 10 from the pool and burned them
    supply["pool"] -= 10.0
    await eng.fast_exits_once()
    assert p.agent_buy_at == clock.now()


def test_the_boost_sale_waits_for_the_agents_buy_when_switched_on():
    from memebot.config import ExitConfig
    from memebot.models import Position, Stage
    from memebot.portfolio.exits import decide_exit

    g = 1000.0
    pos = Position(mint="M", symbol="M", strategy="boost", stage=Stage.MIGRATED, entry_price_usd=1.0, entry_sol=0.05,
                   tokens=100.0, opened_at=g - 60, migrated_at=g)
    off = ExitConfig(sell_into_boost_pct=100.0, boost_sell_after_s=300.0, exit_after_graduation_s=360.0)
    on = off.model_copy(update={"boost_sell_on_agent_buy": True})
    assert decide_exit(pos, 1.0, off, g + 300) is not None              # off: the fixed 300 s sale, as today
    assert decide_exit(pos, 1.0, on, g + 300) is None                   # on: waits for the agent's next buy
    pos.agent_buy_at = g + 290                                          # a buy before the window doesn't count
    assert decide_exit(pos, 1.0, on, g + 300) is None
    pos.agent_buy_at = g + 301
    d = decide_exit(pos, 1.0, on, g + 302)
    assert d is not None and d.boost and "after the agent's buy" in d.reason
    pos.agent_buy_at = None
    d = decide_exit(pos, 1.0, on, g + 306)                              # no buy seen: the deadline sells
    assert d is not None and d.boost
    early = on.model_copy(update={"boost_sell_after_s": 180.0})        # a sale moved out of the window keeps its time
    assert decide_exit(pos, 1.0, early, g + 180) is not None


def test_boost_sells_on_the_agents_buy_by_default():
    from memebot.config import Config

    cfg = Config()
    assert cfg.exits_for("boost").boost_sell_on_agent_buy is True     # confirmed Oct 13 (Ideas #310)
    assert cfg.exits_for("momentum").boost_sell_on_agent_buy is False
    assert cfg.exits_for("boost").boost_hybrid_at_s == 30.0           # the hybrid, the default exit since Oct 13
    assert cfg.exits_for("momentum").boost_hybrid_at_s == 0.0


def test_a_dead_coin_on_the_curve_is_sold_once_it_stays_under_the_line():
    from memebot.config import ExitConfig
    from memebot.models import Position, Stage
    from memebot.portfolio.exits import decide_exit

    pos = Position(mint="D", symbol="D", strategy="boost", stage=Stage.CURVE, entry_price_usd=1.0, entry_sol=0.05,
                   tokens=100.0, opened_at=0.0)
    off = ExitConfig(stop_loss_pct=100.0, emergency_price_crash_pct=1e9, time_stop_minutes=120.0)
    on = off.model_copy(update={"dead_coin_pct": 30.0, "dead_coin_hold_s": 5.0})
    assert decide_exit(pos, 0.6, off, 10.0) is None                 # off: held, as today
    assert decide_exit(pos, 0.6, on, 10.0) is None and pos.dead_since == 10.0   # the clock starts
    assert decide_exit(pos, 0.75, on, 12.0) is None and pos.dead_since is None  # back above the line: starts over
    assert decide_exit(pos, 0.65, on, 14.0) is None
    d = decide_exit(pos, 0.62, on, 19.5)
    assert d is not None and d.sell_fraction == 1.0 and "dead coin" in d.reason
    pos.dead_since, pos.migrated_at = None, 18.0                    # graduated: the rule is for the curve only
    assert decide_exit(pos, 0.6, on, 20.0) is None and decide_exit(pos, 0.6, on, 30.0) is None


def test_the_hybrid_exit_sells_a_slider_at_30_s_and_keeps_a_coin_already_above_1_1x():
    from memebot.config import ExitConfig
    from memebot.constants import PUMP_GRADUATION_MCAP_SOL, PUMP_TOTAL_SUPPLY_TOKENS
    from memebot.models import MarketSnapshot, Position, Stage
    from memebot.portfolio.exits import decide_exit

    grad = PUMP_GRADUATION_MCAP_SOL / PUMP_TOTAL_SUPPLY_TOKENS
    g = 1000.0
    cfg = ExitConfig(sell_into_boost_pct=100.0, boost_sell_after_s=300.0, exit_after_graduation_s=360.0,
                     boost_hybrid_at_s=30.0, boost_hybrid_hold_x=1.1)

    def snap(x):
        return MarketSnapshot(mint="H", ts=0.0, price_sol=grad * x, price_usd=grad * x * 100, sol_price_usd=100.0)

    def pos():
        return Position(mint="H", symbol="H", strategy="boost", stage=Stage.MIGRATED, entry_price_usd=grad * 0.9 * 100,
                        entry_sol=0.05, tokens=100.0, opened_at=g - 60, migrated_at=g)

    slider = pos()
    assert decide_exit(slider, grad * 0.95 * 100, cfg, g + 20, snap(0.95)) is None      # not yet 30 s
    d = decide_exit(slider, grad * 0.95 * 100, cfg, g + 31, snap(0.95))
    assert d is not None and d.boost and "hybrid exit" in d.reason
    runner = pos()
    assert decide_exit(runner, grad * 1.4 * 100, cfg, g + 31, snap(1.4)) is None and runner.hybrid_held
    assert decide_exit(runner, grad * 1.0 * 100, cfg, g + 60, snap(1.0)) is None          # kept: no second look
    d = decide_exit(runner, grad * 1.6 * 100, cfg, g + 300, snap(1.6))
    assert d is not None and "sell into BOOST buyback" in d.reason                        # the normal sale


def test_a_pools_boost_counts_the_fees_it_keeps_since_the_oct_8_release():
    """pump.fun's Oct 8 release keeps protocol and creator fees in the pool and subtracts them from its virtual SOL until
    they're swept: a boosted pool reads 17.585 - fees there, so the BOOST is the virtual SOL plus the kept fees."""
    import base64

    from memebot.data.pool_price import PoolPrice, pool_kept_fees_sol

    acc = pumpswap_pool_account(17.585 - 0.4)
    raw = bytearray(base64.b64decode(acc["data"][0]))
    raw[271:279] = int(0.3e9).to_bytes(8, "little")      # protocol_fees
    raw[279:287] = int(0.1e9).to_bytes(8, "little")      # creator_fees
    acc["data"][0] = base64.b64encode(bytes(raw)).decode()
    kept = pool_kept_fees_sol(acc)
    assert kept == pytest.approx(0.4)
    assert PoolPrice(1.0, 20.0, 1.0, 17.185, None, kept).boost_sol == pytest.approx(17.585)
    short = {"owner": acc["owner"], "data": [base64.b64encode(bytes(raw[:270])).decode(), "base64"]}
    assert pool_kept_fees_sol(short) == 0.0 and pool_kept_fees_sol(None) == 0.0     # older accounts: none kept
