"""x-stop: is there a forecastable right tail, during the buyback or AFTER the agent stops? At one decision time a
boosted model, fitted on earlier weeks only, forecasts the move to a later time; the realised move by forecast
tenth. Then the shapes on offer: fixed rules with (nearly) the same mean and very different spreads."""
import lightgbm as lgb
import numpy as np

import xstop as S
from xpanel import build

d = build()
X, fill, px, known = d["X"], d["fill"], d["px"], d["known"]
for s0, s1 in ((330, 630), (330, 898), (300, 898), (30, 300), (30, 898)):
    k0, k1 = S.k_of(s0), S.k_of(s1)
    P, Y = [], []
    for w in S.folds(d):
        tr, te = S.split(d, w)
        tr, te = tr[known[tr, k0]], te[known[te, k0]]
        ytr = fill[tr, k1] / px[tr, k0] - 1
        m = lgb.LGBMRegressor(n_estimators=80, learning_rate=0.05, num_leaves=6, min_child_samples=40,
                              subsample=0.8, subsample_freq=1, colsample_bytree=0.8, reg_lambda=5.0, n_jobs=1,
                              verbose=-1, random_state=3).fit(X[tr, k0], np.clip(ytr, -1, 2))
        P.append(m.predict(X[te, k0]))
        Y.append(fill[te, k1] / px[te, k0] - 1)
    p, y = np.concatenate(P), np.concatenate(Y)
    b = np.digitize(p, np.quantile(p, np.arange(0.1, 1.0, 0.1)))
    print(f"g+{s0} -> g+{s1}: all {100 * y.mean():+.1f}% (median {100 * np.median(y):+.1f}); by forecast tenth, "
          "mean: " + " ".join(f"{100 * y[b == i].mean():+.0f}" for i in range(10)) + " | median: "
          + " ".join(f"{100 * np.median(y[b == i]):+.0f}" for i in range(10))
          + f" | top tenth: up {np.mean(y[b == 9] > 0):.0%}, 2x+ {np.mean(y[b == 9] > 1):.0%}", flush=True)

print("\nthe shapes on offer (fixed rules, nothing fitted; the 8 fold weeks, all buys; paired with today's hybrid)")
rows_all = np.array([m["row"] for m in d["meta"] if m["pool"]])
k30, k300 = S.k_of(30), S.k_of(300)
h = S.hybrid_tau(d, rows_all)
shapes = {
    "today's hybrid (panel)": h,
    "sell all at g+30": np.full(len(rows_all), k30),
    "hold all to g+300": np.full(len(rows_all), k300),
    "hold all to g+240": np.full(len(rows_all), S.k_of(240)),
    "reverse hybrid (sell 1.2x+ at g+30, rest g+300)": S.hybrid_tau(d, rows_all, bar=0.0, pop=1.2),
    "half at g+30, half at g+300": [((0.5, k30), (0.5, k300))] * len(rows_all),
    "hybrid, a quarter of each held coin kept to g+898": [((1.0, int(t)),) if t == k30 else ((0.75, int(t)), (0.25, S.K - 1)) for t in h],
}
for name, tau in shapes.items():
    taus = dict(zip(rows_all.tolist(), tau if isinstance(tau, list) else tau.tolist()))
    rr = S.rets(d, taus)
    sc = S.score(rr)
    r = np.array([x["ret"] for x in rr])
    top = np.sort(r)[-max(1, len(r) // 100):].sum()
    print(f"  {name}: mean {r.mean():+.2f}, gain {sc['gain']:+.2f} (90% {sc['lo']:+.2f} to {sc['hi']:+.2f}), folds+ "
          f"{sc['folds_pos']}/8, median {np.median(r):+.1f}, wins {np.mean(r > 0):.0%}, wins of +50 or more "
          f"{np.mean(r >= 50):.1%}, +100 or more {np.mean(r >= 100):.1%}, 95th pct {np.quantile(r, .95):+.0f}, "
          f"sd {r.std():.0f}, top 1% of trades bring {top / 100:+.1f} of {r.sum() / 100:+.1f} stakes")
