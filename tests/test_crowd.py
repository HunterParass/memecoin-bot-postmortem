"""Free pool trade feed + crowd-footprint detectors (CROWD_RESEARCH.md)."""

from datetime import datetime, timezone

from memebot.analysis.flow import TradeTape, compute_flow
from memebot.analysis.safety import SafetyInputs, evaluate_safety
from memebot.config import Config
from memebot.data.geckoterminal import parse_trades
from memebot.data.pumpportal import PumpTrade
from memebot.ml.features import extract_features, filter_edges
from memebot.models import Stage

from .conftest import make_candidate
from .test_engine import make_engine

MINT = "Tok1111111111111111111111111111111111111111"
SOL = "So11111111111111111111111111111111111111112"
T0 = 1_790_000_000.0


def iso(ts):
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def gt_trade(i, ts, trader, kind, tokens, usd, sol_amt=None):
    buy = kind == "buy"
    return {"id": f"solana_{i}", "type": "trade", "attributes": {
        "block_number": 1000 + i, "tx_hash": f"tx{i}", "tx_from_address": trader, "kind": kind,
        "from_token_amount": str(sol_amt if buy else tokens), "to_token_amount": str(tokens if buy else sol_amt),
        "from_token_address": SOL if buy else MINT, "to_token_address": MINT if buy else SOL,
        "volume_in_usd": str(usd), "block_timestamp": iso(ts)}}


def test_parse_geckoterminal_trades():
    d = {"data": [gt_trade(2, T0 + 5, "B", "sell", 500, 60, 0.5), gt_trade(1, T0, "A", "buy", 1000, 120, 1.0),
                  {"id": "bad", "attributes": {"kind": "buy"}}]}
    a, b = parse_trades(d, MINT, sol_price_usd=120)
    assert (a.trader, a.is_buy, a.token_amount, a.ts) == ("A", True, 1000, T0)
    assert b.is_buy is False and b.sol_amount == 0.5 and b.price_sol == 0.001
    no_px = parse_trades(d, MINT)                    # without a SOL price: quote amounts
    assert no_px[0].sol_amount == 1.0


def tr(i, trader, buy, sol, ts, tokens=None):
    return PumpTrade(mint=MINT, trader=trader, is_buy=buy, token_amount=tokens or sol * 1000, sol_amount=sol,
                     new_token_balance=None, v_sol=None, v_tokens=None, market_cap_sol=None, pool="amm",
                     signature=f"s{i}", ts=ts)


def test_tape_merges_overlapping_polls_in_order():
    tape = TradeTape(MINT, created_at=T0)
    assert tape.add_many([tr(1, "a", True, 1, T0 + 1), tr(2, "b", True, 1, T0 + 2)]) == 2
    assert tape.add_many([tr(2, "b", True, 1, T0 + 2), tr(3, "c", True, 1, T0 + 3), tr(0, "z", True, 1, T0)]) == 2
    assert [t.signature for t in tape.trades] == ["s0", "s1", "s2", "s3"]


def test_early_buyers_exit_progress():
    trades = [tr(i, f"e{i}", True, 0.5, T0 + i) for i in range(10)]
    tape = TradeTape(MINT, created_at=T0)
    tape.add_many(trades)
    f = compute_flow(tape, now=T0 + 600)
    assert f.early_exited_share == 0
    tape.add_many([tr(100 + i, f"e{i}", False, 0.6, T0 + 400 + i) for i in range(6)])
    f = compute_flow(tape, now=T0 + 600)
    assert f.early_exited_share == 0.6
    late = TradeTape(MINT, created_at=T0)
    late.add_many([tr(200 + i, f"x{i}", True, 0.5, T0 + 3600 + i) for i in range(10)])
    assert compute_flow(late, now=T0 + 4000).early_exited_share is None   # tape doesn't reach the launch


