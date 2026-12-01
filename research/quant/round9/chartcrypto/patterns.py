"""Chart-pattern detection after Lo, Mamaysky and Wang (2000), "Foundations of Technical Analysis", J. Finance 55(4).

Per window of l + d = 38 bars (l = 35, d = 3): a Gaussian-kernel Nadaraya-Watson fit of the closes on the bar index;
local extrema where the sign of the fit's derivative changes; each matched to the highest (lowest) close within one
bar of it; the ten patterns of the paper's Section II.A on five consecutive extrema whose last one is on bar l - 1 of
the window (the pattern is seen d bars later, at the window's last close).

The bandwidth: the paper uses 0.3 x the window's cross-validation bandwidth. As printed (eqs. 8, 12-13) that rule
smooths almost every extremum away, and the usual leave-one-out version traces every wiggle (PLAN.md section 2.2,
from synthetic random walks only), so neither reproduces the paper's own random-walk pattern counts. The frozen
bandwidth is a fixed H_FIXED bars, calibrated on synthetic random walks to the paper's random-walk frequency of the
patterns that don't depend on volatility. The paper's CV rule is kept here as a diagnostic (cv_bandwidth).
"""
from functools import lru_cache

import numpy as np

L = 35
DLAG = 3
WIN = L + DLAG
H_FIXED = 1.4                                  # bars; PLAN.md section 2.2 (calibrate.py)
PATTERNS = ["HS", "IHS", "BTOP", "BBOT", "TTOP", "TBOT", "RTOP", "RBOT", "DTOP", "DBOT"]
HS_TOL = 0.015
RECT_TOL = 0.0075
DT_TOL = 0.015
DT_GAP = 22
CV_GRID = np.exp(np.linspace(np.log(0.5), np.log(40.0), 64))   # diagnostic only
CV_FACTOR = 0.3

_X = np.arange(WIN, dtype=float)
_D = _X[:, None] - _X[None, :]


@lru_cache(maxsize=64)
def fit_ops(h):
    """Fit operator S and derivative operator dS at bandwidth h (fit = window @ S.T, slope = window @ dS.T)."""
    k = np.exp(-0.5 * (_D / h) ** 2)
    g = k.sum(1)
    s = k / g[:, None]
    kp = -(_D / h ** 2) * k                    # d/dt of the kernel weight on close s, at fit point t
    ds = kp / g[:, None] - s * (kp.sum(1) / g)[:, None]
    return s, ds


def _cv_ops(literal):
    ops = []
    for h in CV_GRID:
        k = np.exp(-0.5 * (_D / h) ** 2)
        den = k.sum(1) - (0.0 if literal else 1.0)
        a = k.copy()
        np.fill_diagonal(a, 0.0)
        ops.append(a / den[:, None])
    return np.stack(ops)


def cv_bandwidth(W, literal=True, chunk=4096):
    """Diagnostic: the paper's per-window CV bandwidth h* (bars) for each window (rows of W). literal=True is
    eqs. (12)-(13) as printed: the omitted close leaves the weighted sum but its kernel weight stays in g_h (eq. 8
    sums over all observations); literal=False is the usual leave-one-out."""
    ops = _cv_ops(literal)
    out = np.empty(len(W))
    for i in range(0, len(W), chunk):
        w = W[i:i + chunk]
        fit = np.einsum("nj,hkj->nhk", w, ops)
        cv = ((w[:, None, :] - fit) ** 2).mean(2)
        out[i:i + chunk] = CV_GRID[cv.argmin(1)]
    return out


def windows(close):
    """All rolling windows of WIN closes, each scaled by its first close (the fit is scale-free)."""
    n = len(close) - WIN + 1
    if n <= 0:
        return np.empty((0, WIN)), np.empty(0, dtype=np.int64)
    idx = np.arange(n)[:, None] + np.arange(WIN)[None, :]
    W = close[idx]
    return W / W[:, :1], np.arange(n)


def extrema(w, dsign):
    """Extrema of one window: list of (kernel_bar, is_max, price_bar, price). dsign: the sign of the fit's slope at
    bars 0..WIN-1 (zeros carried from the previous bar). An extremum at bar k: the slope's sign differs at k and k+1
    (paper: Sgn(m'(t)) = -Sgn(m'(t+1))); its price is the highest (lowest) close in [k-1, k+1]."""
    ex = []
    for k in range(WIN - 1):
        a, b = dsign[k], dsign[k + 1]
        if a != 0 and b != 0 and a != b:
            is_max = a > 0
            lo, hi = max(k - 1, 0), min(k + 1, WIN - 1)
            seg = w[lo:hi + 1]
            j = lo + int(seg.argmax() if is_max else seg.argmin())
            ex.append((k, is_max, j, float(w[j])))
    return ex


def _within(vals, tol):
    m = float(np.mean(vals))
    return all(abs(v - m) <= tol * m for v in vals)


