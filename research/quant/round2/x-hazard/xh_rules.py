"""x-hazard: the rule families. Each returns an alarm on every panel row (P.df order); the first alarm on a buy
sells it. All statistics at a row use only that row's features (data up to its decision time) and earlier rows of
the same buy.

Families:
  insider   the largest holders at the buy have sold a share of their bags (Ideas #179's alarm, on trades)
  cusum     CUSUM on the curve's net flow (SOL) or on the sell-minus-buy count, 5 s steps
  bocpd     Bayesian online changepoint detection (Adams & MacKay 2007) on the 5 s net flow: alarm when a change
            is likely in the last 30 s and the new regime's mean is selling
  hazard    a discrete-time hazard / landmark model of death, refitted on earlier weeks at every fold:
            target 'ng' (P(never graduates | on the curve now)), 'crash' (the price halves within 60 s and the coin
            never graduates: the hazard of the sudden death in the next minute) or 'value' (a regression of what
            holding is worth over selling now)
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

from xh_eval import FOLDS, Panel


# ------------------------------------------------------------------ helpers


def seq_restart(P: Panel) -> np.ndarray:
    """True on each buy's first row."""
    r = np.zeros(len(P.df), bool)
    r[P.start] = True
    return r


def step_net(P: Panel) -> np.ndarray:
    """Net SOL bought on the curve in each 5 s step (from netall, the net since the entry)."""
    na = P.df["netall"].to_numpy(float)
    prev = np.concatenate([[0.0], na[:-1]])
    prev[P.start] = 0.0
    return na - prev


def cusum(y: np.ndarray, restart: np.ndarray) -> np.ndarray:
    """S_k = max(0, S_{k-1} + y_k), restarted on each buy's first row."""
    s = np.empty(len(y))
    acc = 0.0
    for i in range(len(y)):
        if restart[i]:
            acc = 0.0
        acc = acc + y[i]
        if acc < 0.0:
            acc = 0.0
        s[i] = acc
    return s


def runlen(cond: np.ndarray, restart: np.ndarray) -> np.ndarray:
    """How many rows in a row (this one included) cond has held, restarted on each buy."""
    out = np.empty(len(cond))
    c = 0
    for i in range(len(cond)):
        if restart[i]:
            c = 0
        c = c + 1 if cond[i] else 0
        out[i] = c
    return out


# ------------------------------------------------------------------ families


def insider_alarm(P: Panel, K: str, share: float, min_age: float, xcap: float | None) -> np.ndarray:
    d = P.df
    col = {"1": "top1_sold", "3": "top3_sold", "10": "top10_sold"}[K]
    a = (d[col].to_numpy(float) >= share) & (d["age"].to_numpy(float) >= min_age)
    if xcap is not None:
        a &= d["x"].to_numpy(float) < xcap
    return a


def bocpd(y: np.ndarray, restart: np.ndarray, lam: float, sigma: float, sigma0: float, R: int = 120,
          recent: int = 6) -> tuple[np.ndarray, np.ndarray]:
    """Adams & MacKay's run-length posterior with a Gaussian of known variance sigma^2 and an unknown mean (prior
    N(0, sigma0^2)), constant hazard 1/lam, run lengths truncated at R. Returns (P(run length < recent), the
    posterior mean of the current regime, weighted over run lengths)."""
    H = 1.0 / lam
    n = len(y)
    pr = np.empty(n)
    mu_now = np.empty(n)
    rl = np.arange(R + 1)
    for i in range(n):
        if restart[i]:
            w = np.zeros(R + 1)
            w[0] = 1.0
            sx = np.zeros(R + 1)       # sum of the regime's observations for each run length
            cnt = np.zeros(R + 1)
        prec = 1.0 / sigma0 ** 2 + cnt / sigma ** 2
        mu = (sx / sigma ** 2) / prec
        var = sigma ** 2 + 1.0 / prec
        lik = np.exp(-0.5 * (y[i] - mu) ** 2 / var) / np.sqrt(var)
        pw = w * lik
        grow = pw * (1 - H)
        cp = pw.sum() * H
        nw = np.empty(R + 1)
        nw[0] = cp
        nw[1:] = grow[:-1]
        nw[R] += grow[R]
        tot = nw.sum()
        w = nw / tot if tot > 0 else np.eye(1, R + 1)[0]
        nsx = np.empty(R + 1)
        ncnt = np.empty(R + 1)
        nsx[0], ncnt[0] = y[i], 1.0
        nsx[1:], ncnt[1:] = sx[:-1] + y[i], cnt[:-1] + 1
        nsx[R], ncnt[R] = sx[R] + y[i], cnt[R] + 1    # the lumped tail keeps growing (approximately)
        sx, cnt = nsx, ncnt
        prec = 1.0 / sigma0 ** 2 + cnt / sigma ** 2
        mu = (sx / sigma ** 2) / prec
        pr[i] = w[:recent].sum()
        mu_now[i] = float((w * mu).sum())
    return pr, mu_now


