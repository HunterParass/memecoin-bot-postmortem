"""`memebot size-check` (Ideas #228)."""

from memebot.risk.sizing_sim import largest_safe, simulate, size_table


def test_steady_winners_never_trip_and_a_lottery_trips_at_big_sizes():
    calm = simulate([5.0], trades=100, position_pct=5.0, max_dd_pct=25.0, sims=50)
    assert calm.trip_share == 0 and calm.median_pct > 0 and calm.losing_share == 0
    lottery = [-60.0] * 9 + [900.0]                     # nine small-coin losses, one 10x: average +36%
    rows = size_table(lottery, trades=200, max_dd_pct=25.0, sizes=(1.0, 10.0), sims=300)
    assert rows[0].trip_share < rows[1].trip_share and rows[1].trip_share > 0.5
    assert largest_safe(rows, max_trip=0.3).position_pct == 1.0 and largest_safe(rows) is None


def test_size_check_lines_need_enough_trades():
    from memebot.cli import size_check_lines
    from memebot.config import Config
    from memebot.portfolio.store import Store
    from memebot.strategy.boost import ShadowBook

    from .test_boost import NOW, trig

    cfg = Config()
    book = ShadowBook(cfg.strategies.boost, Store(":memory:"))
    assert "needs 30+" in size_check_lines(cfg, book, NOW)[0]
    for i in range(40):
        st = book.record(trig(f"S{i}", ts=NOW - 86400 + i * 600), traded=True)
        st.exit_ts, st.ret_pct, st.reason = st.ts + 400, (300.0 if i % 10 == 0 else -15.0), "test"
    lines = size_check_lines(cfg, book, NOW)
    assert "kill switch" in lines[0] and any("Largest size" in x or "Every size" in x for x in lines)


def test_live_check_says_go_only_when_every_required_box_passes():
    from memebot.cli import live_check
    from memebot.config import Config
    from memebot.models import Position, PositionStatus, Stage
    from memebot.portfolio.store import Store
    from memebot.strategy.boost import ShadowBook

    from .test_boost import NOW, trig

    cfg = Config()
    cfg.risk.risk_per_trade_pct = 0.3          # 1% of the balance a trade
    cfg.risk.max_drawdown_pct = 40.0
    cfg.strategies.boost.skip_hours_utc = []   # trades at every hour; the night skip (#285) has its own tests
    store = Store(":memory:")
    book = ShadowBook(cfg.strategies.boost, store)
    for i in range(240):                        # 15 days, 95% graduated, a 3x every 20 trades
        st = book.record(trig(f"L{i}", ts=NOW - 15 * 86400 + i * 5000), traded=True)
        st.exit_ts, st.reason = st.ts + 400, "test"
        st.ret_pct = 220.0 if i % 20 == 0 else (-85.0 if i % 20 == 19 else 4.0)
        st.graduated_at = None if i % 20 == 19 else st.ts + 100
        if i >= 140:                            # the last 100 also traded on paper, matching their twins
            p = Position(mint=st.mint, symbol=st.symbol, strategy="boost", stage=Stage.CURVE, entry_price_usd=1.0,
                         entry_sol=0.05, tokens=1.0, opened_at=st.ts)
            p.realized_sol = 0.05 * (1 + st.ret_pct / 100)
            p.status, p.closed_at, p.exit_reason = PositionStatus.CLOSED, st.exit_ts, "sell into BOOST buyback"
            store.upsert_position(p)
    go, lines = live_check(cfg, store, book, NOW + 600)
    assert go, "\n".join(lines)
    assert lines[0].startswith("Real money: GO") and not any(x.strip().startswith("FAIL") for x in lines)
    cfg.risk.risk_per_trade_pct = 3.0          # 10% a trade: the kill switch would stop most months
    go, lines = live_check(cfg, store, book, NOW + 600)
    assert not go and any(x.strip().startswith("FAIL") and "size:" in x for x in lines)


def test_a_failed_swap_dry_run_blocks_go():
    from memebot.cli import live_check
    from memebot.config import Config
    from memebot.portfolio.store import Store
    from memebot.strategy.boost import ShadowBook

    from .test_boost import NOW

    cfg = Config()
    store = Store(":memory:")
    _, lines = live_check(cfg, store, ShadowBook(cfg.strategies.boost, store), NOW, swap_ok=False)
    assert any(x.strip().startswith("FAIL") and "swap-check today" in x for x in lines)
    _, lines = live_check(cfg, store, ShadowBook(cfg.strategies.boost, store), NOW, swap_ok=True)
    assert any(x.strip().startswith("PASS") and "swap-check today" in x for x in lines)
