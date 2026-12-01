"""Trades, costs, nulls, the calendar-time portfolio and the block bootstrap (PLAN.md sections 3e-7)."""
import numpy as np

FLOOR = 1e6          # DV floor ($ a day)
SMALL = 1e7          # V4: small targets, DV below $10 million
NEAR, DRAW = 50, 20  # null: 20 drawn from the 50 nearest in log DV


def side_cost(dv):
    """Per-side cost by DV tier (half-spread + 0.05% slippage)."""
    return np.where(dv >= 1e8, 0.0010, np.where(dv >= 2e7, 0.0020, np.where(dv >= 5e6, 0.0035, 0.0065)))


class Panel:
    def __init__(self, z):
        self.cal = z['cal']
        self.syms = list(z['syms'])
        self.C = z['C']
        self.T = z['T']
        self.DV = z['DV']
        self.nd = len(self.cal)
        self.col = {s: j for j, s in enumerate(self.syms)}
        valid = np.isfinite(self.C)
        self.last = np.where(valid.any(0), self.nd - 1 - np.argmax(valid[::-1], axis=0), -1)
        self.first = np.where(valid.any(0), np.argmax(valid, axis=0), self.nd)
        self.spy = self.C[:, 0].astype(np.float64)
        self.month = (self.cal // 100).astype(np.int64)

    def move(self, t, j):
        """Close-to-close move on day t (arrays allowed)."""
        prev = self.C[np.maximum(t - 1, 0), j]
        return self.C[t, j] / prev - 1

    def eligible(self, t, j):
        dv = self.DV[t, j]
        return bool(self.T[t, j]) and np.isfinite(dv) and dv >= FLOOR


def leg_paths(P, t0, j, H, cost_mult=1.0, with_cost=True):
    """Value paths of $1 bought at the close of t0 (arrays of trades) and held H days or to the series end.

    Returns (vals [n, H+1] with NaN after the exit, t1 exit index, gross return). vals[:, k] is the value at the close
    of t0 + k after costs (entry cost at k = 0, exit cost on the exit day)."""
    t0 = np.asarray(t0)
    j = np.asarray(j)
    t1 = np.minimum(t0 + H, P.last[j])
    k = np.arange(H + 1)
    tt = np.minimum(t0[:, None] + k[None, :], P.nd - 1)
    px = P.C[tt, j[:, None]].astype(np.float64)
    rel = px / px[:, :1]
    live = (t0[:, None] + k[None, :]) <= t1[:, None]
    rel[~live] = np.nan
    gross = rel[np.arange(len(t0)), t1 - t0] - 1
    if not with_cost:
        return rel, t1, gross
    dv = P.DV[t0, j].astype(np.float64)
    c = side_cost(dv) * cost_mult
    cin = c * np.where(np.abs(P.move(t0, j)) > 0.04, 2, 1)
    cout = c * np.where(np.abs(P.move(t1, j)) > 0.04, 2, 1)
    vals = rel * (1 - cin)[:, None]
    vals[np.arange(len(t0)), t1 - t0] *= (1 - cout)
    return vals, t1, gross


def spy_paths(spy_index, t0, H, t1):
    """SPY legs over the same days as each trade (no cost); spy_index is a price or total-return index."""
    k = np.arange(H + 1)
    tt = np.minimum(np.asarray(t0)[:, None] + k[None, :], len(spy_index) - 1)
    rel = spy_index[tt] / spy_index[tt[:, :1]]
    rel[(np.asarray(t0)[:, None] + k[None, :]) > np.asarray(t1)[:, None]] = np.nan
    return rel


def null_candidates(P, t, j, rng):
    """The NEAR pool stocks nearest in log DV on day t (eligible that day, not the target), as column indexes."""
    dv = P.DV[t]
    ok = P.T[t] & np.isfinite(dv) & (dv >= FLOOR)
    ok[0] = False
    ok[j] = False
    cand = np.where(ok)[0]
    d = np.abs(np.log(dv[cand]) - np.log(P.DV[t, j]))
    order = np.argsort(d + rng.random(len(d)) * 1e-9)
    return cand[order[:NEAR]]


def portfolio_monthly(P, t0, vals):
    """Calendar-time portfolio from value paths: daily return = (sum of values) / (sum of previous values, 1 on the
    entry day) - 1 over open trades; compounded by month. Returns (months, monthly return, days-with-position)."""
    n, w = vals.shape
    base = np.ones_like(vals)
    base[:, 1:] = vals[:, :-1]
    tt = np.asarray(t0)[:, None] + np.arange(w)[None, :]
    live = np.isfinite(vals)
    num = np.bincount(tt[live], weights=vals[live], minlength=P.nd)
    den = np.bincount(tt[live], weights=base[live], minlength=P.nd)
    r = np.where(den > 0, num / np.where(den > 0, den, 1) - 1, 0.0)
    return r, den > 0


def monthly(P, r, mask_days):
    """Daily returns -> (month keys, compounded monthly returns) over the months from the first to the last active day."""
    act = np.where(mask_days)[0]
    if len(act) == 0:
        return np.array([]), np.array([])
    lo, hi = act[0], act[-1]
    m = P.month[lo:hi + 1]
    lr = np.log1p(r[lo:hi + 1])
    keys, inv = np.unique(m, return_inverse=True)
    return keys, np.expm1(np.bincount(inv, weights=lr))


def mbb_p(e, L, n=10000, seed=20261201):
    """Moving-block bootstrap of the mean of series e (blocks of L): share of resampled means <= 0."""
    e = np.asarray(e, dtype=np.float64)
    m = len(e)
    if m == 0:
        return np.nan
    L = max(1, min(L, m))
    rng = np.random.default_rng(seed)
    nb = int(np.ceil(m / L))
    starts = rng.integers(0, m - L + 1, size=(n, nb))
    idx = (starts[:, :, None] + np.arange(L)[None, None, :]).reshape(n, -1)[:, :m]
    means = e[idx].mean(1)
    return float(np.mean(means <= 0))


def build(P, trades, H, spy_pr, spy_tr, rng, cost_mult=1.0, null=True):
    """All legs for a set of trades (t0, j arrays). Returns a dict with the per-trade numbers and the monthly series."""
    t0, j = trades
    vals, t1, gross = leg_paths(P, t0, j, H, cost_mult)
    net = vals[np.arange(len(t0)), t1 - t0] - 1
    spy = spy_paths(spy_pr, t0, H, t1)
    spyt = spy_paths(spy_tr, t0, H, t1)
    out = {'t0': t0, 'j': j, 't1': t1, 'gross': gross, 'net': net,
           'spy': spy[np.arange(len(t0)), t1 - t0] - 1, 'spy_tr': spyt[np.arange(len(t0)), t1 - t0] - 1}
    rp, act = portfolio_monthly(P, t0, vals)
    rs, _ = portfolio_monthly(P, t0, spy)
    rst, _ = portfolio_monthly(P, t0, spyt)
    keys, mp = monthly(P, rp, act)
    _, ms = monthly(P, rs, act)
    _, mst = monthly(P, rst, act)
    out.update(months=keys, m_port=mp, m_spy=ms, m_spy_tr=mst, vals=vals, act=act)
    if null:
        cands = [null_candidates(P, a, b, rng) for a, b in zip(t0, j)]
        out['cands'] = cands
        nv = np.zeros_like(vals)
        nret = np.zeros(len(t0))
        for i, (a, cs) in enumerate(zip(t0, cands)):
            pick = rng.choice(cs, size=min(DRAW, len(cs)), replace=False)
            v, tt1, _ = leg_paths(P, np.full(len(pick), a), pick, H, cost_mult)
            # a null stock whose series ends early sits in cash until the trade's exit
            v = np.where(np.isnan(v), np.nan, v)
            for q in range(len(pick)):
                if tt1[q] < t1[i]:
                    v[q, tt1[q] - a + 1:t1[i] - a + 1] = v[q, tt1[q] - a]
            v[:, t1[i] - a + 1:] = np.nan
            nv[i] = np.nanmean(v, axis=0) if len(pick) else np.nan
            nret[i] = nv[i, t1[i] - a] - 1
        nv[np.isnan(vals)] = np.nan
        rn, _ = portfolio_monthly(P, t0, nv)
        _, mn = monthly(P, rn, act)
        out.update(null_net=nret, m_null=mn, null_vals=nv)
    return out


def uncentred(P, res, H, spy_pr, rng, n=1000):
    """Share of random portfolios (one random near-size stock per trade) whose mean monthly excess over SPY is at least
    the real portfolio's."""
    t0, cands, t1 = res['t0'], res['cands'], res['t1']
    real = np.mean(res['m_port'] - res['m_spy'])
    ok = np.array([len(c) > 0 for c in cands])
    t0, t1 = t0[ok], t1[ok]
    cl = [c for c in cands if len(c)]
    hits, means = 0, []
    for _ in range(n):
        j = np.array([c[rng.integers(len(c))] for c in cl])
        vals, tt1, _ = leg_paths(P, t0, j, H)
        rp, act = portfolio_monthly(P, t0, vals)
        spy = spy_paths(spy_pr, t0, H, tt1)
        rs, _ = portfolio_monthly(P, t0, spy)
        _, mp = monthly(P, rp, act)
        _, ms = monthly(P, rs, act)
        m = float(np.mean(mp - ms))
        means.append(m)
        hits += m >= real
    return hits / n, float(np.median(means))
