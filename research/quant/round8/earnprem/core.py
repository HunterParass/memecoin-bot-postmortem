"""Shared calculations for the earnings-announcement-premium test (PLAN.md sections 3-7). Numpy on dense day x stock
arrays: T trading days by N companies."""
import numpy as np
import pandas as pd

import common

CAP = 0.05          # no stock above 5% of the account
SPY_SIDE = 0.0002   # SPY bought or sold as idle money, per side
SKIP_DAYS = 25      # skip rule: an announcement in the 25 trading days up to the buy day
EV_MIN = 400        # expected-volume ranks need 400 windows in the previous 365 days
ERAS = [('2005-2008', 2005, 2008), ('2009-2016', 2009, 2016), ('2017-2021', 2017, 2021), ('2022-2026', 2022, 2026)]
WINDOWS = {'[-5,+1]': (5, 1), '[-10,+2]': (10, 2)}
FIT_END = '2016-12-30'
SCORE_START = '2017-01-03'


# ---------- data ----------

def load(end=None):
    """The panel and announcements, cut at `end` (a date string) if given: nothing after it is loaded."""
    z = np.load(common.S + 'panel/panel.npz', allow_pickle=False)
    p = {k: z[k] for k in z.files}
    dates = pd.DatetimeIndex(p['dates'].astype('datetime64[ns]'))
    T = len(dates) if end is None else int(dates.searchsorted(pd.Timestamp(end), side='right'))
    for k in ('adj', 'raw_has', 'dvol', 'med63', 'vdays', 'member', 'exdiv', 'spy', 'irx'):
        p[k] = p[k][:T]
    p['dates'] = dates[:T]
    p['T'], p['N'] = p['adj'].shape
    p['last_raw'] = np.minimum(p['last_raw'], T - 1)
    c = np.load(common.S + 'panel/chains.npz')
    keep = c['F'] < T
    p['ch_j'], p['ch_F'] = c['j'][keep], c['F'][keep]
    o = np.lexsort((p['ch_F'], p['ch_j']))
    p['ch_j'], p['ch_F'] = p['ch_j'][o], p['ch_F'][o]
    p['ch_key'] = p['ch_j'].astype(np.int64) * 100000 + p['ch_F']
    a = p['adj']
    R = np.zeros_like(a)
    R[1:] = a[1:] / a[:-1] - 1
    R[np.isnan(R)] = 0.0
    p['R'] = R
    p['Rspy'] = np.r_[0.0, p['spy'][1:] / p['spy'][:-1] - 1]
    p['tb'] = np.r_[0.0, p['irx'][:-1] / 100 / 252]
    p['elig'] = p['member'] & ~np.isnan(a) & (p['vdays'] >= 40) & ~np.isnan(p['med63'])
    p['cost'] = side_cost(p['med63'], R)
    # Trading days beyond the data (weekdays) so an expected date after the last day still has an index.
    extra = pd.bdate_range(dates[T - 1] + pd.Timedelta(days=1), periods=40)
    p['dates_ext'] = p['dates'].append(extra)
    return p


def side_cost(size, R, mult=1.0):
    """Per-side cost: by size, plus 0.05% slippage, doubled on a day the stock moved more than 4%."""
    base = np.where(size >= 5e8, 0.0005, np.where(size >= 1e8, 0.0010, 0.0020)) + 0.0005
    return mult * base * np.where(np.abs(R) > 0.04, 2.0, 1.0)


def spinoff_days(p):
    """Amendment 4 robustness check: member days where the stock fell more than 20% and more than 20 points below
    SPY, with no announcement by the company within 2 trading days (spin-offs show up like this in price-only data)."""
    R = p['R']
    t, j = np.where((R < -0.20) & (R - p['Rspy'][:, None] < -0.20) & p['member'])
    far = chains_between(p, j, t - 2, t + 2) == 0
    return t[far], j[far]


# ---------- windows ----------

def chains_between(p, j, lo, hi):
    """Number of announcements of company j with first day 0 in [lo, hi] (vectorized)."""
    kj = j.astype(np.int64) * 100000
    return (np.searchsorted(p['ch_key'], kj + hi, side='right') -
            np.searchsorted(p['ch_key'], kj + np.maximum(lo, 0), side='left'))


