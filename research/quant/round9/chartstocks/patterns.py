"""Lo, Mamaysky & Wang (2000) chart-pattern detector, vectorised over rolling windows (PLAN.md section 3).

For one price series it fits a Nadaraya-Watson kernel regression (Gaussian kernel, close on the day number) to every
window of L + D = 38 trading days, finds the turning points of the smoothed curve (sign changes of its derivative at
whole days), maps each to the highest (lowest) close within one day of it, and checks the paper's ten definitions on
the extrema whose last one falls on day L - 1 of the window (D = 3 days before its end). A pattern found in the window
starting at day t is "detected" at the window's last day t + L + D - 1: only closes up to that day are used.

Bandwidth: a fixed H_FIXED trading days, chosen on simulated random walks to reproduce the paper's own counts in
simulated prices (calibrate.py; PLAN.md section 3). The paper's literal rule (0.3 x the leave-one-out cross-validated
bandwidth, chosen per window) is kept as detect_cv() for the record only.
"""
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

L, D = 35, 3
W = L + D
NAMES = ['HS', 'IHS', 'BTOP', 'BBOT', 'TTOP', 'TBOT', 'RTOP', 'RBOT', 'DTOP', 'DBOT']
H_FIXED = 1.75
# Bandwidth grid for the literal cross-validation rule (trading days), log-spaced.
H_GRID = np.exp(np.linspace(np.log(0.5), np.log(40.0), 61))

_x = np.arange(W, dtype=float)
_dx = _x[:, None] - _x[None, :]          # tau - s


def _kern(h):
    return np.exp(-0.5 * (_dx / h) ** 2)


def _cv_bandwidths(Y):
    """Leave-one-out cross-validated bandwidth for each row of Y (n x W). Returns grid indices."""
    best = np.full(len(Y), np.inf)
    arg = np.zeros(len(Y), int)
    for g, h in enumerate(H_GRID):
        K = _kern(h)
        np.fill_diagonal(K, 0.0)
        pred = (Y @ K.T) / K.sum(1)
        err = ((Y - pred) ** 2).sum(1)
        better = err < best
        best[better] = err[better]
        arg[better] = g
    return arg


def _deriv_sign(Y, h):
    """Sign of the derivative of the kernel estimate at each whole day (n x W)."""
    K = _kern(h)
    Kp = -(_dx / h ** 2) * K               # d/dtau of K((tau - s) / h), up to the kernel's constant
    S0, S1 = K.sum(1), Kp.sum(1)
    return np.sign((Y @ Kp.T) * S0 - (Y @ K.T) * S1)


def _extrema_rows(P, sgn):
    """For one window: list of (day, close, +1 max / -1 min) in time order, from sign changes of m'."""
    out = []
    s = sgn.copy()
    # a zero derivative (flat closes) carries the previous sign, so the turn is dated where the sign next changes
    for k in range(1, W):
        if s[k] == 0:
            s[k] = s[k - 1]
    for tau in range(W - 1):
        a, b = s[tau], s[tau + 1]
        if a > 0 and b < 0:
            lo, hi = max(tau - 1, 0), min(tau + 1, W - 1)
            j = lo + int(np.argmax(P[lo:hi + 1]))
            out.append((j, P[j], 1))
        elif a < 0 and b > 0:
            lo, hi = max(tau - 1, 0), min(tau + 1, W - 1)
            j = lo + int(np.argmin(P[lo:hi + 1]))
            out.append((j, P[j], -1))
    return out


def _scan(Yv, sg, starts):
    """Classify the windows that can have an extremum on day L - 1 (a turn at days L - 2 .. L)."""
    s = sg
    turn = (s[:, :-1] * s[:, 1:]) < 0
    cand = np.where(turn[:, L - 2:L + 1].any(1) | (s == 0).any(1))[0]
    out = []
    for r in cand:
        ext = _extrema_rows(Yv[r], sg[r])
        if not ext:
            continue
        for name, (up, lo) in classify(ext).items():
            out.append((int(starts[r]) + W - 1, name, float(up), float(lo)))
    return out


