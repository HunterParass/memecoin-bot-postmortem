"""Tests for: outcome tracker, dev reputation, ML pipeline, RED-PUMP importer, profit vault,
Telegram commands and the Claude review."""

import gzip
import json
import math
import random
import time

import httpx
import pytest
import respx

from memebot.analysis.outcomes import OutcomeTracker
from memebot.analysis.reputation import ReputationDB, find_funder_in_tx
from memebot.analysis.safety import SafetyInputs, evaluate_safety
from memebot.config import Config, ProfitSweepConfig, ReputationConfig, SafetyConfig
from memebot.data.metadata import parse_metadata
from memebot.ml.features import FEATURE_NAMES, extract_features
from memebot.ml.graduation import GRAD_FEATURES, build_dataset, load_redpump, normalize, parse_bool_outcome
from memebot.ml.model import MLScorer, save_model, sklearn_available, train_classifier
from memebot.models import Stage
from memebot.notify.telegram_bot import TelegramCommander
from memebot.portfolio.store import Store
from memebot.portfolio.vault import ProfitVault
from memebot.review import build_context, run_review

from .conftest import make_candidate, make_snapshot
from .test_engine import make_engine

T0 = 1_790_000_000.0
needs_sklearn = pytest.mark.skipif(not sklearn_available(), reason="scikit-learn not installed")


# ----------------------------------------------------------- outcome tracker
def test_outcome_tracker_labels_pump_and_rug():
    st = Store(":memory:")
    labeled = []
    tr = OutcomeTracker(st, on_labeled=lambda o, r, p: labeled.append((o.mint, r, p)))
    feats = {n: 0.0 for n in FEATURE_NAMES}
    tr.record("first", make_candidate("PUMP"), make_snapshot("PUMP", price_usd=1.0, liquidity_usd=50_000), T0, feats, "watch")
    tr.record("first", make_candidate("RUG"), make_snapshot("RUG", price_usd=1.0, liquidity_usd=50_000), T0, feats, "reject: x")
    tr.observe("PUMP", 1.6, 60_000, T0 + 300)   # +60% first...
    tr.observe("PUMP", 0.6, 60_000, T0 + 600)   # ...then -40%: still a pump (target hit first)
    tr.observe("RUG", 0.1, 5_000, T0 + 300)     # -90% and liquidity pulled
    for h in (900, 3600, 14_400):
        assert set(tr.due(T0 + h)) == {"PUMP", "RUG"}
        for m in ("PUMP", "RUG"):
            tr.checkpoint(m, make_snapshot(m, price_usd=0.5, liquidity_usd=40_000), T0 + h)
    assert sorted(labeled) == [("PUMP", 0, 1), ("RUG", 1, 0)]
    row = st.query("SELECT label_rug, label_pump, max_ret FROM observations WHERE mint='PUMP'")[0]
    assert row["label_pump"] == 1 and row["max_ret"] == pytest.approx(60.0)


def test_outcome_tracker_survives_restart():
    st = Store(":memory:")
    tr = OutcomeTracker(st)
    tr.record("first", make_candidate("A"), make_snapshot("A", price_usd=2.0), T0, {}, "watch")
    tr.checkpoint("A", make_snapshot("A", price_usd=2.2), T0 + 900)
    tr.flush(T0 + 900)
    tr2 = OutcomeTracker(st)
    assert tr2.has("A") and tr2.open[("A", "first")].next_idx == 1


def test_feature_vector_is_complete():
    from memebot.models import Candidate

    feats = extract_features(Candidate(mint="M", source="pumpportal:migration", stage=Stage.MIGRATED),
                             make_snapshot("M"), T0)
    assert list(feats) == FEATURE_NAMES
    assert feats["stage_migrated"] == 1.0 and feats["src_migration"] == 1.0
    assert feats["has_telegram"] == 1.0 and math.isnan(feats["top1_pct"])


# ---------------------------------------------------------------- reputation
def test_reputation_tracks_launches_graduations_rugs_and_funders():
    st = Store(":memory:")
    rep = ReputationDB(st)
    for i in range(3):
        rep.record_launch(f"M{i}", "dev1", T0 + i, "X")
    rep.set_funder("dev1", "funderA")
    rep.record_graduation("M0", T0 + 100)
    rep.record_rug("M1")
    rep.record_rug("M1")  # idempotent
    r = rep.get("dev1")
    assert (r.launches, r.graduated, r.rugged, r.funder) == (3, 1, 1, "funderA")
    assert r.funder_rugger_creators == 1
    rep.record_launch("N0", "dev2", T0, "Y")
    rep.set_funder("dev2", "funderA")
    rep.record_rug("N0")
    assert rep.get("dev2").funder_rugger_creators == 2
    rep.prune(T0 + 40 * 86_400)
    assert rep.get("dev1").rugged == 1  # history kept for creators that matter


