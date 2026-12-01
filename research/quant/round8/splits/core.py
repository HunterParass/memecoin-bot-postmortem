"""Shared calculations (PLAN.md sections 3-8), adapted from the PEAD study's core.py. Pure functions on numpy arrays."""
import numpy as np
import pandas as pd

SEED = 20261201
GRID = [0.5, 1.0, 2.0, 3.0, 5.0, 7.5, 10.0]
HOLD = {'V1': 63, 'V2': 252, 'V3': 252, 'V4': 63, 'V5': 252}
BLOCK = {63: 3, 252: 12, 21: 3}
FIT = ('2004-01-01', '2014-12-31')
SCORE_FROM = '2015-01-01'
ERAS = [('2004-2008', '2004-01-01', '2008-12-31'), ('2009-2015', '2009-01-01', '2015-12-31'),
        ('2016-2020', '2016-01-01', '2020-12-31'), ('2021-2026', '2021-01-01', '2026-12-31')]


def load_panel(path):
    z = np.load(path, allow_pickle=False)
    p = {k: z[k] for k in z.files}
    p['dates'] = pd.DatetimeIndex(p['dates'].astype('datetime64[ns]'))
    p['T'], p['N'] = p['adj'].shape
    return p


# ---------- events -> variants ----------

def select(ev, variant, X=None):
    """Eligible events of a variant (PLAN.md section 5). ev: events.csv as a DataFrame with column j and E."""
    e = ev[ev['eligible'] == 1]
    if variant in ('V1', 'V2'):
        return e[e['type'] == 'S']
    if variant == 'V3':
        return e[(e['type'] == 'B') & (e['size_pct'] >= X)]
    if variant == 'V4':
        return e[e['type'] == 'B']
    if variant == 'V5':
        u = pd.concat([e[e['type'] == 'S'], e[(e['type'] == 'B') & (e['size_pct'] >= X)]])
        return u.sort_values(['type']).drop_duplicates(['j', 'E'], keep='last')  # 'S' sorts after 'B'
    raise ValueError(variant)


def window(p, sel, H, which):
    """Trades of sel whose entry falls in the fitting or scored window (and whose exit is inside the data)."""
    d = p['dates'][sel['E'].values]
    if which == 'fit':
        m = (d >= FIT[0]) & (d <= FIT[1])
    else:
        m = d >= SCORE_FROM
    m &= (sel['E'].values + H) <= p['T'] - 1
    return sel[m]


# ---------- trade returns ----------

def side_cost(p, j, t, size, mult=1.0):
    """Per-side cost: by size, plus 0.05% slippage, doubled on a day the stock moved more than 4%."""
    base = np.where(size >= 5e8, 0.0005, np.where(size >= 1e8, 0.0010, 0.0020)) + 0.0005
    a = p['adj']
    prev = a[np.maximum(t - 1, 0), j]
    move = np.abs(a[t, j] / prev - 1)
    big = np.where(np.isnan(move), False, move > 0.04)
    return mult * base * np.where(big, 2.0, 1.0)


def trade(p, j, E, X, mult=1.0):
    """Buy at the close of E, sell at the close of X (or the series' last close if earlier). Vectorized."""
    j, E, X = np.asarray(j), np.asarray(E), np.asarray(X)
    Xe = np.minimum(X, p['last_raw'][j])
    a = p['adj']
    gross = a[Xe, j] / a[E, j] - 1
    size = p['med63'][E, j]
    cE = side_cost(p, j, E, size, mult)
    cX = side_cost(p, j, Xe, size, mult)
    net = (1 - cE) * (1 + gross) * (1 - cX) - 1
    spy = p['spy'][Xe] / p['spy'][E] - 1  # SPY over exactly the trade's days
    return {'gross': gross, 'net': net, 'spy': spy, 'Xe': Xe, 'cE': cE, 'cX': cX}


def eligible_on(p, t):
    """Members on day t that can be bought: a close that day, 40+ days of volume in the 63 before, a size."""
    return p['member'][t] & ~np.isnan(p['adj'][t]) & (p['vdays'][t] >= 40) & ~np.isnan(p['med63'][t])


def size_thirds(sz):
    q = np.nanpercentile(sz, [100 / 3, 200 / 3])
    return np.where(sz < q[0], 0, np.where(sz < q[1], 1, 2))


def pool_for(p, j, E, cache):
    """Null 2's pool: other eligible members on day E, same industry and size third (fallbacks in PLAN.md)."""
    if E not in cache:
        el = np.where(eligible_on(p, E))[0]
        cache.clear()
        cache[E] = (el, size_thirds(p['med63'][E, el]))
    el, thirds = cache[E]
    me = np.searchsorted(el, j)
    if me < len(el) and el[me] == j:
        my_third = thirds[me]
    else:
        my_third = size_thirds(np.append(p['med63'][E, el], p['med63'][E, j]))[-1]
    mask = el != j
    cand = el[mask & (p['ind'][el] == p['ind'][j]) & (thirds == my_third)]
    level = 0
    if len(cand) < 5:
        level, cand = 1, el[mask & (p['ind'][el] == p['ind'][j])]
    if len(cand) < 5:
        level, cand = 2, el[mask]
    return cand, level


