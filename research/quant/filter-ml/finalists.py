"""filter-ml's finalists (the quant round, Ideas #404; research/quant/BRIEF.md section 5): filters on the rule's own
buys. Each `fn(lab, day)` returns the day's kept buys (the rule's `eligible` buys of that trigger day that the filter
does not skip) with the rule's own result (`ret`, net at the audited costs, one stake each).

Frozen: every model and cut is loaded from model/ (fitted on discovery by pipeline.py); nothing is fitted here. The
features (fml_feats.py) read `day` and the day before only, and of those only what each decision's time allows.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
MODEL = HERE / "model"


def _mod(name: str):
    """Load a sibling file under a name of its own (other agents' folders may hold files with the same names)."""
    key = f"filter_ml_{name}"
    spec = importlib.util.spec_from_file_location(key, HERE / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


F = _mod("fml_feats")
M = _mod("fml_model")

_CACHE: dict = {}
_FEATS: dict = {}
_MODELS: dict = {}


def features(lab, day: str):
    """The day's buys with their features (computed once a day, shared by the finalists; the day before's tables are
    kept for the next day)."""
    key = (str(lab.DATA), lab.unlocked(), day)
    if key not in _FEATS:                  # a day's features are ~60 rows: kept for every finalist, never refitted
        _FEATS[key] = F.day_features(lab, day, _CACHE)
        for k in [k for k in _CACHE if k[1] not in (day, F.prev_day(day))]:
            del _CACHE[k]
    return _FEATS[key]


def _rows(f, keep) -> list[dict]:
    out = []
    for (_, r), k in zip(f.iterrows(), keep):
        if k:
            out.append({"mint": r["mint"], "day": r["day"], "entry_ts": float(r["entry_ts"]),
                        "exit_ts": float(r["exit_ts"]), "ret": float(r["ret"]), "size": 1,
                        # the same buy priced at the bot's own look (qlab's ret_look; NaN where it has none)
                        "ret_look": float(r["ret_look"]) if r.get("ret_look") == r.get("ret_look") else None})
    return out


def model_filter(name: str):
    """A frozen model: skip a buy whose score is under the threshold saved with it."""
    def fn(lab, day: str) -> list[dict]:
        f = features(lab, day)
        if f is None or f.empty:
            return []
        if name not in _MODELS:
            folder = MODEL / name
            _MODELS[name] = (M.load(folder), json.loads((folder / "meta.json").read_text()))
        m, meta = _MODELS[name]
        s = m.predict(f)
        return _rows(f, s >= meta["threshold"])
    fn.__name__ = f"model_{name}"
    return fn


def rule_filter(name: str):
    """A frozen 2-3 condition rule: skip a buy when any condition holds (a missing value never skips)."""
    def fn(lab, day: str) -> list[dict]:
        f = features(lab, day)
        if f is None or f.empty:
            return []
        conds = json.loads((MODEL / f"{name}.json").read_text())["conds"]
        skip = np.zeros(len(f), bool)
        for feat, op, cut in conds:
            v = f[feat].to_numpy(float)
            skip |= (v < cut) if op == "<" else (v > cut)
        return _rows(f, ~skip)
    fn.__name__ = f"rule_{name}"
    return fn


def keep_all(lab, day: str) -> list[dict]:
    """No filter: the rule's buys as baseline() counts them (a check that the plumbing reproduces the baseline)."""
    f = features(lab, day)
    return [] if f is None or f.empty else _rows(f, np.ones(len(f), bool))


# 1. one model over everything (the coin's tape, its distance and pace to graduation, the market's state): LightGBM on
#    P(graduated), 5 seeds, fitted on every discovery buy; skip a buy scored under the 10th percentile of the
#    discovery buys' own scores (model/lgb_grad_eta/meta.json: threshold).
# 2. the simple version, a 2-condition rule from the same walk-forward: skip a buy whose last minute had fewer than 30
#    curve trades (a quiet coin) or was more than 70% buys by count (a frenzy); the walk-forward's rule search on the
#    coin's features chose this in 3 of its 4 folds (model/rule_quiet_frenzy.json).
FINALISTS: dict = {
    "ml_grad_skip10": model_filter("lgb_grad_eta"),
    "rule_quiet_frenzy": rule_filter("rule_quiet_frenzy"),
}
