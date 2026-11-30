"""Shared code for the volatility risk premium study: loading the raw downloads, the monthly grids, the strategies,
the metrics and the tests (PLAN.md).

Conventions: CBOE strategies and the VIX rule run on the option cycle (SPX monthly expiration to the next, close to
close); ETFs on calendar months; crypto on Deribit's monthly expiry (08:00 UTC). Costs are a steady daily drag on
CBOE indexes (PLAN.md section 4). T-bills: Yahoo's ^IRX (13-week bill yield) / 100 / 252 a trading day, the rate of
the day before.
"""
import csv
import glob
import json
import os
import zipfile

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.environ.get("R8VRP_RAW", "/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/"
                     "scratchpad/r8vrp")
END = pd.Timestamp("2026-11-27")        # last complete US trading day
FIT_END = pd.Timestamp("2015-12-31")    # cycles starting after this are scored
SCORE_START = pd.Timestamp("2016-01-01")
LEVEL = 0.05 / 6                        # k = 6 hypotheses
BLOCK = 6                               # months per bootstrap block
NBOOT = 10_000
NRAND = 10_000

SPY_ER, QQQ_ER, IWM_ER = 0.000945, 0.0020, 0.0019
LEG_M, LEG_W = 0.0003, 0.00015          # 3 bp per monthly option leg, 1.5 bp per weekly leg

# Index -> (benchmark, yearly cost as a fraction, what it is). PLAN.md section 4.
CBOE = {
    "PUT": ("SPY", 12 * LEG_M, "sell a 1-month at-the-money S&P 500 put monthly, cash in T-bills"),
    "PWT": ("SPY", 0.0, "PUT, but sold at the bid (time-weighted, 11:30-12:00)"),
    "PUTY": ("SPY", 12 * LEG_M, "sell a 1-month 2% out-of-the-money put monthly, cash in T-bills"),
    "WPUT": ("SPY", 52 * LEG_W, "sell a 1-week at-the-money put weekly, cash in T-bills"),
    "BXM": ("SPY", 12 * LEG_M + SPY_ER, "hold the S&P 500, sell a 1-month at-the-money call monthly"),
    "BXY": ("SPY", 12 * LEG_M + SPY_ER, "hold the S&P 500, sell a 1-month 2% out-of-the-money call monthly"),
    "BXMD": ("SPY", 12 * LEG_M + SPY_ER, "hold the S&P 500, sell a 1-month 30-delta call monthly"),
    "BXMW": ("SPY", 13 * LEG_M + SPY_ER, "hold the S&P 500, four staggered 4-week at-the-money calls"),
    "CLL": ("SPY", 16 * LEG_M + SPY_ER, "S&P 500 + quarterly 5% OTM put bought + monthly 10% OTM call sold"),
    "PPUT": ("SPY", 12 * LEG_M + SPY_ER, "S&P 500 + monthly 5% OTM put bought (insurance, not a premium)"),
    "CNDR": ("SPY", 48 * LEG_M, "monthly iron condor (sell 20-delta put and call, buy 5-delta), T-bills"),
    "BXN": ("QQQ", 12 * LEG_M + QQQ_ER, "hold the Nasdaq-100, sell a 1-month at-the-money call monthly"),
    "BXR": ("IWM", 12 * LEG_M + IWM_ER, "hold the Russell 2000, sell a 1-month at-the-money call monthly"),
}
ETFS = {  # fund -> benchmark fund
    "JEPI": "SPY", "XYLD": "SPY", "SPYI": "SPY", "QYLD": "QQQ", "JEPQ": "QQQ", "RYLD": "IWM",
}
X_GRID = [0, 2, 4, 6, 8]
DD_WINDOWS = {"2008": ("2007-10-01", "2009-06-30"), "2020": ("2020-02-01", "2020-06-30"),
              "2022": ("2022-01-01", "2022-12-31")}

# ---------------------------------------------------------------- loading


