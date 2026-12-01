"""Signals, the portfolio engine, the random nulls and the statistics (PLAN.md sections 3-7)."""
import math
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

FIRST_SIGNAL = pd.Timestamp('2009-11-27')
FIT_END = pd.Timestamp('2020-12-31')
SCORE_FIRST_SIGNAL = pd.Timestamp('2020-12-31')
TESTS = {'T1': 'skip a fifth (long only)', 'T2': 'long-short by level', 'T3': 'long-short by jump',
         'T4': 'shorts leaving, N stocks', 'T5': 'least shorted, N stocks'}
LS = (5, 10, 20)
SCHED = ('weekly', 'monthly')
DIRS = ('high_bad', 'high_good')
NS = (10, 20)
BORROW = 0.01
BASE_L = 60
MIN_BASE = 40


def grid(test):
    out = []
    for L in LS:
        for kind in SCHED:
            for d in DIRS:
                if test in ('T4', 'T5'):
                    out += [dict(L=L, kind=kind, dir=d, N=n) for n in NS]
                else:
                    out.append(dict(L=L, kind=kind, dir=d))
    return out


# ----------------------------------------------------------------------------------------------------------- data
FIELDS = ('px', 'real', 'member', 'med63', 'spy', 'tbill', 'sv', 'tv')


def load_panel(end=None, path=None):
    """The panel from prepare.py, cut at `end` (inclusive) so that later data can't be touched."""
    z = np.load(path or common.S + 'panel/panel.npz')
    dates = pd.DatetimeIndex(z['dates'])
    k = len(dates) if end is None else int(dates.searchsorted(pd.Timestamp(end), side='right'))
    P = {'dates': dates[:k], 'ticks': z['ticks'], 'ciks': z['ciks']}
    for f in FIELDS:
        P[f] = z[f][:k]
    return P


def prepare(P):
    """Daily returns, the cost table, and running sums of FINRA volumes (each day uses data up to that day only)."""
    px, real = P['px'], P['real']
    T, N = px.shape
    ret = np.full_like(px, np.nan)
    ret[1:] = px[1:] / px[:-1] - 1  # NaN when the stock is not trading (a gap of more than 5 days)
    P['ret'] = ret
    P['cnt252'] = pd.DataFrame(real.astype(np.int16)).rolling(252, min_periods=1).sum().values
    sv = np.asarray(P['sv'], np.float64)
    tv = np.asarray(P['tv'], np.float64)
    ok = np.isfinite(tv) & (tv > 0) & np.isfinite(sv)
    z = np.zeros((1, N))
    P['cs_sv'] = np.vstack([z, np.cumsum(np.where(ok, sv, 0.0), 0)])
    P['cs_tv'] = np.vstack([z, np.cumsum(np.where(ok, tv, 0.0), 0)])
    P['cs_ok'] = np.vstack([z, np.cumsum(ok, 0)])
    med = P['med63']
    base = np.where(med >= 5e8, 0.0005, np.where(med >= 1e8, 0.0010, 0.0020)) + 0.0005
    big = np.abs(np.nan_to_num(ret)) > 0.04
    P['cost'] = (base * np.where(big, 2.0, 1.0)).astype(np.float64)
    tb = np.nan_to_num(P['tbill']) / 100
    gap = np.diff(P['dates'].values).astype('timedelta64[D]').astype(float)
    rf = np.zeros(T)
    rf[1:] = tb[:-1] * gap / 360  # the bill rate earned from one close to the next
    P['rf_day'] = rf
    return P


def window_ratio(P, s, a, b, need):
    """Short/total over the trading days s-a+1 .. s-b (inclusive-exclusive by count), NaN if too few days."""
    hi, lo = s + 1 - b, s + 1 - a
    if lo < 0:
        return np.full(P['cs_sv'].shape[1], np.nan)
    sv = P['cs_sv'][hi] - P['cs_sv'][lo]
    tv = P['cs_tv'][hi] - P['cs_tv'][lo]
    n = P['cs_ok'][hi] - P['cs_ok'][lo]
    with np.errstate(invalid='ignore', divide='ignore'):
        r = sv / tv
    r[(n < need) | (tv <= 0)] = np.nan
    return r


def level(P, s, L):
    return window_ratio(P, s, L, 0, math.ceil(0.8 * L))


def jump(P, s, L):
    return level(P, s, L) - window_ratio(P, s, L + BASE_L, L, MIN_BASE)


