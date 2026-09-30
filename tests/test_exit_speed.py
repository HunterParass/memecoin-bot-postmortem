"""Exit speed: on-chain pool prices, the fast exit loop, parallel exits, no double sells, timing."""

import asyncio

import pytest
from solders.keypair import Keypair

from memebot.constants import SOL_MINT, TOKEN_PROGRAM
from memebot.data.pool_price import PoolPrice, PoolPriceWatcher
from memebot.data.solana_rpc import derive_ata

from .conftest import make_candidate
from .test_engine import make_engine


def pk():
    return str(Keypair().pubkey())


def token_acc(mint, owner, ui):
    return {"data": {"parsed": {"info": {"mint": mint, "owner": owner, "tokenAmount": {"uiAmount": ui}}}}}


class PoolRpc:
    """Serves the pool's associated token accounts for PumpSwap-style pools."""

    def __init__(self):
        self.pools = {}      # pool -> (mint, base_ui, quote_ui)
        self.calls = 0

    async def get_multiple_accounts_parsed(self, addrs):
        self.calls += 1
        index = {}
        for pool, (mint, base, quote) in self.pools.items():
            index[derive_ata(pool, mint, TOKEN_PROGRAM)] = token_acc(mint, pool, base)
            index[derive_ata(pool, SOL_MINT, TOKEN_PROGRAM)] = token_acc(SOL_MINT, pool, quote)
        return [index.get(a) for a in addrs]


async def test_pool_price_from_reserves_and_unsupported_pools():
    rpc = PoolRpc()
    mint, pool, other_mint, raydium = pk(), pk(), pk(), pk()
    rpc.pools[pool] = (mint, 1_000_000.0, 50.0)
    w = PoolPriceWatcher(rpc)
    got = await w.prices([(mint, pool), (other_mint, raydium)])
    assert got[mint].price_sol == pytest.approx(50 / 1_000_000) and got[mint].quote_sol == 50
    assert other_mint not in got and w.vaults[other_mint] is None      # not a PumpSwap-style pool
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
