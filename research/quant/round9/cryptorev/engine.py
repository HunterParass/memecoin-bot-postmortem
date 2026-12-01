"""The portfolio engine, the random null and the block bootstrap (PLAN.md sections 4, 8 and 9).

Overlapping cohorts (Jegadeesh & Titman 1993): with a holding period of H days the money is split into H cohorts;
cohort c is rebalanced at the decision closes t with (t - t0) % H == c, each into the current selection, equal
weight. All cohorts are formed at t0. A cohort's coins drift with their prices between its rebalances.

Arrays are dense over coins plus one dummy column (index n) that stands for cash (return 0, never traded).
Row t of R is the return from close t to close t+1. cost[t] / cost_forced[t] are the per-side trading cost rates
at close t (fee + slippage); a coin without a candle at close t (not tradable) is sold at the forced rate.
"""
import numpy as np


def _rebalance(vals, new_mask, rate, rate_forced, tradable_t):
    """Move rows of vals (S, n+1) to equal weights over new_mask (S, n+1). Returns (new_vals, cost, traded)."""
    V = vals.sum(1)
    cnt = new_mask.sum(1)
    w = np.where(cnt[:, None] > 0, new_mask / np.maximum(cnt, 1)[:, None], 0.0)
    target = w * V[:, None]
    target[:, -1] = np.where(cnt > 0, 0.0, V)  # nothing to hold: cash
    delta = target - vals
    delta[:, -1] = 0.0
    r = np.where(tradable_t, rate, rate_forced)
    cost = (np.abs(delta) * r).sum(1)
    traded = np.abs(delta).sum(1)
    V2 = V - cost
    new = w * V2[:, None]
    new[:, -1] = np.where(cnt > 0, 0.0, V2)
    return new, cost, traded


def run_long(select, H, R, tradable, cost, cost_forced, t0, t1, schedule=None):
    """Long-only overlapping-cohort portfolio of one strategy (S = 1).

    select(t) -> boolean mask (n,) of the coins to hold from close t. Returns a dict of daily series over
    closes t0..t1 (log returns of days t0->t0+1 ... t1-1->t1), costs and turnover (both as shares of equity).
    schedule: optional function t -> list of cohorts to rebalance at t (default: the overlapping rule)."""
    n = R.shape[1]
    vals = np.zeros((H, 1, n + 1))
    vals[:, 0, -1] = 1.0 / H
    logret, costs, turn, held = [], [], [], []
    sel_hist = {}
    for t in range(t0, t1):
        due = range(H) if t == t0 else ((schedule(t) if schedule else [(t - t0) % H]))
        E0 = vals.sum()
        c_t = 0.0
        tr_t = 0.0
        for c in due:
            m = np.zeros((1, n + 1), bool)
            m[0, :n] = select(t)
            sel_hist.setdefault(c, []).append(int(m.sum()))
            vals[c], cst, trd = _rebalance(vals[c], m, np.append(cost[t], 0), np.append(cost_forced[t], 0),
                                           np.append(tradable[t], True))
            c_t += cst[0]
            tr_t += trd[0]
        g = np.append(1.0 + np.nan_to_num(R[t]), 1.0)
        vals = vals * g
        E1 = vals.sum()
        logret.append(np.log(E1 / E0))
        costs.append(c_t / E0)
        turn.append(tr_t / E0)
        held.append(int((vals[:, 0, :n].sum(0) > 0).sum()))
    return {"log": np.array(logret), "cost": np.array(costs), "turnover": np.array(turn), "held": np.array(held)}


def swaps_of(select, H, t0, t1):
    """For each decision close, how many coins the due cohort's new selection adds (not in its last selection),
    and the selection size. Used to give the random null the same turnover."""
    last = {}
    out = {}
    for t in range(t0, t1):
        due = range(H) if t == t0 else [(t - t0) % H]
        cur = select(t)
        for c in due:
            prev = last.get(c)
            add = int(cur.sum()) if prev is None else int((cur & ~prev).sum())
            out[(t, c)] = (add, int(cur.sum()))
            last[c] = cur
    return out


