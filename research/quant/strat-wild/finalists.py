"""strat-wild's finalists, frozen (BRIEF.md section 5): FINALISTS = {"name": fn}, fn(lab, day) -> the day's trades.

Each fn reads `day` and earlier days only, through `lab` (qlab) alone, and on `day` only what each decision's time
allows (wild.py's decision grid: trades of the seconds over by then; the fill LATENCY_S later; never before seen_ts).
Every model was fitted once on the discovery days by freeze.py and is only loaded here.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent


def _load_core():
    """wild.py under a name of its own: the exam imports every agent's finalists into one process, and a plain
    `import wild` could pick up another folder's module of that name."""
    import importlib.util

    name = "strat_wild_core"
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, HERE / "wild.py")
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
    return sys.modules[name]


wild = _load_core()

MODELS = HERE / "models" if (HERE / "models" / "look_gbm.json").exists() else wild.CACHE / "models"
_COINS: dict = {}
_MODELS: dict = {}


def _coins(lab, day):
    """The day's coins and the two days before it, through qlab.day_coins (cached)."""
    key = (id(lab), day)
    if key not in _COINS:
        _COINS.clear()
        _COINS[key] = wild.lab_coins(lab, day)
    return _COINS[key]


def _samples(lab, day, early=False):
    return wild.day_samples(day, _coins(lab, day), early=early, lab=lab, cache=False)


def _booster(name):
    if name not in _MODELS:
        import lightgbm as lgb

        _MODELS[name] = (lgb.Booster(model_file=str(MODELS / f"{name}.txt")),
                         json.loads((MODELS / f"{name}.json").read_text()))
    return _MODELS[name]


def _out(lab, day, rows):
    """The trades, each checked against the scanner's first sight."""
    c = _coins(lab, day)
    cdf = c[c["day"] == day].sort_values("t60").drop_duplicates("mint").set_index("mint")
    out = []
    for r in rows:
        coin = cdf.loc[r["mint"]].to_dict()
        coin["mint"] = r["mint"]
        lab.check_entry(coin, r["entry_ts"] - wild.LAT)
        out.append({"mint": r["mint"], "day": r["day"], "entry_ts": r["entry_ts"], "exit_ts": r["exit_ts"],
                    "ret": r["ret"], "size": r.get("size", 1.0)})
    return out


def _looks(lab, day):
    """The day's look events: each coin's decision 15 s after it first shows 85% (the bot's own look)."""
    key = (id(lab), lab.unlocked(), day)
    if key not in _LOOKS:                    # both finalists read the same looks (a few hundred rows a day)
        S = _samples(lab, day)
        _LOOKS[key] = S if S.empty else wild.events(S).reset_index(drop=True)
    return _LOOKS[key]


_LOOKS: dict = {}


def _knn_score(E, lib, k):
    X, L = wild.knn_space(E), wild.knn_space(lib)
    mu, sd = L.mean(0), L.std(0) + 1e-6
    L, X = (L - mu) / sd, (X - mu) / sd
    y = np.clip(lib["ret"].to_numpy(float), -100.0, 200.0)
    return np.array([y[np.argsort(((L - row) ** 2).sum(1))[:k]].mean() for row in X])


def knn_look(lab, day):
    """Nearest-neighbour path matching at the bot's own look (15 s after a coin first shows 85%): the 25 discovery
    coins whose last two minutes of price and flow and whose climb from the scanner's first look were most alike;
    buy (at 85-97%) when their mean outcome clears the frozen bar."""
    import pandas as pd

    if "knn" not in _MODELS:
        _MODELS["knn"] = (pd.read_parquet(MODELS / "knn_lib.parquet"), json.loads((MODELS / "knn.json").read_text()))
    lib, meta = _MODELS["knn"]
    if day < meta["start"]:              # the walk-forward's burn-in days: too few earlier days to match against
        return []
    lib = lib[lib["day"] < day]          # neighbours from earlier days only (on a discovery day: the walk-forward)
    E = _looks(lab, day)
    if E.empty:
        return []
    sc = _knn_score(E, lib, meta["k"])
    enter = (sc > meta["enter"]) & ((E["x"] >= 0.85) & (E["x"] <= 0.97)).to_numpy()
    return _out(lab, day, wild.simulate(E, enter, cap=meta.get("cap")))


def look_gbm(lab, day):
    """A small GBM at the bot's own look (one decision a coin): the same price, flow, climb and market features,
    fitted on earlier days' looks to the net outcome of buying there and holding to the hybrid exit; buy (at 85-97%)
    when it forecasts a gain. On a discovery day it loads the walk-forward's model for that day (fitted on the days
    before it), on a later day the one fitted on every discovery day."""
    meta = json.loads((MODELS / "look_gbm.json").read_text())
    if day < meta["start"]:
        return []
    name = "look_gbm" if day > meta["last_discovery_day"] else f"look_gbm_{day}"
    if not (MODELS / f"{name}.txt").exists():
        return []                            # a discovery day outside the walk-forward (none after the burn-in)
    if name not in _MODELS:
        import lightgbm as lgb

        _MODELS[name] = lgb.Booster(model_file=str(MODELS / f"{name}.txt"))
    E = _looks(lab, day)
    if E.empty:
        return []
    pred = _MODELS[name].predict(E[meta["feats"]].to_numpy(np.float32))
    enter = (pred > meta["enter"]) & ((E["x"] >= 0.85) & (E["x"] <= 0.97)).to_numpy()
    return _out(lab, day, wild.simulate(E, enter, cap=meta.get("cap")))


def early_gbm(lab, day):
    """The early universe (added Nov 15 once wallets() landed): every trigger coin, 120 s after the scanner first
    sees it at 60%+, whether or not it ever reaches 85%. A small GBM fitted on earlier days' such moments (the last
    two minutes' price and flow, the climb so far, the market) forecasts the net outcome of buying then and holding
    to the hybrid exit (or the curve, by 59 min after the trigger); buy (at 97% or under) when it forecasts a gain;
    2 slots. On a discovery day the walk-forward's model for that day, on a later day the one fitted on every
    discovery day."""
    meta = json.loads((MODELS / "early_look_gbm.json").read_text())
    if day < meta["start"]:
        return []
    name = "early_look_gbm" if day > meta["last_discovery_day"] else f"early_look_gbm_{day}"
    if not (MODELS / f"{name}.txt").exists():
        return []
    if name not in _MODELS:
        import lightgbm as lgb

        _MODELS[name] = lgb.Booster(model_file=str(MODELS / f"{name}.txt"))
    S = _samples(lab, day, early=True)
    if S.empty:
        return []
    E = wild.events(S, at_s=meta["at_s"]).reset_index(drop=True)
    if E.empty:
        return []
    pred = _MODELS[name].predict(E[meta["feats"]].to_numpy(np.float32))
    enter = (pred > meta["enter"]) & (E["x"] <= meta["top"]).to_numpy()
    return _out(lab, day, wild.simulate(E, enter, cap=meta.get("cap")))


FINALISTS: dict = {}
if (MODELS / "knn_lib.parquet").exists():
    FINALISTS["wild_knn_look"] = knn_look
if (MODELS / "look_gbm.json").exists():
    FINALISTS["wild_look_gbm"] = look_gbm
if (MODELS / "early_look_gbm.json").exists():
    FINALISTS["wild_early_gbm"] = early_gbm