def test_reputation_safety_rules():
    cfg = ReputationConfig(max_creator_rugs=2, max_funder_rugger_creators=2)
    from memebot.analysis.reputation import CreatorRep

    bad = evaluate_safety(SafetyInputs(mint="M", jup=None, mint_info=None,
                                       reputation=CreatorRep("d", launches=9, rugged=2)), SafetyConfig(), cfg)
    assert any("collapsed 2 times" in r for r in bad.hard_fails)
    funded = evaluate_safety(SafetyInputs(mint="M", reputation=CreatorRep("d", funder="f", funder_rugger_creators=3)),
                             SafetyConfig(), cfg)
    assert any("funded by a wallet" in r for r in funded.hard_fails)
    good = evaluate_safety(SafetyInputs(mint="M", reputation=CreatorRep("d", launches=3, graduated=2)),
                           SafetyConfig(), cfg)
    plain = evaluate_safety(SafetyInputs(mint="M", reputation=CreatorRep("d", launches=3)), SafetyConfig(), cfg)
    assert good.risk_points < plain.risk_points  # graduation bonus


def test_find_funder_in_parsed_tx():
    tx = {"transaction": {"message": {"instructions": [
        {"parsed": {"type": "transfer", "info": {"source": "FUNDER", "destination": "DEV", "lamports": 10}}}]}},
          "meta": {"innerInstructions": []}}
    assert find_funder_in_tx(tx, "DEV") == "FUNDER"
    assert find_funder_in_tx(tx, "OTHER") is None


# -------------------------------------------------------------------- ML
def _synthetic(n=800, seed=1):
    rng = random.Random(seed)
    X, y, ts = [], [], []
    for i in range(n):
        signal = rng.random()
        row = [float("nan")] * len(FEATURE_NAMES)
        row[FEATURE_NAMES.index("organic_score")] = signal * 100
        row[FEATURE_NAMES.index("log_liq")] = rng.uniform(3, 6)
        X.append(row)
        y.append(int(rng.random() < 0.15 + 0.6 * signal))
        ts.append(T0 + i)
    return X, y, ts


@needs_sklearn
def test_train_gate_save_and_serve(tmp_path):
    X, y, ts = _synthetic()
    model, res = train_classifier(X, y, ts, list(FEATURE_NAMES), "pump", min_samples=300)
    assert res.passed_gate and res.roc_auc > 0.62
    assert "organic_score" in res.features and "flow_net_sol" not in res.features  # empty columns dropped
    save_model(model, res, tmp_path)
    scorer = MLScorer(tmp_path)
    assert scorer.has("pump")
    hi = scorer.predict({"organic_score": 95, "log_liq": 4.5})["pump"]
    lo = scorer.predict({"organic_score": 5, "log_liq": 4.5})["pump"]
    assert hi > lo
    assert scorer.score_component({"pump": hi}) > scorer.score_component({"pump": lo})


@needs_sklearn
def test_gate_rejects_noise_and_small_data(tmp_path):
    rng = random.Random(3)
    X = [[rng.random()] for _ in range(600)]
    y = [int(rng.random() < 0.3) for _ in range(600)]
    model, res = train_classifier(X, y, list(range(600)), ["organic_score"], "rug", min_samples=300)
    assert not res.passed_gate
    save_model(model, res, tmp_path)
    assert not MLScorer(tmp_path).has("rug")  # failed gate -> not served
    _, small = train_classifier(X[:50], y[:50], list(range(50)), ["organic_score"], "rug", min_samples=300)
    assert "only 50 labeled rows" in small.gate_reason


# ------------------------------------------------------------- RED-PUMP
def test_redpump_normalize_aliases_and_outcomes():
    n = normalize({"mint_address": "M1", "launch_time": "2026-05-09T10:00:00Z", "deployer": "D",
                   "metadata": {"telegram": "https://t.me/x"}, "terminal_state": "GRADUATED"},
                  {"ts": "launch_time"})
    assert n["mint"] == "M1" and n["creator"] == "D" and n["telegram"] and n["graduated"] == 1 and n["ts"] > 0
    assert parse_bool_outcome("timed_out") == 0 and parse_bool_outcome("not_graduated") == 0
    assert parse_bool_outcome(True) == 1


def test_redpump_dataset_has_no_creator_leakage(tmp_path):
    path = tmp_path / "launches.jsonl.gz"
    rows = [
        {"mint": "A", "created_at": T0, "creator": "D", "graduated": 1},
        {"mint": "B", "created_at": T0 + 3600, "creator": "D", "graduated": 0},      # A's outcome not yet known
        {"mint": "C", "created_at": T0 + 2 * 86_400, "creator": "D", "graduated": 0},  # now it is
    ]
    with gzip.open(path, "wt") as fh:
        fh.write("\n".join(json.dumps(r) for r in rows))
    recs, outcomes = load_redpump(path)
    X, y, ts, names = build_dataset(recs, outcomes)
    grads = [row[GRAD_FEATURES.index("creator_prior_grads")] for row in X]
    launches = [row[GRAD_FEATURES.index("creator_prior_launches")] for row in X]
    assert launches == [0, 1, 2] and grads == [0, 0, 1]
    assert y == [1, 0, 0]


