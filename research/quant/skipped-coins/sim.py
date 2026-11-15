"""Executable trade simulation through qlab only: curve entries at/after seen_ts, 2 s fills, audited costs,
pool exits no later than g+900."""
import math
import numpy as np
import qlab

HOLD_S = 7200.0


def isnum(x):
    return x is not None and not (isinstance(x, float) and math.isnan(x))


def hybrid_exit(entry_px, g, pts, ppx, cts, cpx, entry_ts, cost, late=300.0, check=30.0, mult=1.1):
    """Today's hybrid exit from a curve entry. Returns (exit_ts, ret) or None if it can't be priced."""
    if isnum(g) and g <= entry_ts + HOLD_S:
        p30 = qlab.pool_px_at(pts, ppx, g, g + check + qlab.LATENCY_S)
        if p30 is None:
            return None
        if p30 < mult * entry_px:
            return g + check + qlab.LATENCY_S, qlab.net(entry_px, p30, 'amm', cost=cost)
        p = qlab.pool_px_at(pts, ppx, g, g + late + qlab.LATENCY_S)
        return g + late + qlab.LATENCY_S, qlab.net(entry_px, p, 'amm', cost=cost)
    t = entry_ts + HOLD_S + qlab.LATENCY_S
    p = qlab.price_at(cts, cpx, t)
    return t, qlab.net(entry_px, p, 'curve', cost=cost)


def curve_entry(coin, cts, cpx, decision_ts):
    qlab.check_entry(coin, decision_ts)
    g = coin['g'] if isnum(coin['g']) else None
    px = qlab.fill_curve(cts, cpx, decision_ts, g)
    return px


def first_cross(cts, cpx, t0, level, top=None):
    """First trade at/after t0 with px >= level (and <= top if given): its ts, else None. Decision = that trade's
    second + 1 s (block times are whole seconds; a look sees the seconds that are over)."""
    i0 = int(np.searchsorted(cts, t0, side='left'))
    for i in range(i0, len(cts)):
        if cpx[i] >= level and (top is None or cpx[i] <= top):
            return float(cts[i]) + 1.0
    return None
