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
