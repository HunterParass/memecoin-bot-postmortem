"""Shared loaders, the portfolio simulator (daily and monthly) and the metrics of the lazy-portfolio study.

Conventions (PLAN.md section 3): US trading days (SPY's calendar); an ETF at its close plus dividends on the ex-date;
a coin at its Binance daily close of the same UTC date; T-bills accrue the previous day's ^IRX / 100 / 252.
"""
import glob
import io
import json
import os
import zipfile

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = "/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r8lazy"
END = pd.Timestamp("2026-11-27")
V0 = 2000.0
TBILL_FEE = 0.0010  # a year, about a T-bill ETF's fee
ETF_COST = 0.0002   # a side
CRYPTO_COST = {"BTC": 0.0010 + 0.0005, "SOL": 0.0010 + 0.0010}  # exchange fee + slippage, a side
SEED = 20261130
BLOCK = 6
NBOOT = 10_000

WINDOWS = {  # (first scored month, last scored month); the start close is the previous month-end
    "lazy": ("2007-01", "2026-11"),
    "fit": ("2015-01", "2021-11"),
    "score": ("2021-12", "2026-11"),
}


# ---------- loaders ----------

def load_yahoo(ticker):
    """Daily frame: close (split-adjusted), adjclose, div (on the ex-date), dated in the exchange's time zone."""
    with open(os.path.join(RAW, "yahoo", ticker.replace("^", "") + ".json")) as f:
        r = json.load(f)["chart"]["result"][0]
    off = r["meta"].get("gmtoffset", 0)
    ts = np.array(r["timestamp"], dtype="int64")
    dates = pd.to_datetime(ts + off, unit="s").normalize()
    q = r["indicators"]["quote"][0]
    adj = r["indicators"].get("adjclose", [{}])[0].get("adjclose", [None] * len(ts))
    df = pd.DataFrame({"close": pd.to_numeric(pd.Series(q["close"]), errors="coerce").values,
                       "adjclose": pd.to_numeric(pd.Series(adj), errors="coerce").values}, index=dates)
    df = df[~df.index.duplicated(keep="last")]
    div = pd.Series(0.0, index=df.index)
    for ev in r.get("events", {}).get("dividends", {}).values():
        d = pd.to_datetime(int(ev["date"]) + off, unit="s").normalize()
        if d in div.index:
            div[d] += float(ev["amount"])
    df["div"] = div
    df["splits"] = len(r.get("events", {}).get("splits", {}))
    return df


def load_binance(sym):
    """Daily close of each UTC day (Binance 1d candles); open too, for checks."""
    rows = []
    for p in sorted(glob.glob(os.path.join(RAW, "binance", f"{sym}-1d-*.zip"))):
        with zipfile.ZipFile(p) as z:
            for name in z.namelist():
                txt = z.read(name).decode()
                df = pd.read_csv(io.StringIO(txt), header=None)
                if not str(df.iloc[0, 0]).isdigit():  # a header row
                    df = df.iloc[1:]
                rows.append(df.iloc[:, [0, 1, 4]].astype(float))
    df = pd.concat(rows)
    t = df.iloc[:, 0].values
    t = np.where(t > 1e14, t / 1000, t)  # microseconds from 2025 on
    out = pd.DataFrame({"open": df.iloc[:, 1].values, "close": df.iloc[:, 2].values},
                       index=pd.to_datetime(t, unit="ms").normalize())
    return out[~out.index.duplicated(keep="last")].sort_index()


def load_cm(asset):
    with open(os.path.join(RAW, "coinmetrics", f"{asset}.json")) as f:
        rows = json.load(f)
    s = pd.Series({pd.Timestamp(r["time"][:10]): float(r["PriceUSD"]) for r in rows if r.get("PriceUSD")})
    return s.sort_index()


