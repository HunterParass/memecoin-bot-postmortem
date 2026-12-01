"""Signals, the sub-account engine, costs, the random null and the bootstrap (PLAN.md sections 3-8).

Everything known at a decision uses only closes and volumes up to that decision's close.
"""
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402

RAW = common.RAW
STOCK_FEE_YEAR = 0.0020  # the equal-weight index fund's yearly fee
BORROW_YEAR = 0.0050  # T2's short leg
WINDOW = {'stocks': 5, 'coins': 7}  # days in the "week" window
LAG = {'stocks': 1, 'coins': 0}  # trade day = decision day + LAG (PLAN.md section 4)
FORCED = {'stocks': 0.0025, 'coins': 0.0060}  # a held name that stops trading: sold at its last close at this cost
PER_YEAR = {'stocks': 252, 'coins': 365}


class Market:
    """One market's panel plus everything derived from it that does not depend on a rule."""

    def __init__(self, name):
        self.name = name
        z = np.load(RAW / 'panel' / f'{name}.npz', allow_pickle=False)
        self.dates = pd.DatetimeIndex(z['dates'].astype('datetime64[ns]'))
        self.px = z['px'].astype(float)
        self.real = z['real'].astype(bool)
        self.vol = z['vol'].astype(float)
        self.vol[~self.real] = np.nan
        self.vol[~(self.vol > 0)] = np.nan
        self.names = list(z['ticks'] if name == 'stocks' else z['syms'])
        T, N = self.px.shape
        self.T, self.N = T, N
        with np.errstate(divide='ignore', invalid='ignore'):
            lp = np.log(self.px)
        self.lpx = lp
        self.lr = np.vstack([np.full((1, N), np.nan), lp[1:] - lp[:-1]])
        # Frozen log price (a name that stops trading keeps its last value): for valuations and forward returns.
        self.lpx_frozen = pd.DataFrame(lp).ffill().values
        W = WINDOW[name]
        if name == 'stocks':
            self.member = z['member'].astype(bool)
            self.spy = z['spy'].astype(float)
            dv = self.px * self.vol
            n_real = rolling_count(self.real, 55)
            self.data_ok = self.real & (n_real >= 52)
            self.size = roll(dv, 50, 'median', 40, shift=W)
            med63 = roll(dv, 63, 'median', 40, shift=1)
            tier = np.where(med63 >= 5e8, 0.0005, np.where(med63 >= 1e8, 0.0010, 0.0020)) + 0.0005
            big = np.abs(np.exp(self.lr) - 1) > 0.04
            self.cost = np.where(big, 2 * tier, tier)
            self.elig_day = self.member & self.data_ok  # the trade day's real close is checked per rule
            self.fund = self._fund()
        else:
            self.qvol = z['qvol'].astype(float)
            self.qvol[~self.real] = np.nan
            n_real = rolling_count(self.real, 57)
            self.data_ok = self.real & (n_real >= 54)
            self.size = roll(self.qvol, 50, 'median', 40, shift=W)
            ok = self.data_ok & (self.size >= 5e6)
            rank = np.where(ok, -np.nan_to_num(self.size, nan=0.0), np.inf).argsort(1).argsort(1)
            self.universe = ok & (rank < 50)
            slip = np.where(self.size >= 1e8, 0.0005, np.where(self.size >= 2e7, 0.0010,
                            np.where(self.size >= 5e6, 0.0025, 0.0050)))
            self.cost = 0.0010 + slip
            self.elig_day = self.universe
        self.cost = np.nan_to_num(self.cost, nan=0.0060)
        self.avgvol50 = roll(self.vol, 50, 'mean', 40, shift=1)
        self.sd50 = roll(self.lr, 50, 'std', 40, shift=1)
        with np.errstate(divide='ignore', invalid='ignore'):
            self.z = self.lr / self.sd50
            self.ratio = self.vol / self.avgvol50
        self.week_end = self._week_ends()

    def _fund(self):
        """Equal-weight index of members: daily mean simple return of members with a price both days, less fee."""
        r = np.exp(self.lr) - 1
        ok = self.member[:-1] & np.isfinite(r[1:])
        m = np.where(ok, r[1:], 0.0).sum(1) / np.maximum(ok.sum(1), 1)
        g = np.concatenate([[1.0], (1 + m) * (1 - STOCK_FEE_YEAR / 252)])
        return np.cumprod(g)

    def _week_ends(self):
        d = self.dates
        if self.name == 'stocks':  # last trading day of each calendar week (Monday-based)
            wk = (d - pd.to_timedelta(d.weekday, unit='D')).normalize()
            last = pd.Series(np.arange(len(d)), index=d).groupby(wk.values).max().values
            m = np.zeros(len(d), bool)
            m[last] = True
            return m
        return np.asarray(d.weekday == 6)  # Sunday's candle (closes Monday 00:00 UTC)