def nearest_actual(p, j, E, within=20):
    """Nearest announcement F of company j to day E, as F - E (NaN if none within +-within days)."""
    kj = j.astype(np.int64) * 100000
    k = np.searchsorted(p['ch_key'], kj + E, side='left')
    best = np.full(len(j), np.nan)
    for kk in (k - 1, k):
        ok = (kk >= 0) & (kk < len(p['ch_key']))
        kk = np.clip(kk, 0, len(p['ch_key']) - 1)
        same = ok & (p['ch_j'][kk] == j)
        d = (p['ch_F'][kk] - E).astype(float)
        d[~same] = np.nan
        better = ~np.isnan(d) & (np.isnan(best) | (np.abs(d) < np.abs(best)))
        best[better] = d[better]
    best[np.abs(best) > within] = np.nan
    return best


def forecast_windows(p, a, b, hindsight=False):
    """One window per announcement, a year later (or around the announcement itself if hindsight).

    Returns a dict of arrays: j, src (announcement index), E, start, end (trading-day indices; end may pass the
    data), buy, skipped, eligible, hit (an actual announcement inside the window), near (nearest actual F - E)."""
    T = p['T']
    j, F = p['ch_j'], p['ch_F']
    if hindsight:
        E = F.copy()
    else:
        target = p['dates'][F] + pd.Timedelta(days=364)
        E = p['dates_ext'].searchsorted(target, side='left')
    start, end = E - a, E + b
    buy = start - 1
    ok = (buy >= 0) & (buy < T)
    j, F, E, start, end, buy = j[ok], F[ok], E[ok], start[ok], end[ok], buy[ok]
    src = np.where(ok)[0]
    skipped = np.zeros(len(j), bool) if hindsight else chains_between(p, j, buy - SKIP_DAYS, buy) > 0
    eligible = p['elig'][buy, j]
    hit = chains_between(p, j, start, np.minimum(end, T - 1)) > 0
    near = nearest_actual(p, j, E)
    return {'j': j, 'src': src, 'F_src': F, 'E': E, 'start': start, 'end': end, 'buy': buy, 'skipped': skipped,
            'eligible': eligible, 'hit': hit, 'near': near, 'a': a, 'b': b}


def expected_volume(p, w):
    """EV of each window: mean dollar volume on last year's day 0 and day 1 over the median of the 63 days ending
    11 days before it (NaN if fewer than 40 of those days have a volume)."""
    dv = p['dvol']
    T = p['T']
    F, j = w['F_src'], w['j']
    num = np.nanmean(np.stack([dv[np.clip(F, 0, T - 1), j], dv[np.clip(F + 1, 0, T - 1), j]]), axis=0)
    ev = np.full(len(j), np.nan)
    for k in range(len(j)):
        lo, hi = F[k] - 73, F[k] - 10
        if lo < 0:
            continue
        x = dv[lo:hi, j[k]]
        x = x[~np.isnan(x)]
        if len(x) >= 40 and np.median(x) > 0:
            ev[k] = num[k] / np.median(x)
    return ev


def high_ev(p, w, use, ev):
    """Top third of EV against the windows whose buy day fell in the 365 calendar days before (>= 400 of them)."""
    bd = p['dates_ext'][w['buy']].values.astype('datetime64[D]')
    m = use & ~np.isnan(ev)
    idx = np.where(m)[0]
    order = idx[np.argsort(bd[idx], kind='stable')]
    bd_s, ev_s = bd[order], ev[order]
    high = np.zeros(len(ev), bool)
    ranked = np.zeros(len(ev), bool)
    uniq = np.unique(bd_s)
    lo_all = np.searchsorted(bd_s, uniq - np.timedelta64(365, 'D'), side='left')
    hi_all = np.searchsorted(bd_s, uniq, side='left')
    same_hi = np.searchsorted(bd_s, uniq, side='right')
    for u in range(len(uniq)):
        lo, hi = lo_all[u], hi_all[u]
        if hi - lo < EV_MIN:
            continue
        q = np.percentile(ev_s[lo:hi], 200 / 3)
        ids = order[hi:same_hi[u]]
        ranked[ids] = True
        high[ids] = ev[ids] >= q
    return high, ranked


# ---------- holdings ----------

def runs_of(span_j, span_s, span_e, p):
    """Hold matrix H (T x N) from spans (merged where they overlap), cut at each stock's last close."""
    T, N = p['T'], p['N']
    s = np.maximum(span_s, 0)
    e = np.minimum(np.minimum(span_e, T - 1), p['last_raw'][span_j])
    ok = e >= s
    s, e, jj = s[ok], e[ok], span_j[ok]
    ln = e - s + 1
    rows = np.repeat(s - np.r_[0, np.cumsum(ln)[:-1]], ln) + np.arange(ln.sum())
    H = np.zeros((T, N), bool)
    H[rows, np.repeat(jj, ln)] = True
    return H