def schedule(P, kind, first=FIRST_SIGNAL):
    """Signal-day indices: the last trading day of each week or month, with a trading day after it."""
    d = P['dates']
    s = pd.Series(np.arange(len(d)), index=d)
    if kind == 'monthly':
        idx = s.groupby([d.year, d.month]).last().values
    else:
        iso = d.isocalendar()
        idx = s.groupby([iso['year'].values, iso['week'].values]).last().values
    idx = np.sort(idx)
    idx = idx[d[idx] >= first]
    return idx[idx < len(d) - 1]


def eligible(P, s, sig):
    t = s + 1
    return (P['member'][s] & P['real'][s] & P['real'][t] & (P['cnt252'][s] >= 200) & np.isfinite(P['med63'][t])
            & np.isfinite(sig))


def ranked(P, s, sig, rng):
    """Eligible column indices ordered from the lowest signal to the highest, exact ties in a seeded random order."""
    e = np.where(eligible(P, s, sig))[0]
    order = np.lexsort((rng.random(len(e)), sig[e]))
    return e[order]


# ------------------------------------------------------------------------------------------------------ the rules
def signal(P, s, test, L):
    return jump(P, s, L) if test in ('T3', 'T4') else level(P, s, L)


def rule_masks(P, test, cfg, first=FIRST_SIGNAL, seed=common.SEED):
    """The rule's holdings at each trade day: [(t, long mask (N,), short mask (N,) or None, pool mask (N,))].

    'high_bad': a high ratio (or a rise) is bad: the top fifth is skipped / shorted, the bottom fifth (or the N lowest)
    is held. 'high_good': the reverse."""
    rng = np.random.default_rng(seed)
    N = P['px'].shape[1]
    out = []
    for s in schedule(P, cfg['kind'], first):
        sig = signal(P, s, test, cfg['L'])
        e = ranked(P, s, sig, rng)  # low -> high
        if cfg['dir'] == 'high_good':
            e = e[::-1]  # now from the "good" end (by the chosen direction) to the "bad" end
        n5 = len(e) // 5
        good, bad = e[:n5], e[len(e) - n5:]
        pool = np.zeros(N, bool)
        pool[e] = True
        lm = np.zeros(N, bool)
        sm = None
        if test == 'T1':
            lm[e] = True
            lm[bad] = False
        elif test in ('T2', 'T3'):
            lm[good] = True
            sm = np.zeros(N, bool)
            sm[bad] = True
        else:
            lm[e[:cfg['N']]] = True
        out.append((s + 1, lm, sm, pool))
    return out


def index_masks(P, first=FIRST_SIGNAL):
    """The equal-weight index: every eligible member (level signal with L = 20), rebalanced monthly."""
    out = []
    for s in schedule(P, 'monthly', first):
        m = eligible(P, s, level(P, s, 20))
        out.append((s + 1, m, None, m))
    return out


# ------------------------------------------------------------------------------------------------------- engine
def _growth(P, t, t_end):
    """Cumulative growth (days, N) of each stock after the close of t through t_end; frozen after a stop (cash)."""
    R = P['ret'][t + 1:t_end + 1]
    dead = np.maximum.accumulate(np.isnan(R), axis=0)
    return np.cumprod(np.where(dead, 1.0, 1.0 + np.nan_to_num(R)), axis=0), dead


