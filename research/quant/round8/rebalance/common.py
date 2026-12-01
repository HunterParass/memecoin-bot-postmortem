"""Loaders, proxies and the backtest engine for the month-end rebalancing study (see PLAN.md).

Daily frames hold one row per trading day with that day's total return (previous close to this close):
s = stocks (SPY, or the Ken French market in the fit years), b = bonds (IEF, or a 10-year par Treasury from the
Fed's GSW curve), c = cash (T-bills), and tlt (scored years only)."""
import datetime as dt
import json
import os
import zipfile

import numpy as np
import pandas as pd

SCRATCH = os.environ.get(
    "R8REB_SCRATCH", "/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r8rebalance")
HERE = os.path.dirname(os.path.abspath(__file__))

CONTEXT = ("1961-08-01", "1997-08-31")   # before the paper's sample (context only)
FIT = ("1997-09-01", "2016-11-30")       # the paper's start to the month before the scored years
SCORE = ("2016-12-01", "2026-11-30")     # Nasdaq's history starts at the Nov 30, 2016 close
COST = 0.0001                            # 1 bp a side (PLAN.md section 3)
COST_STRESS = 0.0005                     # 5 bp a side (reported only)

# Windows: (decision offset, out-day offsets), both relative to the month's last trading day T.
WINDOWS = {
    "W_a": (-4, (-3, -2, -1, 0, 1)),     # the paper's week: decide at T-4, out T-3..T+1
    "W_b": (-5, (-4, -3, -2, -1, 0)),    # last 5
    "W_c": (-3, (-2, -1, 0)),            # last 3
    "W_d": (0, (1, 2, 3)),               # first 3 of the next month
    "W_e": (0, (1, 2, 3, 4, 5)),         # first 5 of the next month
}


def _num(x):
    return float(str(x).replace("$", "").replace(",", "").strip())


# ---------- loaders ----------

def nasdaq_close(t):
    rows = json.load(open(f"{SCRATCH}/nasdaq/{t}_hist.json"))["data"]["tradesTable"]["rows"]
    s = pd.Series({pd.Timestamp(dt.datetime.strptime(r["date"], "%m/%d/%Y")): _num(r["close"]) for r in rows})
    return s.sort_index()


def nasdaq_divs(t):
    rows = json.load(open(f"{SCRATCH}/nasdaq/{t}_div.json"))["data"]["dividends"]["rows"] or []
    out = {}
    for r in rows:
        if r.get("type", "Cash").lower() != "cash":
            continue
        d = pd.Timestamp(dt.datetime.strptime(r["exOrEffDate"], "%m/%d/%Y"))
        out[d] = out.get(d, 0.0) + _num(r["amount"])
    return pd.Series(out, dtype=float).sort_index()


def yahoo_spy_divs():
    ev = json.load(open(f"{SCRATCH}/yahoo/SPY_div.json"))["chart"]["result"][0]["events"]["dividends"]
    out = {}
    for e in ev.values():
        d = pd.Timestamp(dt.datetime.fromtimestamp(int(e["date"]), dt.timezone.utc).date())
        out[d] = out.get(d, 0.0) + float(e["amount"])
    return pd.Series(out, dtype=float).sort_index()


def sa_spy_divs():
    rows = json.load(open(f"{SCRATCH}/stockanalysis/SPY_div.json"))["data"]["history"]
    return pd.Series({pd.Timestamp(r["dt"]): _num(r["amt"]) for r in rows}, dtype=float).sort_index()


def total_return(close, divs):
    """Daily total return; a dividend is added on its ex-date. Ex-dates must be trading days in `close`."""
    missing = [d for d in divs.index if d not in close.index and close.index[0] < d <= close.index[-1]]
    if missing:
        raise SystemExit(f"ex-dates not in the price file: {missing[:5]}")
    d = divs.reindex(close.index).fillna(0.0)
    return ((close + d) / close.shift(1) - 1).iloc[1:]


def treasury_4w():
    frames = []
    for y in range(2016, 2027):
        f = pd.read_csv(f"{SCRATCH}/treasury/bills_{y}.csv")
        frames.append(pd.DataFrame({"date": pd.to_datetime(f["Date"], format="%m/%d/%Y"),
                                    "r": pd.to_numeric(f["4 WEEKS COUPON EQUIVALENT"], errors="coerce")}))
    s = pd.concat(frames).dropna().drop_duplicates("date").set_index("date")["r"].sort_index()
    return s


