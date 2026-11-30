"""Cross-check the C simulators against slow, independent Python versions on real TRAINING runs (starts before
Dec 2024, valued before Dec 2, 2024). Run: python -I verify.py"""
import datetime as dt
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as cm  # noqa: E402

NONE, BUY, SELL = 0, 1, 2


def path(o, h, lo, c):
    return [o, lo, h, c] if c >= o else [o, h, lo, c]


def py_grid(C, i0, i1, lv, f):
    """General per-line order book (no gap shortcut)."""
    n = len(lv) - 1
    p0 = C.o[i0]
    g = int(np.argmin(np.abs(lv - p0)))
    state = np.array([BUY if j < g else (SELL if j > g else NONE) for j in range(n + 1)])
    q = cm.INVEST / (lv[:g].sum() + (n - g) * p0 * (1 + f))
    coin = q * (n - g)
    cash = cm.INVEST - coin * p0 * (1 + f)
    for i in range(i0, i1):
        pts = path(C.o[i], C.h[i], C.l[i], C.c[i])
        tk = C.tk[i]
        for a, b in zip(pts[:-1], pts[1:]):
            if b < a:
                hits = [j for j in range(n + 1) if state[j] == BUY and lv[j] >= b + tk]
                for j in hits:
                    state[j] = NONE
                    cash -= q * lv[j] * (1 + f)
                    coin += q
                for j in hits:
                    assert state[j + 1] == NONE
                    state[j + 1] = SELL
            elif b > a:
                hits = [j for j in range(n + 1) if state[j] == SELL and lv[j] <= b - tk]
                for j in hits:
                    state[j] = NONE
                    cash += q * lv[j] * (1 - f)
                    coin -= q
                for j in hits:
                    assert state[j - 1] == NONE
                    state[j - 1] = BUY
    return cash + coin * C.c[i1 - 1]


def py_inf(C, i0, i1, g, fl, f):
    p0 = C.o[i0]
    nd = int(np.floor(np.log(1 / fl) / np.log(1 + g) + 1e-9))
    V = cm.INVEST / ((1 + f) + nd * g / (1 + g) * (1 + f))
    cash, coin, k = cm.INVEST - V * (1 + f), V / p0, 0
    for i in range(i0, i1):
        pts = path(C.o[i], C.h[i], C.l[i], C.c[i])
        tk = C.tk[i]
        for a, b in zip(pts[:-1], pts[1:]):
            while b < a and k > -nd and p0 * (1 + g) ** (k - 1) >= b + tk:
                p = p0 * (1 + g) ** (k - 1)
                cash -= (V / p - coin) * p * (1 + f)
                coin, k = V / p, k - 1
            while b > a and p0 * (1 + g) ** (k + 1) <= b - tk:
                p = p0 * (1 + g) ** (k + 1)
                cash += (coin - V / p) * p * (1 - f)
                coin, k = V / p, k + 1
    return cash + coin * C.c[i1 - 1]


def py_dca(C, i0, i1, d, v, tp, nso, f):
    sizes = [v ** k for k in range(nso)]
    unit = cm.INVEST / (1 + sum(sizes))
    cash, coin, cost, inround, nxt = cm.INVEST, 0.0, 0.0, False, i0
    for i in range(i0, i1):
        if not inround and i >= nxt:
            base = C.o[i]
            coin, cost, cash, inround, filled = unit / base, unit, cash - unit * (1 + f), True, 0
        pts = path(C.o[i], C.h[i], C.l[i], C.c[i])
        tk = C.tk[i]
        for a, b in zip(pts[:-1], pts[1:]):
            if not inround:
                break
            if b < a:
                while filled < nso and base * (1 - d * (filled + 1)) >= b + tk:
                    s = unit * sizes[filled]
                    coin += s / (base * (1 - d * (filled + 1)))
                    cost += s
                    cash -= s * (1 + f)
                    filled += 1
            elif b > a and cost / coin * (1 + tp) <= b - tk:
                cash += coin * cost / coin * (1 + tp) * (1 - f)
                coin, cost, inround, nxt = 0.0, 0.0, False, i + 2
    return cash + coin * C.c[i1 - 1]


rng = np.random.default_rng(3)
worst = 0.0
for coin in cm.COINS:
    C = cm.Coin(coin)
    starts = cm.mondays(cm.TRAIN_FIRST[coin], dt.date(2024, 8, 26))
    for s in rng.choice(len(starts), 2, replace=False):
        smin = cm.minute_of(starts[s])
        i0, i1 = C.idx(smin), C.idx(smin + 13 * cm.WEEK)
        for kind, n, step in (("arith", 7, 0.005), ("geo", 180, 0.02)):
            lo, up = cm.ai_range(C, smin, n)
            lv = cm.grid_levels(lo, up, step, kind)
            a, b = cm.run_grid(C, i0, i1, lv)[0], py_grid(C, i0, i1, lv, cm.FEE)
            worst = max(worst, abs(a - b) / b)
        a, b = cm.run_inf(C, i0, i1, 0.01, 0.9)[0], py_inf(C, i0, i1, 0.01, 0.9, cm.FEE)
        worst = max(worst, abs(a - b) / b)
        a, b = cm.run_dca(C, i0, i1, 0.01, 2.0, 0.03)[0], py_dca(C, i0, i1, 0.01, 2.0, 0.03, 6, cm.FEE)
        worst = max(worst, abs(a - b) / b)
        print(coin, starts[s], "checked", flush=True)
print(f"largest relative difference C vs Python: {worst:.2e}")
assert worst < 1e-8
print("verify ok")
