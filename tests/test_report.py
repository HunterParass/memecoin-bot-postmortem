from memebot.backtest.report import TradeRecord, build_report, without_outliers


def trade(ret_pct: float, size: float = 0.05) -> TradeRecord:
    return TradeRecord("boost", size * ret_pct / 100, size, "sell into boost buyback", 5.0)


def test_one_huge_win_among_small_ones_is_an_outlier():
    trades = [trade(10), trade(10), trade(10), trade(1_000_000)]
    usual, far = without_outliers(trades)
    assert [t.ret_pct for t in far] == [1_000_000] and len(usual) == 3
    r = build_report(trades)
    assert r.avg_win_pct > 200_000 and r.trimmed_avg_win_pct == 10 and r.median_win_pct == 10
    assert any(line.startswith("Without 1 outlier(s) (+1000000%)") for line in r.lines())


def test_a_journal_like_ours_leaves_out_only_the_13x_trade():
    rets = [-52.8, -50, -45, -40, -30, 20, 80, 100, 150, 1219.9]
    r = build_report([trade(x) for x in rets])
    assert r.outliers_pct == [1219.9]
    assert round(r.trimmed_avg_win_pct, 1) == 87.5 and round(r.avg_win_pct, 1) == 314.0
    assert round(r.median_loss_pct, 6) == -45
    assert r.trimmed_pnl_sol < r.total_pnl_sol


def test_ordinary_spreads_and_short_lists_keep_every_trade():
    assert without_outliers([trade(x) for x in (-40, -20, 5, 30, 60, 90)])[1] == []
    assert without_outliers([trade(10), trade(5000)])[1] == []           # too few trades to call it
    lines = build_report([trade(x) for x in (-40, -20, 5, 30, 60)]).lines()
    assert "No outliers: every trade is within the usual spread" in lines