def build_daily(btc_source="binance"):
    """Index levels on US trading days up to END: total return of each ETF, the coins, the T-bill holding (TBILL),
    and the risk-free accrual (RF, a daily rate, not a level).

    The calendar is SPY's trading days plus VFINX's (1980 on, for the mutual-fund context; amendment of Nov 30).
    btc_source: "binance" (the plan: Coin Metrics before Binance's first day, then Binance), or, as source
    sensitivities (amendment of Nov 30), "cm" (Coin Metrics PriceUSD throughout) or "yahoo" (Yahoo BTC-USD)."""
    spy, vf = load_yahoo("SPY"), load_yahoo("VFINX")
    days = spy.index[spy["close"].notna()].union(vf.index[vf["close"].notna()])
    days = days[days <= END]
    out = pd.DataFrame(index=days)
    for t in ["SPY", "AGG", "BND", "TLT", "IEF", "GLD", "DBC", "BIL", "VFINX", "VBMFX"]:
        y = load_yahoo(t)
        y = y[y["close"].notna()]
        tr = (y["close"] + y["div"]) / y["close"].shift(1)
        lvl = tr.fillna(1.0).cumprod().reindex(days)
        out[t] = lvl.where(lvl.index < lvl.first_valid_index(), lvl.ffill())  # NaN before the first trade
    irx = load_yahoo("^IRX")["close"].dropna().reindex(days).ffill()
    rf = (irx.shift(1) / 100 / 252).fillna(0.0)
    out["RF"] = rf
    out["TBILL"] = (1 + rf - TBILL_FEE / 252 * (rf.index > rf.index[0])).cumprod()
    cm = load_cm("btc")
    if btc_source == "binance":  # spliced by returns at Binance's first day that is a US trading day
        bn = load_binance("BTCUSDT")["close"]
        s0 = bn.index[0]
        while s0 not in days:
            s0 += pd.Timedelta(days=1)
        btc = pd.concat([cm[cm.index <= s0] / cm[s0] * bn[s0], bn[bn.index > s0]])
        out.attrs["btc_splice"] = str(s0.date())
    elif btc_source == "cm":
        btc = cm
    elif btc_source == "yahoo":
        btc = load_yahoo("BTC-USD")["close"].dropna()
    else:
        raise ValueError(btc_source)
    out["BTC"] = btc.reindex(days)
    out["SOL"] = load_binance("SOLUSDT")["close"].reindex(days)
    out.attrs["btc_source"] = btc_source
    return out


def month_ends(days):
    s = pd.Series(days, index=days)
    return pd.DatetimeIndex(s.groupby(days.to_period("M")).max().values)


def window_days(daily, win):
    """Daily index of a window: from the start close (previous month-end) to the last scored month's last day."""
    first, last = (pd.Period(x, "M") for x in (WINDOWS[win] if isinstance(win, str) else win))
    me = month_ends(daily.index)
    start = me[me.to_period("M") == first - 1][0]
    stop = me[me.to_period("M") == last][0]
    return daily.loc[start:stop]


# ---------- the simulator ----------

def schedule_flags(dates, schedule):
    """Rebalance (or band-check) flags at each date for calendar schedules; the window's final close never trades."""
    p = dates.to_period("M")
    me = pd.Series(p).groupby(p).cumcount(ascending=False).values == 0  # last trading day of each month present
    if schedule in ("monthly", "band", "browne"):
        f = me
    elif schedule == "quarterly":
        f = me & np.isin(dates.month, [3, 6, 9, 12])
    elif schedule == "annual":
        f = me & (dates.month == 12)
    elif schedule in ("never", "band_daily"):
        f = np.ones(len(dates), bool) if schedule == "band_daily" else np.zeros(len(dates), bool)
    else:
        raise ValueError(schedule)
    f = np.array(f, bool)
    f[0] = False
    f[-1] = False
    return f


def band_width(schedule, w, assets):
    """Per-asset allowed drift (absolute weight) for band rules; None for calendar rules."""
    w = np.asarray(w, float)
    if schedule == "browne":
        return np.full(len(w), 0.10)
    if schedule in ("band", "band_daily"):
        crypto = [a in CRYPTO_COST for a in assets]
        if any(crypto):  # half the crypto sleeve, on every part (two-part mixes drift symmetrically)
            return np.full(len(w), w[np.array(crypto)].sum() / 2)
        return np.full(len(w), 0.05)
    return None


