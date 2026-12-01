"""The pairs-trading engine (PLAN.md section 4): pair choice, the one-day-wait trading rule, slot accounting.

Everything is vectorized over pairs: K pairs at once (the strategy's 20, or 1,000 random draws x 20).
Time index t = 0 is the formation's last close; t = 1..T are the trading days.
"""
import numpy as np

EG_CRIT = -3.36  # MacKinnon (2010), 5%, two variables with a constant, about 250 observations


def ssd_matrix(pn):
    """Sum of squared differences between every two columns of pn (F x N normalized prices)."""
    sq = (pn * pn).sum(0)
    d = sq[:, None] + sq[None, :] - 2.0 * (pn.T @ pn)
    np.fill_diagonal(d, np.inf)
    return np.maximum(d, 0.0)


def same_asset_mask(pn, corr_max=0.995):
    """True where two columns' daily returns correlate above corr_max in the formation (the same asset twice)."""
    r = np.diff(np.log(pn), axis=0)
    r = r - r.mean(0)
    sd = np.sqrt((r * r).sum(0))
    sd[sd == 0] = np.inf
    c = (r.T @ r) / np.outer(sd, sd)
    np.fill_diagonal(c, 0.0)
    return c > corr_max


def nearest_partner_pairs(pn, top, allowed=None):
    """Gatev et al.: match each stock with its smallest-SSD partner; rank the unique pairs by SSD; keep `top`.
    `allowed` (N x N bool) restricts partners (same industry). Returns a list of (i, j, ssd), i < j."""
    d = ssd_matrix(pn)
    d[same_asset_mask(pn)] = np.inf
    if allowed is not None:
        d[~allowed] = np.inf
    j = d.argmin(1)
    best = {}
    for i in range(d.shape[0]):
        v = d[i, j[i]]
        if np.isfinite(v):
            a, b = (i, int(j[i])) if i < j[i] else (int(j[i]), i)
            best[(a, b)] = v
    out = sorted(((v, a, b) for (a, b), v in best.items()))[:top]
    return [(a, b, v) for v, a, b in out]


def eg_fit(y, x):
    """Engle-Granger on columns: OLS y = a + b x (F x K each), then an ADF test (one lag, no constant) on the
    residuals. Returns (t-statistic, a, b, residual sd, residuals at the last row)."""
    xm, ym = x.mean(0), y.mean(0)
    xc = x - xm
    b = (xc * (y - ym)).sum(0) / (xc * xc).sum(0)
    a = ym - b * xm
    e = y - a - b * x
    de = np.diff(e, axis=0)
    yv, x1, x2 = de[1:], e[1:-1], de[:-1]
    s11, s22, s12 = (x1 * x1).sum(0), (x2 * x2).sum(0), (x1 * x2).sum(0)
    t1, t2 = (x1 * yv).sum(0), (x2 * yv).sum(0)
    det = s11 * s22 - s12 ** 2
    g = (s22 * t1 - s12 * t2) / det
    p = (s11 * t2 - s12 * t1) / det
    res = yv - g * x1 - p * x2
    s2 = (res * res).sum(0) / (yv.shape[0] - 2)
    tstat = g / np.sqrt(s2 * s22 / det)
    return tstat, a, b, e.std(0, ddof=1)


def eg_both(lp, i, j):
    """Both orderings; keep the one with the lower t-statistic. Returns (tstat, dep, indep, a, b, sd)."""
    t1, a1, b1, s1 = eg_fit(lp[:, i], lp[:, j])
    t2, a2, b2, s2 = eg_fit(lp[:, j], lp[:, i])
    use1 = t1 <= t2
    dep = np.where(use1, i, j)
    ind = np.where(use1, j, i)
    return (np.where(use1, t1, t2), dep, ind, np.where(use1, a1, a2), np.where(use1, b1, b2),
            np.where(use1, s1, s2))


