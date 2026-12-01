"""Signals, the portfolio engine, the random null and the statistics (PLAN.md sections 3-7)."""
import math
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

FIRST_SIGNAL = pd.Timestamp('2004-12-31')
FIT_END = pd.Timestamp('2016-12-31')
VARIANTS = {'V1': '52-week high', 'V2': '12-1 momentum', 'V3': 'low volatility', 'V4': 'weekly reversal',
            'V5': 'blend of V1-V3'}
GRID_N = (10, 15, 20)
SCHED = {'V1': ('monthly', 'quarterly'), 'V2': ('monthly', 'quarterly'), 'V3': ('monthly', 'quarterly'),
         'V4': ('weekly', 'biweekly'), 'V5': ('monthly', 'quarterly')}


# ----------------------------------------------------------------------------------------------------------- data
def load_panel(end=None, path=None):
    """The panel from prepare.py, optionally cut at `end` (inclusive) so later data can't be touched."""
    z = np.load(path or common.S + 'panel/panel.npz')
    dates = pd.DatetimeIndex(z['dates'])
    k = len(dates) if end is None else int(dates.searchsorted(pd.Timestamp(end), side='right'))
    P = {'dates': dates[:k], 'ticks': z['ticks'], 'ciks': z['ciks']}
    for f in ('px', 'real', 'member', 'med63', 'spy', 'tbill'):
        P[f] = z[f][:k]
    return P


def prepare(P):
    """Daily returns, cost table and the signals for every day (each uses closes up to that day only)."""
    px, real = P['px'], P['real']
    T, N = px.shape
    ret = np.full_like(px, np.nan)
    ret[1:] = px[1:] / px[:-1] - 1  # NaN when the stock is not trading (a gap of more than 5 days)
    P['ret'] = ret
    df = pd.DataFrame(px)
    cnt = pd.DataFrame(real.astype(np.int16)).rolling(252, min_periods=1).sum().values
    hi = df.rolling(252, min_periods=200).max().values
    s52 = px / hi
    mom = df.shift(21).values / df.shift(252).values - 1
    lr = np.log(px[1:] / px[:-1])
    lr = np.vstack([np.full((1, N), np.nan), lr])
    lr[~real] = np.nan
    vol = pd.DataFrame(lr).rolling(252, min_periods=200).std().values
    rev = px / df.shift(5).values - 1
    elig = P['member'] & real & (cnt >= 240) & np.isfinite(s52) & np.isfinite(mom) & np.isfinite(vol) \
        & np.isfinite(rev)
    P.update(s52=s52, mom=mom, vol=vol, rev=rev, elig=elig)
    # Costs per side (PLAN.md section 4): tier by 63-day median dollar volume, + 0.05% slippage, x2 on a >4% day.
    med = P['med63']
    base = np.where(med >= 5e8, 0.0005, np.where(med >= 1e8, 0.0010, 0.0020)) + 0.0005
    big = np.abs(np.nan_to_num(ret)) > 0.04
    P['cost'] = (base * np.where(big, 2.0, 1.0)).astype(np.float64)
    return P


def schedule(P, kind):
    """Signal-day indices: the last trading day of each month / quarter / week, or every other week."""
    d = P['dates']
    s = pd.Series(np.arange(len(d)), index=d)
    if kind in ('monthly', 'quarterly'):
        g = s.groupby([d.year, d.month]).last()
        if kind == 'quarterly':
            g = g[[m in (3, 6, 9, 12) for _, m in g.index]]
        idx = g.values
    else:
        iso = d.isocalendar()
        idx = s.groupby([iso['year'].values, iso['week'].values]).last().values
        idx = np.sort(idx)
    idx = np.sort(idx)
    idx = idx[d[idx] >= FIRST_SIGNAL]
    if kind == 'biweekly':
        idx = idx[::2]
    return idx[idx < len(d) - 1]  # a signal day needs a trade day after it


def score(P, v, i):
    """Higher is better. V5: the average of the three percentile ranks among the eligible stocks."""
    if v == 'V1':
        return P['s52'][i]
    if v == 'V2':
        return P['mom'][i]
    if v == 'V3':
        return -P['vol'][i]
    if v == 'V4':
        return -P['rev'][i]
    e = P['elig'][i]
    out = np.full(P['px'].shape[1], np.nan)
    rk = []
    for x in (P['s52'][i], P['mom'][i], -P['vol'][i]):
        r = pd.Series(x[e]).rank(pct=True).values
        rk.append(r)
    out[e] = np.mean(rk, axis=0)
    return out


