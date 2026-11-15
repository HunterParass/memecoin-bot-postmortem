"""Nov 15 (research/PAPER_TESTS_NOV15.md): paper test E120's rule in the bot's own plain Python, checked against the
research code it is frozen from. The rule is NOT running (no live source for its features within the RPC budget:
memebot/strategy/early_model.py says why); these tests keep what is built honest.

- the text-dump model against LightGBM's own predictions (random rows always; discovery rows with QLAB_DATA);
- the features, the market's state and BOOST's regime against wild.py on synthetic tapes;
- the exits; and, with QLAB_DATA, strat-wild's 516 discovery trades through the live code.
"""

import importlib.util
import math
import os
import sys
from pathlib import Path

import numpy as np
import pytest

from memebot.config import Config
from memebot.strategy import early_model as em
from memebot.strategy import paper_tests as pt
from memebot.strategy.gbm_text import TextGBM, f32

ROOT = Path(__file__).resolve().parents[1]
MODELS = ROOT / "research" / "quant" / "strat-wild" / "models"
G = pt.G
HAVE_DATA = bool(os.environ.get("QLAB_DATA")) and Path(os.environ.get("QLAB_DATA", "")).exists()


def wild():
    """strat-wild's core by path (it imports qlab, which needs no data to load)."""
    name = "strat_wild_core_for_tests"
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, ROOT / "research/quant/strat-wild/wild.py")
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
    return sys.modules[name]


def test_the_constants_are_the_finalists():
    import json

    meta = json.loads((MODELS / "early_look_gbm.json").read_text())
    assert (em.AT_S, em.ENTER, em.TOP, em.CAP) == (meta["at_s"], meta["enter"], meta["top"], meta["cap"])
    w = wild()
    assert (em.POLL_S, em.LAG_S, pt.LATENCY_S) == (w.POLL, w.LAG, w.LAT)
    assert (em.HYB_AT_S, em.HYB_X, em.SALE_S, em.STOP_S) == (w.HYB_AT, w.HYB_X, w.SALE_S, w.STOP_S)
    assert (em.EARLY_SPAN_S, em.EARLY_END_S) == (w.EARLY_SPAN_S, w.EARLY_END_S)
    assert (em.WINDOWS, em.FLOW_W, em.PATH_K, em.PATH_STEP, em.SHAPE_K) == (w.WINDOWS, w.FLOW_W, w.PATH_K, w.PATH_STEP,
                                                                           w.SHAPE_K)
    model = TextGBM.load(em.MODEL)
    assert model.feature_names == meta["feats"] and len(model.trees) == 200 and model.objective == "huber"


def test_the_text_model_is_lightgbms_within_1e9_on_random_rows():
    lgb = pytest.importorskip("lightgbm")
    rng = np.random.default_rng(120)
    for name in ("early_look_gbm.txt", "early_look_gbm_2026-08-21.txt", "early_look_gbm_2026-09-13.txt"):
        text = (MODELS / name).read_text()
        model, booster = TextGBM(text), lgb.Booster(model_str=text)
        infos = next(line for line in text.splitlines() if line.startswith("feature_infos=")).split("=", 1)[1].split()
        lo = np.array([float(i.strip("[]").split(":")[0]) if i != "none" else 0.0 for i in infos])
        hi = np.array([float(i.strip("[]").split(":")[1]) if i != "none" else 1.0 for i in infos])
        X = rng.uniform(lo - 0.2 * (hi - lo), hi + 0.2 * (hi - lo), (3000, len(infos)))
        X[rng.random(X.shape) < 0.05] = np.nan
        X[rng.random(X.shape) < 0.05] = 0.0
        X[rng.random(X.shape) < 0.01] = np.inf
        X = X.astype(np.float32)
        ref = booster.predict(X)
        mine = np.array([model.predict([float(v) for v in row]) for row in X])
        assert np.max(np.abs(mine - ref)) <= 1e-9
        named = model.predict_named(dict(zip(model.feature_names, X[0].astype(float))))
        assert abs(named - ref[0]) <= 1e-9


