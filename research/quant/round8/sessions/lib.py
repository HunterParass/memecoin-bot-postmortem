"""The study's engine: prices on the 30-minute grid, the rules as cycles (entry, exit), costs, nulls, bootstrap.

Grid point j is the time T0 + 30j minutes; the price at j is the close of the bar that opens at j - 1 (the last
trade before T_j), carried forward over missing bars. All rules are lists of cycles (entry point, exit point).
"""
import numpy as np
import pandas as pd

from common import COST, FIT_END, FIT_START, N_BAR, SCRATCH, T0, T_END

STEP = pd.Timedelta(minutes=30)
NY = "America/New_York"
BLOCKS = {  # name: (start hour UTC, length hours), PLAN.md section 3
    "A": (0, 8), "E": (8, 8), "U": (16, 8),
    "A+E": (0, 16), "E+U": (8, 16), "U+A": (16, 16),
}
PLACEBO_DRAWS = [19, 15, 10, 7, 21]
SEED = 20261130


def point(ts):
    """Grid point of a timestamp (UTC, naive or aware)."""
    ts = pd.Timestamp(ts)
    if ts.tzinfo is not None:
        ts = ts.tz_convert("UTC").tz_localize(None)
    return int((ts - T0) / STEP)


def load_prices(coin, kind, cut=None, arrays=None):
    """Prices on the grid (length N_BAR + 1) and the first point with data. With cut, bars that open at or after
    the cut are dropped (set to NaN) before anything else, so nothing after it can be read."""
    z = np.load((arrays or SCRATCH / "arrays") / f"{coin}USDT_{kind}.npz")
    close = z["close"].copy()
    if cut is not None:
        close[point(cut):] = np.nan
    first = int(np.argmax(np.isfinite(close)))
    c = pd.Series(close).ffill().to_numpy()
    p = np.full(N_BAR + 1, np.nan)
    p[1:] = c
    p[: first + 1] = np.nan
    if cut is not None:
        p[point(cut) + 1:] = np.nan
    return p, first + 1


def times(points):
    """Timestamps (DatetimeIndex) of grid points."""
    return T0 + pd.to_timedelta(np.asarray(points) * 30, unit="min")


def first_full_day(first_point):
    t = T0 + first_point * STEP
    return t.normalize() + pd.Timedelta(days=1) if t != t.normalize() else t


def period(name, coin=None, first_point=None):
    """(start, end) timestamps of the fit or scored period; the fit start is the later of 2018-01-01 and the coin's
    first full day of data."""
    if name == "score":
        return pd.Timestamp(FIT_END), pd.Timestamp(T_END)
    start = pd.Timestamp(FIT_START)
    if first_point is not None:
        start = max(start, first_full_day(first_point))
    return start, pd.Timestamp(FIT_END)


# ---------------------------------------------------------------- rules as cycles

def block_cycles(start, end, hour, length):
    """Daily cycles: enter at `hour`:00 UTC, exit `length` hours later; only cycles inside [start, end)."""
    d0 = pd.Timestamp(start).normalize() - pd.Timedelta(days=1)
    days = pd.date_range(d0, pd.Timestamp(end), freq="D")
    ent = days + pd.Timedelta(hours=hour)
    ext = ent + pd.Timedelta(hours=length)
    ok = (ent >= start) & (ext <= end)
    return np.array([point(t) for t in ent[ok]]), np.array([point(t) for t in ext[ok]])


def ny_hours(start, end):
    """US stock hours (Mon-Fri 09:30-16:00 New York time) as grid points (open, close), DST handled."""
    days = pd.date_range(pd.Timestamp(start).normalize() - pd.Timedelta(days=1), pd.Timestamp(end), freq="D")
    days = days[days.day_of_week < 5]
    o = (days + pd.Timedelta(hours=9, minutes=30)).tz_localize(NY).tz_convert("UTC").tz_localize(None)
    c = (days + pd.Timedelta(hours=16)).tz_localize(NY).tz_convert("UTC").tz_localize(None)
    ok = (o >= start) & (c <= end)
    return np.array([point(t) for t in o[ok]]), np.array([point(t) for t in c[ok]])


