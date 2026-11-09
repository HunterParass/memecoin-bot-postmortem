"""The vault-keyed BOOST sale (Nov 9, Ideas #393; research/SALE_TIMING_NOV08.md): sell on the buyback agent's buy that
leaves at most boost_vault_sale_sol in its vault, from boost_vault_from_s; off by default and then outside the
certification's fingerprint; the pool read carries the vault in the same request; the quiet pool reads end before
its window opens."""

from memebot.config import Config, ExitConfig
from memebot.constants import SOL_MINT, TOKEN_PROGRAM
from memebot.data.pool_price import PoolPriceWatcher
from memebot.data.solana_rpc import derive_ata
from memebot.models import Position, Stage
from memebot.portfolio.exits import decide_exit
from memebot.strategy import boost
from memebot.strategy.buyback_watch import boost_vault
from memebot.strategy.certify import policy_fingerprint

from .test_exit_speed import PoolRpc, pk, token_acc
from .test_rpc_cut_nov08 import NOW, G, boost_engine

BASE = ExitConfig(sell_into_boost_pct=100.0, boost_sell_after_s=300.0, exit_after_graduation_s=360.0,
                  boost_sell_on_agent_buy=True)
ON = BASE.model_copy(update={"boost_vault_sale_sol": 3.1, "boost_vault_from_s": 240.0})


def held(g=1000.0):
    return Position(mint="M", symbol="M", strategy="boost", stage=Stage.MIGRATED, entry_price_usd=1.0, entry_sol=0.05,
                    tokens=100.0, opened_at=g - 60, migrated_at=g)


def test_it_sells_on_the_agents_buy_that_leaves_the_vault_low_enough():
    g = 1000.0
    pos = held(g)
    pos.agent_buy_at, pos.boost_vault_sol = g + 248, 4.0
    assert decide_exit(pos, 1.0, ON, g + 250) is None                   # 4.0 SOL left: more buys to come
    pos.agent_buy_at, pos.boost_vault_sol = g + 259, 3.0
    d = decide_exit(pos, 1.0, ON, g + 260)
    assert d is not None and d.boost and "after the agent's buy" in d.reason and "3.00 SOL left" in d.reason
    assert decide_exit(pos, 1.0, BASE, g + 260) is None                 # the clock rule waits for 294 s


def test_a_buy_before_its_window_doesnt_count_and_the_deadline_stays():
    g = 1000.0
    pos = held(g)
    pos.agent_buy_at, pos.boost_vault_sol = g + 230, 2.5                 # before 240 s
    assert decide_exit(pos, 1.0, ON, g + 241) is None
    pos.agent_buy_at = g + 300
    pos.boost_vault_sol = 5.0                                            # a slow agent: still 5 SOL at 306 s
    assert decide_exit(pos, 1.0, ON, g + 302) is None
    d = decide_exit(pos, 1.0, ON, g + 306)                               # the last resort, as today
    assert d is not None and d.boost


def test_without_a_vault_read_the_clock_rule_decides():
    g = 1000.0
    pos = held(g)
    pos.agent_buy_at = g + 259                                           # vault never read (None)
    assert decide_exit(pos, 1.0, ON, g + 260) is None
    pos.agent_buy_at = g + 296
    d = decide_exit(pos, 1.0, ON, g + 297)
    assert d is not None and "SOL left" not in d.reason


def test_off_by_default_and_outside_the_fingerprint_until_on():
    cfg = Config()
    ex = cfg.exits_for("boost")
    assert ex.boost_vault_sale_sol == 0.0 and ex.boost_vault_from_s == 240.0
    off = policy_fingerprint(cfg, boost.FILL_MODEL)
    assert off == "1eef0f8e"
    cfg.exit_overrides.boost.update({"boost_vault_sale_sol": 3.1})
    assert policy_fingerprint(cfg, boost.FILL_MODEL) != off             # on: a settings change, a new test


async def test_the_pool_read_carries_the_vault_in_the_same_request():
    rpc = PoolRpc()
    mint, pool = pk(), pk()
    rpc.pools[pool] = (mint, 583_900_000.0, 24.0)
    rpc.other[boost_vault(pool)] = token_acc(SOL_MINT, pool, 3.05)
    w = PoolPriceWatcher(rpc)
    assert (await w.prices([(mint, pool)]))[mint].vault_sol is None      # off: not asked
    assert boost_vault(pool) not in rpc.asked[-1]
    w.read_boost_vault = True
    calls = rpc.calls
    got = (await w.prices([(mint, pool)]))[mint]
    assert got.vault_sol == 3.05 and rpc.calls == calls + 1 and boost_vault(pool) in rpc.asked[-1]
    assert derive_ata(pool, SOL_MINT, TOKEN_PROGRAM) in rpc.asked[-1]    # the pool's own SOL account too


def test_the_quiet_pool_reads_end_before_the_vault_sales_window():
    eng = boost_engine([10.0] * 20)
    pos = Position(mint="M", symbol="M", strategy="boost", stage=Stage.MIGRATED, opened_at=NOW, entry_price_usd=1.0,
                   entry_sol=0.07, tokens=100.0, remaining_tokens=100.0, migrated_at=G, pair_address="POOL")
    assert eng._pool_quiet(pos, G + 235)                                 # off: quiet until 284 s
    cfg = Config()
    cfg.exit_overrides.boost.update({"boost_vault_sale_sol": 3.1})
    eng.cfg = cfg
    assert not eng._pool_quiet(pos, G + 235) and eng._pool_quiet(pos, G + 200)   # on: 2 s reads from 230 s
