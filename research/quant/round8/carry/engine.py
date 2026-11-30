"""The cash-and-carry engine (PLAN section 4), the variant rules (section 5) and the statistics (section 6).

A run holds K "slots". During each day a slot holds one coin's carry sleeve (long spot, short the same number of
coins on the perpetual, margin = 1/3 of the sleeve at 2x) or T-bills (-1). Slots change only at daily closes.
Everything is vectorised over P paths (P = 1 for a normal run; 10,000 for variant 4's random-timing null).
"""
import numpy as np
import pandas as pd

LEV = 2.0
BAND = (1.5, 3.0)
MMR = 0.02
SPOT_FEE, PERP_FEE = 0.001, 0.0005
SLIP_MAJOR, SLIP_OTHER = 0.0005, 0.001
BLOCK, NBOOT, SEED = 4, 10_000, 20261130


def cost_rates(coins, mult=1.0):
    slip = np.array([SLIP_MAJOR if c in ("BTC", "ETH") else SLIP_OTHER for c in coins])
    return mult * (SPOT_FEE + slip), mult * (PERP_FEE + slip)


def simulate(S, F, H, f, tb, assign, cs, cp, lev=LEV, band=None, mmr=MMR, margin_tb=False, track=True):
    """S, F, H, f: (C, T) spot close, perp close, perp high (for the liquidation check), daily funding sum; finite
    wherever a coin is held. tb: (T,) daily T-bill return. assign: (P, K, T) int, the coin held by slot k during
    day t (-1 = T-bills); assign[..., 0] is ignored (day 0 only supplies the opening close). Capital 1, split
    equally across slots. At the close of the last day everything is closed (exit costs).
    Returns dict: equity (P, T) after each close, and with track=True (P = 1 only) event logs."""
    P, K, T = assign.shape
    q = np.zeros((P, K))
    E = np.zeros((P, K))
    cash = np.full((P, K), 1.0 / K)
    cur = np.full((P, K), -1, dtype=np.int64)
    eq = np.zeros((P, T))
    eq[:, 0] = 1.0
    log = {"liq": [], "min_buffer": (np.inf, None, None), "funding": 0.0, "costs": 0.0, "rebal": 0, "switch": 0,
           "slot_days_on": 0, "buffers": []}
    k_lo, k_hi = band if band is not None else (BAND[0] / LEV * lev, BAND[1] / LEV * lev)  # 1.5-3.0 at 2x
    tgt = lev / (lev + 1.0)

    def transition(t, nxt):
        nonlocal q, E, cash, cur
        change = nxt != cur
        on = cur >= 0
        ci = np.where(on, cur, 0)
        closing = change & on
        if closing.any():
            St, Ft = S[ci, t], F[ci, t]
            c = q * St * cs[ci] + q * Ft * cp[ci]
            V = q * St + E - c
            cash = np.where(closing, V, cash)
            q = np.where(closing, 0.0, q)
            E = np.where(closing, 0.0, E)
            if track:
                log["costs"] += float(np.where(closing, c, 0).sum())
                log["switch"] += int(closing.sum())
        opening = change & (nxt >= 0)
        if opening.any():
            ni = np.where(opening, nxt, 0)
            Sn, Fn = S[ni, t], F[ni, t]
            qn = tgt * cash / Sn
            c = qn * Sn * cs[ni] + qn * Fn * cp[ni]
            En = cash - qn * Sn - c
            q = np.where(opening, qn, q)
            E = np.where(opening, En, E)
            cash = np.where(opening, 0.0, cash)
            if track:
                log["costs"] += float(np.where(opening, c, 0).sum())
                log["switch"] += int(opening.sum())
        cur = np.where(change, nxt, cur)

    def value(t):
        on = cur >= 0
        ci = np.where(on, cur, 0)
        return np.where(on, q * S[ci, t] + E, cash).sum(axis=1)

    transition(0, assign[:, :, 1] if T > 1 else np.full((P, K), -1))
    eq[:, 0] = value(0)
    for t in range(1, T):
        on = cur >= 0
        ci = np.where(on, cur, 0)
        St, Ft, Ft1, Ht, ft = S[ci, t], F[ci, t], F[ci, t - 1], H[ci, t], f[ci, t]
        cash = np.where(on, cash, cash * (1.0 + tb[t]))
        if margin_tb:
            E = np.where(on, E * (1.0 + tb[t]), E)
        fund = np.where(on, q * Ft * ft, 0.0)
        neg = np.minimum(0.0, fund)
        eq_high = E - q * (Ht - Ft1) + neg
        liq = on & (eq_high <= mmr * q * Ht)
        if track:
            with np.errstate(divide="ignore", invalid="ignore"):
                p_liq = (E + q * Ft1 + neg) / (q * (1.0 + mmr))
                buf = np.where(on, p_liq / Ht - 1.0, np.inf)
            j = np.unravel_index(np.argmin(buf), buf.shape)
            if buf[j] < log["min_buffer"][0]:
                log["min_buffer"] = (float(buf[j]), t, int(cur[j]))
            log["buffers"].append(float(buf.min()))
            log["funding"] += float(fund.sum())
            log["slot_days_on"] += int(on.sum())
            for idx in zip(*np.nonzero(liq)):
                log["liq"].append((t, int(cur[idx])))
        E = np.where(on & ~liq, E - q * (Ft - Ft1) + fund, np.where(liq, 0.0, E))
        with np.errstate(divide="ignore", invalid="ignore"):
            levnow = q * Ft / E
        need = on & (liq | (E <= 0) | (levnow > k_hi) | (levnow < k_lo))
        if need.any():
            V = q * St + E
            qn = tgt * V / St
            perp_traded = np.where(liq, qn, np.abs(qn - q))
            c = np.abs(qn - q) * St * cs[ci] + perp_traded * Ft * cp[ci]
            En = V - qn * St - c
            q = np.where(need, qn, q)
            E = np.where(need, En, E)
            if track:
                log["costs"] += float(np.where(need, c, 0).sum())
                log["rebal"] += int((need & ~liq).sum())
        nxt = assign[:, :, t + 1] if t + 1 < T else np.full((P, K), -1)
        transition(t, nxt)
        eq[:, t] = value(t)
    return {"equity": eq, "log": log}


