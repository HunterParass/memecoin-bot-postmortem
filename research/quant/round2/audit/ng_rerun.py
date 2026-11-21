"""r2-nevergrad's graduation-model filters re-run with r2-audit's own code (their feature table is the input; its tape
and cross-coin columns were checked in ng_xcheck.py / feats.py, the wallet columns are spot-checked here).

A. w_buyers, w_holders, w_top1, w_top10, w_whale_n for 25 random eligible buys rebuilt from qlab.wallets (ts <= D-1).
B. My own walk-forward: per fold, a LightGBM on the eligible buys of earlier weeks whose trades closed before the
   fold (purged), label = never graduated (qlab's grad), skip the fold's buys scored above the training scores'
   1 - q quantile. Scored with nulls.lift (the amended bar).
C. The shuffle null: ret, ret_look and the label shuffled within each day, B re-run.

python ng_rerun.py check | wf PREFIXES Q [NULL_N]     e.g.  wf t_,w_ 0.3 30
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import bar  # noqa: E402
import nulls  # noqa: E402

qlab = bar.qlab
NG = Path("/home/user/ClaudeBot/.claude/worktrees/agent-ad820b8dbe7cc7ab9/research/quant/round2/nevergrad/cache")


def check(seed=9):
    fa = pd.read_parquet(NG / "feats_all.parquet")
    e = fa[fa["eligible"]].reset_index(drop=True)
    rng = np.random.default_rng(seed)
    c = qlab.con()
    bad = 0
    for r in e.iloc[rng.choice(len(e), 25, replace=False)].itertuples():
        w = qlab.wallets(r.day, [r.mint], c=c)
        w = w[w["ts"] <= float(r.D) - 1]
        if not len(w):
            continue
        sgn = np.where(w["is_buy"], 1.0, -1.0)
        net = (w.assign(n=sgn * w["tok"]).groupby("wallet")["n"].sum()).clip(lower=0)
        held = net.sum()
        px = float(w["px"].iloc[-1])
        srt = np.sort(net.to_numpy())[::-1]
        mine = {"w_buyers": w.loc[w["is_buy"], "wallet"].nunique(), "w_top1": srt[0] / held,
                "w_top10": srt[:10].sum() / held, "w_whale_n": int((net * px >= 3).sum()),
                "w_holders": int((net > 1e-6 * held).sum())}
        ok = all(np.isclose(v, getattr(r, k)) for k, v in mine.items())
        bad += not ok
        print(f"  {r.mint[:8]} {r.day}: " + " ".join(f"{k} {v:.4g}/{getattr(r, k):.4g}" for k, v in mine.items())
              + ("" if ok else "  DIFF"))
    print(f"{bad} differ")


def walk(X, y, ret_mask_train, wk, q, seeds=3):
    import lightgbm as lgb

    skip = np.zeros(len(y), bool)
    for w in bar.FOLDS:
        tr = ret_mask_train[w]
        te = wk == w
        s_tr = np.zeros(tr.sum())
        s_te = np.zeros(te.sum())
        for sd in range(seeds):
            m = lgb.LGBMClassifier(n_estimators=200, learning_rate=0.03, num_leaves=4, max_depth=2,
                                   min_child_samples=50, reg_lambda=5.0, colsample_bytree=0.8, subsample=0.8,
                                   subsample_freq=1, random_state=100 + sd, verbose=-1, n_jobs=2)
            m.fit(X[tr], y[tr])
            s_tr += m.predict_proba(X[tr])[:, 1]
            s_te += m.predict_proba(X[te])[:, 1]
        skip[te] = s_te > np.quantile(s_tr, 1 - q)
    return skip


def wf(prefixes: str, q: float, nnull: int = 0):
    fa = pd.read_parquet(NG / "feats_all.parquet")
    b = bar.base()
    cols = [c for c in fa.columns if c.startswith(tuple(prefixes.split(",")))]
    x = b[["mint", "day", "week", "ret", "ret_look", "grad", "exit_ts"]].merge(
        fa[["mint", "day"] + cols], on=["mint", "day"], how="left").reset_index(drop=True)
    X = x[cols].to_numpy(float)
    y = (~x["grad"].astype(bool)).astype(int).to_numpy()
    wk = x["week"].to_numpy()
    ex = x["exit_ts"].fillna(np.inf).to_numpy(float)
    trm = {w: (wk < w) & (ex < pd.Timestamp(w, tz="UTC").timestamp()) for w in bar.FOLDS}
    skip = walk(X, y, trm, wk, q)
    keep = {(m, d): not s for m, d, s, w in zip(x["mint"], x["day"], skip, wk)}
    out = {}
    for col in ("ret", "ret_look"):
        out[col] = nulls.lift(keep, b, col, perms=300)
        print(f"{prefixes} q{q}: {len(cols)} features;", nulls.lline(out[col]), flush=True)
    if nnull:
        rng = np.random.default_rng(3)
        groups = [np.nonzero(x["day"].to_numpy() == d)[0] for d in sorted(set(x["day"]))]
        r, rl = x["ret"].to_numpy(float), x["ret_look"].to_numpy(float)
        infold = np.isin(wk, bar.FOLDS)
        null = []
        for k in range(nnull):
            perm = np.arange(len(x))
            for g in groups:
                perm[g] = g[rng.permutation(len(g))]
            sk = walk(X, y[perm], trm, wk, q)
            rs = r[perm]
            m = infold & ~np.isnan(rs)
            null.append(rs[m & ~sk].mean() - rs[m].mean())
            if k % 10 == 9:
                print(f"  null {k + 1}: mean {np.mean(null):+.2f} p95 {np.quantile(null, .95):+.2f}", flush=True)
        null = np.array(null)
        print(f"null ({nnull} within-day shuffles, my walk-forward re-run): mean {null.mean():+.2f}, sd "
              f"{null.std():+.2f}, p95 {np.quantile(null, .95):+.2f}, max {null.max():+.2f}; share >= real "
              f"{(null >= out['ret']['lift']).mean():.3f}")


if __name__ == "__main__":
    if sys.argv[1] == "check":
        check()
    else:
        wf(sys.argv[2], float(sys.argv[3]), int(sys.argv[4]) if len(sys.argv) > 4 else 0)
