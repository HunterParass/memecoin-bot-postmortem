"""Outside review, Oct 19: the paper bot's g+30 call (sell, hold, or kept for want of a pool price) is recorded on the
position, and the report sets it next to the shadow twin's call coin by coin; the paper-vs-shadow gap now compares
the same exits."""

import json

from memebot.config import Config
from memebot.models import MarketSnapshot, Position, Stage
from memebot.portfolio.exits import decide_exit
from memebot.portfolio.store import Store
from memebot.strategy.boost import ShadowBook

from .test_boost import NOW, trig

GRAD_USD = 1e-7


def held_position(level):
    pos = Position(mint="M", symbol="M", strategy="boost", stage=Stage.MIGRATED, entry_price_usd=GRAD_USD * 0.88,
                   entry_sol=0.05, tokens=1.0, opened_at=NOW - 100)
    pos.migrated_at = NOW - 31
    return pos


def test_the_paper_bot_records_its_g30_call():
    from memebot.constants import PUMP_GRADUATION_MCAP_SOL, PUMP_TOTAL_SUPPLY_TOKENS

    ex = Config().exits_for("boost")
    grad_sol = PUMP_GRADUATION_MCAP_SOL / PUMP_TOTAL_SUPPLY_TOKENS
    for level, call in ((1.02, "sell"), (1.3, "hold")):
        pos = held_position(level)
        snap = MarketSnapshot(mint="M", ts=NOW, price_sol=level * grad_sol, price_usd=level * grad_sol * 150,
                              dex_id="pumpswap")
        decide_exit(pos, snap.price_usd, ex, NOW, snap=snap)
        assert pos.hybrid_call == call and abs(pos.hybrid_x - level) < 1e-3 and pos.hybrid_s == 31.0
    pos = held_position(1.0)
    pos.migrated_at = NOW - 70                        # no pool price came by g+60: kept for the normal sale
    decide_exit(pos, GRAD_USD, ex, NOW, snap=None)
    assert pos.hybrid_call == "late" and pos.hybrid_held


def test_the_report_sets_the_paper_call_next_to_the_shadow_twins():
    cfg = Config()
    book = ShadowBook(cfg.strategies.boost, Store(":memory:"), hybrid_at_s=30.0)
    rows = []
    for i, (paper, twin_why, twin_ret, paper_ret) in enumerate([
            ("hold", "held past 30s (1.24x)", 40.0, 38.0),
            ("hold", "hybrid exit: 1.08x at 30s, under 1.1x", 15.0, -93.0),     # paper held, the replay sold
            ("late", "hybrid exit: 1.02x at 30s, under 1.1x", 5.0, -60.0),      # paper saw no pool price in time
            ("sell", "hybrid exit: 1.01x at 30s, under 1.1x", 2.0, 1.0)]):
        st = book.record(trig(f"H{i}", ts=NOW - 3600), traded=True)
        st.exit_ts, st.ret_pct, st.reason = NOW - 60, 99.0, "sold into BOOST"
        st.policy_key, st.policy_reason, st.policy_ret_pct = book.policy_key, twin_why, twin_ret
        rows.append({"strategy": "boost", "mint": st.mint, "entry_sol": 0.05, "pnl_sol": paper_ret / 100 * 0.05,
                     "exit_reason": "x", "data": json.dumps({"hybrid_call": paper, "migrated_moved_s": 12.0 if i == 1 else 0,
                                                             "hybrid_moved_s": 0.0})})
    line = book.hybrid_call_line(rows)
    assert "4 coins (twins read on 1-minute candles 4), the same call on 2 (50%)" in line
    # third review (Oct 20): the call's own cost on the twin's prices (its fixed sale +99% vs its hybrid sale +15%)
    assert "paper hold, shadow sell: 1, paper -93% vs shadow +15%, the call itself +84.0 points" in line
    assert "paper kept (no pool price by g+60), shadow sell: 1, paper -60% vs shadow +5%" in line
    assert "graduation clock moved back 5 s+ after the call on 1" in line
    # a move before the call (recorded at the call) isn't counted as after it; a twin's own "late" call is read
    rows[1]["data"] = json.dumps({"hybrid_call": "hold", "migrated_moved_s": 12.0, "hybrid_moved_s": 12.0})
    twin = next(t for t in book.trades if t.mint == rows[0]["mint"])
    twin.policy_reason = "held: no pool price by 60s (1 s)"
    line = book.hybrid_call_line(rows)
    assert "moved back" not in line and "the same call on 2" in line
    # the gap line compares the twins under the bot's exits now, not the fixed sale (all 99% here)
    assert "their shadow twins +15.5%" in book.paper_vs_shadow(rows)
