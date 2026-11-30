"""Shared code for the leverage study: loading the raw downloads, building the series, the backtest, the metrics and
the tests.

Conventions (PLAN.md): the signal is read at a close from data up to that close; the trade happens at the next
trading day's close (lag 1), so the position set by the signal of day t earns day t+2's return. A trade's cost is
taken from the portfolio at the close it happens.
"""
import io
import json
import os
import zipfile

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.environ.get("R8LEV_RAW", "/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/"
                     "scratchpad/r8leverage")

END = pd.Timestamp("2026-11-27")         # last complete US trading day
FIT_END = pd.Timestamp("2016-08-31")
SCORE_START = pd.Timestamp("2016-09-01")
SIDE = 0.0010                            # 0.05% fee + 0.05% slippage, a side
SIM_FEE = 0.0095                         # the leveraged funds' expense ratio for most of their lives
BILL_FEE = 0.0010                        # a T-bill fund's fee (fit years)
HOLD_FEE = {"SPY": 0.000945, "QQQ": 0.0020}
NDX_DIV = 0.005                          # assumed Nasdaq-100 dividend yield before a total-return series exists
SMA_N = 200
LAG = 1

# the four leveraged funds: (index, k)
FUNDS = {"SSO": ("SP", 2), "UPRO": ("SP", 3), "QLD": ("NDX", 2), "TQQQ": ("NDX", 3)}
BASE = {"SP": "SPY", "NDX": "QQQ"}
TESTS = {"T1": ("SP", "SSO"), "T2": ("SP", "UPRO"), "T3": ("NDX", "QLD"), "T4": ("NDX", "TQQQ")}
WINDOWS = {"1929-32": ("1929-09-01", "1932-07-31"), "1987": ("1987-08-01", "1987-12-31"),
           "2000-02": ("2000-03-01", "2002-10-31"), "2008": ("2007-10-01", "2009-03-31"),
           "2020": ("2020-02-01", "2020-04-30"), "2022": ("2022-01-01", "2022-12-31")}

# ---------------------------------------------------------------- loading


def load_yahoo(t, end=END):
    """Daily close (split-adjusted), adjusted close and cash dividend by New York trading date."""
    path = os.path.join(RAW, "yahoo", f"{t.lstrip('^')}.json")
    with open(path) as f:
        d = json.load(f)["chart"]["result"][0]
    off = d["meta"]["gmtoffset"]
    ts = np.array(d["timestamp"], dtype="int64")
    q = d["indicators"]["quote"][0]
    adj = d["indicators"].get("adjclose", [{}])[0].get("adjclose", [None] * len(ts))
    df = pd.DataFrame({"close": q["close"], "adj": adj}, index=pd.to_datetime(ts + off, unit="s").normalize())
    df.index.name = "date"
    df["close"] = pd.to_numeric(df["close"], errors="coerce")
    df["adj"] = pd.to_numeric(df["adj"], errors="coerce")
    n0 = len(df)
    dup = int(df.index.duplicated().sum())
    df = df[~df.index.duplicated(keep="last")]
    df = df.dropna(subset=["close"])
    div = pd.Series(0.0, index=df.index)
    for k, v in (d.get("events", {}) or {}).get("dividends", {}).items():
        day = pd.to_datetime(int(k) + off, unit="s").normalize()
        if day in div.index:
            div[day] += float(v["amount"])
        else:
            raise ValueError(f"{t}: dividend on a day without a bar: {day}")
    df["div"] = div
    df = df[df.index <= end].copy()
    df.attrs.update(rows=n0, duplicates=dup, dropped=n0 - dup - len(div))
    return df


def fund_tr(df):
    """Daily total return from close and dividends (ex-date): (close + div) / previous close - 1."""
    return ((df["close"] + df["div"]) / df["close"].shift(1) - 1.0).iloc[1:]