def cash_returns(days, rate_pct):
    """Cash return for each day in `days` (after the first): the latest rate known at the previous trading day,
    accrued per calendar day (rate / 365)."""
    r = rate_pct.reindex(rate_pct.index.union(days)).ffill().reindex(days)
    prev = pd.Series(days[:-1], index=days[1:])
    gap = (pd.Series(days[1:], index=days[1:]) - prev).dt.days
    return (r.shift(1).iloc[1:] / 100.0) * gap / 365.0


def french_daily():
    with zipfile.ZipFile(f"{SCRATCH}/french/ff_daily.zip") as z:
        txt = z.read(z.namelist()[0]).decode("latin-1")
    rows = []
    started = False
    for line in txt.splitlines():
        p = [x.strip() for x in line.split(",")]
        if not started:
            started = len(p) > 1 and p[1] == "Mkt-RF"
            continue
        if not p[0].isdigit():
            if rows:
                break
            continue
        rows.append((pd.Timestamp(p[0]), float(p[1]), float(p[4])))
    f = pd.DataFrame(rows, columns=["date", "mktrf", "rf"]).set_index("date")
    return pd.DataFrame({"s": (f["mktrf"] + f["rf"]) / 100.0, "c": f["rf"] / 100.0})


def svensson_yield(n, b0, b1, b2, b3, t1, t2):
    """GSW (Svensson) zero-coupon yield in percent, continuously compounded, maturity n years."""
    x1 = n / t1
    e1 = np.exp(-x1)
    f1 = (1 - e1) / x1
    x2 = n / t2
    e2 = np.exp(-x2)
    f2 = (1 - e2) / x2
    return b0 + b1 * f1 + b2 * (f1 - e1) + b3 * (f2 - e2)


def gsw_par10():
    """Daily total return of a constant-maturity 10-year par Treasury note: bought at par on day i-1 (coupon = that
    day's fitted 10-year par yield, semiannual), revalued on day i with day i's curve and maturities shortened by
    the days elapsed. Returns (returns on GSW dates, the day-(i-1) model prices, which should be about 1)."""
    g = pd.read_csv(f"{SCRATCH}/gsw/feds200628.csv", skiprows=9, na_values=["NA", "-999.99"])
    g["Date"] = pd.to_datetime(g["Date"])
    g = g.set_index("Date").sort_index()
    g = g[["BETA0", "BETA1", "BETA2", "BETA3", "TAU1", "TAU2", "SVENPY10"]].copy()
    g = g.dropna(subset=["BETA0", "BETA1", "BETA2", "TAU1", "SVENPY10"])
    nss = g["TAU2"].isna() | g["BETA3"].isna()
    g.loc[nss, "BETA3"] = 0.0
    g.loc[nss, "TAU2"] = 1.0
    p = {k: g[k].to_numpy()[:, None] for k in ("BETA0", "BETA1", "BETA2", "BETA3", "TAU1", "TAU2")}
    tau = np.arange(1, 21)[None, :] * 0.5
    c = g["SVENPY10"].to_numpy()[:, None] / 100.0

    idx = np.arange(1, len(g))
    days = (g.index[1:] - g.index[:-1]).days.to_numpy()[:, None] / 365.25
    args1 = [p[k][idx] for k in ("BETA0", "BETA1", "BETA2", "BETA3", "TAU1", "TAU2")]
    args0 = [p[k][idx - 1] for k in ("BETA0", "BETA1", "BETA2", "BETA3", "TAU1", "TAU2")]
    cc = c[idx - 1]
    n1 = tau - days
    d1 = np.exp(-svensson_yield(n1, *args1) * n1 / 100.0)
    d0 = np.exp(-svensson_yield(tau + 0 * days, *args0) * tau / 100.0)
    p1 = (cc / 2 * d1).sum(1) + d1[:, -1]
    p0 = (cc / 2 * d0).sum(1) + d0[:, -1]
    r = pd.Series(p1 / p0 - 1, index=g.index[1:])
    return r, pd.Series(p0, index=g.index[:-1])


def proxies():
    """Ken French market and RF, with the GSW 10-year note mapped onto French's trading days."""
    f = french_daily()
    r, _ = gsw_par10()
    lvl = (1 + r).cumprod()
    lvl.loc[r.index[0] - pd.Timedelta(days=1)] = 1.0
    lvl = lvl.sort_index()
    f = f[f.index > lvl.index[0]]
    b = lvl.reindex(lvl.index.union(f.index)).ffill().reindex(f.index)
    f["b"] = b / b.shift(1) - 1
    return f.iloc[1:][["s", "b", "c"]]


