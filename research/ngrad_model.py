"""The frozen never-graduate model of Oct 20 (test M, research/nevergrad_entry_study.py), as plain numbers.

research/ngrad_ceiling_study.py --freeze fits it once on research/shadow_oct16.csv and writes research/ngrad_model_oct20.json:
the boosted trees' nodes, their starting value, the features in order and the frozen cut. Scoring needs no
scikit-learn (the home PC's version can't change it): each tree sends a buy left when its feature is at or under the
node's threshold, a missing value the way the tree learned, and the leaves' values add up to the log-odds of never
graduating.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

MODEL_FILE = Path(__file__).resolve().parent / "ngrad_model_oct20.json"


def load(path: Path = MODEL_FILE) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _tree_value(nodes: list[list], x: list[float]) -> float:
    """nodes: [value, feature, threshold, missing_left, left, right, is_leaf] per node, the root first."""
    i = 0
    while True:
        value, feat, thr, miss_left, left, right, leaf = nodes[i]
        if leaf:
            return value
        v = x[feat]
        go_left = miss_left if v is None or (isinstance(v, float) and math.isnan(v)) else v <= thr
        i = left if go_left else right


def risk(model: dict, x: list[float]) -> float:
    """The probability of never graduating, from features in model["features"] order (None or NaN = missing)."""
    z = model["baseline"] + sum(_tree_value(t, x) for t in model["trees"])
    return 1.0 / (1.0 + math.exp(-max(-50.0, min(50.0, z))))
