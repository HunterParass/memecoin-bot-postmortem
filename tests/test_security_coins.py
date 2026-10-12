"""Security audit (hostile coins, bad feeds): the mint check before a real BOOST buy, graduation only from the chain,
the canonical PumpSwap pool, and pools other programs own never priced."""

import asyncio

import pytest
from solders.keypair import Keypair

from memebot.constants import TOKEN_2022_PROGRAM, TOKEN_PROGRAM
from memebot.data.pool_price import CurvePrice, PoolPriceWatcher, canonical_pool, mint_problem
from memebot.data.pumpportal import PumpMigration
from memebot.models import Stage
from memebot.strategy.boost import BoostScanner

from .test_boost import GRAD, NOW, FakeCurves, boost_engine, coin, old_levels
from .test_exit_speed import PoolRpc


def mint_acc(owner=TOKEN_2022_PROGRAM, mint_auth=None, freeze=None, exts=("metadataPointer", "tokenMetadata")):
    return {"owner": owner, "data": {"parsed": {"type": "mint", "info": {
        "mintAuthority": mint_auth, "freezeAuthority": freeze, "decimals": 6, "supply": "1000000000000000",
        "extensions": [{"extension": e, "state": {}} for e in exts]}}}}


def test_mint_problem_passes_pump_mints_and_refuses_hostile_ones():
    assert mint_problem(mint_acc()) is None                                   # create_v2 (99/99 sampled Oct 12)
    assert mint_problem(mint_acc(owner=TOKEN_PROGRAM, exts=())) is None       # legacy create
    assert "permanentDelegate" in mint_problem(mint_acc(exts=("metadataPointer", "permanentDelegate")))
    assert "transferFeeConfig" in mint_problem(mint_acc(exts=("transferFeeConfig",)))
    assert "transferHook" in mint_problem(mint_acc(exts=("transferHook",)))
    assert mint_problem(mint_acc(freeze="Creator1111")) == "freeze authority set"
    assert mint_problem(mint_acc(mint_auth="Creator1111")) == "mint authority not revoked"
    assert mint_problem(mint_acc(owner="Fake111111111111111111111111111111111111111")).startswith("mint owned by")
    assert mint_problem(None) == "mint account not found"                    # fails closed


def test_canonical_pool_is_derived_like_pump_fun_derives_it():
    # pump.fun's list (Oct 12): pool_address of a SOL-quoted curve coin
    assert canonical_pool("DsmaQSkHGPaZnHQqY8KU9ViAwVwv4Ai2LkTurvKWpump") == \
        "Bd9rWsbHd8gUgnBPNevpecXzj7rZZgSgn3sDDquoHxbH"


def test_scanner_skips_coins_with_a_transfer_fee_hook_or_other_program():
    sc = BoostScanner(old_levels(__import__("memebot.config", fromlist=["Config"]).Config()).strategies.boost)
    coins = [dict(coin("FEE"), transfer_fee_bps=100), dict(coin("HOOK"), transfer_hook_program="Hook1111"),
             dict(coin("PROG"), program="other"), dict(coin("OK"), transfer_fee_bps=0, transfer_hook_program="")]
    assert [t.mint for t in sc.scan(coins, NOW)] == ["OK"]


class MintCurves(FakeCurves):
    def __init__(self, problem):
        super().__init__(complete=False)
        self.problem = problem

    async def curve_prices(self, mints):
        return {m: CurvePrice(0.86 * GRAD / 1e9, 88.0, False) for m in mints}

    async def mint_problems(self, mints):
        return {m: self.problem for m in mints}


@pytest.mark.parametrize("problem,bought", [(None, 1), ("Token-2022 extensions: permanentDelegate", 0)])
async def test_live_boost_buy_checks_the_mint_on_chain(problem, bought):
    eng = boost_engine([10.0] * 20)
    eng.cfg.mode = "live"
    eng.cfg.strategies.boost.buy_frac = None     # buy at the trigger
    eng.pool_prices = MintCurves(problem)
    assert await eng.boost_once() == bought
    if not bought:
        assert eng.shadow.trades[-1].decision == "unsafe mint"


async def test_a_feed_graduation_counts_only_once_the_curve_completes():
    eng = boost_engine([10.0] * 20)
    await eng.boost_once()
    [p] = eng.portfolio.open_positions()
    for complete, stage in ((False, Stage.CURVE), (True, Stage.MIGRATED)):
        eng.pool_prices = FakeCurves(complete=complete)
        await eng.on_pump_event(PumpMigration(mint=p.mint, pool="pump-amm", signature="s", ts=NOW))
        while eng._bg_tasks:
            await asyncio.gather(*list(eng._bg_tasks))
        assert p.stage == stage


async def test_a_pool_another_program_owns_is_never_priced():
    rpc = PoolRpc()
    mint, wallet = str(Keypair().pubkey()), str(Keypair().pubkey())
    rpc.pools[wallet] = (mint, 1_000.0, 50.0)     # ATAs of a plain wallet holding the coin and wrapped SOL
    served = rpc.get_multiple_accounts_parsed

    async def system_owned(addrs):
        got = await served(addrs)
        return [{"owner": "11111111111111111111111111111111", "data": ["", "base64"]} if a == wallet else g
                for a, g in zip(addrs, got)]

    rpc.get_multiple_accounts_parsed = system_owned
    w = PoolPriceWatcher(rpc)
    assert await w.prices([(mint, wallet)]) == {} and w.unsupported[mint] == wallet


async def test_a_feed_graduation_still_counts_when_the_chain_cant_be_read():
    """Missing a real graduation costs more than a fake one: an unreadable curve leaves the feed's word standing."""
    eng = boost_engine([10.0] * 20)
    await eng.boost_once()
    [p] = eng.portfolio.open_positions()

    class Down(FakeCurves):
        async def curve_prices(self, mints):
            raise RuntimeError("429")

    eng.pool_prices = Down(complete=False)
    await eng.on_pump_event(PumpMigration(mint=p.mint, pool="pump-amm", signature="s", ts=NOW))
    while eng._bg_tasks:
        await asyncio.gather(*list(eng._bg_tasks))
    assert p.stage == Stage.MIGRATED