def avoid_ny_cycles(start, end):
    """V4: in the market except US stock hours; cycles run from one NY close to the next NY open."""
    o, c = ny_hours(start, end)
    ent, ext = c[:-1], o[1:]
    return ent, ext


def ny_point(day, hh, mm):
    """Grid point of New York local time hh:mm on each date in `day` (DatetimeIndex of dates)."""
    t = (day + pd.Timedelta(hours=hh, minutes=mm)).tz_localize(NY).tz_convert("UTC").tz_localize(None)
    return np.array([point(x) for x in t])


# ---------------------------------------------------------------- returns, costs, daily series

def cycle_returns(lp, ent, ext, c):
    """Net log return of each long cycle: ln P(exit) - ln P(entry) + 2 ln(1 - c)."""
    return lp[ext] - lp[ent] + 2 * np.log1p(-c)


def daily_series(lp, ent, ext, c, start, end):
    """Daily net log returns (UTC days in [start, end)) of a long-only rule given its cycles.
    In-market 30-minute returns are booked on their own day; the entry cost on the entry's day, the exit cost on the
    day of the last held half-hour."""
    s, e = point(start), point(end)
    pos = np.zeros(e - s)
    cost = np.zeros(e - s)
    lc = np.log1p(-c)
    for a, b in zip(ent, ext):
        pos[a - s: b - s] = 1
        cost[a - s] += lc
        cost[b - s - 1] += lc
    r = np.diff(lp[s: e + 1])
    x = pos * r + cost
    return x.reshape(-1, 48).sum(axis=1)


def hold_daily(lp, start, end, c):
    s, e = point(start), point(end)
    r = np.diff(lp[s: e + 1]).reshape(-1, 48).sum(axis=1)
    r[0] += np.log1p(-c)
    r[-1] += np.log1p(-c)
    return r


def stats(daily, n_cycles=None, years=None):
    """Annual log return, annual return, Sharpe (daily simple returns, x sqrt 365), worst drawdown, final $2,000."""
    d = np.asarray(daily, dtype=float)
    yrs = years if years is not None else len(d) / 365.0
    tot = d.sum()
    simple = np.expm1(d)
    sd = simple.std(ddof=1)
    eq = np.exp(np.cumsum(d))
    dd = (eq / np.maximum.accumulate(np.maximum(eq, 1.0)) - 1).min()
    out = {
        "days": int(len(d)), "ann_log": tot / yrs, "ann_ret": float(np.expm1(tot / yrs)),
        "sharpe": float(simple.mean() / sd * np.sqrt(365)) if sd > 0 else float("nan"),
        "max_dd": float(dd), "usd_2000": float(2000 * np.exp(tot)),
    }
    if n_cycles is not None:
        out["trades_per_year"] = n_cycles / yrs
    return out


# ---------------------------------------------------------------- bootstrap and nulls

def week_block_bootstrap(series_list, stat_fn, B=20000, seed=SEED, block_weeks=4, chunk=1000):
    """Circular moving-block bootstrap of paired daily series: blocks of `block_weeks` weeks starting on a 7-day
    boundary counted from the first day; concatenated and cut to the original length. Returns the B statistics."""
    n = len(series_list[0])
    L = 7 * block_weeks
    starts = np.arange(0, n, 7)
    nb = int(np.ceil(n / L))
    rng = np.random.default_rng(seed)
    out = []
    X = [np.asarray(s, dtype=float) for s in series_list]
    for i in range(0, B, chunk):
        m = min(chunk, B - i)
        st = rng.choice(starts, size=(m, nb))
        idx = ((st[:, :, None] + np.arange(L)) % n).reshape(m, -1)[:, :n]
        out.append(stat_fn(*[x[idx] for x in X]))
    return np.concatenate(out)


def sharpe_rows(d):
    s = np.expm1(d)
    return s.mean(axis=1) / s.std(axis=1, ddof=1) * np.sqrt(365)


def vs_hold_test(rule_d, hold_d, B=20000, seed=SEED):
    """P values that the rule beats holding on annual log return and on Sharpe (share of resamples <= 0)."""
    def f(a, b):
        return np.stack([365 * (a.mean(axis=1) - b.mean(axis=1)), sharpe_rows(a) - sharpe_rows(b)], axis=1)
    bs = week_block_bootstrap([rule_d, hold_d], f, B=B, seed=seed)
    obs = f(rule_d[None, :], hold_d[None, :])[0]
    p = (1 + (bs <= 0).sum(axis=0)) / (B + 1)
    return {"d_ann_log": float(obs[0]), "d_sharpe": float(obs[1]), "p_ret": float(p[0]), "p_sharpe": float(p[1])}