def scored_frame():
    """SPY, IEF and TLT total returns from Nasdaq closes (dividends: Nasdaq for IEF/TLT, Yahoo for SPY), cash from
    the Treasury's 4-week bill rate."""
    cl = {t: nasdaq_close(t) for t in ("SPY", "IEF", "TLT")}
    days = cl["SPY"].index
    for t in ("IEF", "TLT"):
        if not cl[t].index.equals(days):
            raise SystemExit(f"{t} dates differ from SPY's")
    out = pd.DataFrame({"s": total_return(cl["SPY"], yahoo_spy_divs()),
                        "b": total_return(cl["IEF"], nasdaq_divs("IEF")),
                        "tlt": total_return(cl["TLT"], nasdaq_divs("TLT"))})
    out["c"] = cash_returns(days, treasury_4w())
    return out


def cut(frame, period):
    return frame[(frame.index >= pd.Timestamp(period[0])) & (frame.index <= pd.Timestamp(period[1]))]


# ---------- calendar and signal ----------

def month_ends(frame):
    """Row numbers of each month's last trading day in `frame`."""
    ym = frame.index.year * 100 + frame.index.month
    last = np.r_[ym[1:] != ym[:-1], True]
    return np.flatnonzero(last)


def signal(frame, quarter=False):
    """D on each day: stock minus bond total return since the previous month-end (quarter-end) close."""
    if quarter:
        key = frame.index.year * 10 + (frame.index.month - 1) // 3
    else:
        key = frame.index.year * 100 + frame.index.month
    gs = (1 + frame["s"]).groupby(key).cumprod()
    gb = (1 + frame["b"]).groupby(key).cumprod()
    return (gs - gb).to_numpy()


def events(frame, window, cutoff=None, below=None, quarter=False, lag=0, months=None):
    """The rule's events: list of dicts (month-end row, decision row, D, out rows). A month counts if its decision
    row is in the frame; out rows past the frame's end are dropped (the window closes at the last close).
    cutoff: D > cutoff; below: D < below; months: restrict to these (year, month) pairs."""
    dec, offs = WINDOWS[window]
    D = signal(frame, quarter=quarter)
    n = len(frame)
    out = []
    for iT in month_ends(frame):
        d = frame.index[iT]
        if quarter and d.month % 3 != 0:
            continue
        if months is not None and (d.year, d.month) not in months:
            continue
        idec = iT + dec
        if idec - lag < 0 or frame.index[idec - lag].month != d.month:
            continue
        x = D[idec - lag]
        if cutoff is not None and not x > cutoff:
            continue
        if below is not None and not x < below:
            continue
        rows = [iT + o for o in offs if iT + o < n]
        if rows:
            out.append({"iT": int(iT), "dec": int(idec), "D": float(x), "rows": rows, "date": str(d.date())})
    return out


def decision_values(frame, window, quarter=False):
    """D at the decision row of every month (every quarter-end month) in the frame."""
    ev = events(frame, window, quarter=quarter)
    return np.array([e["D"] for e in ev])


# ---------- engine ----------

def mask_of(n, evs):
    m = np.zeros(n, bool)
    for e in evs:
        m[e["rows"]] = True
    return m


def path_lr(mask, lr_default, lr_window, c_exit, c_entry):
    """Daily net log returns: lr_window on masked days, lr_default otherwise; the switch into the window costs c_exit
    at the close before its first day, the switch back costs c_entry at the close of its last day. Works on one
    mask (n,) or a batch (k, n)."""
    one = np.ndim(mask) == 1
    mask = np.atleast_2d(mask)
    lr = np.where(mask, lr_window[None, :], lr_default[None, :])
    prev = np.zeros_like(mask)
    prev[:, 1:] = mask[:, :-1]
    nxt = np.zeros_like(mask)
    nxt[:, :-1] = mask[:, 1:]
    starts = mask & ~prev
    ends = mask & ~nxt
    cost = np.zeros(lr.shape)
    k, j = np.nonzero(starts)
    np.add.at(cost, (k, np.maximum(j - 1, 0)), np.log1p(-c_exit))
    k, j = np.nonzero(ends)
    np.add.at(cost, (k, j), np.log1p(-c_entry))
    return (lr + cost)[0] if one else lr + cost