def run(P, trades, cost_mult=1.0, borrow=BORROW, T_end=None):
    """Simulate a long-only or long-short portfolio. trades: [(t, long (paths, N) or (N,), short or None)].

    Long-only: each trade resets the held names to equal weights of the portfolio's value. Long-short: each leg is
    reset to the equity ($1 long and $1 short per $1). Costs (per side, on every traded amount) and borrow (a year,
    on the short leg's value, accrued over trading days) come out of the equity. Returns E (paths, T): the equity at
    each close, 1.0 at the first trade day's close before its cost; and per-trade one-way turnover and cost (as a
    share of the equity), averaged over paths."""
    T = P['ret'].shape[0] if T_end is None else T_end + 1
    C = P['cost'] * cost_mult
    lm0 = np.atleast_2d(trades[0][1])
    paths, N = lm0.shape
    E = np.full((paths, T), np.nan)
    eq = np.ones(paths)
    AL = np.zeros((paths, N))  # dollars in each stock, long leg (after drift)
    AS = np.zeros((paths, N))  # short leg (the value owed)
    turn, costs = [], []
    for k, tr in enumerate(trades):
        t = tr[0]
        if t >= T:
            break
        lm = np.atleast_2d(tr[1]).astype(float)
        sm = None if tr[2] is None else np.atleast_2d(tr[2]).astype(float)
        nl = lm.sum(1, keepdims=True)
        tl = eq[:, None] * lm / np.maximum(nl, 1)
        d = np.abs(tl - AL)
        cost = (d * C[t]).sum(1)
        traded = d.sum(1)
        if sm is not None:
            ns = sm.sum(1, keepdims=True)
            ts = eq[:, None] * sm / np.maximum(ns, 1)
            d2 = np.abs(ts - AS)
            cost = cost + (d2 * C[t]).sum(1)
            traded = traded + d2.sum(1)
        else:
            ts = np.zeros_like(AS)
        cost_frac = cost / eq
        turn.append(float((traded / 2 / eq).mean()) if sm is None else float((traded / 2 / eq / 2).mean()))
        costs.append(float(cost_frac.mean()))
        eq = eq - cost
        # the targets were set before the cost; scale them to the equity after it
        scale = (eq / (eq + cost))[:, None]
        AL, AS = tl * scale, ts * scale
        E[:, t] = eq
        t_end = trades[k + 1][0] if k + 1 < len(trades) and trades[k + 1][0] < T else T - 1
        if t_end <= t:
            continue
        G, dead = _growth(P, t, t_end)  # (days, N)
        VL = AL @ G.T  # (paths, days)
        pnl = VL - AL.sum(1, keepdims=True)
        if sm is not None:
            VS = AS @ G.T
            pnl = pnl - (VS - AS.sum(1, keepdims=True))
            pnl = pnl - borrow / 252 * np.cumsum(VS, 1)  # the fee accrues each trading day on the short value
        E[:, t + 1:t_end + 1] = eq[:, None] + pnl
        eq = E[:, t_end].copy()
        last = G[-1]
        alive = ~dead[-1]
        AL = AL * last
        AS = AS * last
        # a stock that stopped trading is closed at its last close: it becomes cash (no trade, no cost)
        AL[:, ~alive] = 0.0
        AS[:, ~alive] = 0.0
    return E, {'turnover': turn, 'cost': costs}


# --------------------------------------------------------------------------------------------------- random null
def replaced(trades):
    """Names newly held at each trade, per leg (all of them at the first trade)."""
    out = []
    prev = None
    for tr in trades:
        lm, sm = tr[1], tr[2]
        if prev is None:
            out.append((int(lm.sum()), 0 if sm is None else int(sm.sum())))
        else:
            out.append((int((lm & ~prev[0]).sum()), 0 if sm is None else int((sm & ~prev[1]).sum())))
        prev = (lm, sm)
    return out


def _refill(H, pool, block, n_target, n_repl, rng):
    """One leg of the random null at one trade, for all paths at once. H (paths, N) bool held before; pool (N,) the
    eligible names; block (paths, N) names the other leg holds (not allowed here); n_target the leg's size now;
    n_repl how many names the rule replaced. Drops names no longer eligible, then removes random names so that the
    total replaced matches the rule's, then adds random eligible names up to n_target (or trims to it)."""
    paths, N = H.shape
    before = H.sum(1)
    H0 = H.copy()
    H = H & pool[None, :]
    dropped = before - H.sum(1)
    more = np.clip(n_repl - dropped, 0, None)
    more = np.minimum(more, H.sum(1))
    keys = np.where(H, rng.random((paths, N)), np.inf)
    rank = keys.argsort(1).argsort(1)
    H = H & ~(rank < more[:, None])
    for fresh in (True, False):  # new names first (not the ones just dropped); those only if the pool runs short
        need = np.clip(n_target - H.sum(1), 0, None)
        if not need.any():
            break
        cand = pool[None, :] & ~H & ~block & (~H0 if fresh else True)
        keys = np.where(cand, rng.random((paths, N)), np.inf)
        rank = keys.argsort(1).argsort(1)
        H = H | (cand & (rank < need[:, None]))
    over = H.sum(1) - n_target
    if (over > 0).any():
        keys = np.where(H, rng.random((paths, N)), np.inf)
        rank = keys.argsort(1).argsort(1)
        H = H & ~(rank < np.clip(over, 0, None)[:, None])
    return H