def rolling_count(mask, n):
    """Number of True values in the n rows ending at each row."""
    c = np.cumsum(mask.astype(np.int32), axis=0)
    out = c.copy()
    out[n:] = c[n:] - c[:-n]
    return out


def roll(a, n, how, minp, shift):
    df = pd.DataFrame(a).rolling(n, min_periods=minp)
    out = getattr(df, how)()
    return out.shift(shift).values


# ---------------------------------------------------------------------------------------------------------------
# Signals at a decision day


def classes(mk, t, window):
    """The paper's classes at decision day t for every name: (high, low, normal_return, shock S).

    day: the day's volume (return) against each of the 50 days before; week: the window's average daily volume
    (log return) against each same-length period of the reference (stocks 10 x 5 days, coins 7 x 7 days)."""
    W = WINDOW[mk.name]
    if window == 'day':
        L, nper = 1, 50
    else:
        L, nper = W, (10 if mk.name == 'stocks' else 7)
    lo = t - L + 1  # first window day
    v = mk.vol
    with warnings.catch_warnings(), np.errstate(invalid='ignore', divide='ignore'):
        warnings.simplefilter('ignore', RuntimeWarning)
        vw = np.nanmean(v[lo:t + 1], axis=0) if L > 1 else v[t]
        rw = mk.lpx[t] - mk.lpx[lo - 1]
        vref = np.empty((nper, mk.N))
        rref = np.empty((nper, mk.N))
        for p in range(nper):
            b = lo - p * L  # exclusive end; the reference periods end the day before the window
            a = b - L
            vref[p] = np.nanmean(v[a:b], axis=0) if L > 1 else v[a]
            rref[p] = mk.lpx[b - 1] - mk.lpx[a - 1]
        nv = np.isfinite(vref).sum(0)
        below = (vref < vw).sum(0)
        above = (vref > vw).sum(0)
        thr = np.round(0.9 * nv)
        high = np.isfinite(vw) & (nv >= 0.8 * nper) & (below >= thr)
        low = np.isfinite(vw) & (nv >= 0.8 * nper) & (above >= thr)
        nr = np.isfinite(rref).sum(0)
        rb = (rref < rw).sum(0)
        normal = np.isfinite(rw) & (nr >= 0.8 * nper) & (rb >= np.round(0.3 * nr)) & (rb <= np.round(0.7 * nr))
        base = np.nanmean(v[t - L - 49:t - L + 1], axis=0)
        S = np.log(vw / base)
    return high, low, normal, S


def tradable(mk, t, lag):
    """Eligible at decision t and with a real close on the trade day."""
    a = t + lag
    if a >= mk.T:
        return np.zeros(mk.N, bool)
    return mk.elig_day[t] & mk.real[a]


def size_quintile(mk, t, elig):
    q = np.full(mk.N, -1)
    idx = np.where(elig & np.isfinite(mk.size[t]))[0]
    if len(idx):
        r = mk.size[t, idx].argsort().argsort()
        q[idx] = (r * 5) // len(idx)
    return q


# ---------------------------------------------------------------------------------------------------------------
# The engine


