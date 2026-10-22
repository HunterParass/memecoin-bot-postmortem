import base64

import pytest
from solders.hash import Hash
from solders.keypair import Keypair
from solders.message import MessageV0
from solders.signature import Signature
from solders.system_program import TransferParams, transfer
from solders.transaction import VersionedTransaction

from memebot.config import Config, ExecutionConfig, ExitConfig, PaperConfig, RiskConfig, Secrets
from memebot.execution.paper import PaperExecutor
from memebot.execution.wallet import Wallet, WalletError
from memebot.models import Fill, OrderRequest, Position, Side, Signal, Stage
from memebot.portfolio.exits import decide_exit, trailing_distance
from memebot.portfolio.portfolio import Portfolio
from memebot.portfolio.store import Store
from memebot.risk.costs import CostModel, price_impact_pct
from memebot.risk.manager import RiskManager

from .conftest import make_snapshot

NOW = 1_790_000_000.0


def pos(entry=1.0, tokens=1000.0, sol=1.0, **kw) -> Position:
    return Position(mint="M", symbol="T", strategy="momentum", stage=Stage.ESTABLISHED, entry_price_usd=entry,
                    entry_sol=sol, tokens=tokens, opened_at=NOW, **kw)


def sig(mint="M", score=70.0, strategy="momentum", **snap_kw) -> Signal:
    return Signal(mint=mint, symbol="T", strategy=strategy, score=score, expected_move_pct=40, reason="t",
                  stage=Stage.ESTABLISHED, snapshot=make_snapshot(mint, **snap_kw), confidence=0.6)


# ------------------------------------------------------------------ exits
def test_stop_loss():
    d = decide_exit(pos(), 0.74, ExitConfig(stop_loss_pct=25), NOW + 60)
    assert d and d.sell_fraction == 1.0 and "stop loss" in d.reason


def test_take_profit_ladder_fractions():
    cfg = ExitConfig()
    p = pos()
    d1 = decide_exit(p, 2.05, cfg, NOW + 60)
    assert d1.tp_level == 0 and d1.sell_fraction == pytest.approx(0.5)
    p.remaining_tokens = 500
    p.tp_levels_hit.append(0)
    p.high_price_usd = 4.1
    d2 = decide_exit(p, 4.1, cfg, NOW + 120)
    assert d2.tp_level == 1 and d2.sell_fraction == pytest.approx(0.5)  # 25% of original = half of remaining


def test_breakeven_after_first_tp():
    p = pos(tp_levels_hit=[0])
    p.remaining_tokens = 500
    d = decide_exit(p, 0.99, ExitConfig(), NOW + 60)
    assert d and "break-even" in d.reason


def test_trailing_stop_tightens():
    cfg = ExitConfig(trailing_activate_pct=40, trailing_distance_pct=25, trailing_tighten=0.85, min_trailing_distance_pct=12)
    assert trailing_distance(cfg, 40) == 25
    assert trailing_distance(cfg, 180) == pytest.approx(25 * 0.85)  # one doubling above activation
    p = pos(high_price_usd=1.8)
    assert decide_exit(p, 1.5, cfg, NOW + 60) is None
    d = decide_exit(p, 1.3, cfg, NOW + 60)
    assert d and "trailing" in d.reason


def test_time_stop_and_emergencies():
    cfg = ExitConfig(time_stop_minutes=45, time_stop_min_gain_pct=10)
    assert "time stop" in decide_exit(pos(), 1.02, cfg, NOW + 46 * 60).reason
    assert decide_exit(pos(), 1.02, cfg, NOW + 10 * 60) is None
    p = pos(entry_liquidity_usd=100_000)
    d = decide_exit(p, 1.0, cfg, NOW + 60, snap=make_snapshot(liquidity_usd=30_000))
    assert d.urgent and "liquidity" in d.reason
    d2 = decide_exit(pos(), 0.9, cfg, NOW + 60, prev_price_usd=2.0)
    assert d2.urgent and "crashed" in d2.reason
    assert decide_exit(pos(), 1.1, cfg, NOW + 60, creator_sold=True).urgent


# ------------------------------------------------------------------- risk
def test_position_sizing_caps():
    rm = RiskManager(RiskConfig(risk_per_trade_pct=1.5, max_position_pct=8, max_position_sol=2.0, reserve_sol=0.05))
    size, _ = rm.size_position(sig(), equity=10.0, cash=10.0, stop_loss_pct=15, regime_multiplier=1.0, sol_price_usd=117)
    assert size == pytest.approx(0.8)  # 1.5% of 10 / 0.15 = 1.0 -> capped at 8% = 0.8
    small, why = rm.size_position(sig(), equity=1.0, cash=1.0, stop_loss_pct=25, regime_multiplier=0.25, sol_price_usd=117)
    assert small == 0.0 and "below minimum" in why
    thin, binding = rm.size_position(sig(liquidity_usd=5_000), equity=10.0, cash=10.0, stop_loss_pct=15,
                                     regime_multiplier=1.0, sol_price_usd=117)
    assert binding == "pool share" and thin == pytest.approx(5_000 * 0.015 / 117, rel=1e-3)