def classify(ex):
    """Patterns completed by the extremum on kernel bar L-1. Returns (names, the five extrema or None, E1, Ea/Eb)."""
    found = []
    upto = [e for e in ex if e[0] <= L - 1]
    if not upto or upto[-1][0] != L - 1:
        return found, None
    last = upto[-1]
    five = upto[-5:] if len(upto) >= 5 else None
    if five is not None:
        e1, e2, e3, e4, e5 = (e[3] for e in five)
        if five[0][1]:                         # E1 is a maximum
            if e3 > e1 and e3 > e5 and _within([e1, e5], HS_TOL) and _within([e2, e4], HS_TOL):
                found.append("HS")
            if e1 < e3 < e5 and e2 > e4:
                found.append("BTOP")
            if e1 > e3 > e5 and e2 < e4:
                found.append("TTOP")
            tops, bots = [e1, e3, e5], [e2, e4]
            if _within(tops, RECT_TOL) and _within(bots, RECT_TOL) and min(tops) > max(bots):
                found.append("RTOP")
        else:
            if e3 < e1 and e3 < e5 and _within([e1, e5], HS_TOL) and _within([e2, e4], HS_TOL):
                found.append("IHS")
            if e1 > e3 > e5 and e2 < e4:
                found.append("BBOT")
            if e1 < e3 < e5 and e2 > e4:
                found.append("TBOT")
            tops, bots = [e2, e4], [e1, e3, e5]
            if _within(tops, RECT_TOL) and _within(bots, RECT_TOL) and min(tops) > max(bots):
                found.append("RBOT")
    # Double top / bottom: E1 = the window's first extremum; Ea (Eb) = the highest maximum (lowest minimum) after it
    # up to bar L-1; it must be the extremum completing the pattern on bar L-1; tops more than 22 bars apart.
    first, later = upto[0], upto[1:]
    if first[1] and last[1] and later:
        a = max((e for e in later if e[1]), key=lambda e: e[3])
        if a is last and _within([first[3], a[3]], DT_TOL) and a[2] - first[2] > DT_GAP:
            found.append("DTOP")
    if (not first[1]) and (not last[1]) and later:
        b = min((e for e in later if not e[1]), key=lambda e: e[3])
        if b is last and _within([first[3], b[3]], DT_TOL) and b[2] - first[2] > DT_GAP:
            found.append("DBOT")
    return found, five


def detect(close, h=H_FIXED):
    """Every pattern in a close series (no gaps). Returns (records, stats). A record: window start bar, the bar the
    pattern is seen (the window's last bar), the pattern, its extrema [(bar, price / window's first close)], and the
    window's first close."""
    close = np.asarray(close, dtype=float)
    W, starts = windows(close)
    if len(W) == 0:
        return [], {"windows": 0, "extrema_per_window": float("nan")}
    _, ds = fit_ops(float(h))
    sg = np.sign(W @ ds.T)
    change = (sg[:, 1:] != sg[:, :-1]) & (sg[:, 1:] != 0) & (sg[:, :-1] != 0)
    n_ext = change.sum(1)
    cand = np.nonzero(change[:, L - 1])[0]      # an extremum on bar L-1
    out = []
    for r in cand:
        s = sg[r].copy()
        for k in range(1, WIN):
            if s[k] == 0:
                s[k] = s[k - 1]
        ex = extrema(W[r], s)
        names, five = classify(ex)
        if not names:
            continue
        t0 = int(starts[r])
        upto = [e for e in ex if e[0] <= L - 1]
        for nm in names:
            rec = {"start": t0, "seen": t0 + WIN - 1, "pattern": nm, "first_close": float(close[t0])}
            if nm in ("DTOP", "DBOT"):
                rec["ext"] = [(t0 + upto[0][2], upto[0][3]), (t0 + upto[-1][2], upto[-1][3])]
            else:
                rec["ext"] = [(t0 + e[2], e[3]) for e in five]
            out.append(rec)
    return out, {"windows": int(len(W)), "extrema_per_window": float(n_ext.mean())}


def boundary_lines(rec):
    """Upper and lower boundary of a triangle, rectangle or broadening pattern as functions of the absolute bar
    (price units). Rectangles: horizontal at the highest top and the lowest bottom. Triangles and broadening
    formations: least-squares lines through the tops and through the bottoms (two or three points each)."""
    scale = rec["first_close"]
    pts = [(b, p * scale) for b, p in rec["ext"]]
    top_first = rec["pattern"] in ("BTOP", "TTOP", "RTOP")
    tops = pts[0::2] if top_first else pts[1::2]
    bots = pts[1::2] if top_first else pts[0::2]
    if rec["pattern"] in ("RTOP", "RBOT"):
        hi, lo = max(p for _, p in tops), min(p for _, p in bots)
        return (lambda b: hi), (lambda b: lo)

    def line(p):
        x = np.array([q[0] for q in p], dtype=float)
        y = np.array([q[1] for q in p], dtype=float)
        slope, icept = np.polyfit(x, y, 1)
        return lambda b: slope * b + icept
    return line(tops), line(bots)
