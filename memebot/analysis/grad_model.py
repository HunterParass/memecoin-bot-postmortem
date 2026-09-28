"""Will a BOOST trigger graduate? A small model on the features recorded at every trigger (Ideas #80/#153).

A BOOST trade wins when the coin graduates and loses ~88% when it doesn't (no stop), so the graduation
rate is the whole game: at the 85% trigger, break-even needs roughly 80% of coins to graduate. One
feature at a time is `memebot feature-report`; this combines them in a regularised logistic model.

It is trained on the earlier half of the closed shadow trades and scored on the later half, then the
other way round. With a few hundred trades and dozens of features a model always fits its own data, so
it is only called useful when it ranks the *other* half well in both directions (AUC above 0.6) and the
top third of its picks did better than the bottom third both times.
"""

from __future__ import annotations

import statistics

SKIP = {"hour", "tape_tries", "tape_complete"}


def _matrix(trades, keys, medians):
    return [[float(t.features.get(k)) if isinstance(t.features.get(k), (int, float, bool)) else medians[k]
             for k in keys] for t in trades]


def graduation_model_report(trades, min_trades: int = 100) -> list[str]:
    try:
        import numpy as np
        from sklearn.linear_model import LogisticRegression
        from sklearn.metrics import roc_auc_score
        from sklearn.preprocessing import StandardScaler
    except ImportError:
        return ['The graduation model needs scikit-learn: pip install -e ".[ml]"']
    rows = sorted((t for t in trades if t.closed and t.ret_pct is not None), key=lambda t: t.ts)
    if len(rows) < min_trades:
        return [f"{len(rows)} closed shadow trades; the graduation model needs {min_trades}+."]
    keys = sorted({k for t in rows for k, v in t.features.items()
                   if isinstance(v, (int, float, bool)) and k not in SKIP})
    keys = [k for k in keys if sum(isinstance(t.features.get(k), (int, float, bool)) for t in rows) >= 0.7 * len(rows)]
    if not keys:
        return ["No features recorded on enough trades yet."]
    medians = {k: statistics.median(float(t.features[k]) for t in rows
                                    if isinstance(t.features.get(k), (int, float, bool))) for k in keys}
    y_all = [int(t.graduated_at is not None) for t in rows]
    if len(set(y_all)) < 2:
        return ["Every closed shadow trade had the same outcome; nothing to learn yet."]
    half = len(rows) // 2
    parts = (rows[:half], rows[half:])
    out = [f"Graduation model on {len(rows)} closed shadow trades, {len(keys)} features; "
           f"{sum(y_all) / len(y_all):.0%} of them graduated."]
    useful = True
    for name, train, test in (("earlier -> later", parts[0], parts[1]), ("later -> earlier", parts[1], parts[0])):
        ytr = [int(t.graduated_at is not None) for t in train]
        yte = [int(t.graduated_at is not None) for t in test]
        if len(set(ytr)) < 2 or len(set(yte)) < 2:
            out.append(f"  {name}: one half has only one outcome; can't score it")
            useful = False
            continue
        scaler = StandardScaler().fit(_matrix(train, keys, medians))
        model = LogisticRegression(C=0.3, max_iter=2000).fit(scaler.transform(_matrix(train, keys, medians)), ytr)
        p = model.predict_proba(scaler.transform(_matrix(test, keys, medians)))[:, 1]
        auc = roc_auc_score(yte, p)
        order = np.argsort(p)
        thirds = [order[: len(order) // 3], order[len(order) // 3: 2 * len(order) // 3], order[2 * len(order) // 3:]]
        cells = []
        rets = []
        for label, idx in zip(("bottom", "middle", "top"), thirds):
            g = statistics.mean(yte[i] for i in idx)
            r = statistics.mean(test[i].ret_pct for i in idx)
            rets.append(r)
            cells.append(f"{label} third graduated {g:.0%}, avg {r:+.0f}%")
        out.append(f"  trained {name}: AUC {auc:.2f}; " + "; ".join(cells))
        useful = useful and auc > 0.6 and rets[2] > rets[0]
    scaler = StandardScaler().fit(_matrix(rows, keys, medians))
    model = LogisticRegression(C=0.3, max_iter=2000).fit(scaler.transform(_matrix(rows, keys, medians)), y_all)
    top = sorted(zip(model.coef_[0], keys), key=lambda x: -abs(x[0]))[:8]
    out.append("  strongest features (all data; + means more likely to graduate): "
               + ", ".join(f"{k} {c:+.2f}" for c, k in top))
    out.append("  Verdict: " + ("USEFUL in both directions: worth a shadow variant that only takes the top picks."
                                if useful else "not useful yet: it doesn't rank the other half well both ways. "
                                "More trades (and the holder data) may change that."))
    return out