def load_cboe(sym):
    """Daily close of a CBOE index (or the VIX close), by New York trading date, to END."""
    df = pd.read_csv(os.path.join(RAW, "cboe", f"{sym}.csv"))
    col = "CLOSE" if "CLOSE" in df.columns else sym
    s = pd.Series(df[col].astype(float).values, index=pd.to_datetime(df["DATE"], format="%m/%d/%Y"), name=sym)
    s = s[~s.index.duplicated(keep="last")].sort_index().dropna()
    s = s[s > 0]
    if sym == "PUT":   # 7 scattered rows before the daily history (PLAN.md amendment, Nov 30 17:58)
        s = s[s.index >= "2007-01-03"]
    return s[s.index <= END]


def load_yahoo(t):
    """Daily close (split-adjusted), adjusted close and cash dividend by New York trading date, to END."""
    with open(os.path.join(RAW, "yahoo", f"{t.lstrip('^')}.json")) as f:
        d = json.load(f)["chart"]["result"][0]
    off = d["meta"]["gmtoffset"]
    ts = np.array(d["timestamp"], dtype="int64")
    q = d["indicators"]["quote"][0]
    idx = pd.to_datetime(ts + off, unit="s").normalize()
    df = pd.DataFrame({"close": q["close"]}, index=idx)
    adj = d["indicators"].get("adjclose")
    df["adj"] = adj[0]["adjclose"] if adj else np.nan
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


def tr_returns(df):
    """Daily total return from close and dividends (ex-date): (close + div) / previous close - 1. The first day
    carries 0 (it is the base day)."""
    r = (df["close"] + df["div"]) / df["close"].shift(1) - 1.0
    r.iloc[0] = 0.0
    return r


def rf_daily(dates):
    """Daily T-bill return on each date in `dates`: the previous trading day's ^IRX / 100 / 252."""
    irx = load_yahoo("^IRX")["close"]
    allx = irx.reindex(irx.index.union(pd.DatetimeIndex(dates))).ffill()
    prev = allx.shift(1).reindex(pd.DatetimeIndex(dates))
    return (prev / 100.0 / 252.0).fillna(0.0)


def load_french_rf():
    """Ken French monthly RF (percent a month), indexed by month end."""
    path = glob.glob(os.path.join(RAW, "french", "*.zip"))[0]
    with zipfile.ZipFile(path) as z:
        txt = z.read(z.namelist()[0]).decode("latin-1").splitlines()
    rows = []
    for line in txt:
        p = [x.strip() for x in line.split(",")]
        if len(p) >= 5 and len(p[0]) == 6 and p[0].isdigit():
            rows.append((pd.Timestamp(p[0][:4] + "-" + p[0][4:] + "-01") + pd.offsets.MonthEnd(0), float(p[4])))
        elif rows and p[0] == "":
            continue
        elif rows and not (len(p[0]) == 6 and p[0].isdigit()):
            break   # the annual block starts after the monthly one
    return pd.Series(dict(rows))


def load_delivery(cur):
    with open(os.path.join(RAW, "deribit_delivery", f"{cur.lower()}_usd.json")) as f:
        recs = json.load(f)
    return pd.Series({pd.Timestamp(r["date"]): float(r["delivery_price"]) for r in recs}).sort_index()


def load_dvol(cur):
    with open(os.path.join(RAW, "deribit_dvol", f"{cur}.json")) as f:
        rows = json.load(f)
    s = pd.Series({pd.to_datetime(r[0], unit="ms"): float(r[4]) for r in rows}).sort_index()
    return s[~s.index.duplicated(keep="last")]


def load_instruments(cur):
    with open(os.path.join(RAW, "deribit_instruments", f"{cur}.csv")) as f:
        return list(csv.DictReader(f))


# ---------------------------------------------------------------- grids


def roll_dates(trading_days):
    """SPX monthly expiration dates: the third Friday of each month, or the last trading day before it."""
    td = pd.DatetimeIndex(sorted(trading_days))
    out = []
    for m in pd.period_range(td[0], td[-1], freq="M"):
        first = m.to_timestamp()
        fri = first + pd.Timedelta(days=(4 - first.weekday()) % 7) + pd.Timedelta(days=14)
        cand = td[td <= fri]
        if len(cand) and cand[-1] >= fri - pd.Timedelta(days=4) and cand[-1].month == fri.month:
            out.append(cand[-1])
    return pd.DatetimeIndex(out)


