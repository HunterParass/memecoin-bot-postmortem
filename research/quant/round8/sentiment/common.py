"""Shared loaders, signals and strategy engines for the Fear & Greed / Hash Ribbons / stock-to-flow study (PLAN.md).

Day convention: index = UTC day d; a price for day d is its close (00:00 UTC of d+1). The position over day t's return
(close t-1 to close t) is decided at the close of t-1. A decision at the close of t knows: Fear & Greed values stamped
up to t - FNG_LAG; Coin Metrics metrics up to t - CM_LAG; prices up to t.
"""
import glob
import io
import json
import os
import zipfile

import numpy as np
import pandas as pd

RAW = os.environ.get(
    "R8SENT_RAW",
    "/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r8sentiment")
HERE = os.path.dirname(os.path.abspath(__file__))

COST = 0.0015          # 0.10% fee + 0.05% slippage, each side (PLAN section 4)
FNG_LAG = 0            # data rule (c): a decision at the close of t uses values stamped up to t - FNG_LAG
CM_LAG = 1             # data rule (b): a decision at the close of t uses metrics up to t - CM_LAG
HALVINGS = pd.to_datetime(["2012-11-28", "2016-07-09", "2020-05-11", "2024-04-20"])
DATA_END = pd.Timestamp("2026-11-29")
FG_FIT = (pd.Timestamp("2018-02-01"), pd.Timestamp("2021-11-30"))
FG_SCORE = (pd.Timestamp("2021-11-30"), DATA_END)      # closes; returns from Dec 1, 2021
HR_FIT = (pd.Timestamp("2012-01-01"), pd.Timestamp("2020-11-30"))
HR_SCORE = (pd.Timestamp("2020-11-30"), DATA_END)      # closes; returns from Dec 1, 2020
CYCLES = [("C1", "2012-11-28", "2016-07-09"), ("C2", "2016-07-09", "2020-05-11"), ("C3", "2020-05-11", "2024-04-20"),
          ("C4", "2024-04-20", "2026-11-29")]
DCA_AMOUNT = 100.0
LUMP = 2000.0
FG_LO, FG_HI = 25, 75
TIER = {"Extreme Fear": 1.5, "Fear": 1.0, "Neutral": 0.75, "Greed": 0.5, "Extreme Greed": 0.25}
S2F_A, S2F_B, LOST = 14.6, 3.3, 1_000_000.0


# ---------------------------------------------------------------- loaders

def load_fng():
    """Fear & Greed by the UTC day of its timestamp: value (float) and label."""
    with open(os.path.join(RAW, "fng", "fng.json")) as f:
        rows = json.load(f)["data"]
    ts = pd.to_datetime(np.array([int(r["timestamp"]) for r in rows]), unit="s")
    df = pd.DataFrame({"value": [float(r["value"]) for r in rows],
                       "label": [r["value_classification"] for r in rows], "ts": ts}, index=ts.normalize())
    df.index.name = "date"
    return df.sort_index().loc[lambda x: ~x.index.duplicated(keep="last")]


def load_cm(asset="btc"):
    with open(os.path.join(RAW, "coinmetrics", f"{asset}.json")) as f:
        rows = json.load(f)
    df = pd.DataFrame(rows)
    df.index = pd.to_datetime(df.pop("time").str[:10])
    df.index.name = "date"
    df = df.drop(columns=["asset"])
    for c in df.columns:
        if c != "AssetEODCompletionTime":
            df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def load_binance(sym):
    rows = []
    for p in sorted(glob.glob(os.path.join(RAW, "binance", f"{sym}-1d-*.zip"))):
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
    p = os.path.join(RAW, "yahoo", "IRX.json")
    with open(p) as f:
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

def calendar(start="2010-07-18", end=DATA_END):
    return pd.date_range(start, end, freq="D")


def bill_returns(cal, use="irx"):
    """Daily T-bill return on calendar days: the previous day's 13-week discount rate as a bond-equivalent yield,
    accrued over one calendar day (PLAN section 1)."""
    src = load_irx() if use == "irx" else load_treasury()
    d = src.loc[:cal[-1]].reindex(cal.union(src.index)).ffill().reindex(cal)
    y = 365 * d / (36000 - 91 * d)
    r = (1 + y.shift(1)) ** (1 / 365) - 1
    return r.fillna(0.0)


