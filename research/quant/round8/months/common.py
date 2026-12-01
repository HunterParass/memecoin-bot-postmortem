"""Shared loaders and the month-rule engine for the month-of-year study (see PLAN.md).

Everything works on log returns: a rule's daily (or monthly) net log return is the asset's when "in", the T-bill's
when "out", plus log(1 - cost) on every switch (the portfolio starts in cash, so the first purchase is a switch).
"""
import glob
import hashlib
import json
import math
import os
import zipfile
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

COST = {"crypto": 0.0015, "spy": 0.0003}  # a side: fee + slippage (PLAN section 4)
NY = ZoneInfo("America/New_York")
SCRATCH = "/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r8months"
HERE = os.path.dirname(os.path.abspath(__file__))


# ---------------------------------------------------------------- loaders (raw files -> pandas)

def load_binance(sym, root=SCRATCH):
    """Daily closes (UTC day of the candle's open time) from the monthly and daily 1d zips."""
    rows = {}
    for f in sorted(glob.glob(os.path.join(root, "binance", f"{sym}-1d-*.zip"))):
        with zipfile.ZipFile(f) as z:
            for n in z.namelist():
                for line in z.read(n).decode().splitlines():
                    p = line.split(",")
                    if not p[0].strip().isdigit():
                        continue  # a header row
                    t = int(p[0])
                    t = t / 1e3 if t < 1e14 else t / 1e6  # milliseconds before 2025, microseconds after
                    d = datetime.fromtimestamp(t, timezone.utc).date()
                    rows[pd.Timestamp(d)] = float(p[4])
    return pd.Series(rows).sort_index()


def load_cm(asset, root=SCRATCH):
    """Coin Metrics PriceUSD: the price at 00:00 UTC ending the stamped day (the same instant as Binance's close)."""
    data = json.load(open(os.path.join(root, "coinmetrics", f"{asset}.json")))
    s = pd.Series({pd.Timestamp(r["time"][:10]): float(r["PriceUSD"]) for r in data if r.get("PriceUSD")})
    return s.sort_index()


def _french_rows(name, root=SCRATCH):
    with zipfile.ZipFile(os.path.join(root, "french", name)) as z:
        text = z.read(z.namelist()[0]).decode("latin1")
    out = []
    for line in text.splitlines():
        p = [x.strip() for x in line.split(",")]
        if p and p[0].isdigit() and len(p) >= 5:
            out.append(p)
        elif out and "Annual" in line:
            break  # the monthly file's annual block follows
    return out


def load_french_monthly(root=SCRATCH):
    """Ken French monthly: mkt = Mkt-RF + RF (the US market's total return), rf = RF (1-month T-bill), as fractions."""
    rows = _french_rows("F-F_Research_Data_Factors_CSV.zip", root)
    idx = pd.PeriodIndex([f"{r[0][:4]}-{r[0][4:6]}" for r in rows], freq="M")
    mkt = np.array([float(r[1]) + float(r[4]) for r in rows]) / 100
    rf = np.array([float(r[4]) for r in rows]) / 100
    return pd.DataFrame({"mkt": mkt, "rf": rf}, index=idx)


def load_french_daily(root=SCRATCH):
    rows = _french_rows("F-F_Research_Data_Factors_daily_CSV.zip", root)
    idx = pd.DatetimeIndex([pd.Timestamp(r[0]) for r in rows])
    mkt = np.array([float(r[1]) + float(r[4]) for r in rows]) / 100
    rf = np.array([float(r[4]) for r in rows]) / 100
    return pd.DataFrame({"mkt": mkt, "rf": rf}, index=idx)


def load_yahoo_spy(root=SCRATCH):
    """SPY daily close/open (split-adjusted, not dividend-adjusted), adjclose, and dividends on their ex-dates."""
    d = json.load(open(os.path.join(root, "yahoo", "SPY.json")))["chart"]["result"][0]
    q = d["indicators"]["quote"][0]
    dates = [pd.Timestamp(datetime.fromtimestamp(t, NY).date()) for t in d["timestamp"]]
    df = pd.DataFrame({"close": q["close"], "open": q["open"],
                       "adjclose": d["indicators"]["adjclose"][0]["adjclose"]}, index=pd.DatetimeIndex(dates))
    df = df[~df.index.duplicated(keep="last")]
    div = pd.Series(0.0, index=df.index)
    for v in d.get("events", {}).get("dividends", {}).values():
        day = pd.Timestamp(datetime.fromtimestamp(v["date"], NY).date())
        if day in div.index:
            div[day] += float(v["amount"])
    df["div"] = div
    return df.dropna(subset=["close"])


