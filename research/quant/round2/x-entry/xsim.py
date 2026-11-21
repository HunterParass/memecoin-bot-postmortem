"""x-entry: the entry engine. A buy decided at a 5-s scan p sees the curve trades with ts <= p - 1 s (the bot's
look: history_backtest.LOOK_LAG_S), fills at the curve's price 2 s later (qlab.fill_curve; none if the curve
completed first: a missed buy), and then sells by today's hybrid exactly as exits/exitsim.py does (judged at g+30 s
against 1.1x the graduation price, else the agent's buys at g+294-306 s; the 2 h curve time stop from the fill).

The hybrid's pool exit doesn't depend on the entry (its 1.1x is against the graduation price), so it is computed once
a coin (`prep`) and every entry of that coin reuses it; `check()` confirms this against exitsim.simulate.
"""

from __future__ import annotations

import math

import numpy as np

import xdata
from xdata import qlab, xs

G = qlab.G
LAT = qlab.LATENCY_S
POLL = 5.0
LAG = 1.0
HYB = xs.P()
COST = qlab.costs()
T_STOP = HYB["time_stop_s"]
R_G = 115.005   # the curve's virtual SOL at completion (30 virtual + ~85 real): SOL left to complete at price x*G is
                # about R_G * (1 - sqrt(x)) on a standard constant-product curve


def prep(coin: dict) -> dict:
    coin["_G"] = G
    coin["X"] = coin["X_ts"] = None
    if coin["g"] is not None and len(coin["pts"]):
        d, why = xs.pool_exit(coin, HYB)
        coin["X"] = xs.pool_fill_px(qlab, coin, d + LAT)
        coin["X_ts"] = d + LAT
        coin["X_why"] = why
    return coin


def fill_at(coin, d: float):
    """The curve fill of a buy decided at d (price, fill time), or None if the curve completed first."""
    p = qlab.fill_curve(coin["cts"], coin["cpx"], d, coin["g"])
    return None if p is None else (p, d + LAT)


def exit_of(coin, e0: float):
    """(price, venue, ts) of today's hybrid for a position filled at e0, or None if it can't be priced."""
    g = coin["g"]
    if g is not None and g <= e0 + T_STOP:
        if coin["X"] is None:
            return None
        return coin["X"], "amm", coin["X_ts"]
    d = e0 + T_STOP
    if coin["curve_end"] is not None and d + LAT > coin["curve_end"]:
        return None
    px, venue, t = xs.curve_fill(qlab, coin, d)
    if px is None:
        return None
    return px, venue, t


def ret_at(coin, d: float, extra_fee: float = 0.0):
    """Net % of a buy decided at scan d under today's hybrid: (ret, fill_px, fill_ts, exit_ts) or
    ('missed', ...) when the curve completed before the fill, or None when the exit can't be priced."""
    f = fill_at(coin, d)
    if f is None:
        return "missed"
    px, e0 = f
    x = exit_of(coin, e0)
    if x is None:
        return None
    r = qlab.net(px, x[0], x[1], 0, COST) - extra_fee
    return r, px, e0, x[2]


def visible(coin, p: float) -> int:
    """Index one past the last trade a look at p can see (ts <= p - LAG)."""
    return int(np.searchsorted(coin["cts"], p - LAG, side="right"))


def x_at(coin, p: float):
    i = visible(coin, p)
    return None if i == 0 else coin["cpx"][i - 1] / G


def completed_by(coin, p: float) -> bool:
    g = coin["g"]
    return g is not None and g + LAG <= p


def scans(coin, start: float, end: float):
    """The 5-s scans from start (a scan) to end."""
    n = int(max(0, math.floor((end - start) / POLL + 1e-9))) + 1
    return start + POLL * np.arange(n)


def check(coins, n: int = 400) -> dict:
    """Today's hybrid at the look's fill: this engine against exitsim.simulate (the calibrated one)."""
    gaps = []
    for c in coins[:n]:
        if c["look_ts"] is None:
            continue
        r = ret_at(c, c["look_ts"])
        if not isinstance(r, tuple):
            continue
        cc = dict(c)
        cc["entry_ts"], cc["entry_px"] = r[2], r[1]
        s = xs.simulate(qlab, cc, HYB, COST)
        if s is None:
            continue
        gaps.append(r[0] - s["ret"])
    g = np.array(gaps)
    return {"n": len(g), "max_abs_gap": float(np.abs(g).max()) if len(g) else None,
            "mean_gap": float(g.mean()) if len(g) else None}


# ------------------------------------------------------------------ the scan state (what the bot can see at p)


def state(coin, p: float) -> dict:
    """Features at scan p from trades with ts <= p - 1 s only."""
    cts, cpx, csol, cbuy = coin["cts"], coin["cpx"], coin["csol"], coin["cbuy"]
    i = visible(coin, p)
    if i == 0:
        return {}
    x = cpx[i - 1] / G
    t85 = coin["t85"] if coin["t85"] is not None and coin["t85"] <= p - LAG else None
    lo85 = int(np.searchsorted(cts, (t85 if t85 else coin["t60"]) - 0.5, side="left"))
    hi = cpx[lo85:i].max() / G if i > lo85 else x
    lo = cpx[lo85:i].min() / G if i > lo85 else x
    out = {"x": x, "hi": hi, "dd": 1 - x / hi if hi > 0 else 0.0, "rise": x / lo - 1 if lo > 0 else 0.0,
           "t_look": p - coin["look_ts"] if coin["look_ts"] else np.nan,
           "t85": p - t85 if t85 else np.nan, "t60": p - coin["t60"],
           "age": p - coin["created"] if coin["created"] else np.nan,
           "remain": R_G * (1 - math.sqrt(min(1.0, x)))}
    for w in (10, 30, 60, 180):
        j = int(np.searchsorted(cts, p - LAG - w, side="right"))
        s, b = csol[j:i], cbuy[j:i]
        bs, ss = float(s[b].sum()), float(s[~b].sum())
        out[f"buy{w}"] = bs
        out[f"sell{w}"] = ss
        out[f"net{w}"] = bs - ss
        out[f"n{w}"] = i - j
        out[f"maxsell{w}"] = float(s[~b].max()) if (~b).any() else 0.0
        k = j - 1
        x0 = cpx[k] / G if k >= 0 else x
        out[f"mom{w}"] = x / x0 - 1 if x0 > 0 else 0.0
    pace = max(out["net60"], 0.0) / 60.0
    out["eta"] = min(3600.0, out["remain"] / pace) if pace > 0 else 3600.0
    out["buyshare30"] = out["buy30"] / (out["buy30"] + out["sell30"]) if out["buy30"] + out["sell30"] > 0 else 0.5
    return out


FEATS = ["x", "hi", "dd", "rise", "t_look", "t85", "t60", "age", "remain", "eta", "buyshare30"] + \
    [f"{k}{w}" for w in (10, 30, 60, 180) for k in ("buy", "sell", "net", "n", "maxsell", "mom")]


def load(verbose=False):
    cs = xdata.load(verbose=verbose)
    return [prep(c) for c in cs]