def test_metadata_parse():
    m = parse_metadata({"name": "X", "symbol": "X", "twitter": " https://x.com/a ", "extensions": {"telegram": "t.me/x"}})
    assert m["twitter"] == "https://x.com/a" and m["telegram"] == "t.me/x" and "website" not in m


# ------------------------------------------------------------------ vault
def test_vault_sweep_rules():
    v = ProfitVault(ProfitSweepConfig(stable_pct=50, min_sweep_sol=0.1, only_above_start=True), Store(":memory:"))
    v.on_close(0.1)
    assert v.sweep_amount(6.0, 5.0, 5.0, 0.05) == 0.0  # 0.05 pending < minimum
    v.on_close(0.3)
    assert v.sweep_amount(4.8, 5.0, 4.8, 0.05) == 0.0  # below starting bankroll: rebuild first
    assert v.sweep_amount(5.15, 5.0, 5.0, 0.05) == pytest.approx(0.15)  # capped at the excess over start
    assert v.sweep_amount(6.0, 5.0, 5.0, 0.05) == pytest.approx(0.2)
    v.record_sweep(0.2, 23.4, T0, "sig", True)
    assert v.state.pending_sol == pytest.approx(0.0) and v.state.stable_usd == pytest.approx(23.4)


async def test_engine_sweeps_profit_without_tripping_drawdown():
    eng, market, clock = make_engine()
    eng.cfg.profit_sweep.min_sweep_sol = 0.01
    await eng.record_equity_once()
    await eng.add_candidate(make_candidate("GOOD"))
    await eng.evaluate_once()
    clock.advance(25)
    await eng.evaluate_once()
    market.price *= 3.0
    clock.advance(10)
    await eng.manage_positions_once()   # take profits
    market.price *= 0.6
    clock.advance(10)
    await eng.manage_positions_once()   # trailing exit -> close -> sweep
    assert not eng.portfolio.open_positions()
    assert eng.vault.state.sweeps == 1 and eng.vault.state.stable_usd > 0
    assert not eng.risk.state.kill_switch
    rows = eng.store.query("SELECT COUNT(*) n FROM vault_sweeps")[0]["n"]
    assert rows == 1


# ------------------------------------------------------------- telegram
@respx.mock
async def test_telegram_commands_and_authorization():
    eng, market, clock = make_engine()
    await eng.add_candidate(make_candidate("GOOD", symbol="GOOD"))
    await eng.evaluate_once()
    clock.advance(25)
    await eng.evaluate_once()
    assert eng.portfolio.open_positions()
    base = "https://api.telegram.org/botTOKEN"
    def m(chat, text, sender=None):
        return {"chat": {"id": chat, "type": "private"}, "from": {"id": sender or chat}, "date": int(time.time()),
                "text": text}
    updates = [
        {"update_id": 1, "message": m(999, "/sellall yes")},   # stranger: ignored
        {"update_id": 2, "message": m(42, "/pause")},
        {"update_id": 3, "message": m(42, "/sellall")},        # needs confirmation
        {"update_id": 4, "message": m(42, "/sell good")},
        {"update_id": 5, "message": m(42, "/status")},
    ]
    respx.get(f"{base}/getUpdates").mock(return_value=httpx.Response(200, json={"ok": True, "result": updates}))
    sent = respx.post(f"{base}/sendMessage").mock(return_value=httpx.Response(200, json={"ok": True}))
    tg = TelegramCommander("TOKEN", "42", eng)
    assert await tg.poll_once() == 4
    replies = [json.loads(c.request.content)["text"] for c in sent.calls]
    assert "Paused" in replies[0] and "confirm" in replies[1] and "Sold GOOD" in replies[2]
    assert "PAUSED" in replies[3]
    assert eng.manual_pause and not eng.portfolio.open_positions()
    assert tg.offset == 6
    await tg.close()


# ---------------------------------------------------------------- review
class _FakeStream:
    def __init__(self, text, stop="end_turn"):
        self.msg = type("Msg", (), {"stop_reason": stop,
                                    "content": [type("B", (), {"type": "text", "text": text})()]})()

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    async def get_final_message(self):
        return self.msg


class _FakeClient:
    def __init__(self, text, stop="end_turn"):
        self.kw = None
        outer = self

        class _Messages:
            def stream(self, **kw):
                outer.kw = kw
                return _FakeStream(text, stop)

        self.beta = type("Beta", (), {"messages": _Messages()})()