def runs_from_H(H):
    """Consecutive held days per stock: arrays j, s, e (inclusive)."""
    d = np.diff(H.astype(np.int8), axis=0, prepend=0, append=0)
    st = np.argwhere(d.T == 1)    # (j, t) sorted by j then t
    en = np.argwhere(d.T == -1)
    return st[:, 0], st[:, 1], en[:, 1] - 1


def size_matrix(p, rj, rs, re_):
    """Each held day carries the stock's size on its run's buy day (for value weights)."""
    T, N = p['T'], p['N']
    SZ = np.zeros((T, N))
    ln = re_ - rs + 1
    rows = np.repeat(rs - np.r_[0, np.cumsum(ln)[:-1]], ln) + np.arange(ln.sum())
    SZ[rows, np.repeat(rj, ln)] = np.repeat(p['med63'][np.maximum(rs - 1, 0), rj], ln)
    return SZ


def weights(H, SZ=None, cap=CAP):
    """Target weights for each day: equal (SZ None) or proportional to SZ, none above cap; the rest is idle."""
    n = H.sum(1)
    if SZ is None:
        return H * np.minimum(1.0 / np.maximum(n, 1), cap)[:, None]
    S = np.where(H, np.nan_to_num(SZ), 0.0)
    capped = np.zeros_like(H)
    w = np.zeros(H.shape)
    for _ in range(100):
        free = H & ~capped
        mass = 1.0 - cap * capped.sum(1)
        tot = (S * free).sum(1)
        w = np.where(capped, cap, np.where(free, S * (mass / np.where(tot > 0, tot, 1.0))[:, None], 0.0))
        new = (w > cap + 1e-12) & ~capped
        if not new.any():
            break
        capped |= new
    return w


def portfolio(p, W, idle='spy', cost_mult=1.0, R=None):
    """Daily net returns of holding target weights W (set at the previous close), idle money in SPY or T-bills.

    Returns dict: net (T,), gross, cost (paid at each close, charged to the next day), turnover split."""
    R = p['R'] if R is None else R
    ri = p['Rspy'] if idle == 'spy' else p['tb']
    wi = 1.0 - W.sum(1)
    gross = (W * R).sum(1) + wi * ri
    g1 = 1.0 + gross
    WD = W * (1.0 + R) / g1[:, None]
    WDi = wi * (1.0 + ri) / g1
    dW = np.abs(W[1:] - WD[:-1])                       # trades at the close of day t, t = 0..T-2
    c = p['cost'][:-1] * cost_mult
    ex = (W[1:] == 0) | (WD[:-1] == 0)                  # entries and exits (vs rebalancing)
    stock_cost = (dW * c).sum(1)
    di = np.abs(wi[1:] - WDi[:-1])
    idle_cost = di * (SPY_SIDE if idle == 'spy' else 0.0)
    cost = np.r_[0.0, stock_cost + idle_cost]
    net = g1 * (1.0 - cost) - 1.0
    return {'net': net, 'gross': gross, 'cost': cost,
            'to_entry_exit': np.r_[0.0, (dW * ex).sum(1)], 'to_rebalance': np.r_[0.0, (dW * ~ex).sum(1)],
            'to_idle': np.r_[0.0, di], 'cost_entry_exit': np.r_[0.0, (dW * ex * c).sum(1)],
            'n': (W > 0).sum(1), 'idle': wi}


# ---------- placebo ----------

def own_window_matrix(p, a, b):
    """X (T x N): the stock is inside one of its own expected windows (same rule, before skip/eligibility)."""
    w = forecast_windows(p, a, b)
    T, N = p['T'], p['N']
    s = np.clip(w['start'], 0, T)
    e = np.minimum(w['end'], T - 1)
    ok = e >= s
    s, e, jj = s[ok], e[ok], w['j'][ok]
    ln = e - s + 1
    rows = np.repeat(s - np.r_[0, np.cumsum(ln)[:-1]], ln) + np.arange(ln.sum())
    X = np.zeros((T, N), bool)
    X[rows, np.repeat(jj, ln)] = True
    return X


