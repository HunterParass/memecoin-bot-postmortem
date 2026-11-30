"""Shared code for the short-VIX study: loading the raw downloads, the signals, the strategies (daily, with costs),
the metrics and the tests (PLAN.md).

Timing convention (PLAN.md section 4): sig[t] is read at close t; the position pos[t] = sig[t-1] is set at close t and
held over day t+1's return; a trade at close t is paid out of day t+1's return.
"""
import json
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.environ.get("R8SV_RAW", "/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/"
                     "scratchpad/r8shortvol")
END = pd.Timestamp("2026-11-27")         # last full US trading day
FIT_END = pd.Timestamp("2016-12-30")     # last close of the fit years (the base day of the scored years)
FIT_BASE = pd.Timestamp("2006-07-31")    # base day of the fit years (first full month with every input)
SVXY_START = pd.Timestamp("2011-10-04")  # SVXY's first close; real returns from the next day
LEV_CUT = pd.Timestamp("2018-02-28")     # SVXY targets -0.5x from this day
K = 4
LEVEL = 0.05 / K
BLOCK = 6
NBOOT = 10_000
NRAND = 10_000
C_GRID = [0.80, 0.85, 0.90, 0.95]
SLEEVE_W = 0.10
SVXY_FEE = 0.0095
COMMISSION = 0.0005
SLIP_VIX, SLIP_SPY = 0.0010, 0.0001
COST_VIX = COMMISSION + SLIP_VIX         # 0.15% a side for SVXY, VIXY, UVXY, VXX, SVIX
COST_SPY = COMMISSION + SLIP_SPY         # 0.06% a side for SPY
BLOWUP = -0.10                           # a blowup day: SVXY closes 10% or more down
EPISODE_GAP = 10                         # blowup days less than 10 trading days apart are one episode
WINDOWS = {"feb2018": ("2018-02-01", "2018-02-09"), "mar2020": ("2020-02-20", "2020-03-31"),
           "aug2024": ("2024-08-01", "2024-08-09"), "apr2025": ("2025-04-01", "2025-04-10")}
DAYS = {"2018-02-05": "Feb 5, 2018", "2018-02-06": "Feb 6, 2018", "2024-08-05": "Aug 5, 2024"}

# ---------------------------------------------------------------- loading


def load_cboe(sym):
    """Daily close of a CBOE index, by trading date, to END. Zero or missing values dropped."""
    df = pd.read_csv(os.path.join(RAW, "cboe", f"{sym}.csv"))
    col = "CLOSE" if "CLOSE" in df.columns else sym
    s = pd.Series(pd.to_numeric(df[col], errors="coerce").values,
                  index=pd.to_datetime(df["DATE"], format="%m/%d/%Y"), name=sym)
    s = s[~s.index.duplicated(keep="last")].sort_index().dropna()
    s = s[s > 0]
    return s[s.index <= END]


def load_yahoo(t):
    """Daily open, close (split-adjusted), adjusted close and cash dividend by New York trading date, to END."""
    with open(os.path.join(RAW, "yahoo", f"{t.lstrip('^')}.json")) as f:
        d = json.load(f)["chart"]["result"][0]
    off = d["meta"]["gmtoffset"]
    ts = np.array(d["timestamp"], dtype="int64")
    q = d["indicators"]["quote"][0]
    idx = pd.to_datetime(ts + off, unit="s").normalize()
    df = pd.DataFrame({"open": q["open"], "close": q["close"]}, index=idx, dtype=float)
    adj = d["indicators"].get("adjclose")
    df["adj"] = np.array(adj[0]["adjclose"], dtype=float) if adj else np.nan
    df.index.name = "date"
    div = pd.Series(0.0, index=df.index)
    for k, v in (d.get("events", {}) or {}).get("dividends", {}).items():
        day = pd.to_datetime(int(k) + off, unit="s").normalize()
        if day not in div.index:
            raise ValueError(f"{t}: dividend on a day without a bar: {day}")
        div[day] += float(v["amount"])
    df["div"] = div
    n0 = len(df)
    df = df[~df.index.duplicated(keep="last")].dropna(subset=["close"])
    df.attrs["dropped"] = n0 - len(df)
    return df[df.index <= END].copy()