def test_follow_wave_fast_flips_and_bump_bots():
    trades = [tr(i, f"r{i}", True, 0.05 + 0.01 * i, T0 + i * 20) for i in range(10)]
    trades.append(tr(50, "LEADER", True, 3.0, T0 + 300))
    trades += [tr(60 + i, f"f{i}", True, 0.1, T0 + 301 + i) for i in range(9)]          # the wave
    trades += [tr(80, "flip", True, 0.2, T0 + 320), tr(81, "flip", False, 0.2, T0 + 325)]
    trades += [tr(90 + i, f"bot{i}", True, 0.0123, T0 + 330 + i) for i in range(6)]      # same size x6
    tape = TradeTape(MINT, created_at=T0 - 7200)
    tape.add_many(trades)
    f = compute_flow(tape, now=T0 + 400)
    assert f.follow_wave == 9 and 90 <= f.follow_wave_age_s <= 110
    assert f.fast_flip_share > 0 and f.repeat_size_share > 0.2
    assert f.buy_vwap_sol is not None


def safety_for(flow, stage):
    return evaluate_safety(SafetyInputs(mint=MINT, stage=stage, flow=flow), Config().safety)


def test_crowd_warnings_and_no_bundle_false_alarm_for_graduated_pools():
    tape = TradeTape(MINT, created_at=T0)
    tape.add_many([tr(i, f"s{i}", True, 0.5, T0 + 0.1 * i) for i in range(12)])
    f = compute_flow(tape, now=T0 + 120)
    assert f.early_burst_buyers >= 8
    mig = safety_for(f, Stage.MIGRATED)
    assert not any("bundled" in w for w in mig.warnings)
    assert any("early buyers still loaded" in w for w in mig.warnings)
    assert any("bundled" in w for w in safety_for(f, Stage.CURVE).warnings)


def test_filter_edges():
    assert filter_edges({"top10_pct": 29.1, "creator_pct": 4.5, "dev_initial_buy_pct": 1.0}) == (2.0, 1.0)
    assert filter_edges({"top10_pct": 12.0, "creator_pct": float("nan")}) == (0.0, 0.0)


class FakeFeed:
    def __init__(self):
        self.calls = []

    async def pool_trades(self, pool, mint, sol_price_usd=None):
        self.calls.append(mint)
        return [tr(len(self.calls) * 10 + i, f"w{i}", True, 0.2, T0 + i) for i in range(3)]


async def test_engine_polls_positions_first_within_budget():
    eng, market, clock = make_engine()
    feed = FakeFeed()
    eng.pool_feed = feed
    eng.cfg.crowd.max_polls_per_cycle = 2
    await eng.add_candidate(make_candidate("GOOD"))
    await eng.evaluate_once()
    clock.advance(25)
    await eng.evaluate_once()
    [p] = eng.portfolio.open_positions()
    p.pair_address = "PoolOfGood"
    for m in ("C1", "C2", "C3"):
        await eng.add_candidate(make_candidate(m))
    await eng.evaluate_once()
    for m in ("C1", "C2", "C3"):
        eng.watchlist[m].pair_address = f"Pool{m}"
    assert await eng.refresh_pool_tapes_once() == 2
    assert feed.calls[0] == p.mint and len(feed.calls) == 2    # position first, then the budget ran out
    assert len(eng.tapes[p.mint]) == 3
    assert await eng.refresh_pool_tapes_once() == 2           # the next cycle serves the rest
    assert p.mint not in feed.calls[2:]                        # recently polled items wait their turn
    eng.cfg.crowd.pool_trades = False
    assert await eng.refresh_pool_tapes_once() == 0


async def test_graduated_tokens_get_windowed_flow_and_crowd_features():
    eng, market, clock = make_engine()
    await eng.add_candidate(make_candidate("GOOD"))
    now = clock.now()
    tape = eng.tapes["GOOD"] = TradeTape("GOOD", created_at=now - 7200)
    tape.add_many([tr(i, f"w{i}", True, 0.3, now - 4000 + i) for i in range(20)])     # old, outside the window
    tape.add_many([tr(100 + i, f"n{i}", True, 0.3, now - 60 + i) for i in range(12)])
    await eng.evaluate_once()
    cand = eng.watchlist["GOOD"].cand
    feats = extract_features(cand, None, now, flow=compute_flow(tape, now=now, window_s=1800))
    assert feats["flow_follow_wave"] == 0 and feats["flow_unique_buyers"] > 0
