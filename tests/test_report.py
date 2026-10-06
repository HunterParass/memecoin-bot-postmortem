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


def test_report_since_shows_only_trades_opened_from_that_date(tmp_path, capsys):
    from datetime import datetime, timezone

    from memebot.cli import main
    from memebot.models import Position, PositionStatus, Stage
    from memebot.portfolio.store import Store

    db = tmp_path / "j.db"
    cfg = tmp_path / "c.yaml"
    cfg.write_text(f"storage:\n  db_path: {db}\n")
    store = Store(str(db))
    for i, (day, pnl) in enumerate((("2026-09-27", -0.03), ("2026-10-03", 0.02), ("2026-10-04", 0.01))):
        t = datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp() + 3600
        p = Position(mint=f"M{i}", symbol="M", strategy="boost", stage=Stage.CURVE, opened_at=t, entry_price_usd=1.0,
                     entry_sol=0.05, tokens=1.0, remaining_tokens=0.0, high_price_usd=1.0, realized_sol=0.05 + pnl)
        p.closed_at, p.exit_reason, p.status = t + 600, "sell into boost buyback", PositionStatus.CLOSED
        store.upsert_position(p)
    store.conn.close()
    assert main(["--config", str(cfg), "report", "--since", "2026-10-03"]) == 0
    out = capsys.readouterr().out
    assert "since 2026-10-03 (UTC)" in out and "Trades: 2" in out and "Win rate: 100.0%" in out
    assert main(["--config", str(cfg), "report", "--since", "last week"]) == 2


def test_report_shows_the_boost_decisions_and_switch_without_a_graduation_baseline(tmp_path, capsys):
    import argparse
    import time

    from memebot.cli import cmd_report
    from memebot.config import Config
    from memebot.portfolio.store import Store
    from memebot.strategy.boost import ShadowBook

    from .test_boost import trig

    db = tmp_path / "j.db"
    store = Store(str(db))
    book = ShadowBook(Config().strategies.boost, store)
    now = time.time()
    for i, decision in enumerate(["bought", "bought", "slots full"]):
        st = book.record(trig(f"M{i}", ts=now - 3600), traded=True)
        st.exit_ts, st.ret_pct, st.reason = now - 600, 20.0, "sold into BOOST"
        book.set_decision(st, decision)
    store.close()
    cmd_report(argparse.Namespace(config="does-not-exist.yaml", db=str(db), since=None))
    out = capsys.readouterr().out
    assert "baseline" not in out.lower()                       # no recorded graduations in this journal
    assert "by decision" in out and "slots full 1" in out and "bought 2" in out
    assert "BOOST trading is OFF" in out and "Ready for real money: NO" in out


def test_the_report_shadow_book_measures_from_the_bots_own_sale_time():
    from memebot.cli import boost_book
    from memebot.config import Config
    from memebot.portfolio.store import Store

    cfg = Config()
    book = boost_book(cfg, Store(":memory:"))
    assert book.exit_after_s == cfg.exits_for("boost").boost_sell_after_s == 300.0   # not the class default (180)


def test_the_updater_checks_that_the_install_still_imports():
    from memebot.utils.version import check_install

    assert check_install() is None          # this test environment has the package installed


def test_export_writes_utf8_so_emoji_coin_names_work_on_windows(tmp_path):
    import csv

    from memebot.config import Config
    from memebot.portfolio.store import Store
    from memebot.strategy.boost import BoostTrigger, ShadowBook

    book = ShadowBook(Config().strategies.boost, Store(":memory:"))
    book.record(BoostTrigger("MINT1", "\U0001d54fCOIN", 1_790_000_000.0, 50e9, 0.85, 0.0, None, 0.0), traded=False)
    out = tmp_path / "s.csv"
    assert book.export_csv(str(out)) == 1
    [row] = list(csv.DictReader(out.open(encoding="utf-8")))
    assert row["symbol"] == "\U0001d54fCOIN"


def test_env_saved_with_a_bom_still_loads_its_first_key(tmp_path, monkeypatch):
    from memebot.config import load_dotenv

    env = tmp_path / ".env"
    env.write_bytes("﻿MEMEBOT_TEST_KEY=abc\n".encode("utf-8"))
    monkeypatch.delenv("MEMEBOT_TEST_KEY", raising=False)
    load_dotenv(env)
    import os

    assert os.environ.get("MEMEBOT_TEST_KEY") == "abc"
    monkeypatch.delenv("MEMEBOT_TEST_KEY", raising=False)