def legs(frame, kind, cost=COST, cash_zero=False, bond="b"):
    """(lr_default, lr_window, c_exit, c_entry) for a rule kind: 'tbills' (SPY -> T-bills), 'bonds' (SPY -> bond
    fund), 'reverse' (T-bills -> SPY)."""
    ls = np.log1p(frame["s"].to_numpy())
    lc = np.zeros(len(frame)) if cash_zero else np.log1p(frame["c"].to_numpy())
    if kind == "tbills":
        return ls, lc, cost, cost
    if kind == "bonds":
        return ls, np.log1p(frame[bond].to_numpy()), 2 * cost, 2 * cost
    if kind == "reverse":
        return lc, ls, cost, cost
    raise ValueError(kind)


def monthly(frame, daily_lr):
    key = frame.index.year * 100 + frame.index.month
    return pd.Series(daily_lr, index=frame.index).groupby(key).sum()


def block_boot_p(d, B=10000, block=12, seed=1):
    """One-sided circular block bootstrap: P = share of resampled means of the centred series >= the observed mean."""
    d = np.asarray(d, float)
    n = len(d)
    obs = d.mean()
    x = d - obs
    nb = int(np.ceil(n / block))
    rng = np.random.default_rng(seed)
    starts = rng.integers(0, n, size=(B, nb))
    idx = ((starts[:, :, None] + np.arange(block)[None, None, :]) % n).reshape(B, -1)[:, :n]
    means = x[idx].mean(1)
    return float((1 + (means >= obs).sum()) / (1 + B))


def random_days(frame, n_events, offs_len, cand_months, lr_default, lr_window, c_exit, c_entry, R=10000, seed=2,
                batch=500):
    """Random-days null (amendment 2): n_events blocks of offs_len consecutive trading days, each starting on a random
    trading day of a different month drawn at random from cand_months ((year, month) pairs). Returns the total net
    log growth of R random paths. (Placing blocks in the rule's own months is biased: the signal picks months whose
    earlier days were strong.)"""
    n = len(frame)
    ym = frame.index.year * 100 + frame.index.month
    rows_of = [np.flatnonzero(ym == y * 100 + m) for (y, m) in cand_months]
    rows_of = [r for r in rows_of if len(r)]
    rng = np.random.default_rng(seed)
    out = np.empty(R)
    for b0 in range(0, R, batch):
        k = min(batch, R - b0)
        m = np.zeros((k, n), bool)
        for i in range(k):
            for j in rng.choice(len(rows_of), size=n_events, replace=False):
                st = rng.choice(rows_of[j])
                m[i, st:min(st + offs_len, n)] = True
        out[b0:b0 + k] = path_lr(m, lr_default, lr_window, c_exit, c_entry).sum(1)
    return out


def random_months(frame, window, n_events, cand_months, lr_default, lr_window, c_exit, c_entry, R=10000, seed=3,
                  batch=500):
    """Random-months null: the same window in n_events months drawn without replacement from cand_months."""
    n = len(frame)
    base = {(e["date"][:7]): e for e in events(frame, window)}
    cand = [base[f"{y:04d}-{m:02d}"] for (y, m) in cand_months if f"{y:04d}-{m:02d}" in base]
    rng = np.random.default_rng(seed)
    out = np.empty(R)
    for b0 in range(0, R, batch):
        k = min(batch, R - b0)
        m = np.zeros((k, n), bool)
        for i in range(k):
            for j in rng.choice(len(cand), size=n_events, replace=False):
                m[i, cand[j]["rows"]] = True
        out[b0:b0 + k] = path_lr(m, lr_default, lr_window, c_exit, c_entry).sum(1)
    return out


def max_drawdown(daily_lr):
    w = np.exp(np.cumsum(np.r_[0.0, daily_lr]))
    return float((w / np.maximum.accumulate(w) - 1).min())


def summary(frame, daily_lr, cash_lr=None):
    """Yearly growth, $2,000 end value, Sharpe (monthly, over cash) and worst drop of a daily net log-return path."""
    years = len(frame) / 252.0
    mo = monthly(frame, daily_lr)
    total = float(np.sum(daily_lr))
    res = {"growth_pct_yr": float((np.exp(total / years) - 1) * 100), "end_2000": float(2000 * np.exp(total)),
           "worst_drop_pct": max_drawdown(daily_lr) * 100}
    if cash_lr is not None:
        ex = np.expm1(mo) - np.expm1(monthly(frame, cash_lr))
        res["sharpe"] = float(ex.mean() / ex.std(ddof=1) * np.sqrt(12)) if ex.std(ddof=1) > 0 else float("nan")
    return res


