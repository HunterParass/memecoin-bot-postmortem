"""Shared loaders, signals and strategy engines for the on-chain valuation study (see PLAN.md).

Day convention: index = UTC day d. Coin Metrics' PriceUSD(d) is the day's close (checked against Binance in
checks.py). A trade at the close of day t uses metrics up to day t-1 (LAG_TRADE). A lump rule's position over day
t's return (close t-1 to close t) is set at the close of t-1, so by metrics up to day t-2.
"""
import glob
import io
import json
import os
import zipfile

import numpy as np
import pandas as pd

RAW = os.environ.get(
    "R8ONCHAIN_RAW",
    "/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r8onchain")
HERE = os.path.dirname(os.path.abspath(__file__))

COST = 0.0015            # 0.10% fee + 0.05% slippage, each side (PLAN section 4)
LAG_TRADE = 1            # a trade at the close of day t uses metrics up to day t - LAG_TRADE (data rule (b))
HALVINGS = pd.to_datetime(["2012-11-28", "2016-07-09", "2020-05-11", "2024-04-20"])
FIT_START, FIT_END = pd.Timestamp("2011-01-01"), pd.Timestamp("2020-11-30")
SCORE_START, SCORE_END = pd.Timestamp("2020-11-30"), pd.Timestamp("2026-11-29")  # closes; returns from Dec 1
CYCLES = [("C0", "2010-07-18", "2012-11-28"), ("C1", "2012-11-28", "2016-07-09"), ("C2", "2016-07-09", "2020-05-11"),
          ("C3", "2020-05-11", "2024-04-20"), ("C4", "2024-04-20", "2026-11-29")]
DCA_AMOUNT = 100.0
LUMP = 2000.0


# ---------------------------------------------------------------- loaders