# ------------------------------------------------------------------ the hazard model

FEATS_FLOW = ["lage", "x", "dd", "xmin", "xmax", "prog", "lunder", "lflat", "net30", "net60", "net120", "netall",
              "nb60", "ns60", "lsince_buy", "lsince_trade", "bigsell60"]
# the largest holders' and all holders' selling since the buy (post-buy dynamics)
FEATS_HOLD = ["top1_sold", "top3_sold", "top10_sold", "top10_sold60", "hold_sold", "nsell_h60"]
# who held the coin at the buy (known at the buy itself: a filter's information, the filter round's job)
FEATS_STATIC = ["early_sold", "top10_share", "churn0", "lnhold0"]


def design(P: Panel) -> pd.DataFrame:
    d = P.df
    X = pd.DataFrame({
        "lage": np.log(d["age"].to_numpy(float)),
        "lunder": np.log1p(d["under_s"].to_numpy(float)),
        "lflat": np.log1p(d["flat_s"].to_numpy(float)),
        "lsince_buy": np.log1p(d["since_buy"].to_numpy(float)),
        "lsince_trade": np.log1p(d["since_trade"].to_numpy(float)),
        "lnhold0": np.log1p(d["nhold0"].to_numpy(float)),
    })
    for c in FEATS_FLOW + FEATS_HOLD + FEATS_STATIC:
        if c not in X:
            X[c] = d[c].to_numpy(float)
    return X


def train_rows(P: Panel, coin_mask: np.ndarray, max_age: float = 3600.0) -> np.ndarray:
    """Training rows: the coins in coin_mask, every row in the first 2 min, then one in six (30 s), to 1 h."""
    d = P.df
    age = d["age"].to_numpy(float)
    k = d["k"].to_numpy(int)
    cm = coin_mask[P.coin_of_row]
    return cm & (age <= max_age) & ((age <= 120) | (k % 6 == 0))


def labels(P: Panel, target: str) -> np.ndarray:
    d = P.df
    if target in ("ng", "rise"):
        return d["ng"].to_numpy(bool).astype(float)
    if target == "crash":
        return d["crash60"].to_numpy(bool).astype(float)
    if target == "value":
        # what holding is worth over selling now (points), clipped: the jackpots would swamp a squared loss
        return np.clip(P.base[P.coin_of_row] - P.sell, -100, 100)
    raise ValueError(target)


def fit_model(P: Panel, X: pd.DataFrame, rows: np.ndarray, target: str, feats: list[str], kind: str = "gbm"):
    import lightgbm as lgb
    from sklearn.linear_model import LogisticRegression, Ridge

    y = labels(P, target)
    r = rows & np.isfinite(P.sell)
    if target == "value":
        r &= np.isfinite(y)
    # each buy weighs the same in total (a never-graduate has ~10x the rows of a graduate)
    cr = P.coin_of_row[r]
    cnt = np.bincount(cr, minlength=len(P.mints)).astype(float)
    w = 1.0 / cnt[cr]
    Xr = X.loc[r, feats]
    yr = y[r]
    if kind == "gbm":
        prm = dict(n_estimators=120, learning_rate=0.08, num_leaves=15, min_child_samples=200, subsample=0.8,
                   subsample_freq=1, colsample_bytree=0.8, reg_lambda=1.0, n_jobs=2, verbose=-1)
        m = lgb.LGBMRegressor(**prm) if target == "value" else lgb.LGBMClassifier(**prm)
        m.fit(Xr, yr, sample_weight=w)
        return ("gbm", m, feats, None)
    med = Xr.median()
    Z = Xr.fillna(med)
    mu, sd = Z.mean(), Z.std().replace(0, 1)
    Z = ((Z - mu) / sd).clip(-4, 4)
    if target == "value":
        m = Ridge(alpha=10.0).fit(Z, yr, sample_weight=w)
    else:
        m = LogisticRegression(C=0.1, max_iter=500).fit(Z, yr.astype(int), sample_weight=w)
    return ("lin", m, feats, (med, mu, sd))


def predict(model, X: pd.DataFrame, rows: np.ndarray | None = None) -> np.ndarray:
    kind, m, feats, norm = model
    Xr = X[feats] if rows is None else X.loc[rows, feats]
    if kind == "lin":
        med, mu, sd = norm
        Xr = ((Xr.fillna(med) - mu) / sd).clip(-4, 4)
    if hasattr(m, "predict_proba"):
        return m.predict_proba(Xr)[:, 1]
    return m.predict(Xr)
