"""x-entry: the entry as an optimal-stopping problem, solved by least-squares Monte Carlo (Longstaff-Schwartz) on the
real paths, walk-forward.

At each decision scan k (after the look), the bot either buys now (it gets ret_k, which it can't see: it is the
future) or waits for the next decision scan (it gets the value of acting well from there on; 0 if the curve completes
first). Backwards from the deadline, the realized continuation value Y_k (following the fitted policy from k+1 on)
minus ret_k is regressed on what the bot sees at k; the bot waits where the fitted difference is above the margin.
The deadline either forces a buy ('buy') or allows none ('skip': buy only if the fitted value of buying is above 0).
Each fold is fitted on the weeks before it only.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

import xpol

DEC = [0, 1, 2, 3, 4, 6, 9, 12, 18, 24, 36, 60]
FEATS = ["x", "dd", "rise", "mom10", "mom30", "mom60", "mom180", "net10", "net30", "net60", "net180", "n10", "n30",
         "n60", "maxsell30", "buyshare30", "eta", "t85", "age", "x0", "k", "sell30", "buy30"]
LOGF = {"eta", "t85", "age", "n10", "n30", "n60"}
CLIP = 100.0


def design(df: pd.DataFrame, stats=None):
    X = df[FEATS].astype(float).copy()
    for f in LOGF:
        X[f] = np.log1p(X[f].clip(lower=0))
    if stats is None:
        lo, hi = X.quantile(0.01), X.quantile(0.99)
        X = X.clip(lo, hi, axis=1)
        mu, sd = X.mean(), X.std().replace(0, 1)
        stats = (lo, hi, mu, sd)
    lo, hi, mu, sd = stats
    X = ((X.clip(lo, hi, axis=1) - mu) / sd).fillna(0.0)
    return X.to_numpy(), stats


class Ridge:
    def __init__(self, lam=10.0, kind="ridge"):
        self.lam, self.kind = lam, kind

    def fit(self, X, y):
        if self.kind == "gbm":
            import lightgbm as lgb

            self.m = lgb.LGBMRegressor(n_estimators=150, learning_rate=0.03, num_leaves=7, min_child_samples=150,
                                       subsample=0.8, subsample_freq=1, colsample_bytree=0.8, verbose=-1, n_jobs=2)
            self.m.fit(X, y)
            return self
        Xa = np.c_[np.ones(len(X)), X]
        A = Xa.T @ Xa + self.lam * np.diag([0] + [1] * X.shape[1])
        self.b = np.linalg.solve(A, Xa.T @ y)
        return self

    def predict(self, X):
        if self.kind == "gbm":
            return self.m.predict(X)
        return np.c_[np.ones(len(X)), X] @ self.b


def panel(st: pd.DataFrame, dec=DEC):
    """The decision scans only, one row per (coin, k), with the realized ret_k (0 if missed; NaN if unpriced)."""
    p = st[st["k"].isin(dec)].copy()
    p["r"] = np.where(p["missed"], 0.0, p["ret"])
    return p


def fit(pn: pd.DataFrame, k_h: int, fallback: str, kind: str = "ridge", lam: float = 10.0, margin: float = 0.0):
    """Backward induction on the training panel; returns the per-k models and the feature stats."""
    dec = [k for k in DEC if k <= k_h]
    X, stats = design(pn)
    pn = pn.assign(_i=np.arange(len(pn)))
    by_k = {k: g for k, g in pn.groupby("k")}
    V = {}          # ci -> realized value from the current k on
    models = {}
    last = dec[-1]
    g = by_k.get(last)
    if g is not None:
        r = g["r"].to_numpy()
        if fallback == "buy":
            V = dict(zip(g["ci"], r))
        else:
            m = Ridge(lam, kind).fit(X[g["_i"]], np.clip(r, -CLIP, CLIP))
            models[last] = m
            buy = m.predict(X[g["_i"]]) > 0
            V = dict(zip(g["ci"], np.where(buy, r, 0.0)))
    for k in reversed(dec[:-1]):
        g = by_k.get(k)
        if g is None:
            continue
        r = g["r"].to_numpy()
        # continuation: the coin's value from the next decision scan (0 if it has no row there: it completed)
        Y = np.array([V.get(ci, 0.0) for ci in g["ci"]])
        ok = ~np.isnan(r) & ~np.isnan(Y)
        m = Ridge(lam, kind).fit(X[g["_i"]][ok], np.clip(Y[ok] - r[ok], -CLIP, CLIP))
        models[k] = m
        wait = m.predict(X[g["_i"]]) > margin
        V = dict(zip(g["ci"], np.where(wait, Y, r)))
    return models, stats, dec


def play(pn: pd.DataFrame, models, stats, dec, fallback: str, margin: float = 0.0, ct_index=None):
    """Plays the fitted policy on a panel: per coin, the first decision scan where the bot buys."""
    X, _ = design(pn, stats)
    pn = pn.assign(_i=np.arange(len(pn)))
    choice = {}
    for k in dec:
        g = pn[(pn["k"] == k) & ~pn["ci"].isin(choice)]
        if not len(g):
            continue
        if k == dec[-1]:
            if fallback == "buy":
                buy = np.ones(len(g), bool)
            else:
                buy = models[k].predict(X[g["_i"]]) > 0
        else:
            buy = models[k].predict(X[g["_i"]]) <= margin
        for ci, b, r, kk in zip(g["ci"], buy, g["r"], g["k"]):
            if b:
                choice[ci] = (kk, r)
            elif k == dec[-1]:
                choice[ci] = (None, 0.0)
    out = pd.DataFrame(index=ct_index)
    out["k"] = pd.Series({ci: v[0] for ci, v in choice.items()})
    out["pol"] = pd.Series({ci: v[1] for ci, v in choice.items()})
    out["pol"] = out["pol"].fillna(0.0)          # never decided: the curve completed between decision scans
    out["bought"] = out["k"].notna() & (out["pol"] != 0)
    return out


def walk(ct, st, k_h=24, fallback="buy", kind="ridge", lam=10.0, margin=0.0):
    pn = panel(st)
    pn = pn[pn["k"] <= k_h]
    pn["week"] = pn["ci"].map(ct["week"])
    pol = pd.Series(np.nan, index=ct.index)
    bought = pd.Series(False, index=ct.index)
    kch = pd.Series(np.nan, index=ct.index)
    waits = {}
    for w in xpol.FOLDS:
        tr = pn[(pn["week"] < w) & pn["r"].notna()]
        te = pn[pn["week"] == w]
        models, stats, dec = fit(tr, k_h, fallback, kind, lam, margin)
        idx = ct.index[ct["week"] == w]
        o = play(te, models, stats, dec, fallback, margin, idx)
        pol[idx] = o["pol"].reindex(idx).fillna(0.0)
        bought[idx] = o["bought"].reindex(idx).fillna(False)
        kch[idx] = o["k"].reindex(idx)
        waits[w] = float((o["k"].fillna(-1) != 0).mean())
    walk.k = kch
    return pol, bought, waits
