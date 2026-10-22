"""The tenth outside review (Oct 22, narrow, at a2ef806): the report's GO came from days it computed itself, before the
bot had written them (the ninth review's guard held GO back only once such a day was 55 hours late); and, from its
cost section, paper filled an order the price had moved past its slippage limit while it was on its way."""

import pytest

from memebot.models import Position, Side, Stage
from memebot.strategy.certify import KV_KEY, LEDGER_AT_S, ledger, lines, settle

from .test_boost import boost_engine
from .test_certify_history_oct16 import DAY
from .test_paper_requote import paper, req
from .test_review_oct21c import GO, go_book


def test_go_waits_for_the_day_that_tips_it_to_be_written(tmp_path):
    """38 buys a day: 26 written days are 988 buys, under the 1000 GO needs; the 27th, settled but not yet written
    (a restart's grace holds the write back), would tip the count."""
    store, book = go_book(tmp_path, days=27)
    store.kv_set(KV_KEY, {"j": 1, "start": DAY, "policy": "p"})
    settle(store, book, DAY + 26 * 86400 + LEDGER_AT_S, store.kv_get(KV_KEY))
    assert len(ledger(store, store.kv_get(KV_KEY))) == 26
    now = DAY + 27 * 86400 + 8 * 3600                                    # day 27 ended 8 h ago, past its write time
    out = lines(book, store, now)
    assert out[0].endswith("not yet") and "1026 of 1000 buys" in out[0]  # the provisional figures are still shown
    assert any("not in the ledger yet" in x and "1 day" in x for x in out[1:])
    settle(store, book, now, store.kv_get(KV_KEY))                       # written: now it stands
    assert lines(book, store, now)[0].endswith(GO)


def test_a_written_go_stands_while_the_next_day_is_still_settling(tmp_path):
    """The verdict is the ledger's, as of its last written day: a later day not yet due doesn't take it away."""
    store, book = go_book(tmp_path, days=30)
    store.kv_set(KV_KEY, {"j": 1, "start": DAY, "policy": "p"})
    settle(store, book, DAY + 29 * 86400 + LEDGER_AT_S, store.kv_get(KV_KEY))
    assert lines(book, store, DAY + 30 * 86400 + 3 * 3600)[0].endswith(GO)   # day 30 ended 3 h ago: not settled


async def test_paper_applies_lives_price_floor_and_its_slippage_on_the_way():
    """Live builds the swap at once (its minimum out: the quote less the slippage) and refuses it unsent when that
    pays under the floor from the decision's price; on-chain, a price that moved past the slippage before it landed
    fails it, fees paid. Paper filled both (the tenth review)."""
    ex = paper()
    cases = ((Side.SELL, 1.0, 0.85, 1000, "moved"),       # fell 15% on its way: fails on-chain
             (Side.SELL, 1.0, 0.95, 1000, None),
             (Side.SELL, 1.0, 1.20, 1000, None),          # a move in the order's favour
             (Side.SELL, 0.80, 0.80, 1000, "floor"),      # 20% under the decision's price at the build: unsent
             (Side.SELL, 0.92, 0.92, 1000, None),         # 8% under it: inside the floor
             (Side.BUY, 1.0, 1.10, 800, "moved"),
             (Side.BUY, 1.0, 1.05, 800, None))
    for side, build, landed, limit, why in cases:
        reads = iter((build, landed))

        async def requote(r):
            return next(reads)
        ex.requote = requote
        r = req(side)
        r.slippage_bps = limit
        f = await getattr(ex, side.value)(r)
        assert f.success is (why is None), (side, build, landed, f.error)
        if why == "moved":
            assert "on its way" in f.error and f.fees_sol > 0               # a failed swap still pays its fees
        if why == "floor":
            assert "price floor" in f.error and not f.fees_sol              # never sent


async def test_a_manual_or_alarm_sale_takes_the_chains_price_not_the_indexers():
    """sell_position (Telegram /sell, the insider alarm) priced its order from the indexer: one that lags a crash puts
    the floor over what the route pays, and live refuses the sale."""
    from .test_paper_requote import Reader

    eng = boost_engine([10.0] * 20)
    eng.pool_prices = Reader(pool=None)
    eng.sol_price = 150.0
    now = eng.clock.now()
    p = Position(mint="M", symbol="m", strategy="boost", stage=Stage.MIGRATED, entry_price_usd=1.0, entry_sol=0.05,
                 tokens=1.0, opened_at=now - 100, remaining_tokens=1.0, pair_address="POOL", migrated_at=now - 400)
    assert await eng._onchain_price_usd(p) is None                         # no pool price: the indexer's stands
    eng.pool_prices = Reader(pool=2e-7)
    assert await eng._onchain_price_usd(p) == pytest.approx(2e-7 * 150)


def test_the_pool_is_read_every_half_second_around_the_hybrids_call():
    """From one 2 s interval before g+30 until the hybrid has judged the coin; otherwise the 2 s poll."""
    eng = boost_engine([10.0] * 20)
    now = eng.clock.now()
    assert eng._fast_exit_interval() == 2.0                                  # nothing held
    p = Position(mint="M", symbol="m", strategy="boost", stage=Stage.MIGRATED, entry_price_usd=1.0, entry_sol=0.05,
                 tokens=1.0, opened_at=now - 100, remaining_tokens=1.0, pair_address="POOL", migrated_at=now - 10)
    eng.portfolio.positions["M"] = p
    assert eng._fast_exit_interval() == 2.0                                  # g+10: not yet
    for since, want in ((28.0, 0.5), (30.5, 0.5), (59.0, 0.5), (61.0, 2.0)):   # judged by g+60 at the latest
        p.migrated_at = now - since
        assert eng._fast_exit_interval() == want, since
    p.migrated_at = now - 31
    p.hybrid_held = True                                                     # judged: back to the 2 s poll
    assert eng._fast_exit_interval() == 2.0
    p.hybrid_held, p.hybrid_sell = False, True
    assert eng._fast_exit_interval() == 2.0
    p.hybrid_sell = False
    eng.cfg.exit_overrides.boost["hybrid_poll_s"] = 0.0                      # off
    assert eng._fast_exit_interval() == 2.0