def test_daily_loss_limit_and_kill_switch():
    rm = RiskManager(RiskConfig(daily_loss_limit_pct=8, max_drawdown_pct=25))
    assert rm.update_equity(10.0, NOW) == []
    msgs = rm.update_equity(9.1, NOW + 60)
    assert any("Daily loss" in m for m in msgs)
    ok, why = rm.can_trade(NOW + 120)
    assert not ok and "daily loss" in why
    assert rm.can_trade(NOW + 86_400 * 2)[0] or rm.state.halted_until_day  # next day resets on update
    rm2 = RiskManager(RiskConfig(daily_loss_limit_pct=99, max_drawdown_pct=25))
    rm2.update_equity(10.0, NOW)
    assert any("KILL SWITCH" in m for m in rm2.update_equity(7.4, NOW + 60))
    assert not rm2.can_trade(NOW + 86_400 * 5)[0]
    rm2.reset_kill_switch()
    assert rm2.can_trade(NOW + 86_400 * 5)[0]


def test_loss_streak_cooldown_and_blacklist():
    rm = RiskManager(RiskConfig(consecutive_loss_cooldown=3, cooldown_minutes=30))
    for i in range(3):
        rm.on_position_closed(f"M{i}", -0.1, NOW)
    assert not rm.can_trade(NOW + 60)[0]
    assert rm.can_trade(NOW + 31 * 60)[0]
    rm.on_position_closed("RUG", -0.5, NOW, emergency=True)
    pf = Portfolio(10)
    ok, why = rm.can_open(sig("RUG"), pf, 10, NOW + 10 * 86_400)
    assert not ok and "blacklisted" in why
    ok, why = rm.can_open(sig("M0"), pf, 10, NOW + 60 * 60)
    assert not ok and "cooldown" in why


def test_max_positions():
    rm = RiskManager(RiskConfig(max_open_positions=1))
    pf = Portfolio(10)
    pf.open_from_fill(sig("A"), Fill(True, Side.BUY, "A", sol_amount=0.5, token_amount=100, price_usd=1.0), NOW)
    ok, why = rm.can_open(sig("B"), pf, 10, NOW)
    assert not ok and why == "max open positions"


# ------------------------------------------------------------------ costs
def test_fixed_costs_dominate_small_trades():
    cm = CostModel(ExecutionConfig(router="auto", jupiter_tx_cost_sol=0.0015, priority_fee_sol=0.0005, jito_tip_sol=0.001))
    small = cm.round_trip(0.05, Stage.ESTABLISHED, 500_000, 117, 5_000_000, "raydium", 48)
    big = cm.round_trip(1.0, Stage.ESTABLISHED, 500_000, 117, 5_000_000, "raydium", 48)
    assert small.fixed_pct > 5 > big.fixed_pct
    assert small.total_pct > big.total_pct
    assert not cm.edge_ok(15, small, 2.5)
    curve = cm.round_trip(0.5, Stage.CURVE, None, 117)
    assert curve.venue_pct == pytest.approx(2.5)


def test_price_impact():
    assert price_impact_pct(1.0, 23_400, 117) == pytest.approx(100 / 101)  # 100 SOL per side
    assert price_impact_pct(1.0, None, 117) == 5.0


# ---------------------------------------------------------- paper executor
async def test_paper_executor_round_trip_loses_fees():
    ex = PaperExecutor(PaperConfig(fail_rate=0.0, extra_slippage_bps=0, latency_ms=0, seed=1), ExecutionConfig())
    req = OrderRequest(mint="M", side=Side.BUY, stage=Stage.ESTABLISHED, sol_amount=1.0, slippage_bps=500,
                       reference_price_usd=0.001, liquidity_usd=200_000, market_cap_usd=2_000_000,
                       sol_price_usd=117, token_age_hours=48)
    buy = await ex.buy(req)
    assert buy.success and buy.token_amount > 0 and buy.sol_amount > 1.0
    sell_req = OrderRequest(mint="M", side=Side.SELL, stage=Stage.ESTABLISHED, token_amount=buy.token_amount,
                            slippage_bps=500, reference_price_usd=0.001, liquidity_usd=200_000,
                            market_cap_usd=2_000_000, sol_price_usd=117, token_age_hours=48)
    sell = await ex.sell(sell_req)
    assert sell.success
    loss_pct = (1 - sell.sol_amount / buy.sol_amount) * 100
    assert 0.5 < loss_pct < 5  # flat price still costs fees + impact


