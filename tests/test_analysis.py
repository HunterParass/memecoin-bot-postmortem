import pytest
from solders.keypair import Keypair

from memebot.analysis.flow import CreatorRegistry, EarlyBuyerRegistry, TradeTape, compute_flow
from memebot.analysis.holders import compute_holder_stats
from memebot.analysis.regime import RegimeDetector
from memebot.analysis.safety import SafetyInputs, evaluate_safety
from memebot.analysis.scoring import band, score_token
from memebot.config import RegimeConfig, SafetyConfig, ScoringWeights
from memebot.data.jupiter import parse_token
from memebot.data.pumpportal import PumpTrade
from memebot.data.rugcheck import parse_report
from memebot.data.solana_rpc import parse_mint_account, pump_bonding_curve
from memebot.models import Stage

from .conftest import load_fixture, make_snapshot


def trade(mint, trader, is_buy, sol, ts, v_tokens=900_000_000.0, v_sol=35.0, bal=None):
    return PumpTrade(mint=mint, trader=trader, is_buy=is_buy, token_amount=sol * 1e7, sol_amount=sol,
                     new_token_balance=bal, v_sol=v_sol, v_tokens=v_tokens, market_cap_sol=None, pool="pump",
                     signature="s", ts=ts)


# ------------------------------------------------------------------ flow
def test_flow_detects_bundle_creator_sell_and_wash():
    tape = TradeTape("M", created_at=1000.0, creator="dev")
    for i in range(10):  # 10 wallets buy within the first second: bundle-like
        tape.add(trade("M", f"b{i}", True, 0.5, 1000.2 + i * 0.05))
    for k in range(3):  # a wash trader round-trips repeatedly
        tape.add(trade("M", "wash", True, 0.2, 1010 + k))
        tape.add(trade("M", "wash", False, 0.2, 1010.5 + k))
    tape.add(trade("M", "dev", False, 2.0, 1020.0))
    f = compute_flow(tape, now=1030.0)
    assert f.early_burst_buyers == 10
    assert f.creator_sold and f.creator_sell_sol == pytest.approx(2.0)
    assert f.wash_wallet_share > 0
    assert f.unique_buyers == 11
    assert f.n_sells == 4


def test_flow_price_and_drawdown():
    tape = TradeTape("M", created_at=0.0)
    vt = [1_000_000_000, 900_000_000, 800_000_000, 950_000_000]
    for i, v in enumerate(vt):
        tape.add(trade("M", f"w{i}", True, 0.1, 10.0 + i, v_tokens=v, v_sol=32190.0 / (v / 1e6)))
    f = compute_flow(tape, now=20.0)
    assert f.price_change_pct > 0
    assert f.drawdown_from_peak_pct > 0
    assert f.progress == pytest.approx((1_073_000_000 - 950_000_000) / 793_100_000)


def test_sniper_registry():
    reg = EarlyBuyerRegistry(early_window_s=10, min_launches=3)
    for n in range(3):
        reg.observe(trade(f"T{n}", "sniper", True, 1.0, 100.0 * n + 1), created_at=100.0 * n)
    reg.observe(trade("T9", "late", True, 1.0, 500.0), created_at=0.0)
    assert reg.is_sniper("sniper") and not reg.is_sniper("late")


def test_creator_registry_serial_launcher():
    reg = CreatorRegistry()
    for i in range(5):
        reg.record_launch("dev", ts=1000.0 + i)
    assert reg.launches_24h("dev", now=2000.0) == 5
    assert reg.launches_24h("dev", now=1000.0 + 90_000) == 0


# --------------------------------------------------------------- holders
def test_holder_stats_excludes_program_vaults():
    wallet_a, wallet_b = str(Keypair().pubkey()), str(Keypair().pubkey())
    curve_pda = pump_bonding_curve("Coyj3LtKn1BNSgWc9HsGK5SKoGfEoDaymig4wrN6pump")
    largest = [
        {"address": "acc_curve", "uiAmount": 700_000_000.0},  # bonding curve vault: excluded
        {"address": "acc_a", "uiAmount": 50_000_000.0},
        {"address": "acc_a2", "uiAmount": 10_000_000.0},       # same owner, second account
        {"address": "acc_b", "uiAmount": 20_000_000.0},
    ]
    owners = {"acc_curve": curve_pda, "acc_a": wallet_a, "acc_a2": wallet_a, "acc_b": wallet_b}
    st = compute_holder_stats(largest, owners, 1_000_000_000.0, creator=wallet_b)
    assert st.program_held_pct == pytest.approx(70.0)
    assert st.top1_pct == pytest.approx(6.0)
    assert st.top10_pct == pytest.approx(8.0)
    assert st.creator_pct == pytest.approx(2.0)