def coint_pairs(pn, top, max_tested=5000, chunk=1000):
    """Rad, Low & Faff (2016): pairs in SSD order (all pairs), the first `top` that pass Engle-Granger at 5%.
    Returns (list of (dep, indep, a, b, sd, ssd, tstat), number tested)."""
    d = ssd_matrix(pn)
    d[same_asset_mask(pn)] = np.inf
    n = d.shape[0]
    iu, ju = np.triu_indices(n, 1)
    v = d[iu, ju]
    k = min(max_tested, int(np.isfinite(v).sum()))
    order = np.argsort(v, kind='stable')[:k]
    lp = np.log(pn)
    out, tested = [], 0
    for s in range(0, k, chunk):
        idx = order[s:s + chunk]
        t, dep, ind, a, b, sd = eg_both(lp, iu[idx], ju[idx])
        for q in range(len(idx)):
            tested += 1
            if t[q] < EG_CRIT:
                out.append((int(dep[q]), int(ind[q]), a[q], b[q], sd[q], v[idx[q]], t[q]))
                if len(out) == top:
                    return out, tested
    return out, tested


class Legs:
    """Per-asset arrays over t = 0..T for one portfolio (columns = assets of the formation universe)."""

    def __init__(self, rl, rs, cl, cs, carry, last_ok, bench=None):
        self.rl, self.rs, self.cl, self.cs, self.carry = rl, rs, cl, cs, carry
        self.last_ok = last_ok  # last t with a usable price, contiguous from t = 0 (T if it trades to the end)
        self.bench = bench      # (T+1,) benchmark daily return subtracted in long-only mode, or None


def simulate(gap, thr, A, B, legs, long_only=False, record=False, wait=1):
    """Run the rule on K pairs. gap: (T+1) x K, gap = A minus B (positive: A is rich -> short A, long B).
    wait=1: trades are done at the close after the signal (the plan); wait=0: at the signal's close (context).
    Returns pnl (T+1 x K, row 0 = 0), value (T+1 x K, slot values, row 0 = 1), opened (K bool) and, if record,
    a list of trades (k, t_open, t_close, value at open, profit after costs, converged)."""
    T1, K = gap.shape
    T = T1 - 1
    pos = np.zeros(K, np.int8)        # +1: long B / short A; -1: long A / short B
    pend_open = np.zeros(K, np.int8)
    pend_close = np.zeros(K, bool)
    L = np.zeros(K)
    S = np.zeros(K)
    V = np.ones(K)
    t_open = np.zeros(K, np.int32)
    v_open = np.zeros(K)
    acc = np.zeros(K)                  # profit of the open trade so far
    opened = np.zeros(K, bool)
    dead = np.zeros(K, bool)           # wiped-out slots (Amendment 3)
    pnl = np.zeros((T1, K))
    val = np.ones((T1, K))
    trades = []
    last_ok = np.minimum(legs.last_ok[A], legs.last_ok[B])
    ar = np.arange(K)

    def legs_of():
        return np.where(pos > 0, B, A), np.where(pos > 0, A, B)

    def close(mask, t, converged):
        if not mask.any():
            return
        lg, sg = legs_of()
        cost = legs.cl[t, lg] * L + (0.0 if long_only else legs.cs[t, sg] * S)
        cost = np.where(mask, cost, 0.0)
        V[:] -= cost
        pnl[t] -= cost
        acc[:] -= cost
        if record:
            for k in ar[mask]:
                trades.append((int(k), int(t_open[k]), int(t), float(v_open[k]), float(acc[k]), bool(converged[k])))
        pos[mask] = 0
        L[mask] = 0.0
        S[mask] = 0.0
        pend_close[mask] = False

    def open_(mask, t):
        if not mask.any():
            return
        pos[mask] = pend_open[mask]
        lg, sg = legs_of()
        cost = legs.cl[t, lg] * V + (0.0 if long_only else legs.cs[t, sg] * V)
        cost = np.where(mask, cost, 0.0)
        L[mask] = V[mask]
        if not long_only:
            S[mask] = V[mask]
        v_open[mask] = V[mask]
        V[:] -= cost
        pnl[t] -= cost
        acc[mask] = -cost[mask]
        t_open[mask] = t
        opened[mask] = True

    def signals(t):
        g = gap[t]
        crossed = (pos != 0) & ~pend_close & (pos * g <= 0)
        pend_close[crossed] = True
        flat = (pos == 0) & (t < last_ok) & ~dead
        sig = flat & (np.abs(g) > thr)
        pend_open[sig] = np.sign(g[sig]).astype(np.int8)

    for t in range(1, T1):
        # 1. Mark open positions to market (they were set at an earlier close).
        op = pos != 0
        if op.any():
            lg, sg = legs_of()
            rl = np.nan_to_num(legs.rl[t, lg])
            if long_only:
                p = L * (rl - (0.0 if legs.bench is None else legs.bench[t]))
                L[:] = np.where(op, L * (1 + rl), 0.0)
            else:
                rs = np.nan_to_num(legs.rs[t, sg])
                newL, newS = L * (1 + rl), S * (1 + rs)
                p = (newL - L) - (newS - S) + np.nan_to_num(legs.carry[t, sg]) * S
                L[:] = np.where(op, newL, 0.0)
                S[:] = np.where(op, newS, 0.0)
            p = np.where(op, p, 0.0)
            V[:] += p
            pnl[t] += p
            acc[:] += p
            # Amendment 3: a slot can't lose more than it holds. At zero or below the pair is closed (a margin call
            # or liquidation), the slot is set to zero and stays empty for the rest of the period.
            wiped = op & (V <= 0)
            if wiped.any():
                pnl[t] -= np.where(wiped, V, 0.0)
                acc[:] -= np.where(wiped, V, 0.0)
                V[wiped] = 0.0
                L[wiped] = 0.0
                S[wiped] = 0.0
                dead[wiped] = True
                close(wiped, t, np.zeros(K, bool))
                pend_open[wiped] = 0
        if wait:
            # 2. A close signalled at the previous close is done now. 3. Likewise an open, if both legs trade.
            close(pend_close & (pos != 0), t, np.ones(K, bool))
            open_((pend_open != 0) & (pos == 0) & (t <= last_ok), t)
            pend_open[:] = 0
            if t < T:
                signals(t)
        elif t < T:
            signals(t)
            close(pend_close & (pos != 0), t, np.ones(K, bool))
            signals(t)  # a pair closed today may open again at once (only if the gap is wide the other way)
            open_((pend_open != 0) & (pos == 0) & (t <= last_ok), t)
            pend_open[:] = 0
        # 4. A leg's prices end today, or the period ends: close what is open (converged if the gap has crossed).
        m = (pos != 0) & ((t >= last_ok) | (t == T))
        close(m, t, pend_close | (pos * gap[t] <= 0))
        val[t] = V
    return pnl, val, opened, trades