def random_trades(trades, test, paths=1000, seed=common.SEED):
    """Random portfolios with the rule's size, schedule and number of names replaced (PLAN.md section 6)."""
    rng = np.random.default_rng(seed + 7)
    repl = replaced(trades)
    N = trades[0][1].shape[0]
    out = []
    HL = np.zeros((paths, N), bool)
    HS = np.zeros((paths, N), bool)
    XS = np.zeros((paths, N), bool)  # T1: the skipped fifth
    for k, (t, lm, sm, pool) in enumerate(trades):
        if test == 'T1':
            n_skip = int(pool.sum() - lm.sum())
            # replaced names of the skipped set = names newly skipped
            prev_skip = None if k == 0 else trades[k - 1][3] & ~trades[k - 1][1]
            skip = pool & ~lm
            r = n_skip if prev_skip is None else int((skip & ~prev_skip).sum())
            XS = _refill(XS, pool, np.zeros_like(XS), n_skip, r, rng)
            out.append((t, pool[None, :] & ~XS, None))
        elif sm is not None:
            HL = _refill(HL, pool, HS, int(lm.sum()), repl[k][0], rng)
            HS = _refill(HS, pool, HL, int(sm.sum()), repl[k][1], rng)
            out.append((t, HL.copy(), HS.copy()))
        else:
            HL = _refill(HL, pool, np.zeros_like(HL), int(lm.sum()), repl[k][0], rng)
            out.append((t, HL.copy(), None))
    return out


# --------------------------------------------------------------------------------------------------------- stats
def month_ends(P, t0):
    d = P['dates']
    s = pd.Series(np.arange(len(d)), index=d)
    me = s.groupby([d.year, d.month]).last().values
    return np.sort(me[me > t0])


def monthly(E, P, t0, first_trade=None):
    """Monthly returns from equity paths (paths, T) for the months ending after t0. If t0 is the first trade day, the
    first month starts at 1.0 (so the first buy's cost counts); otherwise at the value at t0's close."""
    me = month_ends(P, t0)
    Eb = E[:, np.concatenate([[t0], me[:-1]])].copy()
    if first_trade is None or t0 == first_trade:
        Eb[:, 0] = 1.0
    return E[:, me] / Eb - 1, me


def bench_monthly(series_daily, P, t0):
    me = month_ends(P, t0)
    return series_daily[me] / series_daily[np.concatenate([[t0], me[:-1]])] - 1


def rf_index(P):
    return np.cumprod(1 + P['rf_day'])


def block_index(n, reps=10000, block=3, seed=common.SEED):
    rng = np.random.default_rng(seed)
    nb = -(-n // block)
    st = rng.integers(0, n - block + 1, size=(reps, nb))
    return (st[:, :, None] + np.arange(block)).reshape(reps, -1)[:, :n]


def sharpe(r, rf):
    x = r - rf
    return float(x.mean() / x.std(ddof=1) * math.sqrt(12))


def max_dd(v):
    v = v[np.isfinite(v)]
    return float((v / np.maximum.accumulate(v) - 1).min())


def compare(r, b, idx):
    """Growth gap (mean monthly log return difference) with the block-bootstrap P values (PLAN.md section 7)."""
    g = np.log1p(r) - np.log1p(b)
    gap = float(g.mean())
    bm = g[idx].mean(1)
    return {'gap_month': gap, 'gap_year': gap * 12, 'p_centred': float(((bm - gap) >= gap).mean()),
            'p_uncentred': float((bm <= 0).mean()), 'months_ahead': float((r > b).mean()), 'n_months': int(len(r))}


def position(gap_rule, gaps_random):
    return float((np.asarray(gaps_random) >= gap_rule).mean())


def newey_west_t(x, lags):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    n = len(x)
    u = x - x.mean()
    v = (u @ u) / n
    for k in range(1, lags + 1):
        v += 2 * (1 - k / (lags + 1)) * (u[k:] @ u[:-k]) / n
    return float(x.mean() / math.sqrt(v / n)) if v > 0 else float('nan')


def next_period_fifths(P, test_signal, L, kind, first=FIRST_SIGNAL, seed=common.SEED):
    """Section 8 item 1: per signal day, each fifth's mean next-period return (trade-day close to the next trade-day
    close, before costs) minus the mean of all eligible stocks. Returns an array (periods, 5), fifth 1 = lowest."""
    rng = np.random.default_rng(seed)
    sched = schedule(P, kind, first)
    rows = []
    for k, s in enumerate(sched[:-1]):
        t, t2 = s + 1, sched[k + 1] + 1
        sig = jump(P, s, L) if test_signal == 'jump' else level(P, s, L)
        e = ranked(P, s, sig, rng)
        if len(e) < 25:
            continue
        G, _ = _growth(P, t, t2)
        r = G[-1, e] - 1
        q = np.array_split(np.arange(len(e)), 5)
        rows.append([r[i].mean() - r.mean() for i in q])
    return np.array(rows)