def test_the_text_model_refuses_what_it_cannot_evaluate():
    text = (MODELS / "early_look_gbm.txt").read_text()
    with pytest.raises(ValueError):
        TextGBM(text.replace("objective=huber", "objective=binary sigmoid:1", 1))
    with pytest.raises(ValueError):
        TextGBM(text.replace("num_cat=0", "num_cat=1", 1))
    with pytest.raises(ValueError):
        TextGBM(text.replace("is_linear=0", "is_linear=1", 1))
    with pytest.raises(ValueError):
        TextGBM.load(em.MODEL).predict([0.0] * 3)
    assert f32(0.1) == float(np.float32(0.1)) and math.isnan(f32(math.nan)) and f32(1e60) == math.inf


def synthetic(rng):
    """A coin row and its tape: whole-second trades from before the grid to after the decision."""
    t60 = 1_790_000_000.0 + float(rng.integers(0, 80_000))
    seen = t60 + float(rng.integers(0, 12))
    n = int(rng.integers(1, 600))
    start = t60 - float(rng.choice([5, 60, 600, 1200]))
    ts = np.sort(np.floor(rng.uniform(start, seen + 140, n)))
    x = np.clip(0.3 + np.cumsum(rng.normal(0.002, 0.03, n)), 0.05, 1.0)
    sol = np.round(rng.exponential(0.8, n), 9) + 1e-9
    isb = rng.random(n) < 0.6
    t85 = float(ts[int(rng.integers(0, n))]) if rng.random() < 0.6 else math.nan
    coin = {"mint": "m", "t60": t60, "seen_ts": seen, "seen_px": float(rng.uniform(0.6, 1.0)) * G,
            "seen_high": float(rng.uniform(0.9, 1.1)) * G if rng.random() < 0.9 else 0.0,
            "created": t60 - float(rng.integers(5, 40_000)) if rng.random() < 0.8 else math.nan, "t85": t85,
            "tape_vol": float(rng.uniform(0, 300)), "tape_n": int(rng.integers(0, 900))}
    return coin, (ts, x * G, sol, isb)


def test_the_live_features_are_wild_pys_on_synthetic_tapes():
    w = wild()
    rng = np.random.default_rng(516)
    names = [n for n in TextGBM.load(em.MODEL).feature_names if not n.startswith(("m_", "r_"))]
    cells = 0
    for _ in range(120):
        coin, tape = synthetic(rng)
        q = em.decision_time(coin["seen_ts"])
        grid = w.Grid(tape, coin["t60"] - 900, q + float(rng.integers(0, 400)))
        with np.errstate(all="ignore"):
            ref = w.coin_features(coin, grid, np.array([q]), coin["t60"])
        live = dict(coin, created=None if math.isnan(coin["created"]) else coin["created"],
                    t85=None if math.isnan(coin["t85"]) else coin["t85"])
        mine = em.tape_features(live, list(zip(*(a.tolist() for a in tape))), q)
        for name in names:
            a, b = f32(float(mine[name])), float(np.float32(ref[name][0]))
            assert a == b or (a != a and b != b), (name, a, b)
            cells += 1
    assert cells == 120 * len(names) and len(names) == 118


def test_the_market_and_the_regime_are_wild_pys():
    import pandas as pd

    w = wild()
    rng = np.random.default_rng(7)
    n, t0 = 400, 1_790_000_000.0
    t60 = t0 + np.sort(rng.uniform(0, 30_000, n))
    t85 = np.where(rng.random(n) < 0.6, t60 + rng.integers(1, 3000, n), np.nan)
    g = np.where((rng.random(n) < 0.7) & ~np.isnan(t85), t85 + rng.integers(1, 4000, n), np.nan)
    ret = rng.normal(-3, 60, n)
    cdf = pd.DataFrame({"t60": t60, "t85": t85, "g": g, "seen_ts": t60 + 3, "created": t60 - 100, "standard": True,
                        "cfee60": 0.0, "bought": rng.random(n) < 0.5, "ret": ret,
                        "exit_ts": t60 + rng.integers(100, 9000, n)})
    ref = w.Market(cdf)
    num = lambda v: None if v != v else float(v)  # noqa: E731
    market = em.Market([(float(a), num(b), num(c)) for a, b, c in zip(t60, t85, g)])
    o = cdf[cdf["bought"]].sort_values("exit_ts")
    regime = em.Regime([(float(a), float(b)) for a, b in zip(o["exit_ts"], o["ret"])])
    for q in t0 + rng.uniform(-100, 40_000, 300):
        q = float(np.floor(q))
        want = {k: float(v[0]) for k, v in ref.features(np.array([q])).items()}
        got = {**market.features(q), **regime.features(q)}
        assert set(got) == set(want) and len(got) == 13
        for k in want:
            assert f32(got[k]) == float(np.float32(want[k])) or (got[k] != got[k] and want[k] != want[k]), (k, q)


