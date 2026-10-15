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

import bisect
import math
import statistics
from dataclasses import asdict, dataclass, field

SKIP = {"hour", "tape_tries", "tape_complete", "launch_gap_1h_s"}   # the last: our launch feed's health, not the coin
RETRAIN_S = 7 * 86400.0


def _num(v) -> bool:
    return isinstance(v, (int, float, bool))


def _matrix(trades, keys, medians):
    return [[float(t.features.get(k)) if _num(t.features.get(k)) else medians[k]
             for k in keys] for t in trades]


def _prepare(trades, min_trades: int):
    """(rows, keys, medians, labels), or a one-line reason there's nothing to fit. The model's own scores
    (grad_*) are never inputs."""
    rows = sorted((t for t in trades if t.closed and t.ret_pct is not None), key=lambda t: t.ts)
    if len(rows) < min_trades:
        return f"{len(rows)} closed shadow trades; the graduation model needs {min_trades}+."
    keys = sorted({k for t in rows for k, v in t.features.items()
                   if _num(v) and k not in SKIP and not k.startswith("grad_")})
    keys = [k for k in keys if sum(_num(t.features.get(k)) for t in rows) >= 0.7 * len(rows)]
    if not keys:
        return "No features recorded on enough trades yet."
    medians = {k: statistics.median(float(t.features[k]) for t in rows if _num(t.features.get(k))) for k in keys}
    y_all = [int(t.graduated_at is not None) for t in rows]
    if len(set(y_all)) < 2:
        return "Every closed shadow trade had the same outcome; nothing to learn yet."
    return rows, keys, medians, y_all


@dataclass
class GradModel:
    """A fitted graduation model, kept as plain numbers (JSON in the journal), so scoring a trigger needs
    neither scikit-learn nor pickles. `rank` places a score among the training trades' scores: 0.67 and up
    is the model's top third."""
    keys: list[str]
    medians: dict[str, float]
    mean: list[float]
    scale: list[float]
    coef: list[float]
    intercept: float
    trained_at: float
    n: int
    useful: bool = False                    # passed the split-half lift check when it was fitted
    quantiles: list[float] = field(default_factory=list)   # the training scores at 0%, 1%, ..., 100%

    def prob(self, features: dict) -> float:
        z = self.intercept
        for k, m, s, c in zip(self.keys, self.mean, self.scale, self.coef):
            v = features.get(k)
            x = float(v) if _num(v) else self.medians[k]
            z += c * (x - m) / (s or 1.0)
        return 1.0 / (1.0 + math.exp(-max(-50.0, min(50.0, z))))

    def rank(self, p: float) -> float:
        if not self.quantiles:
            return 0.5
        return bisect.bisect_right(self.quantiles, p) / len(self.quantiles)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict | None) -> GradModel | None:
        try:
            return cls(**d) if d else None
        except TypeError:
            return None


def _split_check(rows, keys, medians, y_all):
    """Train on one half of the trades by date, score the other, both ways. Returns (lines, useful)."""
    import numpy as np
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import roc_auc_score
    from sklearn.preprocessing import StandardScaler

    half = len(rows) // 2
    parts = (rows[:half], rows[half:])
    out = []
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
    return out, useful


def fit_model(trades, now: float, min_trades: int = 100) -> GradModel | None:
    """Fit on every closed shadow trade so far (all of them before `now`). None if there aren't enough or
    scikit-learn isn't installed."""
    try:
        from sklearn.linear_model import LogisticRegression
        from sklearn.preprocessing import StandardScaler
    except ImportError:
        return None
    prep = _prepare(trades, min_trades)
    if isinstance(prep, str):
        return None
    rows, keys, medians, y_all = prep
    _, useful = _split_check(rows, keys, medians, y_all)
    X = _matrix(rows, keys, medians)
    scaler = StandardScaler().fit(X)
    lr = LogisticRegression(C=0.3, max_iter=2000).fit(scaler.transform(X), y_all)
    m = GradModel(keys=keys, medians=medians, mean=[float(x) for x in scaler.mean_],
                  scale=[float(x) for x in scaler.scale_], coef=[float(x) for x in lr.coef_[0]],
                  intercept=float(lr.intercept_[0]), trained_at=now, n=len(rows), useful=useful)
    scores = sorted(m.prob(t.features) for t in rows)
    m.quantiles = [scores[min(len(scores) - 1, round(q * (len(scores) - 1) / 100))] for q in range(101)]
    return m


def live_check_line(trades) -> str | None:
    """How the model's picks did on triggers it scored before knowing the outcome: the honest test."""
    rows = [t for t in trades if t.closed and t.ret_pct is not None and _num(t.features.get("grad_rank"))]
    if len(rows) < 15:
        return f"  graduation model's live picks: {len(rows)} scored trades closed so far (15+ to compare)" if rows else None
    top = [t for t in rows if t.features["grad_rank"] >= 0.67]
    low = [t for t in rows if t.features["grad_rank"] < 0.33]
    cell = lambda g: (f"{len(g)} trades, {sum(t.graduated_at is not None for t in g) / len(g):.0%} graduated, "  # noqa: E731
                      f"avg {statistics.mean(t.ret_pct for t in g):+.1f}%") if g else "none"
    return f"  graduation model's live picks: top third {cell(top)}; bottom third {cell(low)}"


def graduation_model_report(trades, min_trades: int = 100) -> list[str]:
    try:
        from sklearn.linear_model import LogisticRegression
        from sklearn.preprocessing import StandardScaler
    except ImportError:
        return ['The graduation model needs scikit-learn: pip install -e ".[ml]"']
    prep = _prepare(trades, min_trades)
    if isinstance(prep, str):
        return [prep]
    rows, keys, medians, y_all = prep
    out = [f"Graduation model on {len(rows)} closed shadow trades, {len(keys)} features; "
           f"{sum(y_all) / len(y_all):.0%} of them graduated."]
    lines, useful = _split_check(rows, keys, medians, y_all)
    out += lines
    scaler = StandardScaler().fit(_matrix(rows, keys, medians))
    model = LogisticRegression(C=0.3, max_iter=2000).fit(scaler.transform(_matrix(rows, keys, medians)), y_all)
    top = sorted(zip(model.coef_[0], keys), key=lambda x: -abs(x[0]))[:8]
    out.append("  strongest features (all data; + means more likely to graduate): "
               + ", ".join(f"{k} {c:+.2f}" for c, k in top))
    out.append("  Verdict: " + ("USEFUL in both directions: worth a shadow variant that only takes the top picks."
                                if useful else "not useful yet: it doesn't rank the other half well both ways. "
                                "More trades (and the holder data) may change that."))
    live = live_check_line(trades)
    if live:
        out.append(live)
    return out
