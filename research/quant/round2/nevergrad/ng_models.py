"""r2-nevergrad: the procedures the walk-forward runs. Each makes proc(train, test) -> skip."""
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")


def pop(tr, which):
    if which == "elig":
        return tr[tr["eligible"]]
    if which == "bought":          # the eligible buys and the night buys: the same rule, the same kind of coin
        return tr[tr["bought"]]
    if which == "looks_raw":       # every look that said "bought" (the non-standard curves almost never graduate)
        return tr
    return tr[tr["standard"]]      # every standard-curve look that said "bought": the rule's kind of coin


def lgb_proc(cols, q, which="bought", seeds=3, leaves=4, rounds=150, target="dead"):
    import lightgbm as lgb

    def proc(tr, te):
        p = pop(tr, which)
        X, y = p[cols].to_numpy(float), p[target].to_numpy(int)
        s_te = np.zeros(len(te))
        e = tr[tr["eligible"]]
        s_tr = np.zeros(len(e))
        for sd in range(seeds):
            m = lgb.LGBMClassifier(n_estimators=rounds, learning_rate=0.03, num_leaves=leaves, max_depth=2,
                                   min_child_samples=60, reg_lambda=10.0, colsample_bytree=0.7, subsample=0.8,
                                   subsample_freq=1, random_state=sd, verbose=-1, n_jobs=2)
            m.fit(X, y)
            s_te += m.predict_proba(te[cols].to_numpy(float))[:, 1]
            s_tr += m.predict_proba(e[cols].to_numpy(float))[:, 1]
        proc.last = s_te / seeds
        return s_te > np.quantile(s_tr, 1 - q)
    return proc


def _prep(p, cols):
    X = p[cols].to_numpy(float)
    med = np.nanmedian(X, axis=0)
    med = np.where(np.isnan(med), 0, med)
    Xf = np.where(np.isnan(X), med, X)
    lo, hi = np.quantile(Xf, 0.25, axis=0), np.quantile(Xf, 0.75, axis=0)
    iqr = np.where(hi - lo > 0, hi - lo, 1.0)
    return med, iqr


def _tx(p, cols, med, iqr):
    X = p[cols].to_numpy(float)
    X = np.where(np.isnan(X), med, X)
    return np.clip((X - med) / iqr, -3, 3)


def logit_proc(cols, q, which="bought", C=0.05, target="dead"):
    from sklearn.linear_model import LogisticRegression

    def proc(tr, te):
        p = pop(tr, which)
        med, iqr = _prep(p, cols)
        m = LogisticRegression(C=C, max_iter=300)
        m.fit(_tx(p, cols, med, iqr), p[target].to_numpy(int))
        s_te = m.decision_function(_tx(te, cols, med, iqr))
        s_tr = m.decision_function(_tx(tr[tr["eligible"]], cols, med, iqr))
        proc.last = s_te
        proc.coef = dict(zip(cols, m.coef_[0]))
        return s_te > np.quantile(s_tr, 1 - q)
    return proc


def rank_proc(cols_signed, q):
    """No fitting beyond the train quantiles: the mean of the features' train-percentiles (sign fixed beforehand),
    skip the top q. cols_signed: [(col, +1 if high means never-graduate else -1)]."""
    def proc(tr, te):
        e = tr[tr["eligible"]]

        def sc(d):
            s = np.zeros(len(d))
            for c, sg in cols_signed:
                ref = np.sort(e[c].dropna().to_numpy(float))
                v = d[c].to_numpy(float)
                pct = np.searchsorted(ref, v) / max(len(ref), 1)
                pct = np.where(np.isnan(v), 0.5, pct)
                s += pct if sg > 0 else 1 - pct
            return s / len(cols_signed)
        s_te = sc(te)
        proc.last = s_te
        return s_te > np.quantile(sc(e), 1 - q)
    return proc


def auto_rank_proc(cols, k, q, which="elig", min_weeks_frac=0.75, target="dead"):
    """Chosen inside the fold: the k features with the largest train AUC edge for never-graduating whose side holds
    in most train weeks; then the rank-mean rule above."""
    import ng_wf as W

    def proc(tr, te):
        p = pop(tr, which)
        y = p[target].to_numpy()
        cand = []
        for c in cols:
            s = p[c].to_numpy(float)
            a = W.auc(y, s)
            if np.isnan(a):
                continue
            ws = [W.auc(g[target].to_numpy(), g[c].to_numpy(float)) for _, g in p.groupby("week")]
            same = np.mean([np.sign(v - 0.5) == np.sign(a - 0.5) for v in ws if not np.isnan(v)])
            if same >= min_weeks_frac:
                cand.append((abs(a - 0.5), c, 1 if a > 0.5 else -1))
        cand.sort(reverse=True)
        chosen = [(c, sg) for _, c, sg in cand[:k]]
        proc.chosen = chosen
        inner = rank_proc(chosen, q)
        out = inner(tr, te)
        proc.last = inner.last
        return out
    return proc


def two_proc(cols_fast, cols_slow, q, which="looks", C=0.05, kind="logit"):
    """Two kinds of death, two models: P(sudden death) and P(slow death) from separate fits, summed. Skip the top q
    of the sum (threshold from the train eligible buys' own sums)."""
    from sklearn.linear_model import LogisticRegression

    def proc(tr, te):
        p = pop(tr, which)
        e = tr[tr["eligible"]]
        s_te, s_tr = np.zeros(len(te)), np.zeros(len(e))
        parts = {}
        for tgt, cols in (("fast", cols_fast), ("slow", cols_slow)):
            y = p[tgt].to_numpy(int)
            if kind == "logit":
                med, iqr = _prep(p, cols)
                m = LogisticRegression(C=C, max_iter=300).fit(_tx(p, cols, med, iqr), y)
                a_te = m.predict_proba(_tx(te, cols, med, iqr))[:, 1]
                a_tr = m.predict_proba(_tx(e, cols, med, iqr))[:, 1]
            else:
                import lightgbm as lgb
                a_te, a_tr = np.zeros(len(te)), np.zeros(len(e))
                for sd in range(3):
                    m = lgb.LGBMClassifier(n_estimators=150, learning_rate=0.03, num_leaves=4, max_depth=2,
                                           min_child_samples=60, reg_lambda=10.0, colsample_bytree=0.7,
                                           subsample=0.8, subsample_freq=1, random_state=sd, verbose=-1, n_jobs=2)
                    m.fit(p[cols].to_numpy(float), y)
                    a_te += m.predict_proba(te[cols].to_numpy(float))[:, 1] / 3
                    a_tr += m.predict_proba(e[cols].to_numpy(float))[:, 1] / 3
            parts[tgt] = a_te
            s_te += a_te
            s_tr += a_tr
        proc.last = s_te
        proc.parts = parts
        return s_te > np.quantile(s_tr, 1 - q)
    return proc