def random_block_null(lp, start, end, hour, length, c, B=20000, seed=SEED, chunk=500, circular=False):
    """Random-hours null for a daily block rule: 24-hour windows from the entry hour that lie inside [start, end);
    in each, the block sits at a random whole-hour offset u in 0..24-length; one round trip per window.
    circular (Amendment 1): the offset is any hour 0..23 and a block that runs past the window's end wraps to its
    start, so every hour of the clock is equally likely to be held (still one round trip charged per window).
    Returns (rule total over the same windows, null totals, P_random)."""
    ent, _ = block_cycles(start, end, hour, 24)  # windows of 24 hours that fit inside the period
    if circular:
        R = lp[ent[:, None] + 2 * np.arange(1, 25)[None, :]] - lp[ent[:, None] + 2 * np.arange(24)[None, :]]
        C = np.concatenate([np.zeros((len(ent), 1)), np.cumsum(np.concatenate([R, R], axis=1), axis=1)], axis=1)
        M = C[:, length: length + 24] - C[:, :24]  # window x start hour (wrapping) block log return
    else:
        offs = np.arange(0, 24 - length + 1) * 2
        a = ent[:, None] + offs[None, :]
        M = lp[a + 2 * length] - lp[a]  # window x offset block log return
    fixed = len(ent) * 2 * np.log1p(-c)
    rule = M[:, 0].sum() + fixed
    rng = np.random.default_rng(seed)
    tot = []
    for i in range(0, B, chunk):
        m = min(chunk, B - i)
        u = rng.integers(0, M.shape[1], size=(m, M.shape[0]))
        tot.append(M[np.arange(M.shape[0])[None, :], u].sum(axis=1) + fixed)
    tot = np.concatenate(tot)
    return float(rule), tot, float((1 + (tot >= rule).sum()) / (B + 1))