def _random_masks(rng, prev_mask, univ, n_keep, n_total):
    """Per row: keep up to n_keep of the previously held coins still in the universe (at random), then fill to
    n_total with random universe coins not previously held. prev_mask (S, n); univ (n,) bool."""
    S, n = prev_mask.shape
    keys = rng.random((S, n))
    elig_prev = prev_mask & univ[None, :]
    k = np.minimum(elig_prev.sum(1), n_keep)
    kk = np.where(elig_prev, keys, np.inf)
    order = np.argsort(kk, axis=1)
    ranks = np.empty_like(order)
    ranks[np.arange(S)[:, None], order] = np.arange(n)[None, :]
    keep = elig_prev & (ranks < k[:, None])
    pool = univ[None, :] & ~prev_mask
    need = np.minimum(n_total - k, pool.sum(1))
    keys2 = np.where(pool, rng.random((S, n)), np.inf)
    order2 = np.argsort(keys2, axis=1)
    ranks2 = np.empty_like(order2)
    ranks2[np.arange(S)[:, None], order2] = np.arange(n)[None, :]
    add = pool & (ranks2 < need[:, None])
    return keep | add


def run_random_long(swaps, univ_of, H, R, tradable, cost, cost_forced, t0, t1, S=1000, seed=0):
    """S random long-only portfolios with the strategy's selection sizes and swap counts (from swaps_of), drawn
    from the same universe, same cohorts and costs. Returns the (S, days) daily log returns."""
    rng = np.random.default_rng(seed)
    n = R.shape[1]
    vals = np.zeros((H, S, n + 1))
    vals[:, :, -1] = 1.0 / H
    out = np.zeros((S, t1 - t0))
    for t in range(t0, t1):
        due = range(H) if t == t0 else [(t - t0) % H]
        E0 = vals.sum((0, 2))
        u = univ_of(t)
        for c in due:
            add, size = swaps[(t, c)]
            prev = vals[c, :, :n] > 0
            if t == t0:
                prev = np.zeros_like(prev)
            m = np.zeros((S, n + 1), bool)
            m[:, :n] = _random_masks(rng, prev, u, max(size - add, 0), size)
            vals[c], _, _ = _rebalance(vals[c], m, np.append(cost[t], 0), np.append(cost_forced[t], 0),
                                       np.append(tradable[t], True))
        g = np.append(1.0 + np.nan_to_num(R[t]), 1.0)
        vals = vals * g[None, None, :]
        out[:, t - t0] = np.log(vals.sum((0, 2)) / E0)
    return out