def test_the_decision_and_its_window():
    coin = {"seen_ts": 1002.0, "t60": 1000.0}
    assert em.decision_time(1002.0) == 1125.0 and em.decision_time(1005.0) == 1125.0
    assert em.decides(coin) and em.decides(coin, g=1128.0) and not em.decides(coin, g=1127.0)
    assert not em.decides({"seen_ts": 1000.0 + 2830.0, "t60": 1000.0})      # too late after its trigger
    model = TextGBM.load(em.MODEL)
    feats = {n: 0.0 for n in model.feature_names}
    pred, buy = em.decide(model, dict(feats, x=0.5))
    assert buy == (pred > 0)
    assert em.decide(model, dict(feats, x=0.98))[1] is False                # past 97%: never
    assert em.CAP == 2 and pt.STAKE_SOL == 0.07


def held(t60=1000.0, q=1125.0, px=0.8 * G):
    return em.Held({"mint": "m", "ts": q, "look_at": q, "status": pt.OPEN, "fill_at": q + 2, "fill_px": px}, t60)


def test_the_exits_are_the_hybrid_and_the_59_minute_stop():
    h = held()
    assert h.stop_at == 1000.0 + 3540.0 and h.clock(h.stop_at - 1) is None
    sale = h.clock(h.stop_at)
    assert sale[:2] == ("stop", h.stop_at) and h.curve_fill(sale, 0.5 * G, False, h.stop_at + 2)
    assert h.rec["status"] == pt.CLOSED and h.rec["venue"] == "curve"
    assert h.rec["ret"] == pytest.approx(pt.net(0.8 * G, 0.5 * G, "curve"))

    h = held()
    h.graduated(2000.0)
    assert h.clock(2400.0) is None                                          # not judged yet: no blind sale
    sale = h.hybrid(1.05 * G)
    assert sale[:2] == ("hybrid30", 2030.0) and h.pool_fill(sale, 1.02 * G, 2032.0)
    assert h.rec["exit_reason"] == "hybrid30" and h.rec["ret"] == pytest.approx(pt.net(0.8 * G, 1.02 * G, "amm"))

    h = held()
    h.graduated(2000.0)
    assert h.hybrid(1.2 * G) is None and h.clock(2299.0) is None
    sale = h.clock(2300.0)
    assert sale[:2] == ("sale300", 2300.0) and h.pool_fill(sale, None, 2302.0)
    assert h.rec["status"] == pt.UNPRICED and "ret" not in h.rec

    h = held()
    sale = h.clock(h.stop_at)
    assert not h.curve_fill(sale, None, True, h.stop_at + 2) and h.phase == "pool"   # completed in the sale's 2 s
    assert h.hybrid(None) is None and h.clock(h.g + 300)[0] == "sale300"            # no pool price at g+30: held


def test_e120_is_not_wired_into_the_bot():
    assert not hasattr(Config().paper_tests, "e120") and "e120" not in pt.TESTS
    for path in ("memebot/engine.py", "memebot/cli.py", "memebot/today.py"):
        assert "early_model" not in (ROOT / path).read_text()


@pytest.mark.skipif(not HAVE_DATA, reason="the old history isn't here (set QLAB_DATA to ClaudeBot-data): ~12 min")
def test_the_live_code_reproduces_strat_wilds_516_discovery_trades():
    sys.path.insert(0, str(ROOT / "research"))
    import e120_parity

    r = e120_parity.compare()
    assert r["ref"] == 516 and r["live"] == 516 and r["matched"] == 516, r
    assert r["max_ts_gap"] <= e120_parity.TOL_TS and r["max_ret_gap"] <= e120_parity.TOL_RET
    assert r["looks"] == r["looks_ref"] and r["cells_differ"] == 0
    assert r["max_pred_gap"] <= 1e-9 and r["max_pred_gap_final"] <= 1e-9