def load_shiller():
    """Shiller's monthly S&P 500 annualized dividend, by month (period)."""
    df = pd.read_csv(os.path.join(RAW, "shiller", "shiller_monthly.csv"))
    s = pd.Series(pd.to_numeric(df["Dividend"], errors="coerce").values,
                  index=pd.to_datetime(df["Date"]).dt.to_period("M"))
    p = pd.Series(pd.to_numeric(df["SP500"], errors="coerce").values, index=s.index)
    return s.dropna(), p.dropna()


def load_french_rf():
    """Ken French daily RF (1-month T-bill return), as a fraction."""
    with zipfile.ZipFile(os.path.join(RAW, "french", "ff3_daily.zip")) as z:
        txt = z.read(z.namelist()[0]).decode("latin-1")
    rows = []
    for line in io.StringIO(txt):
        parts = [p.strip() for p in line.split(",")]
        if len(parts) >= 5 and parts[0].isdigit() and len(parts[0]) == 8:
            rows.append((parts[0], float(parts[4]) / 100))
        elif rows and not (parts and parts[0].isdigit()):
            break
    return pd.Series([r[1] for r in rows], index=pd.to_datetime([r[0] for r in rows], format="%Y%m%d"))


# ---------------------------------------------------------------- series


def calendar():
    """The trading-day calendar: ^GSPC's dates to END."""
    return load_yahoo("^GSPC").index


def bill_returns(cal):
    """Daily T-bill return on the calendar: from ^IRX's previous close (bond-equivalent yield, accrued over the
    calendar days); before ^IRX's first day, Ken French's RF compounded between calendar days."""
    irx = load_yahoo("^IRX")["close"]
    irx = irx[irx > -1]
    d = irx.reindex(cal, method="ffill")
    y = 365 * d / (36000 - 91 * d)
    days = pd.Series(cal, index=cal).diff().dt.days
    r_irx = (1 + y.shift(1)) ** (days / 365) - 1
    rf = load_french_rf()
    lvl = (1 + rf).cumprod().reindex(cal, method="ffill")
    r_ff = lvl.pct_change()
    first = irx.index[0]
    r = r_ff.where(cal <= first, r_irx)
    return r.iloc[1:]


def sp_tr(cal):
    """S&P 500 daily total return: ^SP500TR from its first day; before, ^GSPC price return + Shiller's dividend."""
    px = load_yahoo("^GSPC")["close"].reindex(cal)
    div, _ = load_shiller()
    per = cal.to_period("M")
    ndays = pd.Series(1, index=cal).groupby(per).transform("sum")
    dm = pd.Series(div.reindex(per).values, index=cal)
    r_built = px.pct_change() + (dm / 12 / ndays) / px.shift(1)
    tr = load_yahoo("^SP500TR")["close"].reindex(cal)
    r_tr = tr.pct_change()
    first = tr.first_valid_index()
    r = r_built.where(cal <= first, r_tr)
    return r.iloc[1:], r_built.iloc[1:], r_tr.iloc[1:]


def ndx_tr(cal):
    """Nasdaq-100 daily total return: ^XNDX if served, else QQQ + its fee; before either, ^NDX + 0.5% a year."""
    px = load_yahoo("^NDX")["close"].reindex(cal)
    days = pd.Series(cal, index=cal).diff().dt.days
    r = px.pct_change() + NDX_DIV * days / 365
    src = "NDX price + 0.5%"
    if os.path.exists(os.path.join(RAW, "yahoo", "XNDX.json")):
        x = load_yahoo("^XNDX")["close"].reindex(cal)
        first = x.first_valid_index()
        r = r.where(cal <= first, x.pct_change())
        src = f"^XNDX from {first.date()}"
    else:
        q = load_yahoo("QQQ")
        rq = fund_tr(q).reindex(cal) + HOLD_FEE["QQQ"] * days / 365
        first = q.index[0]
        r = r.where(cal <= first, rq)
        src = f"QQQ + fee from {first.date()}"
    first_ndx = px.first_valid_index()
    r = r[r.index > first_ndx]
    return r, src


def sim_fund(r_idx, r_bill, k, spread, fee=SIM_FEE):
    """Simulated daily-reset k x fund: k x index - (k - 1) x (T-bill + spread) - fee (both a year, by calendar day)."""
    days = pd.Series(r_idx.index, index=r_idx.index).diff().dt.days.fillna(1)
    rb = r_bill.reindex(r_idx.index)
    return k * r_idx - (k - 1) * (rb + spread * days / 365) - fee * days / 365