async def test_review_builds_context_and_writes_report(tmp_path):
    eng, market, clock = make_engine()
    await eng.add_candidate(make_candidate("GOOD"))
    await eng.evaluate_once()
    clock.advance(25)
    await eng.evaluate_once()
    cfg = Config()
    cfg.review.out_dir = str(tmp_path)
    ctx = build_context(eng.store, cfg, now=clock.now())
    assert "config" in ctx and "outcomes_by_decision" in ctx
    review = {"headline": "Thin data", "verdict": "insufficient_data", "what_worked": ["filters"],
              "what_lost_money": [], "filter_analysis": ["n/a"], "risks_and_warnings": [],
              "proposals": [{"setting": "exits.stop_loss_pct", "current": "25", "proposed": "22",
                             "reason": "r", "confidence": "low", "evidence_count": 3}],
              "sample_size_note": "1 trade"}
    client = _FakeClient(json.dumps(review))
    res = await run_review(eng.store, cfg, now=clock.now(), client=client)
    assert res.ok and res.path.exists()
    assert "exits.stop_loss_pct" in res.path.read_text()
    assert client.kw["model"] == "claude-opus-5-5" and client.kw["fallbacks"] == "default"
    assert client.kw["output_config"]["format"]["type"] == "json_schema"
    assert "Thin data" in res.telegram_text()
    refused = await run_review(eng.store, cfg, now=clock.now(), client=_FakeClient("", stop="refusal"))
    assert not refused.ok
    dry = await run_review(eng.store, cfg, now=clock.now(), dry_run=True)
    assert dry.ok and dry.path.name.endswith("-context.json")

    class _NoCredentials:
        class beta:
            class messages:
                @staticmethod
                def stream(**kw):
                    raise TypeError('"Could not resolve authentication method. Expected one of api_key..."')

    nokey = await run_review(eng.store, cfg, now=clock.now(), client=_NoCredentials())
    assert not nokey.ok and "ANTHROPIC_API_KEY" in nokey.error   # a message, not a crash


async def test_engine_keeps_learning_while_halted():
    eng, market, clock = make_engine()
    eng.risk.state.kill_switch = True
    await eng.add_candidate(make_candidate("GOOD"))
    await eng.evaluate_once()
    assert not eng.portfolio.open_positions()
    assert eng.outcomes.has("GOOD")  # still recording training data


async def test_a_kill_switch_pulled_on_telegram_stops_paper_too():
    eng, market, clock = make_engine()
    assert eng.risk.ignore_pauses                                     # paper trades through automatic pauses...
    eng.risk.state.kill_switch, eng.risk.state.kill_reason = True, "drawdown 40.0% from peak 1.000 SOL"
    assert eng.risk.can_trade(clock.now())[0]
    tg = TelegramCommander("TOKEN", "42", eng)
    assert "Real money would be stopped" in await tg.handle("/status")
    assert "Kill switch would be on for real money" in eng.daily_report("2026-01-01")
    assert "Kill switch ON" in await tg.handle("/killswitch")         # ...but not through one you pull
    ok, why = eng.risk.can_trade(clock.now())
    assert not ok and "engaged manually via Telegram" in why
    assert "KILL SWITCH ON" in eng.daily_report("2026-01-01")
    await eng.add_candidate(make_candidate("GOOD", symbol="GOOD"))
    await eng.evaluate_once()
    clock.advance(25)
    await eng.evaluate_once()
    assert not eng.portfolio.open_positions()
    await tg.close()


def test_paper_trades_the_minimum_size_after_a_drawdown_instead_of_stopping():
    from memebot.config import RiskConfig
    from memebot.risk.manager import RiskManager

    cfg = RiskConfig(risk_per_trade_pct=2.0, min_position_sol=0.04, max_position_pct=15, reserve_sol=0.032)
    from memebot.models import MarketSnapshot, Signal, Stage

    rm = RiskManager(cfg)
    s = Signal(mint="X", symbol="X", strategy="boost", score=100.0, expected_move_pct=60, reason="t",
               stage=Stage.CURVE, snapshot=MarketSnapshot(mint="X", ts=0.0, liquidity_usd=1e6), ts=0.0)
    # 0.5 SOL left: 2% / 30% = 0.033 SOL, under the 0.04 floor
    assert rm.size_position(s, 0.5, 0.5, 30.0, 1.0, 150.0)[0] == 0.0                     # real money: skip
    size, why = rm.size_position(s, 0.5, 0.5, 30.0, 1.0, 150.0, floor_to_min=True)
    assert size == 0.04 and "paper" in why
    assert rm.size_position(s, 0.5, 0.06, 30.0, 1.0, 150.0, floor_to_min=True)[0] == 0.0  # no cash for it: skip