def test_holder_stats_use_the_raw_amount_when_the_ui_amount_is_scaled():
    wallet = str(Keypair().pubkey())
    curve_pda = pump_bonding_curve("Coyj3LtKn1BNSgWc9HsGK5SKoGfEoDaymig4wrN6pump")
    largest = [   # a Token-2022 coin whose "ui" amounts are doubled
        {"address": "acc_curve", "amount": str(600_000_000 * 10**6), "decimals": 6, "uiAmount": 1.2e9},
        {"address": "acc_a", "amount": str(30_000_000 * 10**6), "decimals": 6, "uiAmount": 6.0e7},
    ]
    st = compute_holder_stats(largest, {"acc_curve": curve_pda, "acc_a": wallet}, 1_000_000_000.0)
    assert st.program_held_pct == pytest.approx(60.0) and st.top1_pct == pytest.approx(3.0)


# ---------------------------------------------------------------- safety
def clean_inputs(**kw) -> SafetyInputs:
    base = dict(
        mint="M", stage=Stage.MIGRATED,
        mint_info=parse_mint_account("M", load_fixture("mint_clean.json")),
        jup=parse_token(load_fixture("jupiter_token.json")[0]),
        sell_route_ok=True, sell_impact_pct=2.0,
    )
    base.update(kw)
    return SafetyInputs(**base)


def test_safety_clean_token_passes():
    rep = evaluate_safety(clean_inputs(), SafetyConfig())
    assert rep.passed, rep.hard_fails


def test_safety_rejects_token2022_traps():
    rep = evaluate_safety(clean_inputs(mint_info=parse_mint_account("M", load_fixture("mint_token2022.json"))),
                          SafetyConfig())
    assert not rep.passed
    joined = " | ".join(rep.hard_fails)
    assert "permanentDelegate" in joined and "transfer hook" in joined and "transfer tax 5.00%" in joined


def test_safety_rejects_authorities_and_fails_closed():
    mi = parse_mint_account("M", load_fixture("mint_clean.json"))
    mi.freeze_authority = "Someone"
    rep = evaluate_safety(clean_inputs(mint_info=mi), SafetyConfig())
    assert any("freeze authority" in r for r in rep.hard_fails)
    rep2 = evaluate_safety(SafetyInputs(mint="M"), SafetyConfig())
    assert not rep2.passed and "cannot verify" in rep2.hard_fails[0]


def test_safety_rugcheck_danger_but_ignores_low_liquidity():
    rep = evaluate_safety(clean_inputs(rug=parse_report("M", load_fixture("rugcheck_summary.json"))), SafetyConfig())
    assert not rep.passed
    assert rep.hard_fails == ["RugCheck danger: Top 10 holders high ownership"]


def test_safety_honeypot_and_serial_launcher():
    rep = evaluate_safety(clean_inputs(sell_route_ok=False, creator_launches_24h=9), SafetyConfig())
    joined = " | ".join(rep.hard_fails)
    assert "no sell route" in joined and "serial launcher" in joined


def test_safety_low_organic_is_fatal_after_migration_only():
    jup = parse_token(load_fixture("jupiter_token.json")[0])
    jup.organic_score = 5
    assert not evaluate_safety(clean_inputs(jup=jup), SafetyConfig()).passed
    curve = evaluate_safety(clean_inputs(jup=jup, stage=Stage.CURVE, sell_route_ok=None), SafetyConfig())
    assert curve.passed and curve.risk_points > 0


# --------------------------------------------------------------- scoring
def test_band():
    assert band(10, 0, 5, 20, 50) == 1.0
    assert band(-1, 0, 5, 20, 50) == 0.0
    assert band(50, 0, 5, 20, 50, overshoot=0.3) == pytest.approx(0.3)


def test_scoring_prefers_healthy_token():
    good = make_snapshot()
    bad = make_snapshot(price_change_5m=-15, price_change_1h=-40, buys_5m=10, sells_5m=60, organic_score=8,
                        volume_5m=500, liquidity_usd=6000, socials={})
    w = ScoringWeights()
    g = score_token(good, Stage.ESTABLISHED, w)
    b = score_token(bad, Stage.ESTABLISHED, w)
    assert g.total > 60 > b.total
    assert g.components["organic"] > b.components["organic"]
    assert "+momentum" in g.reasons and "-momentum" in b.reasons


def test_scoring_subtracts_risk_points():
    s = make_snapshot()
    rep = evaluate_safety(clean_inputs(), SafetyConfig())
    rep.risk_points = 20
    assert score_token(s, Stage.ESTABLISHED, ScoringWeights(), rep).total < score_token(s, Stage.ESTABLISHED, ScoringWeights()).total


# ---------------------------------------------------------------- regime
def test_regime_shrinks_in_cold_market():
    r = RegimeDetector(RegimeConfig())
    assert r.update(sol_change_24h=-12.0, now=10_000).multiplier < 0.9
    hot = RegimeDetector(RegimeConfig())
    for i in range(30):
        hot.record_migration(9_000 + i)
    assert hot.update(sol_change_24h=6.0, now=10_000).multiplier > 1.0