# ------------------------------------------------------------------------------------------------------- trades
def strategy_trades(P, v, n, kind, lag=1, seed=common.SEED, score_fn=None):
    """[(trade-day index, cols)] for the top-n eligible stocks at each signal day, plus names replaced per trade."""
    rng = np.random.default_rng(seed)
    out, repl, prev = [], [], None
    for i in schedule(P, kind):
        t = i + lag
        ok = P['elig'][i] & P['real'][t]
        e = np.where(ok)[0]
        sc = (score_fn or score)(P, v, i)[e]
        order = np.lexsort((rng.random(len(e)), -sc))  # by score, exact ties in a seeded random order
        cols = np.sort(e[order[:n]])
        out.append((t, cols))
        repl.append(len(cols) if prev is None else len(np.setdiff1d(cols, prev)))
        prev = cols
    return out, repl


def random_trades(P, trades, repl, paths=1000, seed=common.SEED):
    """Random portfolios with the strategy's size and names replaced at each trade (PLAN.md section 6).
    Returns [(trade-day index, cols (paths, n))]. The signal day is the trade day minus the strategy's lag."""
    rng = np.random.default_rng(seed + 7)
    out, H = [], None
    sig = [t - 1 for t, _ in trades]
    for k, (t, cols) in enumerate(trades):
        n = len(cols)
        pool = np.where(P['elig'][sig[k]] & P['real'][t])[0]
        if H is None:
            H = np.array([np.sort(rng.choice(pool, n, replace=False)) for _ in range(paths)])
        else:
            newH = np.empty((paths, n), dtype=H.dtype)
            inpool = np.zeros(P['px'].shape[1], bool)
            inpool[pool] = True
            for p in range(paths):
                h = H[p]
                keep = h[inpool[h]]
                drop = len(h) - len(keep)
                r = min(max(repl[k], drop), n)
                more = r - drop
                if more > 0:
                    keep = np.delete(keep, rng.choice(len(keep), more, replace=False))
                need = n - len(keep)
                cand = pool[~np.isin(pool, h)]
                add = rng.choice(cand, need, replace=False) if need > 0 else np.empty(0, int)
                newH[p] = np.sort(np.concatenate([keep, add]))
            H = newH
        out.append((t, H))
    return out


# ------------------------------------------------------------------------------------------------------- engine
def run(P, trades, cost_mult=1.0):
    """Equal weights at each trade-day close, drift in between, costs on the traded amounts (PLAN.md section 4).

    trades: [(t, cols)] with cols (n,) or (paths, n). Returns V (paths, T): value at each close, 1.0 before the first
    trade (NaN before), and per-trade stats (one-way turnover, cost) averaged over paths."""
    ret, C = P['ret'], P['cost'] * cost_mult
    T = ret.shape[0]
    first = np.atleast_2d(trades[0][1])
    npaths = first.shape[0]
    V = np.full((npaths, T), np.nan)
    turn, costs = [], []
    hold, val, dead = None, None, None
    v_now = np.ones(npaths)
    for k, (t, cols) in enumerate(trades):
        cols = np.atleast_2d(cols)
        n = cols.shape[1]
        if hold is None:
            cost = (C[t][cols] / n).sum(1)
            tr = np.ones(npaths)
        else:
            cur = np.where(dead, 0.0, val)  # stock positions still trading; dead ones are cash
            eq = hold[:, :, None] == cols[:, None, :]
            target = (v_now / n)[:, None]
            cur_new = (cur[:, :, None] * eq).sum(1)
            sold = cur * ~eq.any(2)
            d_new = np.abs(target - cur_new)
            c_old = np.take_along_axis(np.broadcast_to(C[t], (npaths, C.shape[1])), hold, 1)
            c_new = np.take_along_axis(np.broadcast_to(C[t], (npaths, C.shape[1])), cols, 1)
            cost_amt = (sold * c_old).sum(1) + (d_new * c_new).sum(1)
            cost = cost_amt / v_now
            tr = ((sold.sum(1) + d_new.sum(1)) / 2) / v_now
        v_now = v_now * (1 - cost)
        V[:, t] = v_now
        turn.append(float(tr.mean()))
        costs.append(float(cost.mean()))
        hold = cols
        t_end = trades[k + 1][0] if k + 1 < len(trades) else T - 1
        if t_end <= t:
            val = np.repeat((v_now / n)[:, None], n, 1)
            dead = np.zeros_like(val, bool)
            continue
        R = ret[t + 1:t_end + 1][:, cols]  # (days, paths, n)
        dd = np.maximum.accumulate(np.isnan(R), axis=0)
        g = np.cumprod(np.where(dd, 1.0, 1.0 + np.nan_to_num(R)), axis=0)
        pv = (v_now / n)[None, :, None] * g
        V[:, t + 1:t_end + 1] = pv.sum(2).T
        val, dead = pv[-1], dd[-1]
        v_now = V[:, t_end].copy()
    return V, {'turnover': turn, 'cost': costs}