def load_nasdaq_spy(root=SCRATCH):
    d = json.load(open(os.path.join(root, "nasdaq", "spy_hist.json")))
    rows = d["data"]["tradesTable"]["rows"]
    s = pd.Series({pd.Timestamp(datetime.strptime(r["date"], "%m/%d/%Y")): float(r["close"].replace("$", "")
                                                                                    .replace(",", ""))
                   for r in rows})
    return s.sort_index()


def load_stockanalysis_spy(root=SCRATCH):
    d = json.load(open(os.path.join(root, "stockanalysis", "spy_10y.json")))["data"]
    return pd.DataFrame({"close": [float(r["c"]) for r in d], "adj": [float(r["a"]) for r in d]},
                        index=pd.DatetimeIndex([pd.Timestamp(r["t"]) for r in d])).sort_index()


def load_treasury(root=SCRATCH):
    """The 4-week bill's coupon-equivalent rate (% a year), daily."""
    out = {}
    for f in sorted(glob.glob(os.path.join(root, "treasury", "bills_*.csv"))):
        df = pd.read_csv(f)
        col = [c for c in df.columns if c.strip().upper() == "4 WEEKS COUPON EQUIVALENT"][0]
        for dt, v in zip(df["Date"], df[col]):
            if pd.notna(v):
                out[pd.Timestamp(datetime.strptime(dt, "%m/%d/%Y"))] = float(v)
    return pd.Series(out).sort_index()


# ---------------------------------------------------------------- series

def rf_monthly(french_m, treas, months):
    """Cash per month: Ken French RF; after its last month, the 4-week coupon-equivalent rate on the previous
    month's last business day / 12 (PLAN section 2)."""
    out = {}
    for m in months:
        if m in french_m.index:
            out[m] = french_m.loc[m, "rf"]
        else:
            prev_end = (m - 1).to_timestamp(how="end")
            t = treas[treas.index <= prev_end]
            if t.empty:
                raise SystemExit(f"no T-bill rate for {m}")
            out[m] = t.iloc[-1] / 100 / 12
    return pd.Series(out)


def daily_asset(close=None, tr=None, rf_m=None, start=None, end=None):
    """Build the daily arrays a rule runs on, for days in [start, end] (dates of the returns).
    close: daily closes (crypto; return = close / previous available close - 1), or tr: daily total returns (SPY).
    rf_m: monthly cash returns (PeriodIndex); spread geometrically over the month's days present in the data."""
    if tr is None:
        tr = close / close.shift(1) - 1
    tr = tr.dropna()
    tr = tr[(tr.index >= pd.Timestamp(start)) & (tr.index <= pd.Timestamp(end))]
    months = tr.index.to_period("M")
    k = pd.Series(1, index=tr.index).groupby(months).transform("sum").to_numpy()
    rfm = rf_m.reindex(months).to_numpy()
    if np.isnan(rfm).any():
        raise SystemExit("missing cash rate for a month")
    lrf = np.log1p(rfm) / k
    mid = np.unique(months.asi8, return_inverse=True)[1]
    starts = np.flatnonzero(np.r_[True, mid[1:] != mid[:-1]])
    return {"dates": tr.index, "lr": np.log1p(tr.to_numpy()), "lrf": lrf, "months": months[starts],
            "starts": starts, "mid": mid}


def monthly_view(a):
    """The same asset on the month grid (one step per month)."""
    lr = np.add.reduceat(a["lr"], a["starts"])
    lrf = np.add.reduceat(a["lrf"], a["starts"])
    n = len(lr)
    return {"dates": a["months"].to_timestamp(how="end"), "lr": lr, "lrf": lrf, "months": a["months"],
            "starts": np.arange(n), "mid": np.arange(n)}


def from_monthly(r, rf):
    """A monthly series (e.g. Ken French) as an asset on the month grid."""
    n = len(r)
    return {"dates": r.index.to_timestamp(how="end"), "lr": np.log1p(r.to_numpy()), "lrf": np.log1p(rf.to_numpy()),
            "months": r.index, "starts": np.arange(n), "mid": np.arange(n)}


# ---------------------------------------------------------------- rules

def month_mask(a, in_months):
    """Daily (or monthly) mask: in when the step's calendar month is one of in_months (1-12)."""
    cal = np.asarray(a["months"].month)[a["mid"]]
    return np.isin(cal, list(in_months))


