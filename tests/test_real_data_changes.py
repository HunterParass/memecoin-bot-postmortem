"""Rules changed by the real-data study (research/REAL_DATA_RESULTS.md) and the study script itself."""

import json
import sys
from pathlib import Path

import pytest

from memebot.analysis.scoring import score_token
from memebot.config import Config
from memebot.models import Stage
from memebot.strategy.base import EvalContext
from memebot.strategy.strategies import MigrationStrategy

from .conftest import make_candidate, make_snapshot

NOW = 1_790_000_000.0


def test_social_links_only_count_before_graduation():
    w = Config().scoring
    snap = make_snapshot(socials={"twitter": "https://x.com/a", "telegram": "t", "website": "w"})
    curve = score_token(snap, Stage.CURVE, w)
    graduated = score_token(snap, Stage.MIGRATED, w)
    assert "social" in curve.components and "social" not in graduated.components
    w.social_graduated = 0.5
    assert "social" in score_token(snap, Stage.MIGRATED, w).components


def migration_ctx(first, low, now_price):
    cand = make_candidate("M", Stage.MIGRATED, migrated_at=NOW - 20 * 60)
    snap = make_snapshot("M", now=NOW, price_usd=now_price, liquidity_usd=80_000, price_change_5m=3.0,
                         buys_5m=40, sells_5m=20)
    score = type("S", (), {"total": 90.0, "components": {}})()
    return EvalContext(cand=cand, snap=snap, safety=None, score=score, now=NOW, peak_price_usd=max(first, now_price),
                       first_price_usd=first, min_price_usd=low)


def test_migration_skips_tokens_that_collapsed_early():
    strat = MigrationStrategy(Config().strategies.migration)
    strat.cfg.max_drawdown_from_peak_pct = 99    # isolate the rule
    assert strat.cfg.max_drop_from_first_pct == 0                        # off by default (candle replay)
    assert strat.evaluate(migration_ctx(1.0, 0.3, 0.9)) is not None
    strat.cfg.max_drop_from_first_pct = 60
    assert strat.evaluate(migration_ctx(1.0, 0.8, 1.0)) is not None      # held up: fine
    assert strat.evaluate(migration_ctx(1.0, 0.3, 0.9)) is None          # fell 70% at some point


def test_study_script_runs_on_dataset_shaped_files(tmp_path, monkeypatch, capsys):
    melt = tmp_path / "MELT"
    (melt / "data/label").mkdir(parents=True)
    (melt / "data/memecoin").mkdir(parents=True)
    lines = ["mint_address,min_ratio,manipulated,return_ratio,label"]
    lst, meta = [], []
    for i in range(12):
        mint = f"M{i}pump"
        lines.append(f"{mint},{0.1 + 0.08 * i},{'yes' if i % 2 else 'no'},{-0.7 + 0.2 * i},high")
        lst.append(json.dumps({"token_address": mint, "timestamp": str(1_735_000_000 + 600 * i)}))
        meta.append(json.dumps({"address": mint, "name": "Frog King" if i < 4 else f"Coin{i}", "symbol": "FROG",
                                "description": "x", "twitter": "https://x.com/a" if i % 3 else None,
                                "website": None, "telegram": "t" if i % 2 else None}))
    (melt / "data/label/label.csv").write_text("\n".join(lines))
    (melt / "data/memecoin/memecoin_list.jsonl").write_text("\n".join(lst))
    (melt / "data/memecoin/metadata.jsonl").write_text("\n".join(meta))
    calls = tmp_path / "calls.jsonl"
    calls.write_text("\n".join(json.dumps({"mc": 10_000 + i * 1000, "peak": 1 + i * 0.5, "t": 1_785_000_000 + 3600 * i})
                               for i in range(10)))
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "research"))
    import real_data_study

    monkeypatch.setattr(sys, "argv", ["x", "--melt", str(melt), "--calls", str(calls), "--out", str(tmp_path / "o.md")])
    real_data_study.main()
    out = (tmp_path / "o.md").read_text()
    assert "Buying the moment a token graduates" in out and "reached 2x" in out


def test_only_the_boost_strategy_is_on_by_default():
    st = Config().strategies
    assert st.boost.enabled and not st.migration.enabled and not st.momentum.enabled and not st.curve.enabled
    assert not st.copytrade.enabled and not st.swing.enabled


def test_migration_can_skip_tokens_far_above_the_graduation_market_cap():
    from memebot.constants import PUMP_GRADUATION_MCAP_SOL
    from memebot.strategy.strategies import mcap_vs_graduation

    strat = MigrationStrategy(Config().strategies.migration)
    strat.cfg.max_drawdown_from_peak_pct = 99
    ctx = migration_ctx(1.0, 0.9, 1.0)
    grad_usd = PUMP_GRADUATION_MCAP_SOL * ctx.snap.sol_price_usd
    ctx.snap.market_cap_usd = 3 * grad_usd
    assert mcap_vs_graduation(ctx.snap) == pytest.approx(3.0)
    strat.cfg.max_mcap_vs_graduation = 0
    assert strat.evaluate(ctx) is not None                          # off: anything goes
    strat.cfg.max_mcap_vs_graduation = 1.5
    assert strat.evaluate(ctx) is None                              # 3x graduation: skip
    ctx.snap.market_cap_usd = 1.2 * grad_usd
    sig = strat.evaluate(ctx)
    assert sig is not None and "1.2x graduation market cap" in sig.reason