def costs_for(assets, crypto_cost=None):
    cc = crypto_cost or CRYPTO_COST
    return np.array([cc[a] if a in CRYPTO_COST else ETF_COST for a in assets])


def _rebalance(h, w, c):
    """New holdings at target weights after paying costs on the trades (fixed point; costs are small)."""
    V = h.sum(axis=-1, keepdims=True)
    Vn = V.copy()
    for _ in range(6):
        Vn = V - (c * np.abs(w * Vn - h)).sum(axis=-1, keepdims=True)
    hn = w * Vn
    return hn, (V - Vn)[..., 0], np.abs(hn - h)


def simulate(levels, w, schedule, c, v0=V0):
    """Daily (or any-step) simulation on index levels (T x N, the first row is the start close).

    Returns dict: values (T,), costs (total $), n_rebal, n_trades, trade_sizes (list of $), cost_by_year.
    """
    L = np.asarray(levels, float)
    w = np.asarray(w, float)
    dates = levels.index
    flags = schedule_flags(dates, schedule)
    bw = band_width(schedule, w, list(levels.columns))
    h = v0 * w * (1 - c)
    cost0 = v0 - h.sum()
    vals = np.empty(len(L))
    vals[0] = h.sum()
    total_cost, n_reb, n_tr, sizes, events = cost0, 0, 0, [], []
    for t in range(1, len(L)):
        h = h * L[t] / L[t - 1]
        if flags[t]:
            do = True
            if bw is not None:
                wt = h / h.sum()
                do = bool(np.any(np.abs(wt - w) > bw + 1e-12))
            if do:
                h, cst, tr = _rebalance(h[None, :], w, c)
                h = h[0]
                total_cost += float(cst[0])
                n_reb += 1
                moved = tr[0][tr[0] > 0.005]
                n_tr += len(moved)
                sizes += list(moved)
                events.append((str(dates[t].date()), float(cst[0])))
        vals[t] = h.sum()
    return {"values": pd.Series(vals, index=dates), "costs": total_cost, "cost_first": cost0, "n_rebal": n_reb,
            "n_trades": n_tr, "trade_sizes": sizes, "events": events}


def monthly_levels(daily_win, cols):
    me = month_ends(daily_win.index)
    return daily_win.loc[me, cols]


def monthly_rf(daily_win):
    me = month_ends(daily_win.index)
    g = (1 + daily_win["RF"].iloc[1:]).groupby(daily_win.index[1:].to_period("M")).prod() - 1
    return g.reindex(me[1:].to_period("M")).values


def simulate_paths(R, w, schedule, c, months, assets, v0=V0):
    """Monthly simulation on many paths at once. R: (B, M, N) gross monthly returns; months: the calendar month
    (1-12) of each position (kept fixed under resampling). Returns month-end values (B, M) and costs (B,)."""
    if schedule == "band_daily":
        raise ValueError("band_daily needs daily data")
    B, M, N = R.shape
    w = np.asarray(w, float)
    months = np.asarray(months)
    flags = {"monthly": np.ones(M, bool), "band": np.ones(M, bool), "browne": np.ones(M, bool),
             "quarterly": np.isin(months, [3, 6, 9, 12]), "annual": months == 12,
             "never": np.zeros(M, bool)}[schedule].copy()
    flags[-1] = False  # the window's final close never trades
    bw = band_width(schedule, w, assets)
    h = np.tile(v0 * w * (1 - c), (B, 1))
    costs = np.full(B, v0 - h[0].sum())
    vals = np.empty((B, M))
    for m in range(M):
        h = h * R[:, m, :]
        if flags[m]:
            if bw is not None:
                wt = h / h.sum(axis=1, keepdims=True)
                sel = np.any(np.abs(wt - w) > bw + 1e-12, axis=1)
            else:
                sel = np.ones(B, bool)
            if sel.any():
                hn, cst, _ = _rebalance(h[sel], w, c)
                h[sel] = hn
                costs[sel] += cst
        vals[:, m] = h.sum(axis=1)
    return vals, costs


# ---------- metrics ----------

