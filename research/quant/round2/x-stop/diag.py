"""x-stop diagnostics: (1) the in-sample ceiling of each method (fitted and scored on the same 8 weeks: an optimist's
bound, not a result), (2) the fitted value function and sell boundary in plain numbers, (3) a martingale test: can
the state forecast the pool's next move at all, out of sample."""
import sys

import numpy as np

import xstop as S
from xpanel import FEATS, GRID, K, build

d = build()
what = sys.argv[1:] or ["ceiling", "boundary", "martingale"]
allrows = np.array([m["row"] for m in d["meta"] if m["pool"]])
fw = S.folds(d)
inrows = np.array([m["row"] for m in d["meta"] if m["pool"] and m["week"] in set(fw)])

if "ceiling" in what:
    print("IN-SAMPLE ceilings (fit and scored on the same weeks; not counted as variants, never a result)")
    for name, fit, app, kw in (
            ("dp_price", S.dp_fit, S.dp_apply, {}),
            ("dp_price_agent_mom", S.dp_fit, S.dp_apply, dict(use_agent=True, use_mom=True)),
            ("lsm_ridge_small", S.lsm_fit, S.lsm_apply, dict(model="ridge", basis="small")),
            ("lsm_gbm", S.lsm_fit, S.lsm_apply, dict(model="gbm", win=4, step=3))):
        f = fit(d, inrows, **kw)
        taus = dict(zip(inrows.tolist(), app(d, inrows, f).tolist()))
        print("  " + S.line(name + " IN-SAMPLE", S.score(S.rets(d, taus))), flush=True)
    ent = np.array([m["entry_px"] for m in d["meta"] if m["pool"]])
    ref = np.array([m["ref"] for m in d["meta"] if m["pool"]])
    best = max(((S.net(ent[inrows], d["fill"][inrows, S.hybrid_tau(d, inrows, j, b, s)]).mean(), j, b, s)
                for j in (15.0, 30.0, 60.0) for b in (0.9, 1.0, 1.1, 1.2, 1.3, 1.4)
                for s in (180.0, 240.0, 300.0, 330.0)))
    print(f"  best hybrid in sample: judge g+{best[1]:.0f}, bar {best[2]}, sale g+{best[3]:.0f}: "
          f"{best[0] - ref[inrows].mean():+.2f} a pool row over today's")

if "boundary" in what:
    f = S.dp_fit(d, allrows, tstep=3)
    names = ["<0.5"] + [f"{np.exp(a):.2f}-{np.exp(b):.2f}" for a, b in zip(S.LX_EDGES[:-1], S.LX_EDGES[1:])] + [
        ">3.5"]
    cell, nb = S._cell(d, allrows, False)
    print("\nDP on (time, price/G), fitted on all 48 days: what waiting 15 s and then following the best policy is "
          "worth over selling now, in % of the price now (negative: sell, marked S); /n = coins in the cell")
    print("    s   " + " ".join(f"{x:>10}" for x in names))
    for k in sorted(f["pol"]):
        if GRID[k] not in (5.0, 20.0, 35.0, 65.0, 95.0, 125.0, 155.0, 185.0, 215.0, 245.0, 275.0, 290.0, 305.0,
                           320.0, 335.0, 350.0, 365.0, 425.0, 545.0, 665.0, 785.0):
            continue
        row = []
        for b in range(nb):
            n = int((cell[:, k] == b).sum())
            v = f["adv"][k][b] * 100
            row.append(f"{'S' if f['pol'][k][b] else ' '}{v:+5.1f}/{n:<4d}")
        print(f"  {GRID[k]:>4.0f} " + " ".join(row))
    # the plain sell boundary: the share of coins the DP would sell at each time
    tau = S.dp_apply(d, allrows, f)
    print("  DP sale times (all-data fit), deciles:", np.quantile(GRID[tau], np.arange(0.1, 1.0, 0.1)))

if "martingale" in what:
    import lightgbm as lgb

    print("\nMARTINGALE TEST: a boosted model forecasts fill(t+h)/price(t)-1 from the state, fitted on earlier weeks "
          "only; out-of-sample R2 and the realised move by forecast fifth")
    Xall, fill, px, known = d["X"], d["fill"], d["px"], d["known"]
    for lo, hi, h in ((30, 200, 30), (30, 200, 120), (30, 120, 180), (200, 320, 30), (300, 420, 60)):
        ks = [k for k in range(K) if lo <= GRID[k] <= hi and (GRID[k] - lo) % 15 == 0]
        hk = int(h / 5)
        preds, ys, wk = [], [], []
        for w in fw:
            tr, te = S.split(d, w)

            def stack(rows):
                X = np.concatenate([Xall[rows, k] for k in ks])
                y = np.concatenate([fill[rows, min(k + hk, K - 1)] / px[rows, k] - 1 for k in ks])
                m = np.concatenate([known[rows, k] for k in ks])
                return X[m], y[m]
            Xtr, ytr = stack(tr)
            Xte, yte = stack(te)
            mdl = lgb.LGBMRegressor(n_estimators=80, learning_rate=0.05, num_leaves=8, min_child_samples=200,
                                    subsample=0.8, subsample_freq=1, colsample_bytree=0.8, reg_lambda=5.0,
                                    n_jobs=1, verbose=-1, random_state=3).fit(Xtr, np.clip(ytr, -1, 1))
            preds.append(mdl.predict(Xte))
            ys.append(yte)
        p, y = np.concatenate(preds), np.concatenate(ys)
        r2 = 1 - np.sum((y - p) ** 2) / np.sum((y - y.mean()) ** 2)
        yc = np.clip(y, -1, 1)
        r2c = 1 - np.sum((yc - p) ** 2) / np.sum((yc - yc.mean()) ** 2)
        q = np.quantile(p, [0.2, 0.4, 0.6, 0.8])
        b = np.digitize(p, q)
        print(f"  decisions g+{lo}-{hi}, horizon {h} s: R2 {r2:+.4f} (targets clipped at +-100%: {r2c:+.4f}); "
              "realised mean move % by forecast fifth (low to high): "
              + " ".join(f"{100 * y[b == i].mean():+.1f}" for i in range(5))
              + " | medians " + " ".join(f"{100 * np.median(y[b == i]):+.1f}" for i in range(5)), flush=True)
        if h == 120:
            imp = sorted(zip(mdl.feature_importances_, FEATS), reverse=True)[:8]
            print("     last fold's most-used state:", ", ".join(f"{n}" for _, n in imp))
