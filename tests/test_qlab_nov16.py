"""Ideas #404 (Nov 16): the quant round's shared lab (research/quant/qlab.py) on the synthetic day of
tests/test_history_v2_nov14.py, packed by research/quant_pack.py: the final exam stays locked, the outcomes are the
paper system's own, and the costs and fills are the audited ones."""

import importlib.util
import sys
from pathlib import Path

import pytest

pytest.importorskip("duckdb")
pytest.importorskip("pandas")

from .test_history_v2_nov14 import DAY, SWAP_FILE, fake_download, hb, load, out, v2, world  # noqa: E402,F401

qp = load("quant_pack")
QUANT = Path(__file__).resolve().parent.parent / "research" / "quant"
sys.path.insert(0, str(QUANT))
spec = importlib.util.spec_from_file_location("qlab", QUANT / "qlab.py")
qlab = importlib.util.module_from_spec(spec)
spec.loader.exec_module(qlab)


@pytest.fixture
def lab(tmp_path, out, monkeypatch):            # noqa: F811
    t0 = world(tmp_path)
    c = v2.con()
    v2.curve_day(c, DAY, [tmp_path / "trade_x.parquet"])
    c.close()
    fake_download(tmp_path, monkeypatch)
    v2.pools_one({"path": SWAP_FILE, "first": t0 - 3600, "last": t0 + 7200, "size": 1}, v2.graduated_triggers())
    v2.cmd_build([DAY])
    qp.cmd_pack()
    monkeypatch.setattr(qlab, "DATA", qp.quant_dir())
    monkeypatch.setattr(qlab, "_ALLOWED", {})
    monkeypatch.delenv("QLAB_FINAL_EXAM", raising=False)
    return t0


def test_the_final_exam_is_locked(lab, monkeypatch):
    assert DAY >= qlab.HOLDOUT_FROM and qlab.days("discovery") == []
    for f in (lambda: qlab.days("holdout"), lambda: qlab.curve(DAY), lambda: qlab.bars(DAY),
              lambda: qlab.wallets([DAY]), lambda: qlab.coins("all"), lambda: qlab.build_outcomes()):
        with pytest.raises(qlab.HoldoutLocked):
            f()
    with pytest.raises(qlab.HoldoutLocked):
        qlab.pools(["GRADpump"])
    monkeypatch.setenv("QLAB_FINAL_EXAM", "1")
    assert qlab.days("holdout") == [DAY] and not qlab.curve(DAY).empty


def test_the_outcomes_are_the_paper_systems_own(lab, monkeypatch):
    t0 = lab
    monkeypatch.setattr(qlab, "HOLDOUT_FROM", "2026-10-01")          # the synthetic day as a discovery day
    monkeypatch.setenv("QLAB_FINAL_EXAM", "1")
    got = qlab.build_outcomes()
    assert got["discovery"] >= 2 and got["holdout"] == 0 and 2.0 < sum(
        got["costs"][k] for k in ("buy_pct", "sell_amm_pct", "fixed_pct")) < 4.5
    monkeypatch.delenv("QLAB_FINAL_EXAM")
    df = qlab.coins()
    rows = {r.mint: r for r in df.itertuples()}
    assert rows["GRADpump"].eligible and rows["DEADpump"].eligible and not rows["MAYHpump"].standard
    assert 50 < rows["GRADpump"].ret < 300 and rows["DEADpump"].ret < -30
    assert rows["GRADpump"].look == "bought" and rows["GRADpump"].seen_ts == t0 + 5
    one = qlab.day_coins(DAY)
    assert set(one["mint"]) == set(df["mint"]) and one["ret"].sum() == pytest.approx(df["ret"].sum())
    base = qlab.baseline()
    assert {r["mint"] for r in base} == {"GRADpump", "DEADpump"}
    e = qlab.evaluate(base)
    assert e["n"] == 2 and e["days"] == 1 and e["lo90"] <= e["mean"] <= e["hi90"]
    assert "for 20 tries" in qlab.report("x", base, tried=20)
    # the data around a coin
    tr = qlab.curve(DAY, ["GRADpump"])
    assert set(tr["mint"]) == {"GRADpump"} and tr["ts"].is_monotonic_increasing
    pl = qlab.pools(["GRADpump"])
    assert len(pl) == 180 and (pl["sol"] >= qlab.MIN_POOL_SOL).all()             # the dust swaps left out
    coins_, minutes, seconds = qlab.bars(DAY)
    assert "GRADpump" in minutes


def test_fills_and_costs_are_the_audited_ones(lab, monkeypatch):
    import numpy as np

    c = {"buy_pct": 1.0, "sell_amm_pct": 1.0, "sell_curve_pct": 1.5, "fixed_pct": 1.0, "extra_sell_pct": 0.1}
    assert qlab.net(1.0, 1.0, cost=c) == pytest.approx((0.99 * 0.99 - 0.01 - 1) * 100)
    assert qlab.net(1.0, 2.0, "curve", extra_sells=1, cost=c) == pytest.approx((2 * 0.99 * 0.985 - 0.011 - 1) * 100)
    ts, px = np.array([10.0, 20.0, 30.0]), np.array([1.0, 2.0, 3.0])
    assert qlab.price_at(ts, px, 9) is None and qlab.price_at(ts, px, 21.9) == 2.0
    assert qlab.fill_curve(ts, px, 18.5, g=None) == 2.0                 # 2 s later
    assert qlab.fill_curve(ts, px, 18.5, g=20.0) is None                # the curve completed first
    with pytest.raises(ValueError):
        qlab.pool_px_at(ts, px, g=0.0, t=901.0)
    with pytest.raises(ValueError):
        qlab.check_entry({"mint": "X", "seen_ts": 100.0}, 99.0)
    qlab.check_entry({"mint": "X", "seen_ts": 100.0}, 100.0)