class Placebo:
    """Draws placebo portfolios: each real run replaced by a run on the same days in a random member eligible on the
    run's buy day, not the real stock and not inside its own expected window on any of those days."""

    def __init__(self, p, H, X):
        self.p = p
        rj, rs, re_ = runs_from_H(H)
        keep = rs >= 1
        self.rj, self.rs, self.re = rj[keep], rs[keep], re_[keep]
        CX = np.vstack([np.zeros((1, p['N']), np.int32), np.cumsum(X, axis=0, dtype=np.int32)])
        busy = np.zeros((len(self.rj), p['N']), bool)
        for c0 in range(0, len(self.rj), 5000):  # in chunks (memory)
            sl = slice(c0, c0 + 5000)
            busy[sl] = (CX[self.re[sl] + 1] - CX[self.rs[sl]]) > 0
        ok = p['elig'][self.rs - 1] & ~busy
        ok[np.arange(len(self.rj)), self.rj] = False
        self.cnt = ok.sum(1)
        mx = int(self.cnt.max())
        self.cand = np.full((len(self.rj), max(mx, 1)), -1, np.int32)
        for k in range(len(self.rj)):  # padded candidate lists
            c = np.where(ok[k])[0]
            self.cand[k, :len(c)] = c
        self.has = self.cnt > 0
        self.clashes_left = 0

    def draw(self, rng):
        """One placebo: a stock per run, no stock in two runs whose days overlap (so the placebo holds as many stocks
        each day as the strategy). Clashes are redrawn up to 200 times; any left are merged (counted)."""
        n = len(self.rj)
        pick = np.full(n, -1, np.int64)
        h = np.where(self.has)[0]
        pick[h] = self.cand[h, (rng.random(len(h)) * self.cnt[h]).astype(int)]
        rs, re_ = self.rs[h].astype(np.int64), self.re[h].astype(np.int64)
        big = 10 ** 7
        self.clashes_left = 0
        for _ in range(200):
            ph = pick[h]
            order = np.lexsort((rs, ph))
            k_s = ph[order] * big + rs[order]
            cm = np.maximum.accumulate(ph[order] * big + re_[order])
            clash = k_s <= np.r_[-1, cm[:-1]]
            if not clash.any():
                break
            redo = h[order[clash]]
            pick[redo] = self.cand[redo, (rng.random(len(redo)) * self.cnt[redo]).astype(int)]
        else:
            self.clashes_left = int(clash.sum())
        m = pick >= 0
        return pick[m], self.rs[m], self.re[m]


# ---------- statistics ----------

def monthly(p, net, s0, s1):
    """Calendar-month compounded returns of daily returns net[s0..s1]."""
    d = p['dates'][s0:s1 + 1]
    m = (d.year * 12 + d.month - 1).values
    m = m - m[0]
    return np.expm1(np.bincount(m, weights=np.log1p(net[s0:s1 + 1])))


def sharpe(m, rf):
    x = m - rf
    sd = x.std(ddof=1)
    return float(x.mean() / sd * np.sqrt(12)) if sd > 0 else np.nan


def boot_vs(ms, mb, rf, rng, B=10000, block=3):
    """Moving-block bootstrap of months (strategy and benchmark together). Returns P(mean diff <= 0),
    P(Sharpe diff <= 0) and the 5th/95th percentiles of both differences."""
    M = len(ms)
    nb = int(np.ceil(M / block))
    st = rng.integers(0, M - block + 1, size=(B, nb))
    idx = (st[:, :, None] + np.arange(block)[None, None, :]).reshape(B, -1)[:, :M]
    a, b, r = ms[idx], mb[idx], rf[idx]
    dm = a.mean(1) - b.mean(1)
    xa, xb = a - r, b - r
    sa = xa.mean(1) / xa.std(1, ddof=1) * np.sqrt(12)
    sb = xb.mean(1) / xb.std(1, ddof=1) * np.sqrt(12)
    ds = sa - sb
    return {'P_return': float((dm <= 0).mean()), 'P_sharpe': float((ds <= 0).mean()),
            'diff_return_p5_p95': [float(np.percentile(dm, 5)), float(np.percentile(dm, 95))],
            'diff_sharpe_p5_p95': [float(np.percentile(ds, 5)), float(np.percentile(ds, 95))]}


def perf(net, dates):
    w = np.cumprod(1 + net)
    years = (dates[-1] - dates[0]).days / 365.25
    dd = w / np.maximum.accumulate(np.r_[1.0, w])[1:] - 1
    return {'end_2000': round(float(2000 * w[-1]), 0), 'cagr': round(float(w[-1] ** (1 / years) - 1), 4),
            'max_dd': round(float(dd.min()), 4), 'years': round(years, 2)}