def btc_frame(end=DATA_END):
    """BTC price and on-chain series by UTC day, cut at `end` first; data rule (d): carry missing days forward."""
    cm = load_cm("btc").loc[:end]
    cal = calendar(end=end)
    cm = cm.reindex(pd.date_range(cm.index[0], end, freq="D")).ffill()
    out = pd.DataFrame(index=cal)
    out["price"] = cm["PriceUSD"].reindex(cal)
    out["hashrate"] = cm["HashRate"].reindex(cal)
    out["supply"] = cm["SplyCur"].reindex(cal)
    flow = cm["IssTotNtv"].rolling(365, min_periods=365).sum()
    sf = (cm["SplyCur"] - LOST) / flow
    out["sf"] = sf.reindex(cal)
    out["model_price"] = (np.exp(S2F_A) * sf ** S2F_B / cm["SplyCur"]).reindex(cal)
    sf_raw = cm["SplyCur"] / flow
    out["model_price_nolost"] = (np.exp(S2F_A) * sf_raw ** S2F_B / cm["SplyCur"]).reindex(cal)
    hr = cm["HashRate"]
    out["hr30"] = hr.rolling(30, min_periods=30).mean().reindex(cal)
    out["hr60"] = hr.rolling(60, min_periods=60).mean().reindex(cal)
    return out


def fng_daily(cal, fng=None):
    """Fear & Greed on a calendar (value, label), carried forward over missing days (data rule (d))."""
    fng = load_fng() if fng is None else fng
    v = fng[["value", "label"]].reindex(cal.union(fng.index)).ffill().reindex(cal)
    return v


# ---------------------------------------------------------------- decisions (state at the close of day t)

def state_machine(x, buy_below, sell_above, start=0):
    """State after the close of day t from x[t] (the value known then): 1 from the first t with x < buy_below,
    0 from the first t with x > sell_above, else unchanged (NaN keeps the state)."""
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


def fng_known(fg_value, lag=None):
    """The Fear & Greed value known at the close of day t: the one stamped t - lag."""
    return fg_value.shift(FNG_LAG if lag is None else lag)


def hash_ribbon_state(hr30, hr60, price, cm_lag=None):
    """Hash Ribbons (PLAN v4). At the close of t: capitulation known = HR30 < HR60 on day t - cm_lag. Out (0) while
    the known day is a capitulation day; after a recovery (the known day is no longer a capitulation day), in (1) from
    the first close where SMA10(price) > SMA20(price), until the next capitulation. Returns (state, events)."""
    lag = CM_LAG if cm_lag is None else cm_lag
    cap = (hr30 < hr60).astype(float).where(hr30.notna() & hr60.notna())
    capk = cap.shift(lag).values
    p10 = price.rolling(10, min_periods=10).mean().values
    p20 = price.rolling(20, min_periods=20).mean().values
    idx = hr30.index
    s = np.zeros(len(idx), dtype=np.int8)
    cur, armed, prev_cap = 0, False, None
    events = []
    for i in range(len(idx)):
        c = capk[i]
        if not np.isnan(c):
            if c == 1 and prev_cap != 1:
                if prev_cap is not None:
                    events.append((idx[i], "capitulation"))
                if cur == 1:
                    events.append((idx[i], "sell"))
                cur, armed = 0, False
            elif c == 0 and prev_cap == 1:
                armed = True
                events.append((idx[i], "recovery"))
            prev_cap = c
        if armed and cur == 0 and p10[i] > p20[i]:
            cur, armed = 1, False
            events.append((idx[i], "buy"))
        s[i] = cur
    return pd.Series(s, index=idx), events


def hold_after_buys(state_events, idx, days=365):
    """Shown without a verdict: in for `days` days after each Hash Ribbons buy (by close), else out."""
    s = pd.Series(0, index=idx, dtype=np.int8)
    for d, kind in state_events:
        if kind == "buy":
            s[(idx >= d) & (idx < d + pd.Timedelta(days=days))] = 1
    return s