def month_ends(trading_days):
    td = pd.Series(pd.DatetimeIndex(sorted(trading_days)))
    return pd.DatetimeIndex(td.groupby(td.dt.to_period("M")).max().values)


def grid_returns(daily_r, grid):
    """Compound daily returns between consecutive grid dates: return i covers (grid[i], grid[i+1]]."""
    lvl = (1.0 + daily_r).cumprod()
    lvl = pd.concat([pd.Series([1.0], index=[daily_r.index[0] - pd.Timedelta(days=1)]), lvl])
    g = lvl.reindex(lvl.index.union(grid)).ffill().reindex(grid)
    return (g.shift(-1) / g - 1.0).iloc[:-1]


def net_daily(level, cost_year):
    """Daily returns of an index level net of a steady yearly cost drag. The first day carries 0 (the base day)."""
    r = (1.0 + level.pct_change()) * (1.0 - cost_year / 252.0) - 1.0
    r.iloc[0] = 0.0
    return r


# ---------------------------------------------------------------- metrics


def years_between(a, b):
    return (pd.Timestamp(b) - pd.Timestamp(a)).days / 365.25


def cagr(r, years):
    return float(np.prod(1.0 + np.asarray(r)) ** (1.0 / years) - 1.0)


def sharpe(r, rf, ppy):
    x = np.asarray(r) - np.asarray(rf)
    sd = x.std(ddof=1)
    return float(x.mean() / sd * np.sqrt(ppy)) if sd > 0 else float("nan")


def max_dd(r):
    lvl = np.cumprod(1.0 + np.asarray(r))
    lvl = np.concatenate([[1.0], lvl])
    peak = np.maximum.accumulate(lvl)
    return float((lvl / peak - 1.0).min())


def window_dd(daily_r, a, b):
    """Worst peak-to-trough fall inside [a, b] (from the value at a's start), or None if not covered."""
    if daily_r.index[0] > pd.Timestamp(a) or daily_r.index[-1] < pd.Timestamp(b):
        return None
    x = daily_r[(daily_r.index >= a) & (daily_r.index <= b)]
    return max_dd(x.values)


def payoff_shape(r):
    r = np.asarray(r)
    up, dn = r[r > 0], r[r <= 0]
    sd = r.std(ddof=1)
    skew = float(((r - r.mean()) ** 3).mean() / sd ** 3) if sd > 0 else float("nan")
    avg_up = float(up.mean()) if len(up) else float("nan")
    return {"share_up": float((r > 0).mean()), "avg_up": avg_up, "avg_down": float(dn.mean()) if len(dn) else 0.0,
            "best": float(r.max()), "worst": float(r.min()), "skew": skew,
            "worst_erases_up_months": float(-r.min() / avg_up) if len(up) and r.min() < 0 else 0.0}


def mix_weight(strat, bench, rf):
    """Fixed weight in the benchmark (rest in T-bills) whose monthly volatility equals the strategy's; in [0, 1]."""
    s, b, f = map(np.asarray, (strat, bench, rf))
    target = s.std(ddof=1)
    lo, hi = 0.0, 1.0
    if (b - f).std(ddof=1) == 0 or (hi * b + (1 - hi) * f).std(ddof=1) <= target:
        return 1.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if (mid * b + (1 - mid) * f).std(ddof=1) < target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def summary(grid_r, rf_r, daily_r, start, end, ppy=None):
    """The standard row: CAGR, $2,000 end value, vol, Sharpe, worst drawdown (daily if given), crash windows,
    payoff shape."""
    yrs = years_between(start, end)
    ppy = ppy or len(grid_r) / yrs
    g = cagr(grid_r, yrs)
    row = {"start": str(pd.Timestamp(start).date()), "end": str(pd.Timestamp(end).date()), "months": len(grid_r),
           "cagr": g, "end_value_2000": 2000 * float(np.prod(1 + np.asarray(grid_r))),
           "vol": float(np.asarray(grid_r).std(ddof=1) * np.sqrt(ppy)), "sharpe": sharpe(grid_r, rf_r, ppy),
           "max_dd": max_dd(daily_r.values) if daily_r is not None else max_dd(grid_r)}
    row["max_dd_dollars_2000"] = 2000 * row["max_dd"]
    if daily_r is not None:
        for k, (a, b) in DD_WINDOWS.items():
            row[f"dd_{k}"] = window_dd(daily_r, a, b)
    row.update(payoff_shape(grid_r))
    return row