def cohort_path(mk, s, e, members):
    """Equal-weight buy-and-hold from the close of s to the close of e: (path s..e, drifted weights at e, alive)."""
    X = np.exp(mk.lpx[s:e + 1, members] - mk.lpx[s, members])
    bad = ~np.isfinite(X)
    alive = np.ones(len(members), bool)
    if bad.any():
        dead = np.logical_or.accumulate(bad, axis=0)
        first = dead.argmax(0)
        has = dead[-1]
        cols = np.where(has)[0]
        frozen = X[np.maximum(first[cols] - 1, 0), cols] * (1 - FORCED[mk.name])
        X[:, cols] = np.where(dead[:, cols], frozen, X[:, cols])
        alive = ~has
    path = X.mean(1)
    wend = X[-1] / X[-1].sum()
    return path, wend, alive


class Holding:
    """What a sub-account holds: 'fund' (stocks' equal-weight index), 'cash', 'long' (names) or 'ls' (long-short).
    key: a cache key for holdings whose value path does not depend on the rule (the coin basket)."""
    __slots__ = ('kind', 'L', 'S', 'key')

    def __init__(self, kind, L=None, S=None, key=None):
        self.kind, self.L, self.S, self.key = kind, L, S, key


EMPTY = (np.zeros(0, int), np.zeros(0))


def run(mk, dec, cohorts, K, start, end, bench_kind, shorts=None, baskets=None, lag=None, cost_mult=1.0,
        track=False, cache=None):
    """Simulate K sub-accounts (PLAN.md section 4). dec: decision day indices (sorted); trade days = dec + lag;
    cohorts[i]: name indices (empty -> the benchmark: 'fund' for stocks, the basket baskets[i] for coins, cash for
    long-short). Returns the total value on days start..end (start = the first trade day; 1.0 at the start, before
    the first purchase) and, if track, trading statistics."""
    lag = LAG[mk.name] if lag is None else lag
    a = np.asarray(dec, dtype=int) + lag
    n = int((a <= end).sum())
    a = a[:n]
    V = np.zeros(end - start + 1)
    sub_val = np.full(K, 1.0 / K)
    sub_hold = [None] * K
    sub_start = np.full(K, start)
    stats = {'traded': 0.0, 'cost': 0.0, 'names': []}
    per_year = PER_YEAR[mk.name]
    cache = {} if cache is None else cache

    def bench(i):
        if bench_kind == 'fund':
            return Holding('fund')
        if bench_kind == 'cash' or len(baskets[i]) == 0:
            return Holding('cash')
        return Holding('long', baskets[i], key=('basket', i))

    def hold_for(i):
        L = cohorts[i]
        if shorts is not None:
            S = shorts[i]
            if len(L) == 0 or len(S) == 0:
                return Holding('cash')
            return Holding('ls', L, S)
        if len(L) == 0:
            return bench(i)
        return Holding('long', L)

    def value_path(h, s, e):
        """Path relative to 1 at s; end $ holdings (long, short) relative to the start value, alive names only."""
        if h.kind == 'fund':
            return mk.fund[s:e + 1] / mk.fund[s], EMPTY, EMPTY
        if h.kind == 'cash':
            return np.ones(e - s + 1), EMPTY, EMPTY
        ck = (h.key, s, e) if h.key is not None else None
        if ck is not None and ck in cache:
            return cache[ck]
        pL, wL, alL = cohort_path(mk, s, e, h.L)
        if h.kind == 'long':
            out = pL, (h.L[alL], wL[alL] * pL[-1]), EMPTY
            if ck is not None:
                cache[ck] = out
            return out
        pS, wS, alS = cohort_path(mk, s, e, h.S)
        fee = BORROW_YEAR / per_year * np.arange(e - s + 1) * pS
        return 1 + pL - pS - fee, (h.L[alL], wL[alL] * pL[-1]), (h.S[alS], wS[alS] * pS[-1])

    def leg_cost(old, new, val_old, day):
        idx = np.concatenate([old[0], new[0]]).astype(int)
        if len(idx) == 0:
            return 0.0, 0.0
        w = np.concatenate([-old[1] / val_old, new[1]])
        u, inv = np.unique(idx, return_inverse=True)
        d = np.abs(np.bincount(inv, weights=w, minlength=len(u)))
        return float((d * mk.cost[day, u]).sum() * cost_mult), float(d.sum())

    def switch_cost(old_l, old_s, h, day, val_old):
        new_l = new_s = EMPTY
        if h.kind in ('long', 'ls'):
            new_l = (np.asarray(h.L, int), np.full(len(h.L), 1.0 / len(h.L)))
        if h.kind == 'ls':
            new_s = (np.asarray(h.S, int), np.full(len(h.S), 1.0 / len(h.S)))
        c1, t1 = leg_cost(old_l, new_l, val_old, day)
        c2, t2 = leg_cost(old_s, new_s, val_old, day)
        return c1 + c2, t1 + t2

    # Sub-accounts 1..K-1 hold the benchmark from the start until their first decision (bought from cash).
    for j in range(1 if n else 0, K):
        sub_hold[j] = bench(0) if n else Holding('cash')
        c, tr = switch_cost(EMPTY, EMPTY, sub_hold[j], start, 1.0)
        sub_val[j] *= 1 - c
        stats['traded'] += tr / K
        stats['cost'] += c / K
    for i in range(n):
        j = i % K
        s_new = int(a[i])
        if sub_hold[j] is not None:
            p, lw, sw = value_path(sub_hold[j], sub_start[j], s_new)
            V[sub_start[j] - start:s_new - start] += sub_val[j] * p[:-1]
            val_old = max(float(p[-1]), 1e-9)
            sub_val[j] *= val_old
        else:
            lw, sw, val_old = EMPTY, EMPTY, 1.0
        h = hold_for(i)
        c, tr = switch_cost(lw, sw, h, s_new, val_old)
        if track:
            stats['traded'] += tr * sub_val[j]
            stats['cost'] += c * sub_val[j]
            stats['names'].append(len(h.L) + (len(h.S) if h.kind == 'ls' else 0) if h.kind in ('long', 'ls')
                                  and h.key is None else 0)
        sub_val[j] *= 1 - c
        sub_hold[j] = h
        sub_start[j] = s_new
    for j in range(K):
        if sub_hold[j] is None:
            continue
        p, _, _ = value_path(sub_hold[j], sub_start[j], end)
        V[sub_start[j] - start:end - start + 1] += sub_val[j] * p
    if track:
        return V, stats
    return V