def sma_signal(level, n=SMA_N):
    """1 if the level is strictly above the mean of its last n values (that day included), 0 if not, NaN before."""
    lv = np.asarray(level, float)
    c = np.cumsum(np.insert(lv, 0, 0.0))
    out = np.full(len(lv), np.nan)
    m = (c[n:] - c[:-n]) / n
    out[n - 1:] = (lv[n - 1:] > m).astype(float)
    return out


def held_from_signal(sig, lag=LAG):
    """The position that earns day d's return: the signal of the close lag + 1 days before."""
    s = np.asarray(sig, float)
    out = np.full(len(s), np.nan)
    sh = lag + 1
    out[sh:] = s[:-sh]
    return out


# ---------------------------------------------------------------- backtest


def switch_returns(held, r_in, r_out, side=SIDE):
    """Daily net return of an in/out strategy. held[d] in {0, 1} earns day d. A change between d and d+1 is a trade
    at day d's close: it sells one fund and buys the other, costing 2 x side of the money, taken on day d."""
    h = np.asarray(held, float)
    g = h * np.asarray(r_in, float) + (1 - h) * np.asarray(r_out, float)
    trade = np.zeros_like(h)
    trade[:-1] = np.abs(np.diff(h))
    return (1 + g) * (1 - 2 * side * trade) - 1


def switch_returns_matrix(H, r_in, r_out, side=SIDE):
    """Vectorized switch_returns over rows of H (shuffles x days)."""
    g = H * r_in[None, :] + (1 - H) * r_out[None, :]
    trade = np.zeros_like(H)
    trade[:, :-1] = np.abs(np.diff(H, axis=1))
    return (1 + g) * (1 - 2 * side * trade) - 1


def mix_returns(weights, rets, dates, side=SIDE):
    """A fixed mix (weights sum to 1) of daily return series, rebalanced at each month's last close. Costs: side x
    the money traded at each rebalancing. The first day starts at the target weights with no cost."""
    w0 = np.asarray(weights, float)
    R = np.column_stack([np.asarray(r, float) for r in rets])
    per = pd.DatetimeIndex(dates).to_period("M")
    month_end = np.r_[per[1:] != per[:-1], True]
    w = w0.copy()
    out = np.empty(len(R))
    for i in range(len(R)):
        gw = w * (1 + R[i])
        tot = gw.sum()
        out[i] = tot - 1
        w = gw / tot
        if month_end[i] and i < len(R) - 1:
            cost = side * np.abs(w - w0).sum()
            out[i] = tot * (1 - cost) - 1
            w = w0.copy()
    return out


def spells(held):
    """(first state, in-spell lengths, out-spell lengths) of a 0/1 series."""
    h = np.asarray(held, int)
    cut = np.flatnonzero(np.diff(h)) + 1
    starts = np.r_[0, cut]
    lens = np.diff(np.r_[starts, len(h)])
    states = h[starts]
    return int(h[0]), lens[states == 1], lens[states == 0]


def random_held(held, rng, n):
    """n random timings: in-spells and out-spells each in a random order, alternating from the same first state."""
    first, ins, outs = spells(held)
    T = len(held)
    out = np.empty((n, T))
    a, b = (ins, outs) if first == 1 else (outs, ins)
    sa, sb = (1.0, 0.0) if first == 1 else (0.0, 1.0)
    for j in range(n):
        pa = rng.permutation(a)
        pb = rng.permutation(b)
        seq = np.empty(len(pa) + len(pb), dtype=int)
        st = np.empty(len(seq))
        seq[0::2], st[0::2] = pa, sa
        seq[1::2], st[1::2] = pb, sb
        out[j] = np.repeat(st, seq)
    return out


# ---------------------------------------------------------------- metrics


def month_ids(dates):
    per = pd.DatetimeIndex(dates).to_period("M")
    starts = np.r_[0, np.flatnonzero(per[1:] != per[:-1]) + 1]
    return starts, per[starts]