# ---------------------------------------------------------------- tests


def block_index(n, nboot, block, rng):
    """Circular block bootstrap row indices, shape (nboot, n)."""
    nb = int(np.ceil(n / block))
    starts = rng.integers(0, n, size=(nboot, nb))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]) % n
    return idx.reshape(nboot, nb * block)[:, :n]


def _cagr_rows(m, ppy):
    return np.prod(1.0 + m, axis=1) ** (ppy / m.shape[1]) - 1.0


def _sharpe_rows(m, f, ppy):
    x = m - f
    return x.mean(axis=1) / x.std(axis=1, ddof=1) * np.sqrt(ppy)


def boot_tests(strat, bench, rf, ppy, w, seed=0, nboot=NBOOT, block=BLOCK):
    """One-sided paired block-bootstrap P values (centred) for: CAGR(strategy) > CAGR(same-risk mix) and
    Sharpe(strategy) > Sharpe(benchmark). Returns observed differences and P values."""
    s, b, f = (np.asarray(x, dtype=float) for x in (strat, bench, rf))
    mix = w * b + (1 - w) * f
    n = len(s)
    rng = np.random.default_rng(seed)
    idx = block_index(n, nboot, block, rng)
    d_ret = (np.prod(1 + s) ** (ppy / n) - 1) - (np.prod(1 + mix) ** (ppy / n) - 1)
    d_sh = _sharpe_rows(s[None], f[None], ppy)[0] - _sharpe_rows(b[None], f[None], ppy)[0]
    S, B, F, M = s[idx], b[idx], f[idx], mix[idx]
    br = _cagr_rows(S, ppy) - _cagr_rows(M, ppy)
    bs = _sharpe_rows(S, F, ppy) - _sharpe_rows(B, F, ppy)
    p_ret = (1 + np.sum(br - d_ret >= d_ret)) / (nboot + 1)
    p_sh = (1 + np.sum(bs - d_sh >= d_sh)) / (nboot + 1)
    return {"w_mix": float(w), "mix_cagr": float(np.prod(1 + mix) ** (ppy / n) - 1), "d_return": float(d_ret),
            "p_return": float(p_ret), "d_sharpe": float(d_sh), "p_sharpe": float(p_sh)}


def boot_sharpe_vs(strat, other, rf, ppy, seed=0, nboot=NBOOT, block=BLOCK):
    """One-sided P that Sharpe(strategy) > Sharpe(other), paired block bootstrap, centred."""
    s, o, f = (np.asarray(x, dtype=float) for x in (strat, other, rf))
    rng = np.random.default_rng(seed)
    idx = block_index(len(s), nboot, block, rng)
    d = _sharpe_rows(s[None], f[None], ppy)[0] - _sharpe_rows(o[None], f[None], ppy)[0]
    bd = _sharpe_rows(s[idx], f[idx], ppy) - _sharpe_rows(o[idx], f[idx], ppy)
    return float(d), float((1 + np.sum(bd - d >= d)) / (nboot + 1))


def spells(state):
    """Run-length encoding of a 0/1 sequence: list of (value, length)."""
    out = []
    for v in state:
        if out and out[-1][0] == v:
            out[-1][1] += 1
        else:
            out.append([v, 1])
    return [(v, n) for v, n in out]


def shuffle_spells(state, rng):
    """Random timing keeping time in market and switches: the in-spells and the out-spells are each put in a random
    order and alternated as in the original, from the same starting state."""
    sp = spells(state)
    ins = [n for v, n in sp if v == 1]
    outs = [n for v, n in sp if v == 0]
    rng.shuffle(ins)
    rng.shuffle(outs)
    seq, i, o = [], 0, 0
    for v, _ in sp:
        if v == 1:
            seq += [1] * ins[i]
            i += 1
        else:
            seq += [0] * outs[o]
            o += 1
    return np.array(seq)