def splits(t):
    with open(os.path.join(RAW, "yahoo", f"{t.lstrip('^')}.json")) as f:
        d = json.load(f)["chart"]["result"][0]
    off = d["meta"]["gmtoffset"]
    return {str(pd.to_datetime(int(k) + off, unit="s").date()): v.get("splitRatio")
            for k, v in (d.get("events", {}) or {}).get("splits", {}).items()}


def load_vx():
    """VIX futures daily settlements, monthly contracts: DataFrame (trade date x expiry date); zero settles -> NaN."""
    folder = os.path.join(RAW, "vx")
    cols = {}
    for fn in sorted(os.listdir(folder)):
        if not (fn.startswith("VX_") and fn.endswith(".csv")):
            continue
        exp = pd.Timestamp(fn[3:13])
        df = pd.read_csv(os.path.join(folder, fn))
        s = pd.Series(pd.to_numeric(df["Settle"], errors="coerce").values, index=pd.to_datetime(df["Trade Date"]))
        s = s[~s.index.duplicated(keep="last")]
        cols[exp] = s.where(s > 0)
    out = pd.DataFrame(cols).sort_index()
    return out[out.index <= END]


# ---------------------------------------------------------------- series


def calendar():
    """The master trading calendar: SPY's trading days to END."""
    return load_yahoo("SPY").index


def fund_returns(t, days=None, hi=END):
    """Daily total return (close + dividend) / previous close - 1 on `days` (NaN before the fund's first close).
    The prices are cut at `hi` first."""
    df = load_yahoo(t)
    df = df[df.index <= hi]
    r = (df["close"] + df["div"]) / df["close"].shift(1) - 1.0
    return r if days is None else r.reindex(days)


def inputs(hi):
    """Every daily input on SPY's trading days up to `hi` (each source is cut at `hi` before anything is computed):
    rf, SPY, the real SVXY (NaN before its first close), SHORTVOL's daily return, the simulated -1x fund, VIX, VIX3M
    and their ratio."""
    days = calendar()
    days = days[days <= hi]
    df = pd.DataFrame(index=days)
    df["rf"] = rf_daily(days)
    df["spy"] = fund_returns("SPY", days, hi)
    df["svxy_real"] = fund_returns("SVXY", days, hi)
    sv = load_cboe("SHORTVOL")
    sv = sv[sv.index <= hi]
    df["shortvol_missing"] = ~days.isin(sv.index)
    df["shortvol_r"] = sv.reindex(sv.index.union(days)).ffill().reindex(days).pct_change()
    df["sim"] = sim_short(df["shortvol_r"], df["rf"])
    v = load_cboe("VIX")
    v = v[v.index <= hi]
    df["vix"] = v.reindex(v.index.union(days)).ffill().reindex(days)
    c3 = load_cboe("VIX3M")
    y3 = load_yahoo("^VIX3M")["close"]
    v3 = pd.concat([y3[y3.index < c3.index[0]], c3])
    v3 = v3[v3.index <= hi]
    df["vix3m"] = v3.reindex(v3.index.union(days)).ffill().reindex(days)
    df["ratio"] = df["vix"] / df["vix3m"]
    return df


def rf_daily(days):
    """Daily T-bill return on each day: the previous trading day's ^IRX / 100 / 252."""
    irx = load_yahoo("^IRX")["close"]
    allx = irx.reindex(irx.index.union(pd.DatetimeIndex(days))).ffill()
    prev = allx.shift(1).reindex(pd.DatetimeIndex(days))
    return (prev / 100.0 / 252.0).fillna(0.0)


def sim_short(index_r, rf, lev=1.0, fee=SVXY_FEE):
    """A simulated short-VIX fund: lev x SHORTVOL's daily return (SHORTVOL is already the -1x daily index, so lev=1
    is a -1x fund) + T-bill interest - fee / 252."""
    return lev * index_r + rf - fee / 252.0


def front_second(vx, days):
    """Settlements of the two nearest monthly futures expiring after each day (NaN where not both present)."""
    exps = np.array(sorted(vx.columns))
    f1, f2 = [], []
    for d in days:
        nxt = exps[exps > d]
        if len(nxt) < 2 or d not in vx.index:
            f1.append(np.nan)
            f2.append(np.nan)
            continue
        f1.append(vx.at[d, nxt[0]])
        f2.append(vx.at[d, nxt[1]])
    return pd.Series(f1, index=days), pd.Series(f2, index=days)