def portfolio_returns(pnl, val, groups):
    """Daily returns of portfolios made of column groups (D x n index array): sum of profit / sum of slot values
    the day before (committed capital). Returns (T+1) x D (row 0 = 0)."""
    P = pnl[:, groups].sum(2)
    Vp = val[:, groups].sum(2)
    out = np.zeros_like(P)
    out[1:] = P[1:] / Vp[:-1]
    return out


def employed_returns(pnl, val, opened, groups):
    """The same, counting only the pairs that opened at least once (NaN if none did)."""
    w = opened[groups].astype(float)
    P = (pnl[:, groups] * w).sum(2)
    Vp = (val[:, groups] * w).sum(2)
    out = np.full_like(P, np.nan)
    with np.errstate(invalid='ignore', divide='ignore'):
        out[1:] = P[1:] / Vp[:-1]
    out[0] = 0.0
    return out


def block_bootstrap_p(x, block=6, n=10000, seed=20261130):
    """Share of moving-block bootstrap resamples (blocks of `block` months, with replacement, same length) whose
    mean is 0 or below. Returns (P, the resampled means)."""
    x = np.asarray(x, float)
    m = len(x)
    rng = np.random.default_rng(seed)
    nb = int(np.ceil(m / block))
    starts = rng.integers(0, m - block + 1, size=(n, nb))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]).reshape(n, -1)[:, :m]
    means = x[idx].mean(1)
    return float((means <= 0).mean()), means