def random_ny_null(lp, start, end, c, B=20000, seed=SEED, chunk=500, circular=False):
    """Random-hours null for V4: in the market all the time except, on each weekday, an out-of-market block as long
    as that day's US stock hours placed at a random 30-minute start within the UTC day (00:00-17:30).
    circular (Amendment 1): the start is any half-hour of the UTC day and a block that runs past 24:00 wraps to the
    same day's 00:00 (every half-hour equally likely to be out; one round trip charged a weekday, as the rule)."""
    s, e = point(start), point(end)
    total = lp[e] - lp[s]
    o, cl = ny_hours(start, end)
    ln = cl - o
    day0 = (o // 48) * 48  # the UTC day's 00:00 point
    rule_out = (lp[cl] - lp[o]).sum()
    fixed = len(o) * 2 * np.log1p(-c)
    rule = total - rule_out + fixed
    if circular:
        Q = lp[day0[:, None] + np.arange(1, 49)[None, :]] - lp[day0[:, None] + np.arange(48)[None, :]]
        C = np.concatenate([np.zeros((len(o), 1)), np.cumsum(np.concatenate([Q, Q], axis=1), axis=1)], axis=1)
        rows = np.arange(len(o))
    rng = np.random.default_rng(seed)
    tot = []
    for i in range(0, B, chunk):
        m = min(chunk, B - i)
        if circular:
            t = rng.integers(0, 48, size=(m, len(o)))
            out = (C[rows[None, :], t + ln[None, :]] - C[rows[None, :], t]).sum(axis=1)
        else:
            st = day0[None, :] + rng.integers(0, 48 - ln[None, :] + 1, size=(m, len(o)))
            out = (lp[st + ln[None, :]] - lp[st]).sum(axis=1)
        tot.append(total - out + fixed)
    tot = np.concatenate(tot)
    return float(rule), tot, float((1 + (tot >= rule).sum()) / (B + 1))


# ---------------------------------------------------------------- intraday momentum (V3)

def momentum_trades(p, start, end, anchor, c):
    """One coin's momentum trades in [start, end): returns a DataFrame with day, signal, gross and net return.
    anchor 'utc': signal 00:00-00:30 UTC, trade 23:30-24:00 UTC; 'us': signal 09:30-10:00 NY, trade 15:30-16:00 NY."""
    days = pd.date_range(pd.Timestamp(start).normalize(), pd.Timestamp(end) - pd.Timedelta(days=1), freq="D")
    if anchor == "utc":
        s0 = np.array([point(d) for d in days])
        s1, t0, t1 = s0 + 1, s0 + 47, s0 + 48
    else:
        days = days[days.day_of_week < 5]
        s0, s1 = ny_point(days, 9, 30), ny_point(days, 10, 0)
        t0, t1 = ny_point(days, 15, 30), ny_point(days, 16, 0)
    ok = (t1 <= point(end)) & (s0 >= point(start))
    days, s0, s1, t0, t1 = days[ok], s0[ok], s1[ok], t0[ok], t1[ok]
    sig = np.log(p[s1]) - np.log(p[s0])
    last = p[t1] / p[t0] - 1
    side = np.sign(sig)
    side[~np.isfinite(sig) | ~np.isfinite(last)] = 0
    gross = np.where(side != 0, side * np.nan_to_num(last), 0.0)
    net = np.where(side != 0, gross - 2 * c, 0.0)
    return pd.DataFrame({"day": days, "t0": t0, "t1": t1, "sig": sig, "last": last, "side": side,
                         "gross": gross, "net": net})


def momentum_daily(trades_by_coin, start, end, field="net"):
    """Daily portfolio return (simple): the average over the coins that existed that day (a coin's third earns 0
    on a day it does not trade)."""
    days = pd.date_range(pd.Timestamp(start).normalize(), pd.Timestamp(end) - pd.Timedelta(days=1), freq="D")
    tot = pd.Series(0.0, index=days)
    cnt = pd.Series(0.0, index=days)
    for df in trades_by_coin.values():
        s = df.set_index("day")[field].reindex(days).fillna(0.0)
        # a coin "exists" from its first day with a signal on (weekends inside its span count as existing)
        if not df["sig"].notna().any():
            continue
        first = df["day"][df["sig"].notna()].min()
        tot += s
        cnt += pd.Series((days >= first).astype(float), index=days)
    return (tot / cnt.where(cnt > 0)).fillna(0.0)


def sign_flip_null(trades_by_coin, daily_obs_total, start, end, c, B=20000, seed=SEED, chunk=500):
    """Random-direction null for V3: every trade's side set by a fair coin, same days, coins, weights and costs."""
    days = pd.date_range(pd.Timestamp(start).normalize(), pd.Timestamp(end) - pd.Timedelta(days=1), freq="D")
    cnt = pd.Series(0.0, index=days)
    rows = []
    for df in trades_by_coin.values():
        first = df["day"][df["sig"].notna()].min()
        cnt += pd.Series((days >= first).astype(float), index=days)
    for df in trades_by_coin.values():
        t = df[df["side"] != 0]
        rows.append((t["day"].to_numpy(), np.nan_to_num(t["last"].to_numpy())))
    w = 1.0 / cnt.where(cnt > 0)
    day_pos = {d: i for i, d in enumerate(days)}
    allr, allw = [], []
    for d, last in rows:
        allr.append(last)
        allw.append(w.iloc[[day_pos[x] for x in d]].to_numpy())
    r = np.concatenate(allr)
    ww = np.concatenate(allw)
    fixed = -(2 * c * ww).sum()
    rng = np.random.default_rng(seed)
    tot = []
    for i in range(0, B, chunk):
        m = min(chunk, B - i)
        s = rng.choice(np.array([-1.0, 1.0]), size=(m, len(r)))
        tot.append((s * r * ww).sum(axis=1) + fixed)
    tot = np.concatenate(tot)
    return tot, float((1 + (tot >= daily_obs_total).sum()) / (B + 1))


def mean_test(daily, B=20000, seed=SEED):
    """P that the mean daily return is above 0: share of week-block resampled means <= 0."""
    bs = week_block_bootstrap([daily], lambda a: a.mean(axis=1), B=B, seed=seed)
    return float((1 + (bs <= 0).sum()) / (B + 1))


def costs(kind):
    return {k: v[kind] for k, v in COST.items()}