# ---------------------------------------------------------------- rules

def decision_points(days, start):
    """Indices (into `days`) of the closes where weekly rules decide: the close before `start`, then every Sunday."""
    i0 = days.get_loc(start - pd.Timedelta(days=1))
    pts = [i0] + [i for i in range(i0 + 1, len(days)) if days[i].dayofweek == 6]
    return pts


def avail_mask(S, F):
    """True on day t where a coin has both prices, counting only the span from its first to its last valid day."""
    ok = np.isfinite(S) & np.isfinite(F)
    return ok


def spans(ok):
    """Per coin: first and last day index with data (-1 if none)."""
    first = np.array([np.argmax(r) if r.any() else -1 for r in ok])
    last = np.array([len(r) - 1 - np.argmax(r[::-1]) if r.any() else -1 for r in ok])
    return first, last


def fixed_assign(coin_idx, T):
    """Always-on slots: one slot per coin index in `coin_idx`."""
    a = np.empty((1, len(coin_idx), T), dtype=np.int64)
    for k, c in enumerate(coin_idx):
        a[0, k, :] = c
    a[:, :, 0] = -1
    return a


def weekly_states_to_assign(states, pts, T, coin_of_slot):
    """states: (P, K, n_decisions) bool/int on-off; pts: decision indices relative to the run (0 = opening close).
    Day t in (pts[j], pts[j+1]] follows decision j."""
    P, K, n = states.shape
    a = np.full((P, K, T), -1, dtype=np.int64)
    bounds = list(pts) + [T - 1]
    for j in range(n):
        lo, hi = bounds[j] + 1, bounds[j + 1] + 1
        for k in range(K):
            a[:, k, lo:hi] = np.where(states[:, k, j][:, None] > 0, coin_of_slot[k], -1)
    a[:, :, 0] = -1
    return a


