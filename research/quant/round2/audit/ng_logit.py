"""r2-nevergrad's logistic filter (never graduates, wallet features, trained on earlier weeks' eligible buys, skip the
top q of the training scores) re-run with r2-audit's own code, and its shuffle null.

Mine differs from theirs on purpose in two places, to see whether the number depends on them:
- the training rows are purged (an earlier week's buy counts only if its trade closed before the fold starts);
- `--scale z`: winsorized (1-99%) z-scores instead of their median/IQR scaling clipped at +-3 (`--scale iqr`).
The label is qlab's grad on the eligible buys (theirs: the same `dead` there).

python ng_logit.py PREFIXES Q [--scale iqr|z] [--null N] [--pop elig|looks]
"""

from __future__ import annotations

import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import bar  # noqa: E402
import nulls  # noqa: E402

warnings.filterwarnings("ignore")
NG = Path("/home/user/ClaudeBot/.claude/worktrees/agent-ad820b8dbe7cc7ab9/research/quant/round2/nevergrad/cache")


def scaler(X, how):
    if how == "iqr":
        med = np.nanmedian(X, 0)
        med = np.where(np.isnan(med), 0, med)
        Xf = np.where(np.isnan(X), med, X)
        lo, hi = np.quantile(Xf, .25, 0), np.quantile(Xf, .75, 0)
        iqr = np.where(hi - lo > 0, hi - lo, 1.0)
        return lambda Z: np.clip((np.where(np.isnan(Z), med, Z) - med) / iqr, -3, 3)
    lo, hi = np.nanquantile(X, .01, 0), np.nanquantile(X, .99, 0)
    Xc = np.clip(X, lo, hi)
    mu, sd = np.nanmean(Xc, 0), np.nanstd(Xc, 0)
    mu = np.where(np.isnan(mu), 0, mu)
    sd = np.where((sd > 0) & np.isfinite(sd), sd, 1.0)
    return lambda Z: np.where(np.isnan(Z), 0.0, (np.clip(Z, lo, hi) - mu) / sd)


def newton(Z, y, C=0.05, iters=25):
    """L2 logistic (sklearn's loss at this C, intercept unpenalized) by Newton steps; my own, checked against
    sklearn on the real labels in main()."""
    n, k = Z.shape
    Zb = np.hstack([Z, np.ones((n, 1))])
    w = np.zeros(k + 1)
    pen = np.r_[np.full(k, 1.0 / C), 0.0]
    for _ in range(iters):
        p = 1 / (1 + np.exp(-(Zb @ w)))
        g = Zb.T @ (p - y) + pen * w
        H = (Zb * (p * (1 - p))[:, None]).T @ Zb + np.diag(pen + 1e-9)
        step = np.linalg.solve(H, g)
        w -= step
        if np.abs(step).max() < 1e-8:
            break
    return w


_PRE: dict = {}


def walk(X, y, trm, te_of, q, how, engine="newton"):
    skip = {}
    for w in bar.FOLDS:
        tr = trm[w]
        key = (w, how)
        if key not in _PRE:                          # the scaling uses no label: fixed across shuffles
            sc = scaler(X[tr], how)
            _PRE[key] = (sc(X[tr]), sc(X[tr & ELIG]), sc(X[te_of[w]]))
        Ztr, Ze, Zte = _PRE[key]
        if engine == "sklearn":
            from sklearn.linear_model import LogisticRegression

            m = LogisticRegression(C=0.05, max_iter=2000, tol=1e-8).fit(Ztr, y[tr])
            s_tr, s_te = m.decision_function(Ze), m.decision_function(Zte)
        else:
            wt = newton(Ztr, y[tr].astype(float))
            s_tr, s_te = Ze @ wt[:-1], Zte @ wt[:-1]
        skip[w] = (s_te > np.quantile(s_tr, 1 - q)) | FARM.get(w, False)
    return skip


FARM: dict = {}     # --or-farm: candidate B's farmer flag per fold (label-free, fixed across shuffles)