# ---------------------------------------------------------------- strategies (daily)


def held_from_signal(sig, wdays, lag=1):
    """The position over each return day in wdays, from a 0/1 signal on the full calendar: the signal read at close
    t, traded at close t + lag, held over the next day. lag=1 is the rule; lag=0 (same close) is the upper bound.
    A missing signal keeps the previous one (none before the first: out)."""
    s = pd.Series(sig, dtype=float).ffill().fillna(0.0)
    return s.shift(1 + lag).reindex(pd.DatetimeIndex(wdays)).fillna(0.0).astype(int).values


def window(days, base, end):
    """The return days of a window: after the base day's close, to `end` inclusive."""
    days = pd.DatetimeIndex(days)
    return days[(days > base) & (days <= end)]


def switch_returns(held, fund_r, rf_r, cost):
    """Daily net returns of 'the fund when held, else T-bills'. held: 0/1 arrays (n,) or (m, n): the position over
    each return day. A change between consecutive days is a trade at the close before, paid out of the day's return;
    the position before the first day is cash (so a first day in the fund pays the entry)."""
    held = np.asarray(held, dtype=float)
    f, c = np.asarray(fund_r, dtype=float), np.asarray(rf_r, dtype=float)
    gross = held * f + (1.0 - held) * c
    prev = np.concatenate([np.zeros(held.shape[:-1] + (1,)), held[..., :-1]], axis=-1)
    return (1.0 + gross) * (1.0 - cost * np.abs(held - prev)) - 1.0


def hold_returns(r, cost):
    """Buy and hold: the entry cost is paid out of the first day."""
    out = np.asarray(r, dtype=float).copy()
    out[0] = (1.0 + out[0]) * (1.0 - cost) - 1.0
    return out


def month_ids(days):
    days = pd.DatetimeIndex(days)
    per = days.to_period("M")
    starts = np.r_[0, np.flatnonzero(per[1:] != per[:-1]) + 1]
    return starts, per[starts]


def to_months(daily, starts):
    """Compound daily returns (n,) or (m, n) into months given the first-day index of each month."""
    lg = np.log1p(np.asarray(daily, dtype=float))
    return np.expm1(np.add.reduceat(lg, starts, axis=-1))


def sleeve_returns(held, fund_r, rf_r, spy_r, month_end, w=SLEEVE_W, c_fund=COST_VIX, c_spy=COST_SPY):
    """Daily net returns of w in 'the fund when held, else T-bills' + (1 - w) in SPY, rebalanced to w at each
    month's last close (month_end: bool per day). Vectorized over rows of held (m, n). Entry at the base close."""
    held = np.atleast_2d(np.asarray(held, dtype=float))
    m, n = held.shape
    f, c, s = (np.asarray(x, dtype=float) for x in (fund_r, rf_r, spy_r))
    me = np.asarray(month_end, dtype=bool)
    V = np.full(m, w)                      # sleeve value
    S = np.full(m, 1.0 - w)                # SPY value
    S *= 1.0 - c_spy                       # buying SPY at the base close
    V *= 1.0 - c_fund * held[:, 0]         # buying the fund at the base close if held on day 1
    prev_total = np.ones(m)
    out = np.empty((m, n))
    for i in range(n):
        h = held[:, i]
        if i > 0:                          # a switch at the close before day i
            V *= 1.0 - c_fund * np.abs(h - held[:, i - 1])
        V = V * (1.0 + h * f[i] + (1.0 - h) * c[i])
        S = S * (1.0 + s[i])
        if me[i] and i < n - 1:            # rebalance at this month's last close
            tot = V + S
            tr = np.abs(V - w * tot)
            nxt = held[:, i + 1]
            cost = tr * (c_spy + c_fund * nxt)   # the sleeve's side costs only if it is (going to be) in the fund
            tot = tot - cost
            V, S = w * tot, (1.0 - w) * tot
        total = V + S
        out[:, i] = total / prev_total - 1.0
        prev_total = total
    return out if out.shape[0] > 1 else out[0]


