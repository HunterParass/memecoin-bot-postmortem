"""Trading rules, costs, the portfolio simulator, the nulls and the bootstrap (PLAN.md sections 9-14)."""
import numpy as np
import pandas as pd

FEE = 0.0005
DAY_MS = 86_400_000


def slippage(avgvol):
    v = np.nan_to_num(avgvol, nan=0.0)
    return np.where(v >= 1e9, 0.0005, np.where(v >= 2e8, 0.0010, 0.0020))


def cost_per_side(avgvol, mult=1.0):
    return (FEE + slippage(avgvol)) * mult


def simulate(W, R, F, C):
    """Rebalance to target weights W at each step (rows), earn simple returns R, pay funding F (a long pays a positive
    rate) and costs C per side on the traded notional. W, R, F, C: (n, S), or (P, n, S) is not supported: for many
    paths use simulate_paths. Returns (net simple return per step, turnover per step, cost per step, funding per
    step)."""
    n, S = W.shape
    x = np.zeros(S)
    out = np.zeros(n)
    turn = np.zeros(n)
    cst = np.zeros(n)
    fnd = np.zeros(n)
    R = np.nan_to_num(R)
    F = np.nan_to_num(F)
    for k in range(n):
        w = W[k]
        tr = np.abs(w - x)
        cst[k] = float(tr @ C[k])
        turn[k] = float(tr.sum())
        fnd[k] = float(w @ F[k])
        out[k] = float(w @ R[k]) - fnd[k] - cst[k]
        x = w * (1.0 + R[k]) / (1.0 + out[k])
    return out, turn, cst, fnd


def step_paths(x, w, r, f, c):
    """One step for many paths at once: x, w (P, S); r, f, c (S,). Returns (new x, net return per path)."""
    tr = np.abs(w - x)
    ret = w @ r - w @ f - tr @ c
    x = w * (1.0 + r)[None, :] / (1.0 + ret)[:, None]
    return x, ret


def ts_weights(signal, b, S):
    """Long/flat in one coin (index b): signal (n,) in {0, 1}."""
    W = np.zeros((len(signal), S))
    W[:, b] = signal
    return W