def detect(px, valid=None, h=H_FIXED):
    """Scan one series with a fixed bandwidth. px: closes (NaN where missing); valid[t]: the window starting at t
    may be used. Returns a list of (detect_index, name, upper, lower); detect_index = window start + W - 1."""
    if len(px) < W:
        return []
    Y = sliding_window_view(np.asarray(px, float), W)
    ok = np.isfinite(Y).all(1)
    if valid is not None:
        ok &= np.asarray(valid[:len(Y)], bool)
    idx = np.where(ok)[0]
    if len(idx) == 0:
        return []
    Yv = np.ascontiguousarray(Y[idx])
    return _scan(Yv, _deriv_sign(Yv, h), idx)


def detect_cv(px, bw_mult=0.3):
    """The paper's literal rule: per-window bandwidth = bw_mult x the leave-one-out CV bandwidth (record only)."""
    Y = np.ascontiguousarray(sliding_window_view(np.asarray(px, float), W))
    g = _cv_bandwidths(Y)
    out = []
    for gi in np.unique(g):
        rows = np.where(g == gi)[0]
        out += _scan(Y[rows], _deriv_sign(Y[rows], bw_mult * H_GRID[gi]), rows)
    return out


def _within(a, b, tol):
    m = 0.5 * (a + b)
    return abs(a - m) <= tol * m and abs(b - m) <= tol * m


def _within_all(vals, tol):
    m = float(np.mean(vals))
    return all(abs(v - m) <= tol * m for v in vals)


def classify(ext):
    """The paper's ten definitions on a window's extrema; only patterns whose final extremum is on day L - 1.

    Returns {name: (upper, lower)}: the pattern's last peak and last trough (used only by the breakout rule)."""
    found = {}
    days = [e[0] for e in ext]
    if (L - 1) not in days:
        return found
    k = days.index(L - 1)
    if k >= 4:
        E = [e[1] for e in ext[k - 4:k + 1]]
        typ = ext[k - 4][2]
        alt = all(ext[k - 4 + i][2] == typ * (-1) ** i for i in range(5))
        if alt:
            E1, E2, E3, E4, E5 = E
            if typ > 0:
                # bounds = (the pattern's last peak, its last trough): used only by the breakout rule
                b = (E5, E4)
                if E3 > E1 and E3 > E5 and _within(E1, E5, 0.015) and _within(E2, E4, 0.015):
                    found['HS'] = b
                if E1 < E3 < E5 and E2 > E4:
                    found['BTOP'] = b
                if E1 > E3 > E5 and E2 < E4:
                    found['TTOP'] = b
                tops, bots = [E1, E3, E5], [E2, E4]
                if _within_all(tops, 0.0075) and _within_all(bots, 0.0075) and min(tops) > max(bots):
                    found['RTOP'] = b
            else:
                b = (E4, E5)
                if E3 < E1 and E3 < E5 and _within(E1, E5, 0.015) and _within(E2, E4, 0.015):
                    found['IHS'] = b
                if E1 > E3 > E5 and E2 < E4:
                    found['BBOT'] = b
                if E1 < E3 < E5 and E2 > E4:
                    found['TBOT'] = b
                tops, bots = [E2, E4], [E1, E3, E5]
                if _within_all(tops, 0.0075) and _within_all(bots, 0.0075) and min(tops) > max(bots):
                    found['RBOT'] = b
    # Double top / bottom: E1 = the window's first extremum; Ea (Eb) = the highest max (lowest min) after it must be
    # the extremum on day L - 1, within 1.5% of E1 and more than 22 trading days after it.
    if ext:
        d1, p1, t1 = ext[0]
        last = ext[k]
        later = [e for e in ext[1:] if e[2] == t1]
        if later and last[2] == t1 and last[0] - d1 > 22:
            if t1 > 0:
                top = max(later, key=lambda e: e[1])
                if top[0] == last[0] and top[1] == last[1] and _within(p1, last[1], 0.015):
                    found['DTOP'] = (last[1], np.nan)
            else:
                bot = min(later, key=lambda e: e[1])
                if bot[0] == last[0] and bot[1] == last[1] and _within(p1, last[1], 0.015):
                    found['DBOT'] = (np.nan, last[1])
    return found
