"""Shared code for the factor-fund study (PLAN.md): loading the raw downloads, monthly total returns on the same
months as SPY, the metrics, the block bootstrap, Newey-West regressions and the "tracking-error regret" measures.

Conventions: daily total return = (close + dividend on its ex-date) / previous close - 1; calendar months, last close
to last close; November 2026 ends Nov 27. T-bills for the fund tests: the previous trading day's ^IRX / 100 / 252 per
SPY trading day, compounded within the month. French files are in percent a month; they are returned as fractions.
"""
import glob
import json
import os
import zipfile

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.environ.get("R8FACTORS_RAW", "/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/"
                     "scratchpad/r8factors")
with open(os.path.join(HERE, "frozen.json")) as _f:
    FZ = json.load(_f)
END = pd.Timestamp(FZ["end_date"])
LAST_MONTH = END.to_period("M")
LEVEL = FZ["level"]
NW_LAGS = FZ["nw_lags"]

# ---------------------------------------------------------------- loading


def load_yahoo(t):
    """Daily close (split-adjusted), Yahoo's adjusted close and cash dividend, by New York trading date, to END."""
    with open(os.path.join(RAW, "yahoo", f"{t.lstrip('^')}.json")) as f:
        d = json.load(f)["chart"]["result"][0]
    off = d["meta"]["gmtoffset"]
    ts = np.array(d["timestamp"], dtype="int64")
    q = d["indicators"]["quote"][0]
    idx = pd.to_datetime(ts + off, unit="s").normalize()
    df = pd.DataFrame({"close": np.array(q["close"], dtype=float)}, index=idx)
    adj = d["indicators"].get("adjclose")
    df["adj"] = np.array(adj[0]["adjclose"], dtype=float) if adj else np.nan
    df.index.name = "date"
    div = pd.Series(0.0, index=df.index)
    for k, v in (d.get("events", {}) or {}).get("dividends", {}).items():
        day = pd.to_datetime(int(k) + off, unit="s").normalize()
        if day in div.index:
            div[day] += float(v["amount"])
        else:
            raise ValueError(f"{t}: dividend on a day without a bar: {day}")
    df["div"] = div
    n0 = len(df)
    df = df[~df.index.duplicated(keep="last")].dropna(subset=["close"])
    df.attrs["dropped"] = n0 - len(df)
    return df[df.index <= END].copy()


def tr_daily(df):
    """Daily total return from close and dividends (ex-date). The first day carries 0 (it is the base day)."""
    r = (df["close"] + df["div"]) / df["close"].shift(1) - 1.0
    r.iloc[0] = 0.0
    return r


_CACHE = {}


def daily(t):
    """Cached daily total return of a Yahoo ticker."""
    if t not in _CACHE:
        _CACHE[t] = tr_daily(load_yahoo(t))
    return _CACHE[t]


def rf_daily():
    """Daily T-bill return on each SPY trading day: the previous trading day's ^IRX / 100 / 252."""
    if "_rf" not in _CACHE:
        days = daily("SPY").index
        irx = load_yahoo("^IRX")["close"]
        allx = irx.reindex(irx.index.union(days)).ffill()
        prev = allx.shift(1).reindex(days)
        _CACHE["_rf"] = (prev / 100.0 / 252.0).fillna(0.0)
    return _CACHE["_rf"]


def _french_tables(name):
    """All tables of a French CSV-in-zip: list of (title, DataFrame indexed by the integer key, in percent)."""
    path = os.path.join(RAW, "french", f"{name}.zip")
    with zipfile.ZipFile(path) as z:
        txt = z.read(z.namelist()[0]).decode("latin-1").splitlines()
    tables, title, cols, rows = [], "", None, []
    for line in txt + [""]:
        p = [x.strip() for x in line.split(",")]
        if p[0].isdigit() and cols is not None:
            rows.append([int(p[0])] + [float(x) for x in p[1:len(cols) + 1]])
            continue
        if rows:
            df = pd.DataFrame(rows, columns=["key"] + cols).set_index("key")
            tables.append((title, df))
            rows, cols = [], None
        if len(p) > 1 and p[0] == "" and any(p[1:]):
            cols = p[1:]
        elif line.strip():
            title = line.strip()
    return tables