def xs_weights(score, member, names):
    """Long the top n, short the bottom n of the members with a score; n = max(1, floor(N / 5)); weights +-0.5/n;
    ties broken by name (alphabetical first ranks higher)."""
    n_t, S = score.shape
    W = np.zeros((n_t, S))
    order_name = np.argsort(np.argsort(np.array(names)))  # rank of each name alphabetically
    for k in range(n_t):
        ok = member[k] & ~np.isnan(score[k])
        idx = np.nonzero(ok)[0]
        N = len(idx)
        if N < 2:
            continue
        n = max(1, N // 5)
        srt = idx[np.lexsort((order_name[idx], -score[k, idx]))]
        W[k, srt[:n]] = 0.5 / n
        W[k, srt[-n:]] = -0.5 / n
    return W


def daily_log(times, ret):
    """Sum the log returns of steps by the UTC day of their decision time (a step covers (t, t + h])."""
    d = pd.Series(np.log1p(ret), index=pd.to_datetime(times, unit="ms", utc=True).floor("D"))
    return d.groupby(level=0).sum()


def spells(sig):
    """Split a 0/1 series into runs: returns (first state, list of run lengths)."""
    sig = np.asarray(sig).astype(int)
    cut = np.nonzero(np.diff(sig))[0] + 1
    lens = np.diff(np.concatenate([[0], cut, [len(sig)]]))
    return int(sig[0]), lens


def spell_shuffle(sig, rng, n_paths):
    """Random signals with the same spells: in-runs and out-runs each put in a random order, alternating from the
    same first state (time in market, run lengths and number of switches kept exactly)."""
    first, lens = spells(sig)
    a = lens[0::2]  # runs of the first state
    b = lens[1::2]
    out = np.empty((n_paths, len(sig)), dtype=np.int8)
    for p in range(n_paths):
        pa, pb = rng.permutation(a), rng.permutation(b)
        runs = np.empty(len(lens), dtype=int)
        runs[0::2], runs[1::2] = pa, pb
        states = np.empty(len(lens), dtype=np.int8)
        states[0::2], states[1::2] = first, 1 - first
        out[p] = np.repeat(states, runs)
    return out


def ts_paths_returns(sigs, r, f, c):
    """Net simple returns of many long/flat paths in one coin. sigs (P, n) in {0,1}; r, f, c (n,): the coin's return,
    funding and cost per side at each step."""
    P, n = sigs.shape
    x = np.zeros(P)
    out = np.zeros((P, n))
    for k in range(n):
        w = sigs[:, k].astype(float)
        ret = w * r[k] - w * f[k] - np.abs(w - x) * c[k]
        out[:, k] = ret
        x = w * (1 + r[k]) / (1 + ret)
    return out


def xs_random_paths(W_model, member, R, F, C, rng, n_paths):
    """Random long/short portfolios with the model's turnover: at each step each side keeps as many of its current
    names as the model kept, takes as many names straight from the other side as the model flipped, and fills the
    rest at random from members held on neither side (names that left the universe are replaced, which is the only
    way the turnover can differ). Returns net simple returns (P, n)."""
    n_t, S = W_model.shape
    R, F = np.nan_to_num(R), np.nan_to_num(F)
    longm, shortm = W_model > 0, W_model < 0
    HL = np.zeros((n_paths, S), bool)
    HS = np.zeros((n_paths, S), bool)
    x = np.zeros((n_paths, S))
    out = np.zeros((n_paths, n_t))
    prevL = np.zeros(S, bool)
    prevS = np.zeros(S, bool)
    for k in range(n_t):
        nL, nS = int(longm[k].sum()), int(shortm[k].sum())
        keepL, flipL = int((longm[k] & prevL).sum()), int((longm[k] & prevS).sum())
        keepS, flipS = int((shortm[k] & prevS).sum()), int((shortm[k] & prevL).sum())
        mem = member[k][None, :]
        newL = np.zeros_like(HL)
        newS = np.zeros_like(HS)
        if nL > 0:
            key = lambda: rng.random((n_paths, S))  # noqa: E731
            newL = _top(np.where(HL & mem, key(), -1.0), keepL)
            newS = _top(np.where(HS & mem, key(), -1.0), keepS)
            fL = _top(np.where(HS & mem & ~newS, key(), -1.0), flipL)
            fS = _top(np.where(HL & mem & ~newL, key(), -1.0), flipS)
            newL |= fL
            newS |= fS
            for side, n_side in ((newL, nL), (newS, nS)):
                fresh = mem & ~HL & ~HS & ~newL & ~newS
                side |= _top_var(np.where(fresh, key(), -1.0), n_side - side.sum(1))
                anyfree = mem & ~newL & ~newS  # fallback when too few fresh names
                side |= _top_var(np.where(anyfree, key(), -1.0), n_side - side.sum(1))
        w = np.where(newL, 0.5 / max(nL, 1), 0.0) - np.where(newS, 0.5 / max(nS, 1), 0.0)
        x, ret = step_paths(x, w, R[k], F[k], C[k])
        out[:, k] = ret
        HL, HS = newL, newS
        prevL, prevS = longm[k], shortm[k]
    return out


def _top(keys, m):
    """Boolean mask of the m largest positive keys per row (keys < 0 are ineligible)."""
    P, S = keys.shape
    sel = np.zeros((P, S), bool)
    if m <= 0:
        return sel
    idx = np.argsort(-keys, axis=1)[:, :m]
    ok = np.take_along_axis(keys, idx, 1) >= 0
    rows = np.repeat(np.arange(P)[:, None], m, 1)
    sel[rows[ok], idx[ok]] = True
    return sel


def _top_var(keys, m):
    """As _top with a per-row count m (P,)."""
    P, S = keys.shape
    order = np.argsort(-keys, axis=1)
    rank = np.empty_like(order)
    np.put_along_axis(rank, order, np.arange(S)[None, :].repeat(P, 0), 1)
    return (rank < np.asarray(m)[:, None]) & (keys >= 0)


def block_bootstrap(d, n_boot=10_000, block=20, seed=20261201):
    """Paired circular block bootstrap of a daily difference series d. Returns (mean, centred one-sided P, uncentred
    share of resampled means <= 0)."""
    d = np.asarray(d, float)
    n = len(d)
    rng = np.random.default_rng(seed)
    nb = int(np.ceil(n / block))
    starts = rng.integers(0, n, size=(n_boot, nb))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]).reshape(n_boot, -1)[:, :n] % n
    means = d[idx].mean(1)
    m = d.mean()
    p = (1 + np.sum(means - m >= m)) / (n_boot + 1)
    unc = float(np.mean(means <= 0))
    return float(m), float(p), unc


def stats(daily, start_value=2000.0):
    """Summary of a daily log-return series."""
    daily = pd.Series(daily).dropna()
    n = len(daily)
    if n == 0:
        return {}
    tot = float(daily.sum())
    yrs = n / 365.0
    eq = np.exp(daily.cumsum())
    dd = float((eq / eq.cummax() - 1).min())
    sd = float(daily.std())
    return {"days": n, "cagr": float(np.exp(tot / yrs) - 1), "total": float(np.exp(tot) - 1),
            "end_value": float(start_value * np.exp(tot)), "sharpe": float(daily.mean() / sd * np.sqrt(365)) if sd > 0
            else float("nan"), "max_drawdown": dd, "mean_daily_log": float(daily.mean())}