def random_timing_p(state, on_r, off_r, rf, ppy, seed=0, nrand=NRAND):
    """Share of random timings (same spells) whose Sharpe is at least the rule's."""
    state, on_r, off_r, rf = (np.asarray(x) for x in (state, on_r, off_r, rf))
    rule = np.where(state == 1, on_r, off_r)
    s0 = sharpe(rule, rf, ppy)
    rng = np.random.default_rng(seed)
    cnt = 0
    for _ in range(nrand):
        st = shuffle_spells(state, rng)
        if sharpe(np.where(st == 1, on_r, off_r), rf, ppy) >= s0:
            cnt += 1
    return float((1 + cnt) / (nrand + 1))


# ---------------------------------------------------------------- the VIX rule


def realized_vol_past(spx, n=21):
    """Realized volatility (annualized, vol points) over the n trading days ending at each date."""
    lr = np.log(spx).diff()
    return np.sqrt((lr ** 2).rolling(n).sum() * 252.0 / n) * 100.0


def realized_vol_next(spx, n=21):
    """Realized volatility over the next n trading days after each date (t+1 .. t+n)."""
    lr = np.log(spx).diff()
    fwd = (lr ** 2).rolling(n).sum().shift(-n)
    return np.sqrt(fwd * 252.0 / n) * 100.0


def vix_rule_cycles(put_daily_net, rf_d, rolls, vix, spx, x):
    """Per-cycle state (1 = sell the put this cycle) and returns of the rule, PUT, and T-bills.
    The signal for the cycle starting at roll date R uses the closes of the trading day before R."""
    gap = (vix - realized_vol_past(spx)).dropna()
    states = []
    put_g = grid_returns(put_daily_net, rolls)
    rf_g = grid_returns(rf_d, rolls)
    for r0 in put_g.index:
        prev = gap[gap.index < r0]
        states.append(1 if len(prev) and prev.iloc[-1] >= x else 0)
    states = np.array(states)
    return pd.DataFrame({"state": states, "put": put_g.values, "rf": rf_g.values,
                         "rule": np.where(states == 1, put_g.values, rf_g.values)}, index=put_g.index)


def vix_rule_daily(put_daily_net, rf_d, cyc, rolls):
    """Daily returns of the rule (for drawdowns): PUT on days inside an 'in' cycle, T-bills otherwise."""
    st = pd.Series(np.nan, index=put_daily_net.index)
    for i, r0 in enumerate(cyc.index):
        r1 = rolls[rolls > r0][0]
        st[(st.index > r0) & (st.index <= r1)] = cyc["state"].iloc[i]
    st = st.dropna()
    return pd.Series(np.where(st.values == 1, put_daily_net.reindex(st.index).values, rf_d.reindex(st.index).values),
                     index=st.index)


# ---------------------------------------------------------------- assembling a strategy against its benchmark


def trading_days(hi=END):
    s = load_cboe("SPX")
    return s.index[s.index <= hi]


def bench_daily(t, hi=END):
    df = load_yahoo(t)
    return tr_returns(df[df.index <= hi])


def cboe_daily(sym, hi=END, cost_mult=1.0):
    lvl = load_cboe(sym)
    lvl = lvl[lvl.index <= hi]
    return net_daily(lvl, CBOE[sym][1] * cost_mult)


def table(strat_d, bench_d, rf_d, grid):
    """Grid returns of strategy, benchmark and T-bills over the grid dates all three cover."""
    lo = max(strat_d.index[0], bench_d.index[0], rf_d.index[0])
    hi = min(strat_d.index[-1], bench_d.index[-1], rf_d.index[-1])
    g = grid[(grid >= lo) & (grid <= hi)]
    return pd.DataFrame({"strat": grid_returns(strat_d, g), "bench": grid_returns(bench_d, g),
                         "rf": grid_returns(rf_d, g)}).dropna()


def window(daily, a, b):
    """Daily returns strictly after a, up to and including b (a is the base day)."""
    return daily[(daily.index > a) & (daily.index <= b)]