# ---------------------------------------------------------------------------------------------------------------
# Weekly series, bootstrap


def weekly_points(mk, start, end):
    w = np.where(mk.week_end[start:end + 1])[0] + start
    pts = [start] + [int(x) for x in w if x > start]
    if pts[-1] != end:
        pts.append(end)
    return np.array(pts)


def weekly_log(V, pts, start):
    return np.diff(np.log(V[pts - start]))


def block_boot_means(x, block, n_boot, rng):
    n = len(x)
    nb = int(np.ceil(n / block))
    starts = rng.integers(0, n, size=(n_boot, nb))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]).reshape(n_boot, -1)[:, :n] % n
    return x[idx].mean(1)


def boot_p(x, block=4, n_boot=10000, seed=common.SEED):
    """Centred P (share of resampled means of x - mean(x) at or above mean(x)) and the percentile form (share of
    resampled means of x at or below 0)."""
    rng = np.random.default_rng(seed)
    m = x.mean()
    bm = block_boot_means(x - m, block, n_boot, rng)
    rng = np.random.default_rng(seed + 1)
    br = block_boot_means(x, block, n_boot, rng)
    return float((bm >= m).mean()), float((br <= 0).mean())


# ---------------------------------------------------------------------------------------------------------------
# Random null cohorts


def draw_like(rng, picks_q, pools):
    """For each size quintile q, draw as many names as the picks have in q from pools[q] (without replacement),
    topping up from the whole pool if q runs out."""
    out = []
    allpool = np.concatenate([p for p in pools if len(p)]) if any(len(p) for p in pools) else np.array([], int)
    used = set()
    for q, c in enumerate(picks_q):
        if c == 0:
            continue
        p = pools[q]
        if c <= len(p):
            d = rng.choice(p, c, replace=False)
        else:
            d = p.copy()
        out.extend(int(x) for x in d)
        used.update(int(x) for x in d)
    short = sum(picks_q) - len(out)
    if short > 0:
        rest = np.array([x for x in allpool if int(x) not in used])
        if len(rest):
            out.extend(int(x) for x in rng.choice(rest, min(short, len(rest)), replace=False))
    return np.array(out, dtype=int)
