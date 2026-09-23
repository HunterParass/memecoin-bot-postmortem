"""Train, evaluate, save and serve the bot's own prediction models.

Models (all gradient-boosted trees, scikit-learn HistGradientBoosting, which
handles missing values natively):
  rug        P(token rugs within 4h)             from the outcome tracker's labels
  pump       P(+50% before -30%)                 from the outcome tracker's labels
  graduation P(pump.fun launch graduates in 24h) from the RED-PUMP-2026 dataset

Rules that keep the model honest:
  - TIME-ORDERED split: train on the oldest 75%, test on the newest 25%.
    A random split would leak future market conditions into training
  - a quality gate: a model is only used live when its out-of-sample
    ROC-AUC clears `min_auc` and the test set has enough positive examples
  - base rates are saved with the model so its output is read relative to
    how common the outcome is

scikit-learn is optional (`pip install -e ".[ml]"`). Without it the bot runs
with rule-based scoring only.
"""

from __future__ import annotations

import json
import logging
import math
import pickle
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

from ..portfolio.store import Store
from .features import FEATURE_NAMES, to_vector

log = logging.getLogger(__name__)

NAN = float("nan")


def sklearn_available() -> bool:
    try:
        import sklearn  # noqa: F401

        return True
    except ImportError:
        return False


@dataclass
class TrainResult:
    label: str
    n_train: int
    n_test: int
    pos_rate_train: float
    pos_rate_test: float
    roc_auc: float | None
    pr_auc: float | None
    precision_top_decile: float | None
    passed_gate: bool
    gate_reason: str
    features: list[str]
    top_features: list[tuple[str, float]] = field(default_factory=list)
    trained_at: float = field(default_factory=time.time)

    def lines(self) -> list[str]:
        f = lambda x: "n/a" if x is None else f"{x:.3f}"  # noqa: E731
        out = [
            f"model '{self.label}': train {self.n_train} rows ({self.pos_rate_train:.1%} positive), "
            f"test {self.n_test} rows ({self.pos_rate_test:.1%} positive)",
            f"  out-of-sample ROC-AUC {f(self.roc_auc)} (0.5 = coin flip) | PR-AUC {f(self.pr_auc)} "
            f"(baseline {self.pos_rate_test:.3f}) | precision in top 10% {f(self.precision_top_decile)}",
            f"  quality gate: {'PASSED, will be used live' if self.passed_gate else 'FAILED, not used: ' + self.gate_reason}",
        ]
        if self.top_features:
            out.append("  most useful features: " + ", ".join(f"{n} ({v:+.3f})" for n, v in self.top_features[:8]))
        return out


# ------------------------------------------------------------------- datasets
def load_observation_dataset(store: Store, label: str, kinds: tuple[str, ...] = ("first",)):
    """X, y, ts from labeled observations (oldest first)."""
    col = {"rug": "label_rug", "pump": "label_pump"}[label]
    q = f"SELECT ts, features, {col} AS y FROM observations WHERE done=1 AND {col} IS NOT NULL AND kind IN ({','.join('?' * len(kinds))}) ORDER BY ts"
    X, y, ts = [], [], []
    for r in store.query(q, tuple(kinds)):
        feats = json.loads(r["features"] or "{}")
        X.append([NAN if feats.get(n) is None else float(feats[n]) for n in FEATURE_NAMES])
        y.append(int(r["y"]))
        ts.append(r["ts"])
    return X, y, ts, list(FEATURE_NAMES)