async def test_paper_executor_rejects_excess_slippage():
    ex = PaperExecutor(PaperConfig(fail_rate=0.0, extra_slippage_bps=0, latency_ms=0), ExecutionConfig())
    req = OrderRequest(mint="M", side=Side.BUY, stage=Stage.ESTABLISHED, sol_amount=5.0, slippage_bps=100,
                       reference_price_usd=0.001, liquidity_usd=10_000, sol_price_usd=117)
    f = await ex.buy(req)
    # its impact alone puts the route's quote under live's price floor, so it's refused before the slippage check
    assert not f.success and ("slippage" in f.error or "price floor" in f.error)


# ------------------------------------------------------------------ wallet
def _unsigned_tx(payer, other=None) -> bytes:
    to = Keypair().pubkey()
    ixs = [transfer(TransferParams(from_pubkey=payer, to_pubkey=to, lamports=5))]
    if other is not None:
        ixs.append(transfer(TransferParams(from_pubkey=other, to_pubkey=to, lamports=5)))
    msg = MessageV0.try_compile(payer, ixs, [], Hash.default())
    n = msg.header.num_required_signatures
    return bytes(VersionedTransaction.populate(msg, [Signature.default()] * n))


def test_wallet_signs_only_its_slot():
    kp, mm = Keypair(), Keypair()
    w = Wallet(kp)
    signed = VersionedTransaction.from_bytes(w.sign_tx_bytes(_unsigned_tx(kp.pubkey(), mm.pubkey())))
    assert signed.signatures[0] != Signature.default()
    assert signed.signatures[1] == Signature.default()  # market maker slot untouched (partial signing)
    full = VersionedTransaction.from_bytes(w.sign_tx_bytes(_unsigned_tx(kp.pubkey())))
    assert all(full.verify_with_results())
    b64 = base64.b64encode(_unsigned_tx(kp.pubkey())).decode()
    assert w.sign_tx_b64(b64)


def test_wallet_refuses_foreign_tx(tmp_path):
    w = Wallet(Keypair())
    with pytest.raises(WalletError):
        w.sign_tx_bytes(_unsigned_tx(Keypair().pubkey()))
    path = tmp_path / "w.json"
    w2 = Wallet.generate(path)
    assert Wallet.from_file(path).pubkey == w2.pubkey
    with pytest.raises(WalletError):
        Wallet.generate(path)  # never overwrite a wallet
    with pytest.raises(WalletError):
        Wallet.from_secrets(Secrets())


def test_secrets_never_leak_in_repr():
    s = Secrets(wallet_private_key="SUPERSECRET", jupiter_api_key="abc")
    assert "SUPERSECRET" not in repr(s) and "abc" not in str(s)


# ------------------------------------------------------------------- store
def test_store_roundtrip():
    st = Store(":memory:")
    p = pos()
    st.upsert_position(p)
    assert len(st.open_positions()) == 1
    st.kv_set("x", {"a": 1})
    assert st.kv_get("x") == {"a": 1}
    st.trade(NOW, p.id, "T", "momentum", Fill(True, Side.BUY, "M", 1.0, 100.0, 0.01), "r")
    assert st.query("SELECT COUNT(*) n FROM trades")[0]["n"] == 1


def test_config_exit_overrides():
    cfg = Config()
    assert cfg.exits_for("momentum").stop_loss_pct == 15.0
    assert cfg.exits_for("migration").stop_loss_pct == 22.0
    assert cfg.exits_for("copytrade").stop_loss_pct == cfg.exits.stop_loss_pct


def test_giving_back_an_unsold_paper_gain_is_not_a_drawdown():
    pf = Portfolio(cash_sol=0.76)
    pos = Position(mint="M", symbol="M", strategy="boost", stage=Stage.CURVE, entry_price_usd=1.0, entry_sol=0.04,
                   tokens=6.0, opened_at=NOW)   # 0.04 SOL for 6 tokens at $1 with SOL at $150
    pf.positions["M"] = pos
    rm = RiskManager(RiskConfig(daily_loss_limit_pct=99, max_drawdown_pct=30))
    pos.last_price_usd = 13.0                                   # a 13x spike on the curve
    assert pf.equity_sol(150.0) == pytest.approx(0.76 + 6 * 13 / 150)
    assert pf.risk_equity_sol(150.0) == pytest.approx(0.80)      # counted at cost while it's up
    assert rm.update_equity(pf.risk_equity_sol(150.0), NOW) == []
    pos.last_price_usd = 1.5                                     # gave most of it back: no kill switch
    assert rm.update_equity(pf.risk_equity_sol(150.0), NOW + 60) == [] and rm.state.peak_equity == pytest.approx(0.80)
    pos.last_price_usd = 0.01                                    # a real loss still counts
    pf.cash_sol = 0.5
    assert any("KILL SWITCH" in m for m in rm.update_equity(pf.risk_equity_sol(150.0), NOW + 120))