def mix_monthly(spy_m, rf_m, w, c_spy=COST_SPY):
    """Monthly net returns of w in SPY + (1 - w) in T-bills, rebalanced each month end (entry paid in month 1)."""
    s, f = np.asarray(spy_m, dtype=float), np.asarray(rf_m, dtype=float)
    gross = w * s + (1.0 - w) * f
    drift = np.abs(w * (1.0 + s) / (1.0 + gross) - w)
    drift[-1] = 0.0
    net = (1.0 + gross) * (1.0 - c_spy * drift) - 1.0
    net[0] = (1.0 + net[0]) * (1.0 - c_spy * w) - 1.0
    return net


def mix_weight(strat_m, spy_m, rf_m):
    """Fixed SPY weight (rest T-bills) whose monthly volatility equals the strategy's; in [0, 1]."""
    s, b, f = map(np.asarray, (strat_m, spy_m, rf_m))
    target = s.std(ddof=1)
    if (b - f).std(ddof=1) == 0 or b.std(ddof=1) <= target:
        return 1.0
    lo, hi = 0.0, 1.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if (mid * b + (1 - mid) * f).std(ddof=1) < target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


# ---------------------------------------------------------------- metrics


def years_between(a, b):
    return (pd.Timestamp(b) - pd.Timestamp(a)).days / 365.25


def cagr(r, years):
    return float(np.prod(1.0 + np.asarray(r)) ** (1.0 / years) - 1.0)


def sharpe(r, rf, ppy=12):
    x = np.asarray(r) - np.asarray(rf)
    sd = x.std(ddof=1)
    return float(x.mean() / sd * np.sqrt(ppy)) if sd > 0 else float("nan")


def max_dd(r):
    lvl = np.concatenate([[1.0], np.cumprod(1.0 + np.asarray(r))])
    peak = np.maximum.accumulate(lvl)
    return float((lvl / peak - 1.0).min())


def spells(state):
    out = []
    for v in state:
        if out and out[-1][0] == v:
            out[-1][1] += 1
        else:
            out.append([v, 1])
    return [(v, n) for v, n in out]


def summary(daily, days, rf_d, base, end):
    """The standard row for one strategy's daily net returns over a window."""
    daily = np.asarray(daily, dtype=float)
    days = pd.DatetimeIndex(days)
    starts, months = month_ids(days)
    m = to_months(daily, starts)
    fm = to_months(rf_d, starts)
    yrs = years_between(base, end)
    i_wd = int(np.argmin(daily))
    i_wm = int(np.argmin(m))
    row = {"cagr": cagr(daily, yrs), "end_2000": 2000 * float(np.prod(1 + daily)),
           "vol": float(m.std(ddof=1) * np.sqrt(12)), "sharpe": sharpe(m, fm), "max_dd": max_dd(daily),
           "worst_day": float(daily[i_wd]), "worst_day_date": str(days[i_wd].date()),
           "worst_month": float(m[i_wm]), "worst_month_date": str(months[i_wm]),
           "best_month": float(m.max()), "share_months_up": float((m > 0).mean())}
    row["max_dd_dollars_2000"] = 2000 * row["max_dd"]
    s = pd.Series(daily, index=days)
    for k, (a, b) in WINDOWS.items():
        x = s[(s.index >= a) & (s.index <= b)]
        row[f"win_{k}"] = float(np.prod(1 + x.values) - 1) if len(x) and days[0] <= pd.Timestamp(a) else None
    for d in DAYS:
        row[f"day_{d}"] = float(s[d]) if pd.Timestamp(d) in s.index else None
    mar = pd.Series(m, index=months)
    row["month_2020-03"] = float(mar[pd.Period("2020-03", "M")]) if pd.Period("2020-03", "M") in mar.index else None
    row["month_2018-02"] = float(mar[pd.Period("2018-02", "M")]) if pd.Period("2018-02", "M") in mar.index else None
    yr = s.groupby(s.index.year).apply(lambda x: float(np.prod(1 + x.values) - 1))
    row["years"] = {int(k): float(v) for k, v in yr.items()}
    return row


def held_stats(held, days):
    held = np.asarray(held, dtype=int)
    yrs = years_between(days[0], days[-1]) or 1.0
    sw = int(np.abs(np.diff(held)).sum())
    return {"time_in": float(held.mean()), "switches": sw, "switches_per_year": sw / yrs}


# ---------------------------------------------------------------- tests


