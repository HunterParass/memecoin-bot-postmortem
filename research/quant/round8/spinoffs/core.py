"""The study's machinery (PLAN.md sections 4-8): prices on SPY's calendar with the planned data fixes, costs,
positions, the monthly (calendar-time) portfolio, the random size-matched null, the block bootstrap and the $2,000
accounts. Pure functions on numpy arrays; no downloads."""
import csv
import gzip
import os

import numpy as np

import common

NAS = common.S + 'nasdaq/'


# ---------- prices ----------

def read_series(sym):
    """(dates, open, close, volume) lists from the saved Nasdaq file, or None."""
    p = NAS + sym.replace('/', '.') + '.csv.gz'
    if not os.path.exists(p):
        return None
    d, o, c, v = [], [], [], []
    with gzip.open(p, 'rt') as f:
        for r in csv.DictReader(f):
            d.append(r['date'])
            o.append(float(r['open']) if r['open'] else np.nan)
            c.append(float(r['close']))
            v.append(float(r['volume']) if r['volume'] else 0.0)
    return d, o, c, v


class Calendar:
    """SPY's trading days (Nasdaq data) and helpers."""

    def __init__(self):
        d, _, c, _ = read_series('SPY')
        self.dates = np.array(d)
        self.idx = {x: i for i, x in enumerate(d)}
        self.n = len(d)
        months = np.array([x[:7] for x in d])
        self.month_of = np.searchsorted(np.unique(months), months)
        self.months = np.unique(months)
        # index of each month's last trading day
        self.month_end = np.array([np.max(np.nonzero(months == m)[0]) for m in self.months])

    def first_on_or_after(self, date):
        i = int(np.searchsorted(self.dates, date))
        return i if i < self.n else None


def on_calendar(cal, sym, fill=5):
    """Close, open and volume arrays on the calendar (NaN where missing). Missing closes are filled from the last
    close for at most `fill` trading days (volume 0). Returns dict or None."""
    s = read_series(sym)
    if s is None:
        return None
    d, o, c, v = s
    close = np.full(cal.n, np.nan)
    opn = np.full(cal.n, np.nan)
    vol = np.zeros(cal.n)
    for x, oo, cc, vv in zip(d, o, c, v):
        i = cal.idx.get(x)
        if i is not None:
            close[i], opn[i], vol[i] = cc, oo, vv
    return {'close': close, 'open': opn, 'vol': vol, 'first_date': d[0] if d else ''}


def fix_series(close, vol, fill=5):
    """Planned data fixes (PLAN.md section 4). Returns (close, list of fixes)."""
    c = close.copy()
    fixes = []
    ok = np.nonzero(~np.isnan(c))[0]
    # 10x single-day move: drop the earlier part (a bad stitch)
    for a, b in zip(ok[:-1], ok[1:]):
        r = c[b] / c[a]
        if r >= 10 or r <= 0.1:
            fixes.append(('stitch', int(b), float(r)))
    if fixes:
        cut = max(f[1] for f in fixes)
        c[:cut] = np.nan
        ok = np.nonzero(~np.isnan(c))[0]
    # bad print: >50% away from both neighbours, which agree within 10%
    for k in range(1, len(ok) - 1):
        a, t, b = ok[k - 1], ok[k], ok[k + 1]
        if abs(c[t] / c[a] - 1) > 0.5 and abs(c[t] / c[b] - 1) > 0.5 and abs(c[b] / c[a] - 1) < 0.10:
            fixes.append(('badprint', int(t), float(c[t] / c[a])))
            c[t] = c[a]
    # fill short gaps inside the series
    if len(ok):
        last, gap = np.nan, 0
        for i in range(ok[0], ok[-1] + 1):
            if np.isnan(c[i]):
                gap += 1
                if gap <= fill:
                    c[i] = last
            else:
                last, gap = c[i], 0
    return c, fixes


def dollar_vol(close, vol):
    return np.where(np.isnan(close), np.nan, close * vol)


def median_dv(dv, t, n=20, start=None):
    """Median daily dollar volume over the n trading days ending at t (not before `start`)."""
    a = t - n + 1
    if start is not None:
        a = max(a, start)
    w = dv[max(a, 0):t + 1]
    w = w[~np.isnan(w)]
    w = w[w > 0]
    return float(np.median(w)) if len(w) else np.nan


# ---------- costs (PLAN.md section 5) ----------

