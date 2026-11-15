"""filter-crowd's finalists (BRIEF.md section 5): skip some of the rule's eligible buys from who is trading the coin.

Each finalist is a frozen skip rule from frozen.json (features, sides and thresholds fixed on discovery; nothing is
fitted here). fn(lab, day) reads the day's trigger coins and their trades through qlab only, builds each eligible
buy's features from trades at or before its decision time (features.py), and returns the buys it keeps as trades:
the rule's own outcome for that coin (`ret` from coins(): the audited costs, one stake), entry and exit times.

A buy with no feature value (no trades in the window, or a decision past the wallets table's 1 h after the trigger)
is kept: the filter only skips on evidence.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import features as F  # noqa: E402

FROZEN = json.loads((HERE / "frozen.json").read_text()) if (HERE / "frozen.json").exists() else {}


def _skip(spec: dict, f: dict) -> bool:
    if "either" in spec:         # skip when any of the frozen specs would
        return any(_skip(s, f) for s in spec["either"])
    if "model" in spec:
        return _model_score(spec["model"], f) > spec["model"]["thr"]
    return _skip_rule(spec, f)


def _model_score(m: dict, f: dict) -> float:
    """A frozen logistic over quantile-normalised features (sklearn's QuantileTransformer to a normal, done here
    with its stored quantiles; missing values take the training median)."""
    from scipy.stats import norm

    z = []
    for col, q, med in zip(m["cols"], m["quantiles"], m["medians"]):
        v = f.get(col)
        v = med if not F._ok(v) else float(v)
        q = np.asarray(q, float)
        ref = np.linspace(0, 1, len(q))
        u = 0.5 * (np.interp(v, q, ref) - np.interp(-v, -q[::-1], -ref[::-1]))
        # as scikit-learn 1.9's QuantileTransformer(output_distribution="normal"): values at (within 1e-7 of) the
        # training extremes go to the clip bounds
        if v + 1e-7 > q[-1]:
            u = 1.0
        if v - 1e-7 < q[0]:
            u = 0.0
        b = 1e-7 - np.spacing(1)
        z.append(float(np.clip(norm.ppf(u), norm.ppf(b), norm.ppf(1 - b))))
    s = float(np.dot(m["coef"], z) + m["intercept"])
    return 1.0 / (1.0 + math.exp(-s))


def _skip_rule(spec: dict, f: dict) -> bool:
    """spec: {"all": [{"feature", "side": "high"|"low", "thr"}...]} skips when every condition holds, or
    {"any": [...]} when one does. A missing value never skips."""
    def hit(c):
        v = f.get(c["feature"])
        if v is None or (isinstance(v, float) and math.isnan(v)):
            return False
        if c.get("need_cov") and not f.get("wf_cov", 0.0):
            return False
        return v > c["thr"] if c["side"] == "high" else v < c["thr"]
    if "all" in spec:
        return all(hit(c) for c in spec["all"])
    return any(hit(c) for c in spec["any"])


def _needs(spec: dict) -> tuple[bool, bool]:
    if "either" in spec:
        ns = [_needs(s) for s in spec["either"]]
        return any(n[0] for n in ns), any(n[1] for n in ns)
    cols = spec["model"]["cols"] if "model" in spec else [c["feature"] for c in spec.get("all", []) +
                                                          spec.get("any", [])]
    wal = any(c.startswith(("wf_", "xf_")) for c in cols)
    reg = any(c.startswith("xf_") for c in cols)
    return wal, reg


def run(lab, day: str, spec: dict) -> list[dict]:
    coins = lab.day_coins(day)
    buys = coins[coins["eligible"]]
    if not len(buys):
        return []
    wal, reg = _needs(spec)
    feats = F.day_features(lab, day, lab.day_coins, buys, with_wallets=wal, with_registry=reg, cache=False)
    fmap = {r["mint"]: r for r in feats.to_dict("records")} if len(feats) else {}
    out = []
    for _, b in buys.iterrows():
        if _skip(spec, fmap.get(b["mint"], {})):
            continue
        rl = b.get("ret_look")
        out.append({"mint": b["mint"], "day": day, "entry_ts": float(b["entry_ts"]),
                    "exit_ts": float(b["exit_ts"]) if b["exit_ts"] == b["exit_ts"] else np.nan,
                    "ret": float(b["ret"]), "size": 1,
                    # the same buy at the bot's own look (qlab's ret_look), for the exam's second score
                    "ret_look": float(rl) if F._ok(rl) else None})
    return out


def _make(name: str):
    spec = FROZEN[name]
    return lambda lab, day: run(lab, day, spec)


FINALISTS = {name: _make(name) for name in FROZEN}
