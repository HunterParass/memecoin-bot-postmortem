"""Shadow-trade candles built from the coin's own on-chain trades (data/chain_candles.py, Nov 8, round 6): the two
event decoders, the candles, the signature paging and the two lookups the shadow book takes. Fakes only."""

import asyncio
import base64
import struct

from solders.keypair import Keypair
from solders.pubkey import Pubkey

from memebot.config import Config, ShadowVariant
from memebot.constants import PUMP_INITIAL_VIRTUAL_SOL, PUMP_INITIAL_VIRTUAL_TOKENS
from memebot.data.chain_candles import (
    BUY_EVENT,
    SELL_EVENT,
    ChainCandles,
    Trade,
    candles_from,
    curve_trades,
    helius_credits,
    minute_edges,
    ok_signatures,
    pool_trades,
)
from memebot.data.chain_tape import TRADE_EVENT
from memebot.data.pool_price import bonding_curve_address, canonical_pool
from memebot.risk.costs import CostModel
from memebot.strategy.boost import GRAD_PRICE_SOL, SideCosts, replay_variant

MINT = str(Keypair().pubkey())
OTHER = str(Keypair().pubkey())
CURVE, POOL = bonding_curve_address(MINT), canonical_pool(MINT)
T0 = 1_760_000_040.0   # a minute boundary (divisible by 60)


def trade_event(mint, sol, tokens, buy, v_sol, v_tok, ts=0):
    raw = TRADE_EVENT + bytes(Pubkey.from_string(mint)) + struct.pack("<QQ", int(sol * 1e9), int(tokens * 1e6))
    raw += bytes([1 if buy else 0]) + bytes(32) + struct.pack("<q", int(ts))
    return raw + struct.pack("<QQ", int(v_sol * 1e9), int(v_tok * 1e6)) + bytes(100)


def pool_event(pool, base, quote, buy, user_quote=None):
    raw = (BUY_EVENT if buy else SELL_EVENT) + struct.pack("<q", 0) + struct.pack("<Q", int(base * 1e6))
    raw += bytes(8 * 5) + struct.pack("<Q", int(quote * 1e9)) + bytes(40)   # bytes 24..63, then quote at 64
    raw += struct.pack("<Q", int((user_quote or quote) * 1e9))               # the user's quote, fees in, at 112
    assert len(raw) == 120
    return raw + bytes(Pubkey.from_string(pool)) + bytes(100)


def tx(ts, slot, *events, logs=()):
    return {"blockTime": ts, "slot": slot,
            "meta": {"logMessages": list(logs) + [f"Program data: {base64.b64encode(e).decode()}" for e in events]}}


def test_curve_trades_price_the_reserves_after_the_trade_for_this_mint_only():
    t = tx(T0 + 5, 10, trade_event(MINT, 0.5, 1000.0, True, 40.0, 800_000_000.0),
           trade_event(OTHER, 0.1, 50.0, False, 30.0, 1e9))
    rows = curve_trades(t, MINT)
    assert len(rows) == 1 and rows[0].is_buy and rows[0].sol == 0.5
    assert abs(rows[0].price - 40.0 / 800_000_000.0) < 1e-15
    assert abs(rows[0].paid - 0.5 / 1000.0) < 1e-15


def test_pool_trades_use_the_swap_amounts_and_the_pool_address():
    t = tx(T0 + 65, 20, pool_event(POOL, 1_000_000.0, 0.5, True, user_quote=0.51),
           pool_event(OTHER_POOL := str(Keypair().pubkey()), 1.0, 1.0, False))
    assert OTHER_POOL != POOL
    rows = pool_trades(t, POOL)
    assert len(rows) == 1 and rows[0].is_buy and abs(rows[0].price - 0.5 / 1_000_000.0) < 1e-18
    assert abs(rows[0].paid - 0.51 / 1_000_000.0) < 1e-18 and rows[0].sol == 0.5
    assert pool_trades(t, OTHER_POOL)[0].is_buy is False