def run_longshort(sel_long, sel_short, H, R, F, tradable, cost, cost_forced, t0, t1, S=1, rand=None, seed=0):
    """Dollar-neutral long-short with overlapping cohorts: per $1 of equity, $0.50 long (equal weight over
    sel_long) and $0.50 short (over sel_short), on perpetual futures. F[t] is the funding rate summed over the
    funding times in (close t, close t+1]: longs pay F, shorts receive F. Equity = collateral + profit and loss.

    rand: None for the strategy; or (swaps_long, swaps_short, univ_of) to run S random long-short portfolios
    with the strategy's sizes and swap counts. Returns a dict with daily log returns (S, days), costs, turnover,
    and funding (as shares of equity)."""
    rng = np.random.default_rng(seed)
    n = R.shape[1]
    L = np.zeros((H, S, n + 1))
    Sh = np.zeros((H, S, n + 1))
    E = np.full((H, S), 1.0 / H)
    days = t1 - t0
    logret = np.zeros((S, days))
    costs = np.zeros((S, days))
    turn = np.zeros((S, days))
    fund = np.zeros((S, days))
    for t in range(t0, t1):
        due = range(H) if t == t0 else [(t - t0) % H]
        E0 = E.sum(0)
        rate = np.append(cost[t], 0)
        rate_f = np.append(cost_forced[t], 0)
        trd = np.append(tradable[t], True)
        for c in due:
            ml = np.zeros((S, n + 1), bool)
            ms = np.zeros((S, n + 1), bool)
            if rand is None:
                ml[:, :n] = sel_long(t)
                ms[:, :n] = sel_short(t)
            else:
                swl, sws, univ_of = rand
                u = univ_of(t)
                for leg, sw, m in ((L, swl, ml), (Sh, sws, ms)):
                    add, size = sw[(t, c)]
                    prev = leg[c, :, :n] > 0 if t != t0 else np.zeros((S, n), bool)
                    m[:, :n] = _random_masks(rng, prev, u, max(size - add, 0), size)
                # a coin cannot be on both sides: drop it from the short side (rare)
                ms &= ~ml
            Ec = E[c]
            nl = np.maximum(ml.sum(1), 1)
            ns = np.maximum(ms.sum(1), 1)
            tl = ml / nl[:, None] * (0.5 * Ec)[:, None]
            ts = ms / ns[:, None] * (0.5 * Ec)[:, None]
            r = np.where(trd, rate, rate_f)
            dl = np.abs(tl - L[c])
            ds = np.abs(ts - Sh[c])
            cst = ((dl + ds) * r).sum(1)
            Ec2 = Ec - cst
            scale = np.where(Ec > 0, Ec2 / np.where(Ec > 0, Ec, 1), 0)
            L[c] = tl * scale[:, None]
            Sh[c] = ts * scale[:, None]
            E[c] = Ec2
            costs[:, t - t0] += cst
            turn[:, t - t0] += (dl + ds).sum(1)
        g = np.append(np.nan_to_num(R[t]), 0.0)
        f = np.append(np.nan_to_num(F[t]), 0.0)
        pnl = (L * g).sum(2) - (Sh * g).sum(2)
        fnd = -(L * f).sum(2) + (Sh * f).sum(2)
        E = E + pnl + fnd
        L = L * (1 + g)
        Sh = Sh * (1 + g)
        E1 = E.sum(0)
        logret[:, t - t0] = np.log(np.maximum(E1, 1e-12) / E0)
        costs[:, t - t0] /= E0
        turn[:, t - t0] /= E0
        fund[:, t - t0] = fnd.sum(0) / E0
    return {"log": logret, "cost": costs, "turnover": turn, "funding": fund}


def block_bootstrap(d, block=28, B=10000, seed=20261201):
    """Circular block bootstrap of the mean of the daily series d. Returns (P centred, share of resampled means
    at or below zero = the uncentred position, the resampled means)."""
    d = np.asarray(d, float)
    n = len(d)
    rng = np.random.default_rng(seed)
    nb = int(np.ceil(n / block))
    starts = rng.integers(0, n, size=(B, nb))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]) % n
    idx = idx.reshape(B, -1)[:, :n]
    means = d[idx].mean(1)
    obs = d.mean()
    p_centred = (1 + np.sum(means - obs >= obs)) / (B + 1)
    unc = float(np.mean(means <= 0))
    return float(p_centred), unc, means


def summary(logr, days_per_year=365.0):
    """Yearly growth, worst drawdown, final value of $2,000, from a daily log-return series."""
    logr = np.asarray(logr, float)
    eq = np.exp(np.cumsum(logr))
    peak = np.maximum.accumulate(np.concatenate([[1.0], eq]))[1:]
    dd = float((eq / peak - 1).min()) if len(eq) else 0.0
    return {"yearly": float(np.expm1(logr.mean() * days_per_year)) if len(logr) else None,
            "worst_drop": dd, "usd_2000": float(2000 * eq[-1]) if len(eq) else 2000.0,
            "days": int(len(logr)), "vol_yearly": float(logr.std() * np.sqrt(days_per_year))}