def half_spread(dv):
    if not dv or np.isnan(dv):
        return 0.008
    if dv >= 100e6:
        return 0.0005
    if dv >= 20e6:
        return 0.0010
    if dv >= 5e6:
        return 0.0020
    if dv >= 1e6:
        return 0.0040
    return 0.0080


def rolling_median_dv(dv, n=20):
    """Median of the positive dollar volumes over the n trading days ending at each day (NaN if none)."""
    import pandas as pd
    s = pd.Series(np.where(dv > 0, dv, np.nan))
    return s.rolling(n, min_periods=1).median().to_numpy()


def side_cost(close, dv, t, first=None, mult=1.0, start=None, m=None):
    """Per-side cost at the close of day t: half-spread by 20-day median dollar volume + 0.05% slippage, doubled on a
    >4% move day and on a stock's first trading day. `m` = a precomputed 20-day median dollar volume."""
    if m is None:
        m = median_dv(dv, t, start=start)
    c = half_spread(m) + 0.0005
    prev = close[t - 1] if t > 0 else np.nan
    if first is not None and t == first:
        c *= 2
    elif np.isnan(prev) or abs(close[t] / prev - 1) > 0.04:
        c *= 2
    return c * mult


# ---------- positions and the monthly portfolio ----------

def last_valid(close, t, lo):
    """Last index <= t (and >= lo) with a close."""
    for i in range(t, lo - 1, -1):
        if not np.isnan(close[i]):
            return i
    return None


def position_months(cal, close, e, x, cin, cout, bench_list):
    """Month pieces of a position bought at close e, sold at close x (cin/cout = per-side costs; cout None means
    marked, not sold). Returns list of (month index, net return, [bench returns])."""
    out = []
    m0, m1 = cal.month_of[e], cal.month_of[x]
    for m in range(m0, m1 + 1):
        start = e if m == m0 else cal.month_end[m - 1]
        end = x if m == m1 else cal.month_end[m]
        if end <= start:
            continue
        a = last_valid(close, start, e)
        b = last_valid(close, end, e)
        g = close[b] / close[a]
        if start == e:
            g *= (1 - cin)
        if end == x and cout is not None:
            g *= (1 - cout)
        out.append((m, g - 1, [bc[end] / bc[start] - 1 for bc in bench_list]))
    # an entry on a month's last day: its cost goes to the next month's piece (start == e there), already handled
    return out


def monthly_portfolio(cal, pieces_list, nmonths):
    """Equal-weight monthly portfolio from lists of position pieces. Returns (ret, bench (k x n), count)."""
    k = len(pieces_list[0][0][2]) if pieces_list and pieces_list[0] else 0
    s = np.zeros(nmonths)
    sb = np.zeros((k, nmonths))
    n = np.zeros(nmonths)
    for pcs in pieces_list:
        for m, r, bs in pcs:
            s[m] += r
            n[m] += 1
            for j, b in enumerate(bs):
                sb[j, m] += b
    with np.errstate(invalid='ignore', divide='ignore'):
        return s / n, sb / n, n


# ---------- bootstrap ----------

def block_boot(x, block=6, reps=10000, seed=common.SEED):
    """Moving-block bootstrap of the mean. Returns (P share of means <= 0, uncentred P share of demeaned means >=
    observed, observed mean)."""
    x = np.asarray(x, float)
    x = x[~np.isnan(x)]
    n = len(x)
    if n < block * 2:
        return np.nan, np.nan, float(np.mean(x)) if n else np.nan
    rng = np.random.default_rng(seed)
    nb = int(np.ceil(n / block))
    starts = rng.integers(0, n - block + 1, size=(reps, nb))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]).reshape(reps, -1)[:, :n]
    obs = float(x.mean())
    means = x[idx].mean(axis=1)
    xc = x - obs
    means_c = xc[idx].mean(axis=1)
    return float(np.mean(means <= 0)), float(np.mean(means_c >= obs)), obs


# ---------- accounts and summaries ----------

def growth(rets):
    rets = np.asarray(rets, float)
    return float(np.prod(1 + rets[~np.isnan(rets)]))


def max_drawdown(rets):
    v = np.cumprod(1 + np.nan_to_num(np.asarray(rets, float)))
    peak = np.maximum.accumulate(np.concatenate([[1.0], v]))[1:]
    return float(np.min(v / peak - 1)) if len(v) else np.nan
