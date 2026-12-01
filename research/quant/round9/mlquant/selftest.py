"""Self-tests on synthetic data (PLAN.md section 16, step 3). No market data is read.

1. No look-ahead: on random-walk prices every model's out-of-sample AUC / IC is near chance.
2. Positive control: when a feature known at t carries the next day's return, the models find it.
3. The purge: no training row's label ends later than one day before its refit.
4. Costs and funding signs in the simulator; the lag (a weight at step k earns step k's forward return only).
5. The spell shuffle keeps time in market and switches; random portfolios keep the model's turnover.
6. The bootstrap: near-uniform P on noise, small P on a clear edge.

Usage: R9ML_SCRATCH=... python -I selftest.py   (writes selftest.json here)
"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
from common import HERE, scratch

TMP = scratch() / "selftest_tmp"
os.environ["R9ML_SCRATCH"] = str(TMP)

import backtest as bt  # noqa: E402
import model as mdl  # noqa: E402
from features import build  # noqa: E402
from prepare import grid  # noqa: E402

RES = {}


def check(name, ok, detail):
    RES[name] = {"ok": bool(ok), "detail": detail}
    print(("PASS " if ok else "FAIL ") + name, detail, flush=True)


def synth(leak):
    rng = np.random.default_rng(7)
    g = grid()
    gms = g.as_unit("ms").asi8
    T, S = len(g), 25
    syms = ["BTCUSDT"] + [f"C{i:02d}USDT" for i in range(1, S)]
    vol = rng.uniform(0.006, 0.02, S)
    r = rng.normal(0, 1, (S, T)) * vol[:, None]
    fund = np.full((S, T), np.nan)
    settle = (pd.DatetimeIndex(g).hour % 8 == 0)
    fund[:, settle] = rng.normal(1e-4, 1e-4, (S, settle.sum()))
    if leak:  # the settlement at a day's 00:00 carries the next 24 hours' return
        day0 = np.nonzero(pd.DatetimeIndex(g).hour == 0)[0]
        for k in day0:
            if k + 6 < T:
                fund[:, k] = np.sum(r[:, k + 1:k + 7], axis=1) * 0.05 + rng.normal(0, 2e-4, S)
    lc = np.cumsum(r, axis=1) + 3
    close = np.exp(lc)
    high = close * np.exp(np.abs(rng.normal(0, 0.003, (S, T))))
    low = close * np.exp(-np.abs(rng.normal(0, 0.003, (S, T))))
    qv = np.exp(rng.normal(18, 1, (S, T)))
    tb = qv * rng.uniform(0.4, 0.6, (S, T))
    fund_n = np.where(np.isnan(fund), 0.0, 1.0)
    last8 = pd.DataFrame(fund.T).ffill().to_numpy().T
    oi = np.exp(np.cumsum(rng.normal(0, 0.01, (S, T)), axis=1) + 15)
    arrs = dict(close=close, high=high, low=low, qv=qv, tbqv=tb, fund=fund, fund_last8=last8, fund_n=fund_n,
                oi=oi, oiv=oi * close, topacct=np.exp(rng.normal(0, 0.2, (S, T))),
                toppos=np.exp(rng.normal(0, 0.2, (S, T))), glob=np.exp(rng.normal(0, 0.2, (S, T))),
                takerls=np.exp(rng.normal(0, 0.1, (S, T))))
    (TMP / "prepared").mkdir(parents=True, exist_ok=True)
    (TMP / "listing").mkdir(parents=True, exist_ok=True)
    np.savez_compressed(TMP / "prepared" / "arrays.npz", syms=np.array(syms), grid=gms, **arrs)
    months = pd.period_range("2020-03", "2026-11", freq="M").strftime("%Y-%m")
    uni = {m: ["BTCUSDT"] + list(rng.choice(syms[1:], 19, replace=False)) for m in months}
    (TMP / "listing" / "universe.json").write_text(json.dumps(uni))


def model_quality(leak):
    synth(leak)
    p, dense = build(6, None)
    refits = mdl.months("2022-01", "2022-12")
    out = {}
    for kind, fam in (("ts", "gbm"), ("ts", "lin"), ("xs", "gbm"), ("xs", "lin")):
        Z = mdl.xs_zscore(p, [c for c in p.columns if c.startswith(("r_", "fund", "vol"))]).to_numpy() \
            if (kind, fam) == ("xs", "lin") else None
        pred, _, infos = mdl.walk_forward(p, kind, fam, 6, refits, Z=Z)
        ok = ~np.isnan(pred)
        if kind == "ts":
            from sklearn.metrics import roc_auc_score
            out[f"{kind}-{fam}"] = float(roc_auc_score(p.loc[ok, "up"], pred[ok]))
        else:
            out[f"{kind}-{fam}"] = mdl.daily_ic(p.loc[ok, "t"].to_numpy(), pred[ok], p.loc[ok, "y"].to_numpy())
    return out, p


def main():
    q0, p = model_quality(leak=False)
    check("no look-ahead (random walk: AUC within 0.47-0.53, IC within -0.05..0.05)",
          all(0.47 <= q0[k] <= 0.53 for k in q0 if k.startswith("ts")) and
          all(-0.05 <= q0[k] <= 0.05 for k in q0 if k.startswith("xs")), q0)
    # the purge: rebuild the training mask the way walk_forward does and check the gap
    t = p["t"].to_numpy()
    worst = -10**15
    for m in mdl.months("2022-01", "2022-12"):
        t0 = mdl.month_ms(m)
        tr = (t >= mdl.TRAIN_START) & (t + 6 * mdl.H4_MS + mdl.DAY_MS <= t0)
        worst = max(worst, int((t[tr].max() + 6 * mdl.H4_MS) - t0))
    check("purge and embargo (latest training label ends >= 1 day before the refit)",
          worst <= -mdl.DAY_MS, {"latest_label_end_minus_refit_hours": worst / 3.6e6})
    q1, _ = model_quality(leak=True)
    check("positive control (a planted signal is found: AUC > 0.6, IC > 0.1)",
          all(q1[k] > 0.6 for k in q1 if k.startswith("ts")) and all(q1[k] > 0.1 for k in q1 if k.startswith("xs")),
          q1)
    # simulator: costs, funding sign, the lag
    W = np.array([[1.0, 0.0], [1.0, 0.0], [0.0, 0.0], [0.0, -1.0]])
    R = np.array([[0.10, 0.0], [-0.05, 0.0], [0.20, 0.0], [0.0, -0.10]])
    F = np.array([[0.001, 0.0], [0.001, 0.0], [0.0, 0.0], [0.0, 0.002]])
    C = np.full((4, 2), 0.001)
    ret, turn, cst, fnd = bt.simulate(W, R, F, C)
    exp0 = 0.10 - 0.001 - 0.001
    x1 = 1.1 / (1 + exp0)
    exp1 = -0.05 - 0.001 - abs(1 - x1) * 0.001
    x2 = 0.95 / (1 + exp1)
    exp2 = -x2 * 0.001  # sell everything; step 2's +20% is not earned (flat)
    exp3 = 0.10 + 0.002 - 0.001  # short earns the fall and receives funding
    check("costs, funding sign and lag in the simulator", np.allclose(ret, [exp0, exp1, exp2, exp3]),
          {"got": ret.round(6).tolist(), "expected": np.round([exp0, exp1, exp2, exp3], 6).tolist()})
    rng = np.random.default_rng(1)
    sig = (rng.random(500) < 0.5).astype(int)
    sig = np.repeat(sig, rng.integers(1, 6, 500))[:800]
    paths = bt.spell_shuffle(sig, rng, 200)
    sw = lambda s: int(np.sum(np.abs(np.diff(s))))  # noqa: E731
    check("spell shuffle keeps time in market and switches",
          all(paths[i].sum() == sig.sum() and sw(paths[i]) == sw(sig) and paths[i][0] == sig[0] for i in range(200)),
          {"time_in": int(sig.sum()), "switches": sw(sig)})
    n_t, S = 300, 20
    member = np.ones((n_t, S), bool)
    score = rng.normal(size=(n_t, S))
    score = np.cumsum(score, axis=0)  # slow-moving scores: partial turnover
    Wm = bt.xs_weights(score, member, [f"S{i:02d}" for i in range(S)])
    Rz = np.zeros((n_t, S))
    Cz = np.full((n_t, S), 0.001)
    rm, tm, cm, _ = bt.simulate(Wm, Rz, Rz, Cz)
    pr = bt.xs_random_paths(Wm, member, Rz, Rz, Cz, rng, 50)
    check("random portfolios keep the model's turnover (zero returns: equal costs)",
          np.allclose(np.log1p(pr).sum(1), np.log1p(rm).sum()), {"model_cost": float(cm.sum())})
    ps = [bt.block_bootstrap(rng.normal(0, 1, 800), n_boot=2000, seed=s)[1] for s in range(40)]
    pe = bt.block_bootstrap(rng.normal(0.3, 1, 800), n_boot=2000)[1]
    check("bootstrap: noise gives spread-out P, a clear edge a tiny P",
          0.25 <= float(np.mean(ps)) <= 0.75 and pe < 0.001, {"mean_P_noise": float(np.mean(ps)), "P_edge": pe})
    (HERE / "selftest.json").write_text(json.dumps(RES, indent=1))
    print("all passed" if all(v["ok"] for v in RES.values()) else "SOME FAILED")


if __name__ == "__main__":
    main()
