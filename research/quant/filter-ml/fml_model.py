"""filter-ml's models: a heavily regularized LightGBM (a few seeds averaged) and an L2 logistic on robust-scaled
features, both saved as plain files (LightGBM's text model, JSON) so finalists.py loads them without refitting."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

LGB = dict(objective="binary", num_leaves=4, max_depth=2, min_data_in_leaf=60, learning_rate=0.03,
           feature_fraction=0.7, bagging_fraction=0.8, bagging_freq=1, lambda_l2=10.0, min_gain_to_split=0.0,
           verbose=-1, num_threads=2)
ROUNDS = 150
SEEDS = (1, 2, 3, 4, 5)
RET_W = (-60.0, 150.0)   # the regression target: ret winsorized (fat tails)


def target(df: pd.DataFrame, name: str) -> np.ndarray:
    r = df["ret"].to_numpy(float)
    if name == "pos":
        return (r > 0).astype(float)
    if name == "ret_w":
        return np.clip(r, *RET_W)
    if name == "held":
        return df["held"].to_numpy(float)
    if name == "grad":
        return df["grad"].to_numpy(float)
    if name == "big":
        return (r > 20).astype(float)
    raise ValueError(name)


class LgbModel:
    kind = "lgb"

    def __init__(self, feats, objective="binary", rounds=ROUNDS, params=None):
        self.feats, self.objective, self.rounds = list(feats), objective, rounds
        self.params = dict(LGB, **(params or {}))
        self.boosters = []

    def fit(self, X: pd.DataFrame, y: np.ndarray):
        import lightgbm as lgb

        p = dict(self.params, objective=self.objective)
        if self.objective == "huber":
            p["alpha"] = 30.0
        self.boosters = []
        for s in SEEDS:
            ds = lgb.Dataset(X[self.feats].to_numpy(float), y, free_raw_data=True)
            self.boosters.append(lgb.train(dict(p, seed=s, bagging_seed=s, feature_fraction_seed=s), ds,
                                           num_boost_round=self.rounds))
        return self

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        a = X[self.feats].to_numpy(float)
        return np.mean([b.predict(a) for b in self.boosters], axis=0)

    def importance(self) -> dict:
        imp = np.mean([b.feature_importance("gain") for b in self.boosters], axis=0)
        tot = imp.sum() or 1.0
        return {f: float(v / tot) for f, v in zip(self.feats, imp)}

    def save(self, folder: Path):
        folder.mkdir(parents=True, exist_ok=True)
        for i, b in enumerate(self.boosters):
            b.save_model(str(folder / f"lgb_{i}.txt"))
        (folder / "lgb.json").write_text(json.dumps({"feats": self.feats, "objective": self.objective,
                                                     "rounds": self.rounds, "n": len(self.boosters)}, indent=1))

    @classmethod
    def load(cls, folder: Path):
        import lightgbm as lgb

        meta = json.loads((folder / "lgb.json").read_text())
        m = cls(meta["feats"], meta["objective"], meta["rounds"])
        m.boosters = [lgb.Booster(model_file=str(folder / f"lgb_{i}.txt")) for i in range(meta["n"])]
        return m


class LogitModel:
    """Impute the median, scale by the interquartile range around the median, clip at +-3, L2 logistic."""
    kind = "logit"

    def __init__(self, feats, C=0.05):
        self.feats, self.C = list(feats), C
        self.med = self.iqr = self.coef = None
        self.icpt = 0.0

    def _z(self, X: pd.DataFrame) -> np.ndarray:
        a = X[self.feats].to_numpy(float)
        a = np.where(np.isfinite(a), a, self.med)
        return np.clip((a - self.med) / self.iqr, -3, 3)

    def fit(self, X: pd.DataFrame, y: np.ndarray):
        from sklearn.linear_model import LogisticRegression

        a = X[self.feats].to_numpy(float)
        self.med = np.nanmedian(a, axis=0)
        self.med = np.where(np.isfinite(self.med), self.med, 0.0)
        q75, q25 = np.nanpercentile(a, 75, axis=0), np.nanpercentile(a, 25, axis=0)
        iqr = q75 - q25
        self.iqr = np.where(np.isfinite(iqr) & (iqr > 0), iqr, 1.0)
        lr = LogisticRegression(C=self.C, max_iter=2000)
        lr.fit(self._z(X), y.astype(int))
        self.coef, self.icpt = lr.coef_[0], float(lr.intercept_[0])
        return self

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        return 1.0 / (1.0 + np.exp(-(self._z(X) @ self.coef + self.icpt)))

    def importance(self) -> dict:
        a = np.abs(self.coef)
        tot = a.sum() or 1.0
        return {f: float(v / tot) for f, v in zip(self.feats, a)}

    def signed(self) -> dict:
        return {f: float(v) for f, v in zip(self.feats, self.coef)}

    def save(self, folder: Path):
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "logit.json").write_text(json.dumps({
            "feats": self.feats, "C": self.C, "med": list(map(float, self.med)), "iqr": list(map(float, self.iqr)),
            "coef": list(map(float, self.coef)), "icpt": self.icpt}, indent=1))

    @classmethod
    def load(cls, folder: Path):
        d = json.loads((folder / "logit.json").read_text())
        m = cls(d["feats"], d["C"])
        m.med, m.iqr, m.coef, m.icpt = (np.array(d["med"]), np.array(d["iqr"]), np.array(d["coef"]), d["icpt"])
        return m


def make(cfg: dict):
    if cfg["kind"] == "logit":
        return LogitModel(cfg["feats"], cfg.get("C", 0.05))
    obj = {"pos": "binary", "held": "binary", "grad": "binary", "big": "binary", "ret_w": "huber"}[cfg["target"]]
    return LgbModel(cfg["feats"], obj, cfg.get("rounds", ROUNDS), cfg.get("params"))


def load(folder: Path):
    if (folder / "logit.json").exists():
        return LogitModel.load(folder)
    return LgbModel.load(folder)
