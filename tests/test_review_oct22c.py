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


async def test_paper_refuses_and_fails_exactly_the_orders_live_would():
    """Live builds the swap at once: the route's quote (at the build's price, less fees and impact) less the slippage
    is its minimum out. It's refused unsent under the floor from the decision's price (live's own _reference_floor
    here), and fails on-chain when the landing pays under the minimum, fees paid. Paper filled both (the tenth review)
    and then compared the wrong quantities (the eleventh: a 9% fall with 1% impact failed a 10% sale live fills; a
    favourable move before the build didn't count), and filled a route whose impact was over the slippage, which live
    refuses unsent (the Oct 26 audit). Each case is decided both ways on the same numbers."""
    from memebot.constants import LAMPORTS_PER_SOL
    from memebot.execution.live import LiveExecutor

    ex = paper()
    sol, dec = 150.0, 6
    seen = set()
    for side in (Side.SELL, Side.BUY):
        for limit in (800, 1000, 2500):
            for liq in (1e9, 2e5, 1e4):                      # impact ~0, ~1%, ~15% (5 SOL buys, 6.7 SOL sales)
                for build in (0.70, 0.86, 0.90, 0.97, 1.0, 1.25):
                    for landed_by in (0.80, 0.88, 0.905, 0.95, 1.0, 1.10):
                        landed = build * landed_by if side == Side.SELL else build / landed_by
                        reads = iter((build, landed))

                        async def requote(r, it=reads):
                            return next(it)
                        ex.requote = requote
                        r = req(side)
                        r.slippage_bps, r.liquidity_usd, r.sol_price_usd, r.decimals = limit, liq, sol, dec
                        if side == Side.BUY:
                            r.sol_amount = 5.0
                        fee = ex._fee_pct(r, r.market_cap_usd)
                        if side == Side.SELL:
                            raw = int(r.token_amount * 10 ** dec)
                            impact = ex._impact_pct(r, r.token_amount * build / sol, sol)
                            at = lambda px: raw / 10 ** dec * px / sol * LAMPORTS_PER_SOL   # noqa: E731
                        else:
                            raw = int(r.sol_amount * LAMPORTS_PER_SOL)
                            impact = ex._impact_pct(r, r.sol_amount, sol)
                            at = lambda px: raw / LAMPORTS_PER_SOL * sol / px * 10 ** dec   # noqa: E731
                        cost = (1 - fee / 100) * (1 - impact / 100)
                        min_out = at(build) * cost * (1 - limit / 10_000)
                        floor = LiveExecutor._reference_floor(None, r, raw, dec)
                        landed_out = at(landed) * cost
                        if (abs(min_out / floor - 1) < 1e-3 or abs(landed_out / min_out - 1) < 1e-3
                                or abs(impact - limit / 100) < 1e-3):
                            continue                                         # on a boundary: rounding decides
                        # live refuses unsent a non-urgent route whose impact is over the slippage (the Oct 26 audit)
                        live = ("refused" if impact > limit / 100 or min_out < floor
                                else "failed" if landed_out < min_out else "filled")
                        f = await getattr(ex, side.value)(r)
                        got = ("filled" if f.success else "refused" if "price floor" in f.error
                               or "price impact" in f.error else "failed" if "slippage" in f.error else f.error)
                        assert got != "refused" or f.fees_sol == 0           # nothing sent, nothing paid
                        assert got == live, (side, limit, liq, build, landed_by, f.error)
                        seen.add(live)
    assert seen == {"refused", "failed", "filled"}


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


def test_a_written_go_is_withdrawn_by_what_has_settled_since(tmp_path, monkeypatch):
    """The eleventh review: GO needs the written ledger, and newer settled evidence still withdraws it: trades still
    waiting for their final scores, counted at their worst (the Oct 26 audit: leaving their days out could hide a GO
    for good), or a result past the loss bound."""
    from memebot.strategy import certify
    from memebot.strategy.certify import day_name, reserve

    store, book = go_book(tmp_path, days=30)
    store.kv_set(KV_KEY, {"j": 1, "start": DAY, "policy": "p"})
    settle(store, book, DAY + 29 * 86400 + LEDGER_AT_S, store.kv_get(KV_KEY))
    now = DAY + 30 * 86400 + 8 * 3600                                    # day 30 settled, not yet written
    assert lines(book, store, now)[0].endswith(GO)
    last = day_name(DAY + 29 * 86400)
    real = certify.scoring_pending
    monkeypatch.setattr(certify, "scoring_pending", lambda b, t: day_name(t.entry_ts or t.ts) == last or real(b, t))
    assert lines(book, store, now)[0].endswith(GO)                     # its buys as total losses: GO still holds
    # a thin margin: 12 strong days, then 27 at +13.5% a buy, so the last 28 days' mean a buy is just over half the
    # test's (the Oct 26 rule); the 40th day's trades, at their worst, take it under
    (tmp_path / "thin").mkdir()
    thin, tbook = go_book(tmp_path / "thin", days=40)
    for t in tbook.trades:
        if 12 <= (int((t.entry_ts or t.ts) - DAY) // 86400) <= 38:
            t.ret_pct = 13.5
    tbook._persist(tbook.trades)
    thin.kv_set(KV_KEY, {"j": 1, "start": DAY, "policy": "p"})
    settle(thin, tbook, DAY + 39 * 86400 + LEDGER_AT_S, thin.kv_get(KV_KEY))
    tnow, tlast = DAY + 40 * 86400 + 8 * 3600, day_name(DAY + 39 * 86400)
    monkeypatch.setattr(certify, "scoring_pending", real)
    assert lines(tbook, thin, tnow)[0].endswith(GO)
    monkeypatch.setattr(certify, "scoring_pending", lambda b, t: day_name(t.entry_ts or t.ts) == tlast or real(b, t))
    out = lines(tbook, thin, tnow)
    assert out[0].endswith("not yet") and any("withdraw" in x for x in out)   # at their worst, the window loses
    monkeypatch.setattr(certify, "scoring_pending", real)
    t = next(t for t in book.trades if day_name(t.entry_ts or t.ts) == last)
    t.ret_pct = -(reserve(book) * 100) - 5                               # a loss past one buy's worst case
    book._persist([t])
    out = lines(book, store, now)
    assert out[0].endswith("not yet") and any("the loss bound broke" in x for x in out)
    assert any("withdraw" in x for x in out)