def s2f_deviation(price, model_price, cm_lag=None):
    """D at the close of t = price(t) / model price of day t - cm_lag."""
    return price / model_price.shift(CM_LAG if cm_lag is None else cm_lag)


def position_from_state(state):
    """Position over day t's return = the state decided at the close of t-1."""
    return state.shift(1).fillna(0).astype(np.int8)


# ---------------------------------------------------------------- lump-sum engine

def lump_returns(pos, rb, rc, cost=COST, p0=0):
    """Daily returns of a 0/1 rule: switching at the close of t-1 costs `cost` of the value; p0 = the position
    before the first day (0 = start in T-bills, so a rule that starts in the coin pays one buy, like holding)."""
    p = np.asarray(pos, dtype=float)
    prev = np.concatenate([[p0], p[:-1]]) if p.ndim == 1 else np.concatenate(
        [np.full((p.shape[0], 1), p0), p[:, :-1]], axis=1)
    gross = 1 + p * rb + (1 - p) * rc
    return (1 - cost * np.abs(p - prev)) * gross - 1


# ---------------------------------------------------------------- DCA engine (vectorized over paths)

def dca(rb, rc, buy, target, contrib, cash0=0.0, cost=COST, sell_frac=None):
    """Cash pot + coins. Each day: coins grow by rb, cash by rc; on a buy day (at the close) `contrib` arrives in the
    pot and min(target, pot) buys coins (paying `cost`); if sell_frac is given, that share of the coins is sold into
    the pot first on the days it is > 0 (paying `cost`). Arrays (paths x days) or (days,). Returns (value, coin_value,
    flows)."""
    rb, rc = np.atleast_2d(rb), np.atleast_2d(rc)
    n, T = rb.shape
    buy = np.broadcast_to(np.atleast_2d(buy), (n, T))
    target = np.broadcast_to(np.atleast_2d(target), (n, T))
    sf = None if sell_frac is None else np.broadcast_to(np.atleast_2d(sell_frac), (n, T))
    B = np.zeros(n)
    C = np.full(n, float(cash0))
    V, BV, F = np.empty((n, T)), np.empty((n, T)), np.zeros((n, T))
    for t in range(T):
        B = B * (1 + rb[:, t])
        C = C * (1 + rc[:, t])
        if sf is not None:
            q = B * sf[:, t]
            B = B - q
            C = C + q * (1 - cost)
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
    """Daily time-weighted returns: (V_t - F_t) / V_{t-1} - 1; NaN while nothing is invested yet."""
    V, F = np.atleast_2d(V), np.atleast_2d(F)
    prev = np.concatenate([np.full((V.shape[0], 1), np.nan if v0 is None else v0), V[:, :-1]], axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        r = (V - F) / prev - 1
    r[~(prev > 0)] = np.nan
    return r


def buy_mask(T, every=7):
    m = np.zeros(T, dtype=bool)
    m[::every] = True
    return m


def tier_mult(labels):
    """v2's weekly multiplier from that day's Fear & Greed label."""
    return np.array([TIER[x] for x in labels], dtype=float)


# ---------------------------------------------------------------- metrics

def cagr(r, axis=-1):
    r = np.asarray(r, dtype=float)
    n = np.sum(~np.isnan(r), axis=axis)
    g = np.nansum(np.log1p(r), axis=axis)
    return np.expm1(g * 365.0 / n)


def sharpe(r, rf, axis=-1):
    r = np.asarray(r, dtype=float)
    x = r - np.asarray(rf, dtype=float)
    x = np.where(np.isnan(r), np.nan, x)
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
    d_star = np.asarray(d_star, dtype=float)
    d_star = d_star[~np.isnan(d_star)]
    return float((1 + np.sum(d_star - d_obs >= d_obs)) / (len(d_star) + 1))


def p_rand(obs, rand):
    rand = np.asarray(rand, dtype=float)
    return float((1 + np.sum(rand >= obs)) / (len(rand) + 1))