def yearend_mask(a):
    """T5: hold the returns of December's last 5 trading days and of every January trading day (bought at the close
    of December's 6th-to-last trading day, sold at January's last close)."""
    d = a["dates"]
    m = np.zeros(len(d), bool)
    m[np.asarray(d.month) == 1] = True
    dec = pd.Series(np.arange(len(d)), index=d)[np.asarray(d.month) == 12]
    for _, pos in dec.groupby(dec.index.year):
        p = pos.to_numpy()
        if is_complete_december(d, p):
            m[p[-5:]] = True
    return m


def santa_mask(a):
    """Hirsch's 7 days alone: December's last 5 trading days and January's first 2."""
    d = a["dates"]
    m = np.zeros(len(d), bool)
    s = pd.Series(np.arange(len(d)), index=d)
    for (y, mo), pos in s.groupby([d.year, d.month]):
        p = pos.to_numpy()
        if mo == 12 and is_complete_december(d, p):
            m[p[-5:]] = True
        if mo == 1 and len(p) >= 2 and d[p[0]].day <= 5:
            m[p[:2]] = True
    return m


def is_complete_december(d, p):
    # The data must run past December's end (else "the last 5 days" aren't known yet).
    return d[p[-1]].day >= 24 and p[-1] + 1 < len(d)


def simulate(a, mask, cost):
    """Net log return per month and the switch count. mask: (n,) or (B, n) bool over a's steps."""
    m = np.asarray(mask, bool)
    prev = np.concatenate([np.zeros(m.shape[:-1] + (1,), bool), m[..., :-1]], axis=-1)
    sw = m != prev
    cash = a.get("lcash", a["lrf"])  # what idle money earns (T-bills; 0 in the crypto sensitivity)
    x = np.where(m, a["lr"], cash) + sw * math.log1p(-cost)
    return np.add.reduceat(x, a["starts"], axis=-1), sw.sum(-1), x


def runs(mask):
    """(start, length) of each stretch of True."""
    m = np.r_[False, np.asarray(mask, bool), False].astype(int)
    d = np.diff(m)
    s, e = np.flatnonzero(d == 1), np.flatnonzero(d == -1)
    return list(zip(s.tolist(), (e - s).tolist()))


def random_masks(n, lengths, count, rng):
    """Random placements of the rule's stretches: the same lengths, random order, non-overlapping and not touching
    (at least one 'out' step between two stretches), the out time split uniformly over all such splits."""
    k = len(lengths)
    out = n - sum(lengths)
    free = out - (k - 1)
    if free < 0:
        raise ValueError("stretches don't fit")
    masks = np.zeros((count, n), bool)
    lengths = np.asarray(lengths)
    for b in range(count):
        order = rng.permutation(lengths)
        bars = np.sort(rng.choice(free + k, size=k, replace=False))
        g = np.diff(np.r_[-1, bars, free + k]) - 1
        g[1:k] += 1
        pos = 0
        for j in range(k):
            pos += g[j]
            masks[b, pos:pos + order[j]] = True
            pos += order[j]
    return masks


# ---------------------------------------------------------------- statistics

def cagr(lm):
    lm = np.asarray(lm)
    return np.expm1(lm.sum(-1) * 12 / lm.shape[-1])


def sharpe(lm, lrf):
    ex = np.expm1(np.asarray(lm)) - np.expm1(np.asarray(lrf))
    sd = ex.std(-1, ddof=1)
    return np.where(sd > 0, ex.mean(-1) / np.where(sd > 0, sd, 1) * math.sqrt(12), 0.0)


def max_drawdown(x):
    eq = np.exp(np.r_[0.0, np.cumsum(x)])
    return float((eq / np.maximum.accumulate(eq) - 1).min())