def null_same(p, js, Es, Xs, rng, ndraw=20, mult=1.0, keep=False):
    """Null 2: per trade, the average net return of up to 20 random members of the same industry and size third.

    With keep=True also returns, per trade, the net returns of every pool member (for the uncentred position)."""
    out = np.full(len(js), np.nan)
    level = np.zeros(len(js), int)
    pools = []
    cache = {}
    for k, (j, E, X) in enumerate(zip(js, Es, Xs)):
        cand, level[k] = pool_for(p, j, E, cache)
        draw = rng.choice(cand, size=min(ndraw, len(cand)), replace=False)
        r = trade(p, draw, np.full(len(draw), E), np.full(len(draw), X), mult)['net']
        out[k] = np.nanmean(r)
        if keep:
            allr = trade(p, cand, np.full(len(cand), E), np.full(len(cand), X), mult)['net']
            pools.append(allr[~np.isnan(allr)])
    return (out, level, pools) if keep else (out, level)


def uncentred(pools, spy, observed_mean, rng, R=2000):
    """Share of R random portfolios (one random pool stock per trade, same days) whose mean net excess over SPY is
    at least the real trades' mean."""
    ok = [k for k, pl in enumerate(pools) if len(pl)]
    if not ok:
        return np.nan, np.nan
    sums = np.zeros(R)
    for k in ok:
        pl = pools[k]
        sums += pl[rng.integers(0, len(pl), R)] - spy[k]
    means = sums / len(ok)
    return float((means >= observed_mean).mean()), float(np.median(means))


# ---------- bootstrap over months ----------

def boot_p(month_of_trade, x, month_lo, month_hi, rng, B=10000, block=3):
    """P = share of moving-block resamples of calendar months whose mean (over trades) is 0 or below.

    Months from month_lo to month_hi inclusive are resampled, months without trades included. Returns (mean, P, 5th
    and 95th percentile of the resampled means)."""
    ok = ~np.isnan(x)
    m = month_of_trade[ok] - month_lo
    x = x[ok]
    M = month_hi - month_lo + 1
    if len(x) == 0:
        return np.nan, np.nan, np.nan, np.nan
    S = np.bincount(m, weights=x, minlength=M)
    C = np.bincount(m, minlength=M).astype(float)
    nb = int(np.ceil(M / block))
    starts = rng.integers(0, M - block + 1, size=(B, nb))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]).reshape(B, -1)[:, :M]
    s, c = S[idx].sum(1), C[idx].sum(1)
    stat = np.where(c > 0, s / np.maximum(c, 1), 0.0)
    return float(x.mean()), float((stat <= 0).mean()), float(np.percentile(stat, 5)), float(np.percentile(stat, 95))


def month_int(dates):
    return (dates.year * 12 + dates.month - 1).values


# ---------- portfolios ----------

def daily_portfolio(p, tr, s0, s1):
    """Equal weights across all open positions each day from day s0 to s1; idle money in T-bills."""
    a = p['adj']
    T = p['T']
    sr = np.zeros(T)
    cnt = np.zeros(T)
    for j, E, Xe, cE, cX in zip(tr['j'], tr['E'], tr['Xe'], tr['cE'], tr['cX']):
        last = min(Xe, s1)
        if last <= E:
            continue
        r = a[E + 1:last + 1, j] / a[E:last, j]
        r = np.where(np.isnan(r), 1.0, r)
        r[0] *= (1 - cE)
        if Xe <= s1:
            r[-1] *= (1 - cX)
        sr[E + 1:last + 1] += r - 1
        cnt[E + 1:last + 1] += 1
    tb = np.r_[0, p['irx'][:-1]] / 100 / 252
    ret = np.where(cnt > 0, sr / np.maximum(cnt, 1), tb)
    return ret[s0 + 1:s1 + 1], cnt[s0 + 1:s1 + 1]


def slot_account(p, tr, s0, s1, slots=10, start=2000.0):
    """$2,000 in 10 slots: each signal takes a tenth of the account's value if a slot is free (tr['prio'] orders
    same-day signals, lowest first)."""
    a = p['adj']
    tb = np.r_[0, p['irx'][:-1]] / 100 / 252
    order = np.lexsort((tr['prio'], tr['E']))
    by_day = {}
    for k in order:
        by_day.setdefault(int(tr['E'][k]), []).append(k)
    cash, pos = start, {}
    values = []
    taken = skipped = 0
    held = []
    for t in range(s0, s1 + 1):
        if t > s0:
            cash *= 1 + tb[t]
            for k in pos:
                j = tr['j'][k]
                r = a[t, j] / a[t - 1, j]
                if not np.isnan(r):
                    pos[k] *= r
        for k in [k for k in pos if tr['Xe'][k] == t]:
            cash += pos.pop(k) * (1 - tr['cX'][k])
        for k in by_day.get(t, []):
            if len(pos) >= slots:
                skipped += 1
                continue
            amt = min((cash + sum(pos.values())) / slots, cash)
            cash -= amt
            pos[k] = amt * (1 - tr['cE'][k])
            taken += 1
        values.append(cash + sum(pos.values()))
        held.append(len(pos))
    return np.array(values), taken, skipped, np.array(held)


def perf(rets, dates):
    w = np.cumprod(1 + rets)
    years = (dates[-1] - dates[0]).days / 365.25
    dd = w / np.maximum.accumulate(np.r_[1.0, w])[1:] - 1
    return {'end_2000': round(2000 * w[-1], 0), 'cagr': round(w[-1] ** (1 / years) - 1, 4),
            'max_dd': round(dd.min(), 4), 'years': round(years, 2)}


def perf_values(v, dates):
    years = (dates[-1] - dates[0]).days / 365.25
    dd = v / np.maximum.accumulate(v) - 1
    return {'end_2000': round(v[-1] / v[0] * 2000, 0), 'cagr': round((v[-1] / v[0]) ** (1 / years) - 1, 4),
            'max_dd': round(dd.min(), 4), 'years': round(years, 2)}