def monthly(r, dates):
    """Monthly returns from daily returns (calendar months); works on a vector or on rows of a matrix."""
    starts, _ = month_ids(dates)
    lg = np.log1p(np.asarray(r, float))
    return np.expm1(np.add.reduceat(lg, starts, axis=-1))


def stat_return(m):
    """Yearly growth from monthly returns: exp(12 x mean log(1 + r)) - 1 (along the last axis)."""
    return np.expm1(12 * np.log1p(m).mean(axis=-1))


def stat_sharpe(m, rf):
    x = m - rf
    return x.mean(axis=-1) / x.std(axis=-1, ddof=1) * np.sqrt(12)


def max_dd(r):
    v = np.cumprod(1 + np.asarray(r, float))
    v = np.r_[1.0, v]
    return float((v / np.maximum.accumulate(v) - 1).min())


def block_idx(n, B, block, rng):
    """Circular block bootstrap indices (B x n), blocks of `block` consecutive months."""
    nb = -(-n // block)
    st = rng.integers(0, n, size=(B, nb))
    idx = (st[:, :, None] + np.arange(block)[None, None, :]) % n
    return idx.reshape(B, -1)[:, :n]


def boot_p(ma, mb, rf, B=10000, block=6, seed=1):
    """One-sided paired block bootstrap over months, centred: P(return a > b), P(Sharpe a > b)."""
    ma, mb, rf = (np.asarray(x, float) for x in (ma, mb, rf))
    rng = np.random.default_rng(seed)
    idx = block_idx(len(ma), B, block, rng)
    A, Bm, F = ma[idx], mb[idx], rf[idx]
    out = []
    for f in (lambda a, f_: stat_return(a), stat_sharpe):
        d = f(ma, rf) - f(mb, rf)
        ds = f(A, F) - f(Bm, F)
        out.append(float((1 + np.sum(ds - d >= d)) / (B + 1)))
    return tuple(out)


def describe(r, dates, rf_daily, held=None, r_in=None, base_date=None, start_value=2000.0):
    """The reported numbers for one daily net return series."""
    r = np.asarray(r, float)
    dates = pd.DatetimeIndex(dates)
    rfd = np.asarray(rf_daily, float)
    v = start_value * np.cumprod(1 + r)
    if base_date is None:
        base_date = dates[0] - pd.Timedelta(days=1)
    yrs = (dates[-1] - pd.Timestamp(base_date)).days / 365.25
    per_year = len(r) / yrs
    m = monthly(r, dates)
    mrf = monthly(rfd, dates)
    out = {"end_value": float(v[-1]), "cagr": float((v[-1] / start_value) ** (1 / yrs) - 1),
           "growth_monthly": float(stat_return(m)), "sharpe": float(stat_sharpe(m, mrf)),
           "vol": float(np.std(r, ddof=1) * np.sqrt(per_year)), "max_dd": max_dd(r),
           "worst_day": float(r.min()), "worst_day_date": str(dates[int(np.argmin(r))].date()),
           "years": yrs, "first": str(dates[0].date()), "last": str(dates[-1].date())}
    win = {}
    for k, (a, b) in WINDOWS.items():
        msk = (dates >= pd.Timestamp(a)) & (dates <= pd.Timestamp(b))
        if msk.sum() > 20 and dates[0] <= pd.Timestamp(a) + pd.Timedelta(days=7):
            win[k] = max_dd(r[msk])
    out["window_dd"] = win
    years = dates.year
    out["by_year"] = {int(y): float(np.prod(1 + r[years == y]) - 1) for y in np.unique(years)}
    if held is not None:
        h = np.asarray(held, float)
        out["time_in"] = float(h.mean())
        out["switches_per_year"] = float(np.abs(np.diff(h)).sum() / yrs)
        if h.sum() > 0:
            ri = r[h == 1]
            j = int(np.argmin(ri))
            out["worst_day_in"] = float(ri[j])
            out["worst_day_in_date"] = str(dates[h == 1][j].date())
    return out