def window_table(frame, window, cuts, quarter=False):
    """Average stock, cash and excess return over the window's out-days, by thirds of D at the decision close."""
    ev = events(frame, window, quarter=quarter)
    s = frame["s"].to_numpy()
    c = frame["c"].to_numpy()
    rows = []
    for e in ev:
        rs = float(np.prod(1 + s[e["rows"]]) - 1)
        rc = float(np.prod(1 + c[e["rows"]]) - 1)
        third = 0 if e["D"] <= cuts[0] else (2 if e["D"] > cuts[1] else 1)
        rows.append((third, rs, rc))
    df = pd.DataFrame(rows, columns=["third", "s", "c"])
    out = {}
    for name, g in (("bottom (bonds beat stocks)", df[df.third == 0]), ("middle", df[df.third == 1]),
                    ("top (stocks beat bonds)", df[df.third == 2]), ("all months", df)):
        ex = g["s"] - g["c"]
        out[name] = {"n": int(len(g)), "stock_pct": float(g["s"].mean() * 100), "cash_pct": float(g["c"].mean() * 100),
                     "excess_pct": float(ex.mean() * 100),
                     "t": float(ex.mean() / ex.std(ddof=1) * np.sqrt(len(g))) if len(g) > 2 else float("nan"),
                     "share_up": float((g["s"] > 0).mean())}
    return out


# ---------- one rule, all its numbers ----------

def spec_events(frame, spec, lag=0):
    return events(frame, spec["window"], cutoff=spec.get("cut"), below=spec.get("below"),
                  quarter=spec.get("quarter", False), lag=lag)


def cand_months(frame, spec):
    ms = sorted({(d.year, d.month) for d in frame.index})
    return [m for m in ms if m[1] % 3 == 0] if spec.get("quarter") else ms


def evaluate(frame, spec, B=10000, R=10000, cost=COST, cash_zero=False, bond="b", lag=0, nulls=True, seed=7,
             block=12):
    """The rule against its benchmark (holding SPY; T-bills only for 'reverse'), with the bootstrap P, the random-days
    position and the random-months position (both uncentred: share of random paths at least as good)."""
    ev = spec_events(frame, spec, lag)
    ld, lw, cx, ce = legs(frame, spec["kind"], cost, cash_zero, bond)
    lc = np.zeros(len(frame)) if cash_zero else np.log1p(frame["c"].to_numpy())
    rule = path_lr(mask_of(len(frame), ev), ld, lw, cx, ce)
    d = monthly(frame, rule) - monthly(frame, ld)
    years = len(frame) / 252.0
    gain = [float(np.expm1(lw[e["rows"]].sum()) - np.expm1(ld[e["rows"]].sum())) for e in ev]
    res = {"events": len(ev), "events_per_year": len(ev) / years,
           "orders_per_year": len(ev) / years * (4 if spec["kind"] == "bonds" else 2),
           "rule": summary(frame, rule, lc), "benchmark": summary(frame, ld, lc),
           "diff_end_2000": float(2000 * np.exp(rule.sum()) - 2000 * np.exp(ld.sum())),
           "diff_pct_yr": float((np.exp(rule.sum() / years) - np.exp(ld.sum() / years)) * 100),
           "mean_gain_per_event_pct": float(np.mean(gain) * 100) if gain else float("nan"),
           "share_events_gaining": float(np.mean(np.array(gain) > 0)) if gain else float("nan"),
           "months": int(len(d)), "p_boot": block_boot_p(d.to_numpy(), B=B, block=block, seed=seed) if ev else 1.0,
           "event_dates": [e["date"] for e in ev]}
    unc = events(frame, spec["window"], quarter=spec.get("quarter", False))
    upath = path_lr(mask_of(len(frame), unc), ld, lw, cx, ce)
    res["unconditional"] = {"events": len(unc), "rule": summary(frame, upath, lc),
                            "diff_end_2000": float(2000 * np.exp(upath.sum()) - 2000 * np.exp(ld.sum()))}
    if nulls and ev:
        L = len(WINDOWS[spec["window"]][1])
        cm = cand_months(frame, spec)
        g = rule.sum()
        rd = random_days(frame, len(ev), L, cm, ld, lw, cx, ce, R=R, seed=seed + 1)
        res["p_rand_days"] = float((1 + (rd >= g - 1e-12).sum()) / (1 + R))
        res["rand_days_median_end_2000"] = float(2000 * np.exp(np.median(rd)))
        if len(ev) < len(cm):
            rm = random_months(frame, spec["window"], len(ev), cm, ld, lw, cx, ce, R=R, seed=seed + 2)
            res["p_rand_months"] = float((1 + (rm >= g - 1e-12).sum()) / (1 + R))
            res["rand_months_median_end_2000"] = float(2000 * np.exp(np.median(rm)))
    return res
