"""Shared helpers: Yahoo histories, total return, the T-bill rate, monthly returns, statistics, the block bootstrap."""
import datetime as dt
import json
import math
import os

import numpy as np

SCRATCH = "/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r8mergerarb"
END = dt.date(2026, 11, 27)  # the last close used everywhere
SEED = 20261130
BLOCK = 6
NBOOT = 10_000


def load_yahoo(path):
    """Daily rows from a raw Yahoo chart JSON: dict date -> (close, adjclose, dividend), plus the split list.
    close is Yahoo's split-adjusted close; None when Yahoo has no history."""
    j = json.load(open(path))["chart"]
    if not j.get("result"):
        return None
    r = j["result"][0]
    ts = r.get("timestamp") or []
    if not ts:
        return None
    off = r["meta"].get("gmtoffset", 0)
    q = r["indicators"]["quote"][0]["close"]
    adj = (r["indicators"].get("adjclose") or [{}])[0].get("adjclose") or [None] * len(ts)
    days = {}
    for t, c, a in zip(ts, q, adj):
        if c is None or not math.isfinite(c) or c <= 0:
            continue
        d = dt.datetime.utcfromtimestamp(t + off).date()
        if d > END:
            continue
        days[d] = [c, a, 0.0]
    ev = r.get("events") or {}
    for v in (ev.get("dividends") or {}).values():
        d = dt.datetime.utcfromtimestamp(v["date"] + off).date()
        if d in days:
            days[d][2] += v["amount"]
    splits = []
    for v in (ev.get("splits") or {}).values():
        d = dt.datetime.utcfromtimestamp(v["date"] + off).date()
        splits.append((d, v["numerator"], v["denominator"]))
    dates = sorted(days)
    return {"dates": dates, "close": np.array([days[d][0] for d in dates]),
            "adj": np.array([days[d][1] if days[d][1] is not None else np.nan for d in dates]),
            "div": np.array([days[d][2] for d in dates]), "splits": sorted(splits)}


def yahoo(folder, ticker):
    p = os.path.join(SCRATCH, folder, ticker.replace("^", "_").replace("/", "_") + ".json")
    return load_yahoo(p) if os.path.exists(p) else None


def total_return_index(s):
    """Daily total-return index (close + dividend paid that day over the previous close)."""
    c, dv = s["close"], s["div"]
    r = np.ones(len(c))
    r[1:] = (c[1:] + dv[1:]) / c[:-1]
    return np.cumprod(r)


def tbill_daily(irx):
    """dict date -> one trading day's T-bill return from ^IRX (yield in percent / 252), carried forward."""
    return {d: c / 100 / 252 for d, c in zip(irx["dates"], irx["close"])}


def cash_index(dates, rf):
    """Cash (T-bill) index on the given trading dates, using the latest known ^IRX value for each day."""
    out = np.ones(len(dates))
    keys = sorted(rf)
    j, last = 0, rf[keys[0]]
    for i in range(1, len(dates)):
        while j < len(keys) and keys[j] <= dates[i - 1]:
            last = rf[keys[j]]
            j += 1
        out[i] = out[i - 1] * (1 + last)
    return out


def month_ends(dates):
    """Indexes of the last trading day of each calendar month."""
    idx = []
    for i, d in enumerate(dates):
        if i + 1 == len(dates) or dates[i + 1].month != d.month:
            idx.append(i)
    return idx


def monthly(dates, index, first=None, last=None):
    """List of (yyyy-mm, return) over whole calendar months from an index on daily dates."""
    me = month_ends(dates)
    out = []
    for a, b in zip(me[:-1], me[1:]):
        m = dates[b]
        key = f"{m.year}-{m.month:02d}"
        if first and key < first or last and key > last:
            continue
        out.append((key, index[b] / index[a] - 1))
    return out


def stats(r, rf, bench=None):
    """Monthly return list r and T-bill list rf (same months) -> summary statistics (fractions)."""
    r, rf = np.asarray(r), np.asarray(rf)
    n = len(r)
    grow = np.prod(1 + r)
    cagr = grow ** (12 / n) - 1
    ex = r - rf
    vol = r.std(ddof=1) * math.sqrt(12)
    sharpe = ex.mean() / ex.std(ddof=1) * math.sqrt(12) if ex.std(ddof=1) > 0 else float("nan")
    path = np.cumprod(1 + r)
    dd = (path / np.maximum.accumulate(np.concatenate([[1.0], path]))[1:] - 1).min()
    out = {"months": n, "cagr": cagr, "growth": grow, "excess_mean_month": ex.mean(),
           "excess_per_year": (np.prod(1 + r) ** (12 / n)) - (np.prod(1 + rf) ** (12 / n)),
           "vol": vol, "sharpe": sharpe, "worst_month": r.min(), "worst_dd_monthly": dd,
           "share_months_up": float((r > 0).mean()), "share_months_beat_tbill": float((ex > 0).mean())}
    if bench is not None:
        b = np.asarray(bench)
        out["beta"] = float(np.cov(r, b)[0, 1] / b.var(ddof=1))
        out["corr"] = float(np.corrcoef(r, b)[0, 1])
    return out


def max_drawdown(index):
    """Worst fall from a peak, on a daily index."""
    peak = np.maximum.accumulate(index)
    i = int(np.argmin(index / peak))
    return float(index[i] / peak[i] - 1), i


def block_boot_p(x, seed=SEED, block=BLOCK, nboot=NBOOT):
    """One-sided P that the mean of x is above zero: circular block bootstrap centred on the observed mean."""
    x = np.asarray(x, float)
    n = len(x)
    d = x.mean()
    rng = np.random.default_rng(seed)
    nb = math.ceil(n / block)
    starts = rng.integers(0, n, size=(nboot, nb))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]).reshape(nboot, -1)[:, :n] % n
    means = x[idx].mean(axis=1)
    return (1 + int(np.sum(means - d >= d))) / (nboot + 1)