def block_index(n, nboot, block, rng):
    nb = int(np.ceil(n / block))
    starts = rng.integers(0, n, size=(nboot, nb))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]) % n
    return idx.reshape(nboot, nb * block)[:, :n]


def _cagr_rows(m):
    return np.prod(1.0 + m, axis=1) ** (12.0 / m.shape[1]) - 1.0


def _sharpe_rows(m, f):
    x = m - f
    return x.mean(axis=1) / x.std(axis=1, ddof=1) * np.sqrt(12)


def boot_tests(strat_m, spy_m, mix_m, rf_m, seed=0, nboot=NBOOT, block=BLOCK):
    """One-sided paired block-bootstrap P values (centred): CAGR(strategy) > CAGR(same-risk mix) and
    Sharpe(strategy) > Sharpe(SPY), on monthly net returns."""
    s, b, x, f = (np.asarray(v, dtype=float) for v in (strat_m, spy_m, mix_m, rf_m))
    n = len(s)
    rng = np.random.default_rng(seed)
    idx = block_index(n, nboot, block, rng)
    d_ret = _cagr_rows(s[None])[0] - _cagr_rows(x[None])[0]
    d_sh = _sharpe_rows(s[None], f[None])[0] - _sharpe_rows(b[None], f[None])[0]
    br = _cagr_rows(s[idx]) - _cagr_rows(x[idx])
    bs = _sharpe_rows(s[idx], f[idx]) - _sharpe_rows(b[idx], f[idx])
    return {"d_return": float(d_ret), "p_return": float((1 + np.sum(br - d_ret >= d_ret)) / (nboot + 1)),
            "d_sharpe": float(d_sh), "p_sharpe": float((1 + np.sum(bs - d_sh >= d_sh)) / (nboot + 1))}


def shuffled_states(held, nrand, seed=0):
    """nrand random timings keeping the rule's in-spells and out-spells (each shuffled), alternating as in the rule
    from the same starting state: (nrand, n) 0/1."""
    sp = spells(list(np.asarray(held, dtype=int)))
    vals = np.array([v for v, _ in sp])
    ins = np.array([n for v, n in sp if v == 1], dtype=int)
    outs = np.array([n for v, n in sp if v == 0], dtype=int)
    rng = np.random.default_rng(seed)
    n = int(np.asarray(held).size)
    res = np.empty((nrand, n), dtype=np.int8)
    for k in range(nrand):
        li, lo = rng.permutation(ins), rng.permutation(outs)
        lens = np.empty(len(vals), dtype=int)
        lens[vals == 1] = li
        lens[vals == 0] = lo
        res[k] = np.repeat(vals, lens)
    return res


# ---------------------------------------------------------------- blowups


def blowup_episodes(fund_r, rules):
    """Blowup days (the fund closes BLOWUP or worse) grouped into episodes (days < EPISODE_GAP trading days apart).
    rules: name -> (held 0/1 over the same days, the rule's daily net returns). For each episode and rule: dodged
    (out on every blowup day), partly caught, or caught (in on all), and the rule's and the fund's return over the
    episode (first to last blowup day)."""
    fr = pd.Series(fund_r)
    pos = np.flatnonzero(fr.values <= BLOWUP)
    groups = []
    for p in pos:
        if groups and p - groups[-1][-1] < EPISODE_GAP:
            groups[-1].append(p)
        else:
            groups.append([p])
    out = []
    for g in groups:
        a, b = g[0], g[-1]
        ep = {"first": str(fr.index[a].date()), "last": str(fr.index[b].date()), "blowup_days": len(g),
              "worst_day": float(fr.values[g].min()), "fund_return": float(np.prod(1 + fr.values[a:b + 1]) - 1),
              "rules": {}}
        for name, (held, daily) in rules.items():
            h = np.asarray(held)[g]
            status = "dodged" if h.sum() == 0 else ("caught" if h.sum() == len(g) else "partly caught")
            ep["rules"][name] = {"status": status, "return": float(np.prod(1 + np.asarray(daily)[a:b + 1]) - 1)}
        out.append(ep)
    return out


def episode_counts(eps, name):
    c = {"dodged": 0, "partly caught": 0, "caught": 0}
    for e in eps:
        c[e["rules"][name]["status"]] += 1
    return c