def french_monthly(name, value_weighted=True):
    """The first monthly table of a French file (value-weighted for portfolio files), as fractions, indexed by
    monthly Period; -99.99 / -999 become NaN."""
    for title, df in _french_tables(name):
        keys = df.index.values
        if not (keys.min() > 100000):        # yearly table
            continue
        if "Equal Weight" in title and value_weighted:
            continue
        out = df.copy()
        out = out.where(out > -99.0)
        out.index = pd.PeriodIndex([pd.Period(year=k // 100, month=k % 100, freq="M") for k in keys])
        return out / 100.0
    raise ValueError(f"no monthly table in {name}")


def french_factors():
    """Monthly Mkt-RF, SMB, HML, RF (1926-07 on), RMW, CMA (1963-07 on), UMD (1927-01 on), LowVol (1963-07 on),
    as fractions. SMB and HML are the 3-factor file's (the longest history)."""
    ff3 = french_monthly("F-F_Research_Data_Factors")
    ff5 = french_monthly("F-F_Research_Data_5_Factors_2x3")
    mom = french_monthly("F-F_Momentum_Factor")
    var = french_monthly("Portfolios_Formed_on_VAR")
    out = ff3[["Mkt-RF", "SMB", "HML", "RF"]].copy()
    out = out.join(ff5[["RMW", "CMA"]], how="left")
    out["UMD"] = mom.iloc[:, 0].reindex(out.index)
    out["LowVol"] = (var["Lo 20"] - var["Hi 20"]).reindex(out.index)
    return out


def five_factor_regressors():
    """The fund regressions' factors: Mkt-RF, SMB, HML, RMW, CMA from the 5-factor file, UMD, LowVol; RF."""
    ff5 = french_monthly("F-F_Research_Data_5_Factors_2x3")
    mom = french_monthly("F-F_Momentum_Factor")
    var = french_monthly("Portfolios_Formed_on_VAR")
    out = ff5[["Mkt-RF", "SMB", "HML", "RMW", "CMA", "RF"]].copy()
    out["UMD"] = mom.iloc[:, 0].reindex(out.index)
    out["LowVol"] = (var["Lo 20"] - var["Hi 20"]).reindex(out.index)
    return out

# ---------------------------------------------------------------- months


def first_full_month(t):
    """The first full calendar month after the fund's first trade; a first trade on the month's first SPY trading
    day counts that month (PLAN.md section 3)."""
    d0 = daily(t).index[0]
    spy_days = daily("SPY").index
    month_days = spy_days[(spy_days.to_period("M") == d0.to_period("M"))]
    if len(month_days) and d0 == month_days[0]:
        return d0.to_period("M")
    return d0.to_period("M") + 1


def monthly_from_daily(r, start=None):
    """Compound daily returns into calendar months (Period index). Days before `start` (a Timestamp) are dropped,
    i.e. the first month's base is the close of the day before `start`."""
    if start is not None:
        r = r[r.index >= start]
    return (1.0 + r).groupby(r.index.to_period("M")).prod() - 1.0


def aligned(t, bench="SPY", months=None):
    """Monthly total returns of fund t, the benchmark and T-bills on the same months: from t's first full month (or
    the given PeriodIndex) to Nov 2026. In the first-trading-day case the benchmark and T-bills also start from the
    fund's first close, so all three cover the same days."""
    m0 = first_full_month(t)
    start = daily(t).index[0] + pd.Timedelta(days=1) if m0 == daily(t).index[0].to_period("M") else None
    f = monthly_from_daily(daily(t))
    b = monthly_from_daily(daily(bench), start)
    rf = monthly_from_daily(rf_daily(), start)
    if months is None:
        months = pd.period_range(m0, LAST_MONTH, freq="M")
    df = pd.DataFrame({"fund": f.reindex(months), "bench": b.reindex(months), "rf": rf.reindex(months)})
    if df.isna().any().any():
        raise ValueError(f"{t} vs {bench}: missing months {df[df.isna().any(axis=1)].index.tolist()[:5]}")
    return df


def daily_window(t, m_first, m_last):
    """Daily total returns of t from the first trading day of month m_first to the end of m_last (the base is the
    previous close)."""
    r = daily(t)
    p = r.index.to_period("M")
    return r[(p >= m_first) & (p <= m_last)]

# ---------------------------------------------------------------- metrics


def cagr(r):
    r = np.asarray(r, dtype=float)
    return float(np.exp(np.log1p(r).sum() * 12.0 / len(r)) - 1.0)


def vol(r):
    return float(np.std(np.asarray(r, dtype=float), ddof=1) * np.sqrt(12.0))


def sharpe(r, rf):
    x = np.asarray(r, dtype=float) - np.asarray(rf, dtype=float)
    return float(x.mean() / x.std(ddof=1) * np.sqrt(12.0))


def max_drawdown(daily_r):
    """Largest fall from a high (a negative fraction), on daily values starting at 1 the day before."""
    w = np.concatenate([[1.0], np.cumprod(1.0 + np.asarray(daily_r, dtype=float))])
    return float((w / np.maximum.accumulate(w) - 1.0).min())


def end_value(r, start=2000.0):
    return float(start * np.prod(1.0 + np.asarray(r, dtype=float)))


def mix_weight(fund, bench):
    """The same-volatility mix's stock weight: min(1, vol(fund) / vol(bench)), same months."""
    return min(1.0, vol(fund) / vol(bench))


def calendar_years(r):
    """Calendar-year returns from a monthly Series (Period index), with the number of months in each year."""
    g = (1.0 + r).groupby(r.index.year)
    return {int(y): {"ret": float(v.prod() - 1.0), "months": int(len(v))} for y, v in g}

# ---------------------------------------------------------------- bootstrap


def block_indices(n, block, nboot, rng):
    """Circular block bootstrap indices, shape (nboot, n)."""
    nb = -(-n // block)
    starts = rng.integers(0, n, size=(nboot, nb))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]) % n
    return idx.reshape(nboot, nb * block)[:, :n]


def _cagr_rows(x):
    return np.exp(np.log1p(x).sum(axis=1) * 12.0 / x.shape[1]) - 1.0


def _sharpe_rows(x, rf):
    e = x - rf
    return e.mean(axis=1) / e.std(axis=1, ddof=1) * np.sqrt(12.0)


def boot_test(fund, bench, rf, w, block, nboot, seed):
    """Paired circular block bootstrap (PLAN.md section 4). Returns the observed differences and one-sided P values:
    return = CAGR(fund) - CAGR(w bench + (1 - w) T-bills), Sharpe = Sharpe(fund) - Sharpe(bench)."""
    f, b, c = (np.asarray(x, dtype=float) for x in (fund, bench, rf))
    mix = w * b + (1.0 - w) * c
    d_ret = cagr(f) - cagr(mix)
    d_sh = sharpe(f, c) - sharpe(b, c)
    rng = np.random.default_rng(seed)
    idx = block_indices(len(f), block, nboot, rng)
    fs, bs, cs, ms = f[idx], b[idx], c[idx], mix[idx]
    br = _cagr_rows(fs) - _cagr_rows(ms)
    bsh = _sharpe_rows(fs, cs) - _sharpe_rows(bs, cs)
    p_ret = (1 + np.sum(br - d_ret >= d_ret)) / (nboot + 1)
    p_sh = (1 + np.sum(bsh - d_sh >= d_sh)) / (nboot + 1)
    return {"d_ret": float(d_ret), "p_ret": float(p_ret), "d_sharpe": float(d_sh), "p_sharpe": float(p_sh)}

# ---------------------------------------------------------------- regressions


def ols_nw(y, X, lags=NW_LAGS):
    """OLS with a constant and Newey-West (Bartlett) standard errors, small-sample factor n / (n - k).
    Returns coefficients, standard errors and t (constant first), R² and n."""
    y = np.asarray(y, dtype=float)
    X = np.column_stack([np.ones(len(y)), np.asarray(X, dtype=float).reshape(len(y), -1)])
    n, k = X.shape
    xtx_inv = np.linalg.inv(X.T @ X)
    beta = xtx_inv @ X.T @ y
    e = y - X @ beta
    u = X * e[:, None]
    s = u.T @ u
    for lag in range(1, lags + 1):
        g = u[lag:].T @ u[:-lag]
        s += (1.0 - lag / (lags + 1.0)) * (g + g.T)
    cov = xtx_inv @ s @ xtx_inv * n / (n - k)
    se = np.sqrt(np.diag(cov))
    r2 = 1.0 - (e @ e) / np.sum((y - y.mean()) ** 2)
    return {"coef": beta.tolist(), "se": se.tolist(), "t": (beta / se).tolist(), "r2": float(r2), "n": int(n)}

# ---------------------------------------------------------------- regret


def regret(fund, bench):
    """Tracking-error regret on monthly returns (PLAN.md section 7). R = fund value / benchmark value, starting at
    1 before the first month. Returns the longest stretch below R's previous high (months, start and end labels,
    depth), the longest run with R < 1, and the share of rolling 60-month windows the fund ended behind."""
    months = list(fund.index)
    rel = np.cumprod(1.0 + fund.values) / np.cumprod(1.0 + bench.values)
    r_all = np.concatenate([[1.0], rel])
    labels = ["start"] + [str(m) for m in months]
    best = {"months": 0, "from": None, "to": None, "depth": 0.0, "ongoing": False}
    peak_i, run, depth = 0, 0, 0.0
    for i in range(1, len(r_all)):
        if r_all[i] >= r_all[peak_i] - 1e-12:
            if run > best["months"]:
                best = {"months": run, "from": labels[peak_i], "to": labels[i], "depth": depth, "ongoing": False}
            peak_i, run, depth = i, 0, 0.0
        else:
            run += 1
            depth = min(depth, r_all[i] / r_all[peak_i] - 1.0)
    if run > best["months"]:
        best = {"months": run, "from": labels[peak_i], "to": None, "depth": depth, "ongoing": True}
    behind, longest_behind, lb_from, lb_to, cur_from = 0, 0, None, None, None
    for i in range(1, len(r_all)):
        if r_all[i] < 1.0:
            if behind == 0:
                cur_from = labels[i]
            behind += 1
            if behind > longest_behind:
                longest_behind, lb_from, lb_to = behind, cur_from, labels[i]
        else:
            behind = 0
    share5 = None
    if len(months) >= 60:
        lf = np.log1p(fund.values)
        lb = np.log1p(bench.values)
        cf, cb = np.concatenate([[0.0], np.cumsum(lf)]), np.concatenate([[0.0], np.cumsum(lb)])
        diff = (cf[60:] - cf[:-60]) - (cb[60:] - cb[:-60])
        share5 = float(np.mean(diff < 0))
    return {"longest_below_high": best, "longest_behind_since_launch": {"months": longest_behind, "from": lb_from,
            "to": lb_to}, "share_5y_windows_behind": share5, "end_relative": float(rel[-1])}
