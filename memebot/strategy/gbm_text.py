"""A LightGBM regression model evaluated from its text dump in plain Python (Nov 15, for paper test E120:
research/PAPER_TESTS_NOV15.md says the bot gets no lightgbm dependency).

The dump (Booster.save_model) lists each tree's splits and leaves; a prediction is the sum of one leaf a tree.
What LightGBM does at a numerical split (its Tree::NumericalDecision), kept exactly:
- the decision type's bit 1 is "missing goes left"; bits 2-3 say what counts as missing: 0 nothing, 1 zero, 2 NaN;
- a NaN where NaN isn't the missing kind is read as 0;
- a missing value goes the default way; any other goes left when value <= threshold.
A child under zero is a leaf (its index is ~child).

Only what E120's model uses is supported; anything else (categorical splits, linear leaves, several classes, an
averaged or transformed output) raises at load rather than predict something else. research/gbm_text_check.py holds
it to LightGBM's own predictions within 1e-9.
"""

from __future__ import annotations

import math
import struct
from pathlib import Path
from typing import Sequence

ZERO = 1e-35                      # LightGBM's kZeroThreshold
IDENTITY = ("regression", "regression_l1", "huber", "fair", "quantile", "mape")   # raw score = the prediction


def f32(x: float) -> float:
    """The value as LightGBM saw it in training and in the research: a 32-bit float."""
    if x != x or x in (math.inf, -math.inf):
        return x
    try:
        return struct.unpack("f", struct.pack("f", x))[0]
    except OverflowError:
        return math.inf if x > 0 else -math.inf


class TextGBM:
    def __init__(self, text: str) -> None:
        head, _, rest = text.partition("\nTree=")
        info = dict(line.split("=", 1) for line in head.splitlines() if "=" in line)
        if info.get("num_class", "1") != "1" or info.get("num_tree_per_iteration", "1") != "1":
            raise ValueError("more than one class: not supported")
        if "average_output" in head.split():
            raise ValueError("an averaged model (random forest): not supported")
        self.objective = info.get("objective", "").split()[0] if info.get("objective") else ""
        if self.objective not in IDENTITY:
            raise ValueError(f"objective {self.objective!r}: not supported")
        self.feature_names = info["feature_names"].split()
        if len(self.feature_names) != int(info["max_feature_idx"]) + 1:
            raise ValueError("the feature names don't match max_feature_idx")
        self.trees: list[tuple] = []
        body = rest.split("\nend of trees")[0]
        for block in ("Tree=" + body).split("\nTree=") if rest else []:
            t = dict(line.split("=", 1) for line in block.splitlines() if "=" in line)
            if int(t.get("num_cat", 0)) or int(t.get("is_linear", 0)):
                raise ValueError("categorical splits or linear leaves: not supported")
            leaves = [float(v) for v in t["leaf_value"].split()]
            if int(t["num_leaves"]) == 1:
                self.trees.append(((), (), (), (), (), leaves))
                continue
            kinds = [int(v) for v in t["decision_type"].split()]
            if any(k & 1 for k in kinds):
                raise ValueError("a categorical split: not supported")
            self.trees.append(([int(v) for v in t["split_feature"].split()],
                               [float(v) for v in t["threshold"].split()], kinds,
                               [int(v) for v in t["left_child"].split()],
                               [int(v) for v in t["right_child"].split()], leaves))
        if not self.trees:
            raise ValueError("no trees in the dump")

    @classmethod
    def load(cls, path: str | Path) -> "TextGBM":
        return cls(Path(path).read_text(encoding="utf-8"))

    def predict(self, x: Sequence[float]) -> float:
        """One row's prediction; x in the order of feature_names (NaN for a missing value)."""
        if len(x) != len(self.feature_names):
            raise ValueError(f"{len(x)} features for a model of {len(self.feature_names)}")
        total = 0.0
        for feat, thr, kinds, left, right, leaves in self.trees:
            if not feat:
                total += leaves[0]
                continue
            node = 0
            while node >= 0:
                v, kind = x[feat[node]], kinds[node]
                missing = (kind >> 2) & 3
                nan = v != v
                if nan and missing != 2:
                    v, nan = 0.0, False
                if (missing == 1 and -ZERO <= v <= ZERO) or (missing == 2 and nan):
                    node = left[node] if kind & 2 else right[node]
                else:
                    node = left[node] if v <= thr[node] else right[node]
            total += leaves[~node]
        return total

    def predict_named(self, features: dict) -> float:
        """From a dict of features, each read as a 32-bit float (a missing or None one is NaN)."""
        row = []
        for name in self.feature_names:
            v = features.get(name)
            row.append(math.nan if v is None else f32(float(v)))
        return self.predict(row)