def month_returns(vals, v0=V0):
    """Monthly returns from month-end values (the first month starts from the $2,000 before the first purchase)."""
    vals = np.asarray(vals, float)
    prev = np.concatenate([np.full(vals.shape[:-1] + (1,), v0), vals[..., :-1]], axis=-1)
    return vals / prev - 1


def sharpe(r, rf):
    x = r - rf
    return np.mean(x, axis=-1) / np.std(x, axis=-1, ddof=1) * np.sqrt(12)


def cagr(vals, v0=V0):
    vals = np.asarray(vals, float)
    return (vals[..., -1] / v0) ** (12 / vals.shape[-1]) - 1


def vol(r):
    return np.std(r, axis=-1, ddof=1) * np.sqrt(12)


def max_dd(values):
    v = np.concatenate([[V0], np.asarray(values, float)])
    peak = np.maximum.accumulate(v)
    dd = v / peak - 1
    i = int(np.argmin(dd))
    j = int(np.argmax(v[: i + 1]))
    return float(dd[i]), i - 1, j - 1  # depth, index of the trough and of the high in `values` (-1 = the start)


def boot_index(M, B=NBOOT, block=BLOCK, seed=SEED):
    rng = np.random.default_rng(seed)
    nb = -(-M // block)
    starts = rng.integers(0, M, size=(B, nb))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]) % M
    return idx.reshape(B, -1)[:, :M]


def p_boot(d, dstar):
    return float((1 + np.sum(dstar - d >= d)) / (len(dstar) + 1))


def summarize(sim, win):
    """The reported numbers of one simulated strategy on a window's daily frame `win` (PLAN.md section 3)."""
    v = sim["values"]
    me = month_ends(win.index)[1:]
    mv = v.loc[me].values
    r = month_returns(mv)
    rf = monthly_rf(win)
    years = len(mv) / 12
    dd, i, j = max_dd(v.values[1:])
    days = v.index[1:]
    yr = pd.Series(mv, index=me).groupby(me.year).last()
    prev = pd.concat([pd.Series([V0], index=[yr.index[0] - 1]), yr]).shift(1).iloc[1:]
    cal = (yr / prev - 1).round(4)
    return {
        "months": len(mv), "end_value": round(float(mv[-1]), 2), "cagr": round(float(cagr(mv)), 5),
        "vol": round(float(vol(r)), 5), "sharpe": round(float(sharpe(r, rf)), 4),
        "max_dd": round(dd, 4), "max_dd_usd": round(dd * float(v.values[1:][j] if j >= 0 else V0), 2),
        "dd_high": str(days[j].date()) if j >= 0 else str(v.index[0].date()), "dd_low": str(days[i].date()),
        "rebalances": sim["n_rebal"], "rebalances_a_year": round(sim["n_rebal"] / years, 2),
        "trades_a_year": round(sim["n_trades"] / years, 2),
        "costs_usd": round(sim["costs"], 2), "rebalance_costs_usd": round(sim["costs"] - sim["cost_first"], 2),
        "rebalance_cost_pct_a_year": round((sim["costs"] - sim["cost_first"]) / float(v.mean()) / years * 100, 4),
        "median_trade_usd": round(float(np.median(sim["trade_sizes"])), 2) if sim["trade_sizes"] else None,
        "smallest_trade_usd": round(float(np.min(sim["trade_sizes"])), 2) if sim["trade_sizes"] else None,
        "calendar_years": {int(k): float(x) for k, x in cal.items()},
        "partial_years": [int(me[0].year)] * (me[0].month != 1) + [int(me[-1].year)] * (me[-1].month != 12),
        "rebalance_dates": [e[0] for e in sim["events"]],
    }


def year_drawdown(sim, year):
    """Worst fall from a high inside one calendar year (daily values, the high counted from the year's start)."""
    v = sim["values"]
    prev = v[v.index.year < year]
    s = v[v.index.year == year]
    if len(s) == 0:
        return None
    x = np.concatenate([[prev.iloc[-1]] if len(prev) else [], s.values])
    return round(float(np.min(x / np.maximum.accumulate(x) - 1)), 4)