def test_candles_from_builds_one_minute_ohlc_in_trade_order():
    trades = [Trade(T0 + 50, 3, 0, 1.2, 1.2, 0.1, True), Trade(T0 + 10, 1, 0, 1.0, 1.0, 0.1, True),
              Trade(T0 + 30, 2, 0, 0.8, 0.8, 0.1, False), Trade(T0 + 30, 2, 1, 1.5, 1.5, 0.1, True),
              Trade(T0 + 130, 9, 0, 2.0, 2.0, 0.1, True)]
    cs = candles_from(trades)
    assert cs == [(T0, 1.0, 1.5, 0.8, 1.2), (T0 + 120, 2.0, 2.0, 2.0, 2.0)]   # the empty minute is left out
    assert candles_from(trades, price=lambda t: t.paid * 2)[0][1] == 2.0


def test_ok_signatures_keep_the_block_order_and_the_window():
    newest_first = [{"signature": "e", "blockTime": T0 + 200, "slot": 5, "err": None},
                    {"signature": "d", "blockTime": T0 + 100, "slot": 4, "err": {"x": 1}},
                    {"signature": "c", "blockTime": T0 + 100, "slot": 3, "err": None},    # same block as b: c after b
                    {"signature": "b", "blockTime": T0 + 100, "slot": 3, "err": None},
                    {"signature": "a", "blockTime": T0 - 100, "slot": 1, "err": None}]
    assert [s["signature"] for s in ok_signatures(newest_first, T0, T0 + 150)] == ["b", "c"]
    edges = minute_edges(ok_signatures(newest_first, T0, T0 + 300), depths=(0,))
    assert sorted(edges) == [T0 + 60, T0 + 180]
    assert [s["signature"] for s in edges[T0 + 60][0]] == ["b"] and [s["signature"] for s in edges[T0 + 60][1]] == ["c"]
    # a burst of trade-less transactions at an edge: the candidates widen into the minute
    burst = [{"signature": f"n{i}", "blockTime": T0 + 60 + i // 20, "slot": 10 + i // 20, "err": None}
             for i in range(50)]
    first, last = minute_edges(ok_signatures(list(reversed(burst)), T0, T0 + 300))[T0 + 60]
    assert [s["signature"] for s in first] == [f"n{d}" for d in (0, 1, 2, 3, 5, 8, 13, 21, 34)]
    assert [s["signature"] for s in last] == [f"n{49 - d}" for d in (0, 1, 2, 3, 5, 8, 13, 21, 34)]
    # a minute the sale falls in is swept densely once the probes are spent: every transaction, nearest first
    first, last = minute_edges(ok_signatures(list(reversed(burst)), T0, T0 + 300), deep={T0 + 60})[T0 + 60]
    assert len(first) == 50 and [s["signature"] for s in first[9:13]] == ["n4", "n6", "n7", "n9"]
    assert [s["signature"] for s in last[9:12]] == ["n45", "n43", "n42"]


def curve_account(complete):
    v_sol, v_tok = (0.0, 0.0) if complete else (PUMP_INITIAL_VIRTUAL_SOL, PUMP_INITIAL_VIRTUAL_TOKENS)
    raw = bytes(8) + struct.pack("<5Q", int(v_tok * 1e6), int(v_sol * 1e9), 0, 0, 0) + bytes([1 if complete else 0])
    return {"value": {"data": [base64.b64encode(raw).decode(), "base64"]}}


class FakeRpc:
    """A chain with one coin: `txs` is {address: [tx dicts with 'signature', 'blockTime', 'slot', 'err']}, newest
    first in signature pages of `page`. Blocks: getBlockTime from the slot, getBlock lists the slot's signatures."""

    def __init__(self, curve_txs, pool_txs, complete, page=1000, tip_slot=10_000):
        self.by_addr = {CURVE: sorted(curve_txs, key=lambda t: -t["slot"]),
                        POOL: sorted(pool_txs, key=lambda t: -t["slot"])}
        self.by_sig = {t["signature"]: t for ts in self.by_addr.values() for t in ts}
        self.complete, self.page, self.tip_slot = complete, page, tip_slot
        self.calls = []

    def slot_time(self, slot):
        return T0 - 3600 + slot * 0.4

    async def call(self, method, params):
        self.calls.append(method)
        if method == "getAccountInfo":
            assert params[0] == CURVE
            return curve_account(self.complete)
        if method == "getSlot":
            return self.tip_slot
        if method == "getBlockTime":
            return int(self.slot_time(params[0]))
        if method == "getBlock":
            return {"blockTime": int(self.slot_time(params[0])),
                    "signatures": [t["signature"] for t in self.by_sig.values() if t["slot"] == params[0]]
                    or [f"other-{params[0]}"]}
        if method == "getSignaturesForAddress":
            rows = self.by_addr.get(params[0], [])
            before = params[1].get("before")
            if before:
                if before.startswith("other-"):
                    slot = int(before[6:])
                    rows = [t for t in rows if t["slot"] < slot]
                else:
                    k = next(i for i, t in enumerate(rows) if t["signature"] == before)
                    rows = rows[k + 1:]
            return [{k: t[k] for k in ("signature", "blockTime", "slot", "err")}
                    for t in rows[:min(self.page, params[1]["limit"])]]
        if method == "getTransaction":
            t = self.by_sig[params[0]]
            return None if t["err"] else {"blockTime": t["blockTime"], "slot": t["slot"], "meta": t["meta"]}
        raise AssertionError(method)


def curve_tx(sig, ts, slot, price_frac, err=None, logs=()):
    """A curve trade whose reserves price the coin at `price_frac` of graduation."""
    v_sol = 30.0 + 85.0 * price_frac
    v_tok = v_sol / (price_frac * GRAD_PRICE_SOL) if price_frac else 1e9
    tokens = 0.3 / (price_frac * GRAD_PRICE_SOL) if price_frac else 1000.0   # paid at the reserves' price
    t = tx(ts, slot, trade_event(MINT, 0.3, tokens, True, v_sol, v_tok, ts), logs=logs)
    return {"signature": sig, "blockTime": ts, "slot": slot, "err": err, **t}


def pool_tx(sig, ts, slot, price_frac, err=None):
    t = tx(ts, slot, pool_event(POOL, 1_000_000.0, price_frac * GRAD_PRICE_SOL * 1_000_000.0, True))
    return {"signature": sig, "blockTime": ts, "slot": slot, "err": err, **t}


def slot_of(ts):
    return int((ts - (T0 - 3600)) / 0.4)


def a_graduate(probes=0):
    """Trigger at T0+30 (85% of graduation), graduation at g = T0 + 200, pool trades to g + 400; `probes` trade-less
    successful transactions after each pool trade of the sale minute (an MEV bot's)."""
    g = T0 + 200
    curve = [curve_tx("c1", T0 + 10, slot_of(T0 + 10), 0.80), curve_tx("c2", T0 + 40, slot_of(T0 + 40), 0.86),
             curve_tx("c3", T0 + 55, slot_of(T0 + 55), 0.88), curve_tx("c4", T0 + 70, slot_of(T0 + 70), 0.90),
             curve_tx("c4f", T0 + 75, slot_of(T0 + 75), 0.5, err={"x": 1}),          # failed: not a trade
             curve_tx("c5", T0 + 190, slot_of(T0 + 190), 1.0),
             {"signature": "mig", "blockTime": g, "slot": slot_of(g), "err": None,
              **tx(g, slot_of(g), logs=["Program log: Instruction: MigrateV2",
                                        "Program log: Instruction: CreatePool"])},
             {"signature": "again", "blockTime": g + 100, "slot": slot_of(g + 100), "err": None,
              **tx(g + 100, slot_of(g + 100), logs=["Program log: Instruction: MigrateV2",
                                                    "Program log: Bonding curve already migrated"])},
             {"signature": "sweep", "blockTime": g + 300, "slot": slot_of(g + 300), "err": None,
              **tx(g + 300, slot_of(g + 300), logs=["Program log: Instruction: SweepProtocolFee"])}]
    pool = [pool_tx(f"p{i}", g + 5 + 20 * i, slot_of(g + 5 + 20 * i), 1.0 + 0.05 * i) for i in range(20)]
    for i in range(20):
        t = g + 5 + 20 * i
        if g + 240 <= t < g + 360:   # the sale minute's trades, each followed by a burst of probes
            pool += [{"signature": f"q{i}-{k}", "blockTime": t, "slot": slot_of(t) + 1 + k // 5, "err": None,
                      **tx(t, slot_of(t) + 1 + k // 5)} for k in range(probes)]
    pool += [pool_tx("late", g + 3000, slot_of(g + 3000), 0.5)]
    return g, curve, pool


def test_graduated_at_reads_the_curve_flag_then_the_migration():
    g, curve, pool = a_graduate()
    rpc = FakeRpc(curve, pool, complete=False)
    cc = ChainCandles(rpc)
    assert asyncio.run(cc.graduated_at(MINT)) is None
    assert rpc.calls == ["getAccountInfo"]            # a coin still on its curve costs one call
    rpc = FakeRpc(curve, pool, complete=True)
    cc = ChainCandles(rpc)
    assert asyncio.run(cc.graduated_at(MINT)) == g
    assert rpc.calls.count("getTransaction") == 3     # the sweep, a wallet's late MigrateV2, then the migration
    assert asyncio.run(cc.graduated_at(MINT)) == g and rpc.calls.count("getAccountInfo") == 1   # kept


def test_candles_merge_the_curve_and_the_pool_in_edges_mode():
    g, curve, pool = a_graduate()
    rpc = FakeRpc(curve, pool, complete=True)
    cc = ChainCandles(rpc, mode="edges")
    cs = asyncio.run(cc.candles(MINT, int((T0 + 30 - 3600) * 1000), g + 700))
    by_t = {c[0]: c for c in cs}
    # the trigger minute: open at the first trade (0.80), close at the last (0.88); the next minute holds one trade
    assert abs(by_t[T0][1] / GRAD_PRICE_SOL - 0.80) < 1e-6 and abs(by_t[T0][4] / GRAD_PRICE_SOL - 0.88) < 1e-6
    assert abs(by_t[T0 + 60][1] / GRAD_PRICE_SOL - 0.90) < 1e-6 and by_t[T0 + 60][1] == by_t[T0 + 60][4]
    # the graduation minute (T0+180..240): the curve's last trade opens it, the pool's trade at g+25 closes it
    assert abs(by_t[T0 + 180][1] / GRAD_PRICE_SOL - 1.0) < 1e-6
    assert abs(by_t[T0 + 180][4] / GRAD_PRICE_SOL - 1.05) < 1e-6
    assert max(by_t) <= g + 600 and all(c[0] >= T0 - 60 for c in cs)   # nothing from g+3000, nothing too early
    # edges: at most the first and the last transaction of each minute were read (plus the graduation's two)
    assert cc.detail["txs_read"] <= 2 * cc.detail["minutes"] and cc.detail["graduated"] is True
    assert cc.detail["txs_ok"] == 6 + 20 and cc.detail["complete"] is True   # the two after g aren't in the window
    # the rows feed the book's replay as GeckoTerminal's do: a buy on the 85% close, sold into the buyback
    costs = SideCosts.from_model(CostModel(Config().execution), 0.1)
    r = replay_variant(T0 + 30, 0.85 * GRAD_PRICE_SOL, 0.85, {}, ShadowVariant(), cs, g, g + 7200, costs, 100.0,
                       300.0, 7200.0, with_exit=True, default_entry_frac=0.85, entry_on_close=True)
    assert r is not None and r["reason"] == "sold into BOOST" and r["grad"] is True


def test_sale_minute_is_swept_past_a_burst_of_probes():
    g, curve, pool = a_graduate(probes=40)   # 3 trades in the sale minute, each followed by 40 trade-less transactions
    cc = ChainCandles(FakeRpc(curve, pool, complete=True), mode="edges")
    cs = asyncio.run(cc.candles(MINT, int((T0 + 30 - 3600) * 1000), g + 700))
    by_t = {c[0]: c for c in cs}
    m = (g + 300) - (g + 300) % 60
    assert by_t[m][1] < by_t[m][4]   # the open and the close are different trades: the dense sweep found the last
    assert cc.detail["txs_read"] < 2 * 15 * cc.detail["minutes"] + 2 * 80


def test_full_mode_reads_every_transaction_and_prices_helius():
    g, curve, pool = a_graduate()
    rpc = FakeRpc(curve, pool, complete=True)
    cc = ChainCandles(rpc, mode="full")
    cs = asyncio.run(cc.candles(MINT, int((T0 + 30 - 3600) * 1000), g + 700))
    assert cc.detail["txs_read"] == 26 and len(cs) >= 3   # the curve's 6 trades and the pool's 20
    cr = helius_credits(cc.detail, cc.detail["txs_ok"])
    other = sum(v for k, v in cc.detail.items() if k[:3] == "get" and isinstance(v, int)) \
        - cc.detail["getTransaction"] - cc.detail["getSignaturesForAddress"]
    assert cr["as_run"] == sum(v for k, v in cc.detail.items() if k[:3] == "get" and isinstance(v, int))
    assert cr["full_via_gtfa"] == 10 + other          # 26 transactions: one block of 100 at 10 credits


def test_never_graduate_pages_to_the_window_and_anchors_past_a_long_tail():
    """A coin still traded weeks later: paging from the tip would take many pages, so the lookup anchors at the
    window's end from a block near it (getBlockTime, getBlock) and pages from there."""
    trig = T0 + 30
    curve = [curve_tx(f"c{i}", trig + 20 * i, slot_of(trig + 20 * i), 0.85) for i in range(10)]
    curve += [curve_tx(f"z{i}", trig + 8 * 3600 + 600 * i, slot_of(trig + 8 * 3600 + 600 * i), 0.3) for i in range(9)]
    rpc = FakeRpc(curve, [], complete=False, tip_slot=slot_of(trig + 9 * 3600))
    cc = ChainCandles(rpc, mode="edges", max_pages=30, clock=lambda: rpc.slot_time(rpc.tip_slot), page_size=3)
    cs = asyncio.run(cc.candles(MINT, int((trig - 3600) * 1000), trig + 6 * 3600 + 120))
    assert cs and all(trig - 60 <= c[0] <= trig + 6 * 3600 + 120 for c in cs)
    assert "getBlock" in rpc.calls and cc.detail["txs_ok"] == 10 and cc.detail["graduated"] is False
    assert cc.detail["complete"] is True


# ---- the wiring (Nov 9, the owner's yes): a trade GeckoTerminal gave up on is scored from the chain -----------------

class Blocked:
    """swap-api behind Cloudflare: every lookup raises."""

    async def graduated_at(self, mint):
        raise RuntimeError("pumpswap-api -> HTTP 403")

    async def candles(self, mint, created_ms, before_s, **kw):
        raise RuntimeError("pumpswap-api -> HTTP 403")


class Clock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t


def given_up_gecko(mint, clock):
    from memebot.data.gecko_shadow import GeckoShadowApi

    api = GeckoShadowApi(None, clock=clock)   # no client: it must never be asked
    api.given_up.add(mint)
    return api


def test_chain_schedule_spaces_lookups_and_gives_up():
    import pytest

    from memebot.data import chain_candles as cc_mod
    from memebot.data.gecko_shadow import NotDue

    g, curve, pool = a_graduate()
    clock = Clock(T0 + 900)
    cc = ChainCandles(FakeRpc(curve, pool, complete=True), scheduled=True, clock=clock)
    for _ in range(cc_mod.CHAIN_TRIES):
        assert asyncio.run(cc.graduated_at(MINT)) == g
        assert asyncio.run(cc.candles(MINT, int((T0 - 600) * 1000), g + 700))   # the pass's second call is free
        clock.t += cc_mod.GRACE_S + 1
        with pytest.raises(NotDue, match="due in"):
            asyncio.run(cc.candles(MINT, int((T0 - 600) * 1000), g + 700))
        clock.t += cc_mod.CHAIN_RETRY_S
    with pytest.raises(NotDue, match="given up"):
        asyncio.run(cc.graduated_at(MINT))
    assert MINT in cc.given_up


def test_fallback_hands_a_given_up_coin_to_the_chain_and_stamps_it():
    import pytest

    from memebot.data.gecko_shadow import NotDue, ShadowDataFallback

    g, curve, pool = a_graduate()
    clock = Clock(T0 + 900)
    chain = ChainCandles(FakeRpc(curve, pool, complete=True), scheduled=True, clock=clock)
    api = ShadowDataFallback(Blocked(), given_up_gecko(MINT, clock), "fallback", after_s=0.0, clock=clock,
                             tertiary=chain)
    assert asyncio.run(api.graduated_at(MINT)) == g
    assert asyncio.run(api.candles(MINT, int((T0 - 600) * 1000), g + 700))
    assert api.source(MINT) == "chain" and api.chain_answers == 2 and api.fallback_answers == 0
    # a coin GeckoTerminal hasn't given up on still waits for GeckoTerminal; without a tertiary the NotDue passes
    other = str(Keypair().pubkey())
    api.secondary._not_before[other] = clock.t + 600   # GeckoTerminal's own schedule: not due yet
    with pytest.raises(NotDue, match="due in"):
        asyncio.run(api.graduated_at(other))
    assert api.source(other) == "pumpfun"
    bare = ShadowDataFallback(Blocked(), given_up_gecko(MINT, clock), "fallback", after_s=0.0, clock=clock)
    with pytest.raises(NotDue, match="given up"):
        asyncio.run(bare.graduated_at(MINT))


def test_shadow_book_closes_a_given_up_trade_from_the_chain():
    from memebot.data.gecko_shadow import ShadowDataFallback
    from memebot.portfolio.store import Store
    from memebot.strategy.boost import BoostTrigger, ShadowBook

    g, curve, pool = a_graduate()
    clock = Clock(T0 + 900)
    chain = ChainCandles(FakeRpc(curve, pool, complete=True), scheduled=True, clock=clock)
    api = ShadowDataFallback(Blocked(), given_up_gecko(MINT, clock), "fallback", after_s=0.0, clock=clock,
                             tertiary=chain)
    cfg = Config()
    book = ShadowBook(cfg.strategies.boost, Store(":memory:"), api, CostModel(cfg.execution), stop_pct=100.0,
                      exit_after_s=300.0, curve_time_stop_s=7200.0)
    t = BoostTrigger(MINT, "X", T0 + 30, 0.85 * GRAD_PRICE_SOL * 1e9, 0.85, 0.0, T0 - 600, 100.0)
    book.record(t, traded=False)
    assert asyncio.run(book.resolve_once(T0 + 900)) == 1
    [st] = book.trades
    assert st.done and st.reason == "sold into BOOST" and st.graduated_at == g
    assert st.exit_ts == (g + 300) - (g + 300) % 60   # the candle holding the sale moment
    assert st.features["candle_src"] == "chain"
    assert "from on-chain trades (GeckoTerminal gave up): 1" in book.recording_line(T0 + 900)


def test_the_rescue_setting_is_outside_the_fingerprint():
    from memebot.strategy import boost
    from memebot.strategy.certify import policy_fingerprint

    cfg = Config()
    assert cfg.strategies.boost.shadow_chain_rescue is True
    fp = policy_fingerprint(cfg, boost.FILL_MODEL)
    cfg.strategies.boost.shadow_chain_rescue = False
    assert policy_fingerprint(cfg, boost.FILL_MODEL) == fp == "1eef0f8e"


def test_the_chain_answers_after_7_hours_of_geckoterminal_returning_no_candle():
    """Nov 9 (the merge): a coin GeckoTerminal has been asked about RESCUE_AFTER_LOOKUPS times without a candle goes to
    the chain then, not at given_up (~29 h, after the certification wrote its day); one with candles stays."""
    from memebot.data.gecko_shadow import RESCUE_AFTER_LOOKUPS, GeckoShadowApi, ShadowDataFallback

    g, curve, pool = a_graduate()
    clock = Clock(T0 + 900)
    chain = ChainCandles(FakeRpc(curve, pool, complete=True), scheduled=True, clock=clock)
    gecko = GeckoShadowApi(None, clock=clock)            # no client: it must never be asked
    gecko._lookups[MINT] = RESCUE_AFTER_LOOKUPS
    api = ShadowDataFallback(Blocked(), gecko, "fallback", after_s=0.0, clock=clock, tertiary=chain)
    assert asyncio.run(api.graduated_at(MINT)) == g and api.source(MINT) == "chain"
    other = str(Keypair().pubkey())
    gecko._lookups[other] = RESCUE_AFTER_LOOKUPS
    gecko._candles[other] = (clock.t, g + 700, [(T0, 1.0, 1.0, 1.0, 1.0, 1.0)])   # GeckoTerminal does answer it
    assert not api._rescue(other)
    gecko._lookups[other], gecko._candles[other] = RESCUE_AFTER_LOOKUPS - 1, None
    assert not api._rescue(other)                        # not yet 7 h