def block_indices(n, block, count, rng):
    nb = -(-n // block)
    st = rng.integers(0, n, size=(count, nb))
    return ((st[..., None] + np.arange(block)) % n).reshape(count, nb * block)[:, :n]


def group_indices(labels, count, rng):
    """Resample whole groups (e.g. rule-years) with replacement; returns a list of index arrays."""
    groups = [np.flatnonzero(labels == g) for g in pd.unique(labels)]
    pick = rng.integers(0, len(groups), size=(count, len(groups)))
    return [np.concatenate([groups[j] for j in row]) for row in pick]


def bootstrap_p(rule_lm, hold_lm, lrf_m, count=10000, block=12, seed=1, labels=None):
    """Paired circular block bootstrap (or whole groups when labels is given); one-sided, centred P for
    rule - hold on CAGR and on Sharpe: P = (1 + #{d* - d >= d}) / (count + 1)."""
    rng = np.random.default_rng(seed)
    d_ret = float(cagr(rule_lm) - cagr(hold_lm))
    d_sh = float(sharpe(rule_lm, lrf_m) - sharpe(hold_lm, lrf_m))
    if labels is None:
        idx = block_indices(len(rule_lm), block, count, rng)
        r, h, f = rule_lm[idx], hold_lm[idx], lrf_m[idx]
        bret = cagr(r) - cagr(h)
        bsh = sharpe(r, f) - sharpe(h, f)
    else:
        bret, bsh = np.empty(count), np.empty(count)
        for i, ix in enumerate(group_indices(np.asarray(labels), count, rng)):
            bret[i] = cagr(rule_lm[ix]) - cagr(hold_lm[ix])
            bsh[i] = sharpe(rule_lm[ix], lrf_m[ix]) - sharpe(hold_lm[ix], lrf_m[ix])
    p_ret = (1 + np.sum(bret - d_ret >= d_ret)) / (count + 1)
    p_sh = (1 + np.sum(bsh - d_sh >= d_sh)) / (count + 1)
    return {"d_cagr": d_ret, "d_sharpe": d_sh, "p_ret": float(p_ret), "p_sharpe": float(p_sh),
            "share_boot_rule_ahead_cagr": float(np.mean(bret > 0)),
            "share_boot_rule_ahead_sharpe": float(np.mean(bsh > 0))}


def random_null(a, mask, cost, count=10000, seed=2, chunk=1000):
    """P_rand: the share of random placements of the rule's own stretches with a net total return >= the rule's,
    (1 + #) / (count + 1); also the share with a Sharpe >= the rule's and the random paths' median total."""
    rng = np.random.default_rng(seed)
    lm, _, _ = simulate(a, mask, cost)
    tot, sh = float(lm.sum()), float(sharpe(lm, np.add.reduceat(a["lrf"], a["starts"])))
    lrf_m = np.add.reduceat(a["lrf"], a["starts"])
    lengths = [ln for _, ln in runs(mask)]
    tots, shs = [], []
    done = 0
    while done < count:
        c = min(chunk, count - done)
        rm = random_masks(len(a["lr"]), lengths, c, rng)
        rlm, _, _ = simulate(a, rm, cost)
        tots.append(rlm.sum(-1))
        shs.append(sharpe(rlm, np.broadcast_to(lrf_m, rlm.shape)))
        done += c
    tots, shs = np.concatenate(tots), np.concatenate(shs)
    return {"p_rand": float((1 + np.sum(tots >= tot - 1e-12)) / (count + 1)),
            "share_rand_sharpe_ge": float(np.mean(shs >= sh - 1e-12)),
            "rand_median_total": float(np.expm1(np.median(tots))), "stretches": len(lengths)}


def summary(a, mask, cost, start_value=2000.0):
    lm, sw, x = simulate(a, mask, cost)
    lrf_m = np.add.reduceat(a["lrf"], a["starts"])
    m = np.asarray(mask, bool)
    before = start_value * np.exp(np.r_[0.0, np.cumsum(x)[:-1]])
    prev = np.r_[False, m[:-1]]
    cost_dollars = float((before * (m != prev)).sum() * cost)
    return {"months": int(len(lm)), "cagr": float(cagr(lm)), "total": float(np.expm1(lm.sum())),
            "cost_dollars": cost_dollars,
            "end_value": float(start_value * math.exp(lm.sum())), "sharpe": float(sharpe(lm, lrf_m)),
            "max_dd": max_drawdown(x), "time_in_cash": float(1 - m.mean()), "switches": int(sw),
            "vol": float(np.expm1(lm).std(ddof=1) * math.sqrt(12))}


def calendar_table(r):
    """Per calendar month: years, mean, median, share up, mean log (r: monthly simple returns, PeriodIndex)."""
    out = {}
    for mo in range(1, 13):
        x = r[r.index.month == mo].dropna()
        out[mo] = {"n": int(len(x)), "mean": float(x.mean()) if len(x) else None,
                   "median": float(x.median()) if len(x) else None,
                   "share_up": float((x > 0).mean()) if len(x) else None,
                   "mean_log": float(np.log1p(x).mean()) if len(x) else None,
                   "first": str(x.index[0]) if len(x) else None, "last": str(x.index[-1]) if len(x) else None}
    return out


def month_end_returns(close):
    """Monthly returns from month-end closes (the last available close of each calendar month)."""
    me = close.groupby(close.index.to_period("M")).last()
    return (me / me.shift(1) - 1).dropna()


def code_hash(files):
    h = hashlib.sha256()
    for f in files:
        h.update(open(os.path.join(HERE, f), "rb").read())
    return h.hexdigest()[:16]


def dump(obj, name):
    with open(os.path.join(HERE, name), "w") as f:
        json.dump(obj, f, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))