def load_cm(asset="btc"):
    with open(os.path.join(RAW, "coinmetrics", f"{asset}.json")) as f:
        rows = json.load(f)
    df = pd.DataFrame(rows)
    df.index = pd.to_datetime(df.pop("time").str[:10])
    df.index.name = "date"
    df = df.drop(columns=["asset"])
    for c in df.columns:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def load_binance():
    rows = []
    for p in sorted(glob.glob(os.path.join(RAW, "binance", "BTCUSDT-1d-*.zip"))):
        with zipfile.ZipFile(p) as z:
            for n in z.namelist():
                rows.append(pd.read_csv(io.BytesIO(z.read(n)), header=None, usecols=[0, 1, 4]))
    df = pd.concat(rows)
    df.columns = ["t", "open", "close"]
    t = df["t"].astype("int64")
    t = np.where(t > 10**14, t // 1000, t)  # Binance spot files use microseconds from 2025 on
    df.index = pd.to_datetime(t, unit="ms").normalize()
    df.index.name = "date"
    return df[["open", "close"]].sort_index().loc[lambda x: ~x.index.duplicated()]


def load_irx():
    with open(os.path.join(RAW, "yahoo", "IRX.json")) as f:
        d = json.load(f)["chart"]["result"][0]
    ts = np.array(d["timestamp"], dtype="int64") + d["meta"]["gmtoffset"]
    s = pd.Series(d["indicators"]["quote"][0]["close"], index=pd.to_datetime(ts, unit="s").normalize(), dtype=float)
    s = s[~s.index.duplicated(keep="last")].dropna()
    return s[s > -1]


def load_treasury():
    parts = []
    for p in sorted(glob.glob(os.path.join(RAW, "treasury", "bills_*.csv"))):
        df = pd.read_csv(p)
        parts.append(pd.Series(pd.to_numeric(df["13 WEEKS BANK DISCOUNT"], errors="coerce").values,
                               index=pd.to_datetime(df["Date"], format="%m/%d/%Y")))
    s = pd.concat(parts).sort_index()
    return s[~s.index.duplicated()].dropna()


# ---------------------------------------------------------------- series

def calendar(start="2010-07-18", end=SCORE_END):
    return pd.date_range(start, end, freq="D")


def bill_returns(cal, use="irx"):
    """Daily T-bill return on calendar days: the previous day's 13-week discount rate as a bond-equivalent yield,
    accrued over one calendar day (PLAN section 1)."""
    d = (load_irx() if use == "irx" else load_treasury()).loc[:cal[-1]].reindex(cal, method="ffill")
    y = 365 * d / (36000 - 91 * d)
    r = (1 + y.shift(1)) ** (1 / 365) - 1
    return r.fillna(0.0)


def signals(cm=None, end=SCORE_END):
    """All on-chain signals by UTC day (values describe day d; known the next day), cut at `end` first."""
    cm = load_cm("btc") if cm is None else cm
    cm = cm.loc[:end]
    cal = calendar(end=end)
    cm = cm.reindex(cal).ffill()  # data rule (d): carry a missing day forward
    out = pd.DataFrame(index=cal)
    out["price"] = cm["PriceUSD"]
    out["mvrv"] = cm["CapMVRVCur"]
    rcap = cm["CapMrktCurUSD"] / cm["CapMVRVCur"]
    out["rp"] = rcap / cm["SplyCur"]
    out["nupl"] = 1 - 1 / out["mvrv"]
    mc = cm["CapMrktCurUSD"]
    out["z"] = (mc - rcap) / mc.expanding(min_periods=30).std(ddof=0)
    iss = cm["IssTotUSD"]
    out["puell"] = iss / iss.rolling(365, min_periods=365).mean()
    return out


def state_machine(x, buy_below, sell_above, start=0):
    """Position after seeing x[d]: 1 from the first day x < buy_below, 0 from the first day x > sell_above,
    else unchanged (NaN keeps the state)."""
    v = np.asarray(x, dtype=float)
    s = np.empty(len(v), dtype=np.int8)
    cur = start
    for i, a in enumerate(v):
        if a < buy_below:
            cur = 1
        elif a > sell_above:
            cur = 0
        s[i] = cur
    return pd.Series(s, index=getattr(x, "index", None))


def halving_state(cal, months=18):
    """1 from the close of each halving day to the close of the same day `months` later, else 0 (by close)."""
    s = pd.Series(0, index=cal, dtype=np.int8)
    for h in HALVINGS:
        s[(cal >= h) & (cal < h + pd.DateOffset(months=months))] = 1
    return s


def position_from_state(state, lag=LAG_TRADE):
    """Position over day t's return = the state decided at the close of t-1 from metrics up to t-1-lag.
    For a calendar rule (halving), pass lag=0: the state at the close of t-1 is known then."""
    return state.shift(1 + lag).fillna(0).astype(np.int8)


# ---------------------------------------------------------------- lump-sum engine

def lump_returns(pos, rb, rc, cost=COST, p0=0):
    """Daily returns of a 0/1 rule: switching at the close of t-1 costs `cost` of the value; p0 = the position
    before the first day (0 = start in T-bills, so a rule that starts in BTC pays one buy, like holding)."""
    p = np.asarray(pos, dtype=float)
    prev = np.concatenate([[p0], p[:-1]]) if p.ndim == 1 else np.concatenate(
        [np.full((p.shape[0], 1), p0), p[:, :-1]], axis=1)
    gross = 1 + p * rb + (1 - p) * rc
    return (1 - cost * np.abs(p - prev)) * gross - 1


# ---------------------------------------------------------------- DCA engine (vectorized over paths)

def dca(rb, rc, buy, target, contrib, cash0=0.0, cost=COST):
    """Cash pot + coins. Each day: coins grow by rb, cash by rc; on a buy day (close) `contrib` arrives in the pot
    and min(target, pot) buys coins (paying `cost`). Arrays (paths x days) or (days,). target may be np.inf (all).
    Returns (value, coin_value, flows) arrays of the same shape."""
    rb, rc = np.atleast_2d(rb), np.atleast_2d(rc)
    n, T = rb.shape
    buy = np.broadcast_to(np.atleast_2d(buy), (n, T))
    target = np.broadcast_to(np.atleast_2d(target), (n, T))
    B = np.zeros(n)
    C = np.full(n, float(cash0))
    V, BV, F = np.empty((n, T)), np.empty((n, T)), np.zeros((n, T))
    for t in range(T):
        B = B * (1 + rb[:, t])
        C = C * (1 + rc[:, t])
        b = buy[:, t]
        if b.any():
            C = C + np.where(b, contrib, 0.0)
            F[:, t] = np.where(b, contrib, 0.0)
            amt = np.where(b, np.minimum(target[:, t], C), 0.0)
            C = C - amt
            B = B + amt * (1 - cost)
        V[:, t], BV[:, t] = B + C, B
    return V, BV, F


def twr(V, F, v0=None):
    """Daily time-weighted returns: (V_t - F_t) / V_{t-1} - 1; NaN while there is nothing invested yet."""
    V, F = np.atleast_2d(V), np.atleast_2d(F)
    prev = np.concatenate([np.full((V.shape[0], 1), np.nan if v0 is None else v0), V[:, :-1]], axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        r = (V - F) / prev - 1
    r[~(prev > 0)] = np.nan
    return r


# ---------------------------------------------------------------- metrics

def cagr(r, axis=-1):
    r = np.asarray(r, dtype=float)
    n = np.sum(~np.isnan(r), axis=axis)
    g = np.nansum(np.log1p(r), axis=axis)
    return np.expm1(g * 365.0 / n)


def sharpe(r, rf, axis=-1):
    x = np.asarray(r, dtype=float) - np.asarray(rf, dtype=float)
    m = np.nanmean(x, axis=axis)
    s = np.nanstd(x, axis=axis, ddof=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(s > 0, m / s * np.sqrt(365.0), np.nan)


def max_dd(values):
    v = np.asarray(values, dtype=float)
    peak = np.maximum.accumulate(np.where(np.isnan(v), -np.inf, v))
    with np.errstate(divide="ignore", invalid="ignore"):
        dd = v / peak - 1
    return float(np.nanmin(dd))


def spells(seq):
    """Run-length encode: list of (value, length)."""
    out = []
    for v in seq:
        if out and out[-1][0] == v:
            out[-1][1] += 1
        else:
            out.append([v, 1])
    return [(v, n) for v, n in out]


def composition(rng, total, k, size):
    """`size` uniformly random compositions of `total` into k positive parts (shape size x k)."""
    if k == 1:
        return np.full((size, 1), total, dtype=np.int64)
    cuts = np.sort(np.stack([rng.choice(np.arange(1, total), k - 1, replace=False) for _ in range(size)]), axis=1)
    edges = np.concatenate([np.zeros((size, 1), np.int64), cuts, np.full((size, 1), total)], axis=1)
    return np.diff(edges, axis=1)


def random_binary(rng, seq, size):
    """Random 0/1 sequences with the same first value, number of spells of each value and total days of each value
    as `seq` (PLAN section 5)."""
    sp = spells(list(np.asarray(seq).astype(int)))
    vals = [v for v, _ in sp]
    n1, n0 = vals.count(1), vals.count(0)
    d1, d0 = sum(n for v, n in sp if v == 1), sum(n for v, n in sp if v == 0)
    L1 = composition(rng, d1, n1, size) if n1 else np.zeros((size, 0), np.int64)
    L0 = composition(rng, d0, n0, size) if n0 else np.zeros((size, 0), np.int64)
    out = np.empty((size, len(seq)), dtype=np.int8)
    for i in range(size):
        pos, i1, i0 = 0, 0, 0
        for v in vals:
            if v == 1:
                n = L1[i, i1]
                i1 += 1
            else:
                n = L0[i, i0]
                i0 += 1
            out[i, pos:pos + n] = v
            pos += n
    return out


def random_levels(rng, seq, size):
    """Random multiplier sequences: the rule's spells in a random order, each level's total weeks split by a random
    composition over its spells (adjacent equal spells may merge)."""
    sp = spells(list(seq))
    levels = sorted(set(v for v, _ in sp))
    tot = {v: sum(n for w, n in sp if w == v) for v in levels}
    cnt = {v: sum(1 for w, _ in sp if w == v) for v in levels}
    comps = {v: composition(rng, tot[v], cnt[v], size) for v in levels}
    order_vals = np.array([v for v, _ in sp], dtype=float)
    out = np.empty((size, len(seq)), dtype=float)
    for i in range(size):
        vals = order_vals[rng.permutation(len(sp))]
        used = {v: 0 for v in levels}
        pos = 0
        for v in vals:
            n = comps[v][i, used[v]]
            used[v] += 1
            out[i, pos:pos + n] = v
            pos += n
    return out


def month_blocks(dates, rng, size, block=3):
    """Paired circular block bootstrap over calendar months: index arrays of days for `size` resamples, each made of
    consecutive `block`-month blocks (as many blocks as needed to cover the number of months)."""
    months = pd.PeriodIndex(dates, freq="M")
    uniq = months.unique()
    M = len(uniq)
    day_idx = [np.flatnonzero(months == m) for m in uniq]
    nb = int(np.ceil(M / block))
    starts = rng.integers(0, M, size=(size, nb))
    out = []
    for i in range(size):
        ms = ((starts[i][:, None] + np.arange(block)[None, :]) % M).ravel()[:M]
        out.append(np.concatenate([day_idx[m] for m in ms]))
    return out


def p_boot(d_obs, d_star):
    d_star = np.asarray(d_star)
    return float((1 + np.sum(d_star - d_obs >= d_obs)) / (len(d_star) + 1))


def p_rand(obs, rand):
    rand = np.asarray(rand)
    return float((1 + np.sum(rand >= obs)) / (len(rand) + 1))


# ---------------------------------------------------------------- the DCA rules (PLAN section 3)

def mult_v2(mvrv):
    """Variant 2's weekly multiplier from the last known MVRV: 3 below 1; 2 from 1 to 1.5; 1 from 1.5 to 2.5;
    0.5 from 2.5 to 3.5 (inclusive); 0 above 3.5."""
    x = np.asarray(mvrv, dtype=float)
    return np.select([x < 1.0, x < 1.5, x < 2.5, x <= 3.5], [3.0, 2.0, 1.0, 0.5], 0.0)


def buy_mask(T, every=7):
    m = np.zeros(T, dtype=bool)
    m[::every] = True
    return m


def dca_targets(kind, mvrv_prev, X=None, amount=DCA_AMOUNT):
    """Per-day buy target of a DCA rule, from the MVRV known at the trade (mvrv_prev = MVRV of day t-1)."""
    x = np.asarray(mvrv_prev, dtype=float)
    if kind == "plain":
        return np.full(x.shape, amount)
    if kind == "scaled":
        return mult_v2(x) * amount
    if kind == "floor":
        return np.where(x < X, np.inf, 0.0)
    raise ValueError(kind)
