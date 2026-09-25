import pytest

from memebot.backtest.candles import CandleRule, PoolHistory, _simulate_trade, backtest_pools, load_dir
from memebot.cli import main
from memebot.config import Config, ExitConfig
from memebot.data.geckoterminal import parse_ohlcv, parse_pool
from memebot.risk.costs import CostModel


def candles_from_closes(closes, vol=5_000.0, start=1_790_000_000):
    out, prev = [], closes[0]
    for i, c in enumerate(closes):
        o = prev
        out.append([start + 60 * i, o, max(o, c) * 1.001, min(o, c) * 0.999, c, vol])
        prev = c
    return out


def test_parse_geckoterminal():
    d = {"data": {"attributes": {"ohlcv_list": [[120, 1, 2, 0.5, 1.5, 100], [60, 1, 1, 1, 1, 50]]}}}
    assert parse_ohlcv(d)[0][0] == 60  # sorted oldest first
    pool = parse_pool({"id": "solana_P1", "attributes": {"address": "P1", "name": "X / SOL",
                       "pool_created_at": "2026-09-20T00:00:00Z", "reserve_in_usd": "41000.5"},
                       "relationships": {"base_token": {"data": {"id": "solana_MINT"}}, "dex": {"data": {"id": "pumpswap"}}}})
    assert pool.base_mint == "MINT" and pool.dex == "pumpswap" and pool.reserve_usd == pytest.approx(41000.5)


def test_trade_stop_loss_fills_at_level_not_low():
    cfg = Config()
    exits = ExitConfig(stop_loss_pct=20, time_stop_minutes=10_000, max_hold_hours=1000)
    # entry at 1.0, then a candle that trades down to 0.5 continuously
    c = [[0, 1.0, 1.0, 1.0, 1.0, 1], [60, 1.0, 1.0, 0.5, 0.6, 1]]
    tr = _simulate_trade(c, 0, exits, CostModel(cfg.execution), 1.0, 117.0, 1_000_000, "t")
    assert "stop loss" in tr.exit_reason
    assert -0.30 < tr.pnl_sol / tr.entry_sol < -0.19  # ~ -20% plus costs, not -50%


def test_trade_gap_fills_at_open():
    cfg = Config()
    exits = ExitConfig(stop_loss_pct=20, time_stop_minutes=10_000, max_hold_hours=1000,
                       emergency_price_crash_pct=99)
    c = [[0, 1.0, 1.0, 1.0, 1.0, 1], [60, 0.4, 0.4, 0.35, 0.36, 1]]  # gapped below the stop
    tr = _simulate_trade(c, 0, exits, CostModel(cfg.execution), 1.0, 117.0, 1_000_000, "t")
    assert tr.pnl_sol / tr.entry_sol < -0.55


def test_take_profit_fills_at_target_not_high():
    cfg = Config()
    exits = cfg.exits_for("migration")
    c = [[0, 1.0, 1.0, 1.0, 1.0, 1], [60, 1.0, 5.0, 1.0, 1.1, 1]]  # spike to 5x, closes at 1.1
    tr = _simulate_trade(c, 0, exits, CostModel(cfg.execution), 1.0, 117.0, 1_000_000, "t")
    # 50% sold at 2x, 25% at 4x, the rest trails out: well below "sold everything at 5x"
    assert 0.5 < tr.pnl_sol / tr.entry_sol < 2.0


def test_backtest_rule_vs_baseline(tmp_path):
    ups = [1.0 * (1.004 ** i) for i in range(400)]                      # steady uptrend
    dump = [1.0 * (1.01 ** i) for i in range(90)] + [2.4 * (0.97 ** i) for i in range(300)]
    for name, closes in (("up", ups), ("dump", dump)):
        PoolHistory(name, name, None, None, 500_000, candles_from_closes(closes)).save(tmp_path / f"{name}.json")
    pools = load_dir(tmp_path)
    res = backtest_pools(pools, Config(), CandleRule(min_change_short_pct=1.0, min_change_long_pct=5.0,
                                                     min_volume_accel=0.5, min_volume_5m_usd=100))
    assert res.rule.trades >= 1 and res.baseline.trades == 2
    assert main(["backtest", "--dir", str(tmp_path), "--min-change-5m", "1", "--min-volume-accel", "0.5"]) == 0


def test_cli_simulate_and_init(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert main(["--config", "missing.yaml", "simulate", "--hours", "1"]) == 0
    assert main(["init"]) == 0
    assert (tmp_path / "config.yaml").exists() and (tmp_path / ".env").exists()


def test_cli_refuses_live_without_confirmation(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "config.yaml").write_text("mode: live\nstorage: {log_dir: logs}\n")
    monkeypatch.delenv("MEMEBOT_I_UNDERSTAND_THE_RISKS", raising=False)
    assert main(["run"]) == 2


def test_cli_status_and_resume(tmp_path, monkeypatch):
    from memebot.portfolio.store import Store

    monkeypatch.chdir(tmp_path)
    (tmp_path / "config.yaml").write_text("storage: {db_path: j.db, log_dir: logs}\n")
    assert main(["status"]) == 1  # no journal yet
    st = Store(tmp_path / "j.db")
    st.equity(1_790_000_000, 5.2, 4.0, 1, "neutral")
    st.kv_set("paused_strategies", {"momentum": "losing"})
    st.close()
    assert main(["status"]) == 0
    assert main(["resume-strategy", "momentum"]) == 0
    assert main(["resume-strategy", "momentum"]) == 1


def test_pumpswap_trades_pay_the_creator_fee():
    cfg = Config()
    c = candles_from_closes([1.0, 1.0, 1.0, 1.0, 1.0], vol=5_000)
    exits = cfg.exits_for("migration")
    plain = _simulate_trade(c, 0, exits, CostModel(cfg.execution), 0.1, 117.0, 1_000_000, "t")
    pump = _simulate_trade(c, 0, exits, CostModel(cfg.execution), 0.1, 117.0, 1_000_000, "t", supply=1e5,
                           dex_id="pumpswap")
    assert pump.ret_pct < plain.ret_pct - 1.5     # ~1% a side more on a small PumpSwap market cap