# ------------------------------------------------------------------- training
def train_classifier(
    X: list[list[float]],
    y: list[int],
    ts: list[float],
    feature_names: list[str],
    label: str,
    min_samples: int = 300,
    min_test_positives: int = 15,
    min_auc: float = 0.62,
    test_frac: float = 0.25,
    seed: int = 0,
):
    """Returns (model or None, TrainResult)."""
    if not sklearn_available():
        raise RuntimeError('scikit-learn is not installed: pip install -e ".[ml]"')
    import numpy as np
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.metrics import average_precision_score, roc_auc_score

    n = len(y)
    empty = TrainResult(label, 0, 0, 0.0, 0.0, None, None, None, False, "", feature_names)
    if n < min_samples:
        empty.gate_reason = f"only {n} labeled rows (need {min_samples}); keep paper trading to collect more"
        empty.n_train = n
        return None, empty
    order = np.argsort(np.asarray(ts))
    Xa, ya = np.asarray(X, dtype=float)[order], np.asarray(y, dtype=int)[order]
    # Drop features that carry no information (all missing or constant): they can't help and
    # break the tree binning. The kept list is saved with the model and used when serving.
    keep = []
    for j in range(Xa.shape[1]):
        col = Xa[:, j]
        vals = col[~np.isnan(col)]
        if vals.size >= 10 and np.unique(vals).size > 1:
            keep.append(j)
    if not keep:
        empty.gate_reason = "no usable features"
        return None, empty
    Xa = Xa[:, keep]
    feature_names = [feature_names[j] for j in keep]
    cut = int(n * (1 - test_frac))
    Xtr, ytr, Xte, yte = Xa[:cut], ya[:cut], Xa[cut:], ya[cut:]
    res = TrainResult(label, len(ytr), len(yte), float(ytr.mean()), float(yte.mean()), None, None, None,
                      False, "", feature_names)
    if ytr.min() == ytr.max():
        res.gate_reason = "training labels are all the same class"
        return None, res
    model = HistGradientBoostingClassifier(
        max_iter=300, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=20, l2_regularization=1.0,
        early_stopping=True, validation_fraction=0.15, n_iter_no_change=20, random_state=seed,
    )
    model.fit(Xtr, ytr)
    if yte.min() != yte.max():
        p = model.predict_proba(Xte)[:, 1]
        res.roc_auc = float(roc_auc_score(yte, p))
        res.pr_auc = float(average_precision_score(yte, p))
        k = max(1, len(p) // 10)
        top = np.argsort(-p)[:k]
        res.precision_top_decile = float(yte[top].mean())
        # permutation importance on the test set: which features actually carry signal
        try:
            from sklearn.inspection import permutation_importance

            pi = permutation_importance(model, Xte, yte, scoring="roc_auc", n_repeats=3, random_state=seed)
            ranked = sorted(zip(feature_names, pi.importances_mean), key=lambda kv: -kv[1])
            res.top_features = [(nm, float(v)) for nm, v in ranked if v > 0][:15]
        except Exception as exc:  # pragma: no cover - diagnostics only
            log.debug("permutation importance failed: %s", exc)
    positives = int(yte.sum())
    if res.roc_auc is None:
        res.gate_reason = "test set has a single class"
    elif positives < min_test_positives:
        res.gate_reason = f"only {positives} positive examples in the test set (need {min_test_positives})"
    elif res.roc_auc < min_auc:
        res.gate_reason = f"ROC-AUC {res.roc_auc:.3f} below the {min_auc} gate"
    else:
        res.passed_gate = True
    # final model is refit on ALL data once validated (more data > held-out purity for serving)
    if res.passed_gate:
        model.fit(Xa, ya)
    return model, res


def save_model(model, result: TrainResult, model_dir: str | Path) -> Path:
    d = Path(model_dir)
    d.mkdir(parents=True, exist_ok=True)
    path = d / f"{result.label}.pkl"
    with open(path, "wb") as fh:
        pickle.dump({"model": model, "features": result.features}, fh)
    (d / f"{result.label}.json").write_text(json.dumps(asdict(result), indent=2))
    return path


# -------------------------------------------------------------------- serving
@dataclass
class LoadedModel:
    label: str
    model: object
    features: list[str]
    meta: dict

    @property
    def base_rate(self) -> float:
        return float(self.meta.get("pos_rate_train") or 0.0)

    def predict(self, feats: dict[str, float]) -> float:
        row = [[NAN if feats.get(n) is None else float(feats[n]) for n in self.features]]
        return float(self.model.predict_proba(row)[0][1])


class MLScorer:
    """Loads the models that passed their quality gate and scores live tokens."""

    def __init__(self, model_dir: str | Path, require_gate: bool = True) -> None:
        self.models: dict[str, LoadedModel] = {}
        d = Path(model_dir)
        if not d.exists() or not sklearn_available():
            return
        for meta_path in d.glob("*.json"):
            label = meta_path.stem
            pkl = d / f"{label}.pkl"
            if not pkl.exists():
                continue
            try:
                meta = json.loads(meta_path.read_text())
                if require_gate and not meta.get("passed_gate"):
                    log.info("ML model '%s' present but failed its quality gate; not used", label)
                    continue
                with open(pkl, "rb") as fh:
                    blob = pickle.load(fh)  # noqa: S301 - our own file
                self.models[label] = LoadedModel(label, blob["model"], blob["features"], meta)
                log.info("ML model '%s' loaded (AUC %.3f)", label, meta.get("roc_auc") or 0)
            except Exception as exc:
                log.warning("could not load ML model %s: %s", label, exc)

    def has(self, label: str) -> bool:
        return label in self.models

    def predict(self, feats: dict[str, float]) -> dict[str, float]:
        out: dict[str, float] = {}
        for label in ("rug", "pump"):
            m = self.models.get(label)
            if m is not None:
                try:
                    out[label] = m.predict(feats)
                except Exception as exc:
                    log.debug("ML predict %s failed: %s", label, exc)
        return out

    def predict_graduation(self, feats: dict[str, float]) -> float | None:
        m = self.models.get("graduation")
        if m is None:
            return None
        try:
            return m.predict(feats)
        except Exception:
            return None

    def score_component(self, preds: dict[str, float]) -> float | None:
        """Map model outputs to a 0..1 score component (0.5 = no opinion)."""
        if not preds:
            return None
        s = 0.5
        if "pump" in preds:
            base = self.models["pump"].base_rate or 0.2
            s += (preds["pump"] - base) * 1.5
        if "rug" in preds:
            base = self.models["rug"].base_rate or 0.4
            s -= (preds["rug"] - base) * 1.0
        return max(0.0, min(1.0, s))


def lift_note(res: TrainResult) -> str:
    """Plain-English interpretation for beginners."""
    if res.roc_auc is None:
        return "Not enough data to judge the model yet."
    if res.roc_auc < 0.55:
        return "The model is barely better than a coin flip. The bot will ignore it."
    if res.roc_auc < 0.65:
        return "Weak but real signal. Useful as one input among many."
    if res.roc_auc < 0.75:
        return "Decent signal: the model ranks good vs bad tokens noticeably better than chance."
    return "Strong signal. Double-check it isn't too good to be true (leakage), e.g. with more data."


def safe_log10(x: float) -> float:
    return math.log10(max(x, 0.0) + 1.0)
