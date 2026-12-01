"""The four models and the walk-forward with purge and embargo (PLAN.md sections 7 and 8)."""
import numpy as np
import pandas as pd

from features import CALENDAR, FEATURES

DAY_MS = 86_400_000
H4_MS = 4 * 3600_000
TRAIN_START = int(pd.Timestamp("2020-03-01", tz="UTC").value // 10**6)
SEED = 20261201
VAL_DAYS = 90
C_GRID = (0.001, 0.01, 0.1, 1.0)
ALPHA_GRID = (1.0, 10.0, 100.0, 1000.0)


def gbm_params(kind, h_bars):
    return dict(objective="binary" if kind == "ts" else "regression", learning_rate=0.02, n_estimators=300,
                num_leaves=15, min_child_samples=300 if h_bars == 6 else 1500, colsample_bytree=0.7, subsample=0.7,
                subsample_freq=1, reg_lambda=10.0, max_bin=63, random_state=SEED, n_jobs=1, deterministic=True,
                force_col_wise=True, verbose=-1)


def month_ms(m):
    return int(pd.Timestamp(m + "-01", tz="UTC").value // 10**6)


def next_month(m):
    y, mo = map(int, m.split("-"))
    return f"{y + (mo == 12):04d}-{mo % 12 + 1:02d}"


def months(a, b):
    out = [a]
    while out[-1] < b:
        out.append(next_month(out[-1]))
    return out


def xs_zscore(p, cols):
    """Features z-scored across the members at each decision time, clipped at +-3, NaN to 0."""
    g = p.groupby("t")[cols]
    z = (p[cols] - g.transform("mean")) / g.transform("std")
    return z.clip(-3, 3).fillna(0.0).astype(np.float32)


def ts_design(X, mean, sd, h_bars):
    Z = ((X[[c for c in FEATURES if c not in CALENDAR]] - mean) / sd).clip(-5, 5).fillna(0.0)
    parts = [Z.to_numpy(np.float32)]
    dow = X["dow"].to_numpy()
    parts.append(np.stack([(dow == k) for k in range(7)], 1).astype(np.float32))
    if h_bars == 1:
        hr = X["hour"].to_numpy()
        parts.append(np.stack([(hr == k) for k in range(0, 24, 4)], 1).astype(np.float32))
    return np.hstack(parts)


def daily_ic(t, pred, y):
    d = pd.DataFrame({"t": t, "p": pred, "y": y}).dropna()
    if d.empty:
        return np.nan
    ics = d.groupby("t").apply(lambda g: g["p"].rank().corr(g["y"].rank()) if len(g) > 2 else np.nan,
                               include_groups=False)
    return float(ics.mean())


def logloss(y, p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def shuffle_labels(p, rows, label, kind, rng):
    v = p.loc[rows, label].to_numpy().copy()
    if kind == "ts":
        return rng.permutation(v)
    t = p.loc[rows, "t"].to_numpy()
    order = np.lexsort((rng.random(len(t)), t))  # within each t, a random order
    out = np.empty_like(v)
    srt = np.argsort(t, kind="stable")
    out[srt] = v[order]
    return out


def fit_predict(kind, family, h_bars, Xtr, ytr, ttr, Xte, Ztr=None, Zte=None):
    """Fit one model on a training window and forecast the test rows. Returns (forecast, importance or None, info)."""
    if family == "gbm":
        import lightgbm as lgb
        prm = gbm_params(kind, h_bars)
        m = lgb.LGBMClassifier(**prm) if kind == "ts" else lgb.LGBMRegressor(**prm)
        m.fit(Xtr[FEATURES], ytr)
        f = m.predict_proba(Xte[FEATURES])[:, 1] if kind == "ts" else m.predict(Xte[FEATURES])
        imp = m.booster_.feature_importance("gain")
        return f, imp / max(imp.sum(), 1e-12), {}
    h_ms = h_bars * H4_MS
    vstart = ttr.max() + h_ms + DAY_MS - VAL_DAYS * DAY_MS  # the window's last 90 days of decisions
    inner = ttr + h_ms + DAY_MS <= vstart
    val = ttr >= vstart
    if kind == "ts":
        from sklearn.linear_model import LogisticRegression
        cols = [c for c in FEATURES if c not in CALENDAR]

        def design(fit_rows, rows_list):
            mu = Xtr.loc[fit_rows, cols].mean()
            sd = Xtr.loc[fit_rows, cols].std().replace(0, 1).fillna(1)
            return [ts_design(r, mu, sd, h_bars) for r in rows_list]
        best, best_c = np.inf, C_GRID[0]
        if inner.sum() > 1000 and val.sum() > 100 and len(np.unique(ytr[inner])) == 2:
            A, B = design(inner, [Xtr[inner], Xtr[val]])
            for c in C_GRID:
                lr = LogisticRegression(C=c, max_iter=1000).fit(A, ytr[inner])
                ll = logloss(ytr[val], lr.predict_proba(B)[:, 1])
                if ll < best - 1e-12:
                    best, best_c = ll, c
        A, B = design(np.ones(len(Xtr), bool), [Xtr, Xte])
        lr = LogisticRegression(C=best_c, max_iter=1000).fit(A, ytr)
        return lr.predict_proba(B)[:, 1], None, {"C": best_c}
    from sklearn.linear_model import Ridge
    best, best_a = -np.inf, ALPHA_GRID[0]
    if inner.sum() > 1000 and val.sum() > 100:
        for al in ALPHA_GRID:
            r = Ridge(alpha=al).fit(Ztr[inner], ytr[inner])
            ic = daily_ic(ttr[val], r.predict(Ztr[val]), ytr[val])
            if ic > best + 1e-12:
                best, best_a = ic, al
    r = Ridge(alpha=best_a).fit(Ztr, ytr)
    return r.predict(Zte), None, {"alpha": best_a}


def walk_forward(p, kind, family, h_bars, refit_months, shuffle_seed=None, Z=None, log=None):
    """Monthly refits on an expanding, purged and embargoed window. Returns forecasts (aligned with p), the
    importances per refit and the chosen penalties."""
    label = "up" if kind == "ts" else "yrank"
    t = p["t"].to_numpy()
    h_ms = h_bars * H4_MS
    pred = np.full(len(p), np.nan)
    imps, infos = {}, {}
    rng = np.random.default_rng(shuffle_seed) if shuffle_seed is not None else None
    lab = p[label].to_numpy()
    for m in refit_months:
        t0, t1 = month_ms(m), month_ms(next_month(m))
        tr = (t >= TRAIN_START) & (t + h_ms + DAY_MS <= t0) & ~np.isnan(lab)
        te = (t >= t0) & (t < t1)
        if te.sum() == 0 or tr.sum() < 500:
            continue
        ytr = lab[tr] if rng is None else shuffle_labels(p, tr, label, kind, rng)
        Xtr, Xte = p.loc[tr], p.loc[te]
        Ztr = Z[tr] if Z is not None else None
        Zte = Z[te] if Z is not None else None
        f, imp, info = fit_predict(kind, family, h_bars, Xtr, ytr, t[tr], Xte, Ztr, Zte)
        pred[te] = f
        if imp is not None:
            imps[m] = imp.tolist()
        infos[m] = {**info, "train_rows": int(tr.sum()), "test_rows": int(te.sum())}
        if log:
            log(f"  {kind}-{family} h={h_bars} {m}: train {tr.sum()} test {te.sum()} {info}")
    return pred, imps, infos