def threshold_states(fund, pts_abs, D, theta):
    """Variant 4: on when the mean daily funding over the last D days x 365 exceeds theta (per coin row)."""
    C = fund.shape[0]
    out = np.zeros((C, len(pts_abs)), dtype=np.int64)
    for j, i in enumerate(pts_abs):
        w = fund[:, i - D + 1: i + 1]
        good = np.isfinite(w).all(axis=1) & (i - D + 1 >= 0)
        out[:, j] = good & (np.nanmean(w, axis=1) * 365 > theta)
    return out


def topn_assign(fund, ok, pts_abs, T_run, i_start, N, D, last_valid):
    """Variant 3 slot assignment on the run's days. fund, ok: (C, T_all); pts_abs: decision indices in the full
    panel; the run's day 0 is i_start (= pts_abs[0]). Coins whose data have ended are dropped from their slot from
    the day after their last valid day (back to T-bills until the next decision)."""
    a = np.full((1, N, T_run), -1, dtype=np.int64)
    held = [-1] * N
    bounds = list(pts_abs) + [i_start + T_run - 1]
    for j, i in enumerate(pts_abs):
        w = fund[:, i - D + 1: i + 1]
        okw = ok[:, i - D + 1: i + 1]
        elig = okw.all(axis=1) & np.isfinite(w).all(axis=1) & (i - D + 1 >= 0) & ok[:, i]
        score = np.where(elig, np.nansum(np.where(np.isfinite(w), w, 0), axis=1), -np.inf)
        order = [c for c in np.argsort(-score, kind="stable") if elig[c] and score[c] > 0][:N]
        held = [h if h in order else -1 for h in held]
        for c in order:
            if c not in held:
                held[held.index(-1)] = c
        lo, hi = bounds[j] + 1, bounds[j + 1] + 1
        for k, h in enumerate(held):
            for t_abs in range(lo, hi):
                a[0, k, t_abs - i_start] = h if (h >= 0 and t_abs <= last_valid[h]) else -1
        held = [h if (h >= 0 and hi - 1 <= last_valid[h]) else -1 for h in held]
    a[:, :, 0] = -1
    return a


# ---------------------------------------------------------------- statistics

def weekly(days, daily_ret):
    """Compound daily returns (index = days, from the first return day) into 7-day chunks from the first day."""
    chunk = (days - days[0]).days // 7
    return (1 + pd.Series(daily_ret, index=days)).groupby(chunk).prod() - 1


def cagr(daily_ret, n_days):
    g = float(np.prod(1 + np.asarray(daily_ret)))
    return g ** (365.0 / n_days) - 1


def sharpe_weekly(x):
    x = np.asarray(x)
    sd = x.std(ddof=1)
    return float(x.mean() / sd * np.sqrt(52)) if sd > 0 else np.nan


def block_boot_p(d, block=BLOCK, n=NBOOT, seed=SEED):
    """One-sided, centred circular block bootstrap P for mean(d) > 0."""
    d = np.asarray(d, dtype=float)
    m = len(d)
    rng = np.random.default_rng(seed)
    nb = int(np.ceil(m / block))
    starts = rng.integers(0, m, size=(n, nb))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]).reshape(n, -1)[:, :m] % m
    means = d[idx].mean(axis=1)
    obs = d.mean()
    return float((1 + np.sum(means - obs >= obs)) / (n + 1))


def shuffle_spells(states, rng, n):
    """Random-timing null: shuffle a 0/1 sequence's on-spells and off-spells separately (keeping each kind's
    lengths), alternate them from the same starting state. Returns (n, len) int array."""
    s = np.asarray(states, dtype=np.int64)
    cuts = np.flatnonzero(np.diff(s)) + 1
    runs = np.split(s, cuts)
    first = int(runs[0][0])
    on = [len(r) for r in runs if r[0] == 1]
    off = [len(r) for r in runs if r[0] == 0]
    out = np.empty((n, len(s)), dtype=np.int64)
    for i in range(n):
        a = rng.permutation(on) if on else []
        b = rng.permutation(off) if off else []
        seq, ia, ib, state = [], 0, 0, first
        while ia < len(a) or ib < len(b):
            if state == 1 and ia < len(a):
                seq += [1] * a[ia]
                ia += 1
            elif state == 0 and ib < len(b):
                seq += [0] * b[ib]
                ib += 1
            state = 1 - state
        out[i] = seq
    return out