def main():
    global ELIG
    a = sys.argv[1:]
    pre, q = tuple(a[0].split(",")), float(a[1])
    how = a[a.index("--scale") + 1] if "--scale" in a else "iqr"
    nnull = int(a[a.index("--null") + 1]) if "--null" in a else 0
    popn = a[a.index("--pop") + 1] if "--pop" in a else "elig"
    if "--folds" in a:                               # score (and null) only the first N folds, e.g. 4: before Sep 14
        bar.FOLDS[:] = bar.FOLDS[:int(a[a.index("--folds") + 1])]
    fa = pd.read_parquet(NG / "feats_all.parquet")
    if "--xtable" in a:                              # x_ columns from another table (fix_reg.py's rebuilds)
        xt = pd.read_parquet(HERE / "cache" / a[a.index("--xtable") + 1])
        fa = fa[[c for c in fa.columns if not c.startswith("x_")]].merge(xt, on=["mint", "day"], how="left")
    cols = [c for c in fa.columns if c.startswith(pre)]
    if "--exclude" in a:                             # feature-name prefixes to leave out
        ex = tuple(a[a.index("--exclude") + 1].split(","))
        cols = [c for c in cols if not c.startswith(ex)]
    b = bar.base()
    lab = b[["mint", "day", "week", "ret", "ret_look", "grad", "exit_ts"]].copy()
    lab["eligible"] = True
    x = fa[["mint", "day", "eligible", "dead", "D", "standard"] + cols].merge(lab, on=["mint", "day", "eligible"],
                                                                             how="left")
    if popn == "elig":
        x = x[x["eligible"]]
    elif popn == "looks":                            # theirs (ng_models.pop): standard curves only
        x = x[x["standard"].astype(bool)]
    x = x.reset_index(drop=True)
    x["week"] = [bar.qlab.week_of(d) for d in x["day"]]
    ELIG = x["eligible"].to_numpy(bool)
    target = a[a.index("--target") + 1] if "--target" in a else "dead"
    if target == "dead":
        y = np.where(ELIG, (~x["grad"].astype("boolean").fillna(False)).astype(int), x["dead"]).astype(int)
    else:                                            # my own labels (ng_fast.py), not theirs
        lab2 = pd.read_parquet(HERE / "cache" / "my_labels.parquet")
        x = x.merge(lab2, on=["mint", "day"], how="left")
        y = x[f"my_{target}"].fillna(False).astype(int).to_numpy()
    X = x[cols].to_numpy(float)
    wk = x["week"].to_numpy()
    # an eligible buy's outcome is known at exit_ts; another look's at D + 2 h 5 min
    known = np.where(ELIG, x["exit_ts"].fillna(np.inf), x["D"] + 7500.0)
    trm = {w: (wk < w) & (known < pd.Timestamp(w, tz="UTC").timestamp()) for w in bar.FOLDS}
    te_of = {w: (wk == w) & ELIG for w in bar.FOLDS}
    if "--or-farm" in a:                             # B: skip too when f_farm_held > the training 80th percentile
        ff = pd.read_parquet(NG / "farm_feats.parquet")[["mint", "day", "f_farm_held"]]
        v = x[["mint", "day"]].merge(ff, on=["mint", "day"], how="left")["f_farm_held"].to_numpy(float)
        for w in bar.FOLDS:
            thr = np.nanquantile(v[trm[w] & ELIG], 0.8)
            vt = v[te_of[w]]
            FARM[w] = np.where(np.isfinite(vt), vt > thr, False)
        a[0] = a[0] + ",farm"
    sk = walk(X, y, trm, te_of, q, how)
    sk2 = walk(X, y, trm, te_of, q, how, engine="sklearn")
    print("my Newton fit vs sklearn: skip flags agree on",
          f"{np.mean(np.concatenate([sk[w] == sk2[w] for w in bar.FOLDS])):.2%} of the fold buys", flush=True)
    flag = np.zeros(len(x), bool)
    for w in bar.FOLDS:
        flag[te_of[w]] = sk[w]
    keep = {(m, d): not s for m, d, s, e in zip(x["mint"], x["day"], flag, ELIG) if e}
    tag = f"{a[0].replace(',', '')}_{popn}_{target}_q{int(q * 100)}_{how}_f{len(bar.FOLDS)}_x{len(cols)}_s"
    pd.DataFrame([(m, d, k) for (m, d), k in keep.items()], columns=["mint", "day", "keep"]).to_parquet(
        HERE / "cache" / f"keep_{tag}.parquet", index=False)
    real = {}
    for col in ("ret", "ret_look"):
        real[col] = nulls.lift(keep, b, col, perms=300)
        print(f"{a[0]} q{q} scale {how} pop {popn}: {len(cols)} features;", nulls.lline(real[col]), flush=True)
    if not nnull:
        return
    rng = np.random.default_rng(17)
    kind = np.where(ELIG, 0, 1)
    groups = {}
    for i, (d, k) in enumerate(zip(x["day"], kind)):
        groups.setdefault((d, k), []).append(i)
    groups = [np.array(v) for v in groups.values() if len(v) > 1]
    r, rl = x["ret"].to_numpy(float), x["ret_look"].to_numpy(float)
    null = []
    for k in range(nnull):
        perm = np.arange(len(x))
        for g in groups:
            perm[g] = g[rng.permutation(len(g))]
        s = walk(X, y[perm], trm, te_of, q, how)
        fl = np.zeros(len(x), bool)
        for w in bar.FOLDS:
            fl[te_of[w]] = s[w]
        m = np.isin(wk, bar.FOLDS) & ELIG
        rs, rls = r[perm], rl[perm]
        ok, okl = m & ~np.isnan(rs), m & ~np.isnan(rls)
        null.append((rs[ok & ~fl].mean() - rs[ok].mean(), rls[okl & ~fl].mean() - rls[okl].mean()))
        if k % 50 == 49:
            z = np.array(null)
            print(f"  null {k + 1}: mean {z.mean(0).round(2)} p95 {np.quantile(z, .95, 0).round(2)}", flush=True)
    z = np.array(null)
    p1 = ((z[:, 0] >= real["ret"]["lift"]).sum() + 1) / (nnull + 1)
    p2 = ((z[:, 1] >= real["ret_look"]["lift"]).sum() + 1) / (nnull + 1)
    print(f"null ({nnull} within-day shuffles, my procedure re-run): ret mean {z[:, 0].mean():+.2f} sd "
          f"{z[:, 0].std():.2f} p95 {np.quantile(z[:, 0], .95):+.2f} max {z[:, 0].max():+.2f}; p {p1:.4f} | ret_look "
          f"mean {z[:, 1].mean():+.2f} p95 {np.quantile(z[:, 1], .95):+.2f}; p {p2:.4f}; z-score ret "
          f"{(real['ret']['lift'] - z[:, 0].mean()) / z[:, 0].std():.2f}", flush=True)


if __name__ == "__main__":
    main()