# --------------------------------------------------------------------------------------------------------- stats
def month_ends(P, t0):
    """Indices of the last trading day of each month from the first trade day's month on."""
    d = P['dates']
    s = pd.Series(np.arange(len(d)), index=d)
    me = s.groupby([d.year, d.month]).last().values
    return np.sort(me[me >= t0])


def monthly(V, P, t0):
    """Monthly returns from value series (paths, T); the first month starts at 1.0 at the first trade-day close,
    before that trade's cost (so the first buy's cost counts)."""
    me = month_ends(P, t0)
    Vb = V[:, np.concatenate([[t0], me[:-1]])].copy()
    Vb[:, 0] = 1.0
    return V[:, me] / Vb - 1, me


def spy_monthly(P, t0):
    """SPY over the same months, from the first trade-day close."""
    me = month_ends(P, t0)
    s = P['spy']
    return s[me] / s[np.concatenate([[t0], me[:-1]])] - 1


def rf_monthly(P, t0):
    """The 13-week bill rate at the start of each month, as a monthly rate."""
    me = month_ends(P, t0)
    return P['tbill'][np.concatenate([[t0], me[:-1]])] / 100 / 12


def sharpe(r, rf):
    x = r - rf
    sd = x.std(-1, ddof=1)
    return x.mean(-1) / sd * math.sqrt(12)


def block_index(n, reps=10000, block=3, seed=common.SEED):
    rng = np.random.default_rng(seed)
    nb = -(-n // block)
    st = rng.integers(0, n - block + 1, size=(reps, nb))
    return (st[:, :, None] + np.arange(block)).reshape(reps, -1)[:, :n]


def max_dd(v):
    v = v[np.isfinite(v)]
    return float((v / np.maximum.accumulate(v) - 1).min())


def compare(r, s, rf, idx):
    """Growth gap and Sharpe gap vs SPY with block-bootstrap P (percentile and null-centred)."""
    g = np.log1p(r) - np.log1p(s)
    gap = g.mean()
    bm = g[idx].mean(1)
    sh_r, sh_s = sharpe(r, rf), sharpe(s, rf)
    sb = sharpe(r[idx], rf[idx]) - sharpe(s[idx], rf[idx])
    dsh = sh_r - sh_s
    return {'growth_gap_month': float(gap), 'growth_gap_year': float(gap * 12),
            'p_growth': float((bm <= 0).mean()), 'p_growth_centred': float(((bm - gap) >= gap).mean()),
            'sharpe': float(sh_r), 'sharpe_spy': float(sh_s), 'sharpe_gap': float(dsh),
            'p_sharpe': float((sb <= 0).mean()), 'p_sharpe_centred': float(((sb - dsh) >= dsh).mean()),
            'months_ahead': float((r > s).mean()), 'n_months': int(len(r))}


def summary(r, s, rf, Vd, idx):
    """Everything reported for one portfolio over a span of months (r, s, rf arrays; Vd its daily values)."""
    out = compare(r, s, rf, idx)
    yrs = len(r) / 12
    out.update(cagr=float(np.prod(1 + r) ** (1 / yrs) - 1), cagr_spy=float(np.prod(1 + s) ** (1 / yrs) - 1),
               end_2000=float(2000 * np.prod(1 + r)), end_2000_spy=float(2000 * np.prod(1 + s)),
               max_dd=max_dd(Vd), vol=float(r.std(ddof=1) * math.sqrt(12)))
    return out
