"""The five tests (PLAN.md 6) and shared steps for fit.py and score.py."""
import hashlib
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import candles as K  # noqa: E402
import common as C  # noqa: E402
import data as D  # noqa: E402
import engine as E  # noqa: E402

TESTS = {
    "T1": {"market": "crypto1d", "rule": "buy", "candidates": K.BULL, "label": "Crypto daily: buy on bullish"},
    "T2": {"market": "crypto1d", "rule": "sell", "candidates": K.BEAR, "label": "Crypto daily: sell on bearish"},
    "T3": {"market": "crypto1d", "rule": "both", "candidates": K.ALL, "label": "Crypto daily: all patterns"},
    "T4": {"market": "crypto4h", "rule": "both", "candidates": K.ALL, "label": "Crypto 4-hour: all patterns"},
    "T5": {"market": "stocks", "rule": "both", "candidates": K.ALL, "label": "SPY + QQQ daily: all patterns"},
}
K_TESTS = 5
ALPHA = 0.05 / K_TESTS
MIN_SIGNALS = 30
CODE_FILES = ["common.py", "candles.py", "data.py", "engine.py", "study.py", "fit.py", "score.py"]


def build(market, until=None):
    """until: 'fit' cuts every series at the fit period's end before anything is computed."""
    kind = "stocks" if market == "stocks" else "crypto"
    u = None if until is None else D.ymd_to_ms(E.PERIODS[kind]["fit"][1])
    if market == "crypto1d":
        return E.build_crypto("1d", u)
    if market == "crypto4h":
        return E.build_crypto("4h", u)
    return E.build_stocks(until=u)


def setup(m, period):
    sl = E.slots(m, period)
    times, nlive = E.grid(m, sl)
    return sl, times, nlive


def evaluate(m, sl, times, patterns, rule, H, reps, rng, ret_key="oo", cash_rate=None):
    """The rule vs holding and vs random entries on one period: the numbers the bar and the fit use."""
    port, pos_all = E.run(m, sl, times, patterns, rule, H, ret_key, cash_rate)
    hold, _ = E.run(m, sl, times, [], rule, H, ret_key, cash_rate, hold=True)
    dt, dr = E.daily(m, times, port)
    _, dh = E.daily(m, times, hold)
    d = dr - dh
    rand, own = E.random_stats(m, sl, pos_all, rule, reps, rng, ret_key, cash_rate)
    T = len(times)
    bars_per_day = T / len(dt)
    return {"port": port, "hold": hold, "pos_all": pos_all, "d": d, "dt": dt, "rand_sums": rand, "own_sum": own,
            "D_hold": float(d.mean()), "D_rand_per_bar": float((own - rand.mean()) / T),
            "D_rand": float((own - rand.mean()) / T * bars_per_day), "bars": T, "days": len(dt),
            "check_own_vs_run": float(abs(own - port.sum()))}


def code_hash():
    h = {}
    for f in CODE_FILES:
        p = os.path.join(C.HERE, f)
        if os.path.exists(p):
            h[f] = hashlib.sha256(open(p, "rb").read()).hexdigest()
    return h


def jsonable(x):
    if isinstance(x, dict):
        return {str(k): jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [jsonable(v) for v in x]
    if isinstance(x, np.generic):
        return x.item()
    if isinstance(x, float) and not np.isfinite(x):
        return None
    return x
