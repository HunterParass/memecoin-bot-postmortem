"""Shared pieces: loading the converted Binance arrays, daily bars, ticks, the C simulators, the daily-rule bots,
the benchmarks and the block bootstrap. See PLAN.md for every definition."""
import ctypes
import datetime as dt
import glob
import os
import subprocess

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SCRATCH = "/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r6bots"
ARRAYS = os.environ.get("R6BOTS_ARRAYS", os.path.join(SCRATCH, "binance_spot_arrays"))
COINS = ("BTC", "ETH", "SOL")
INVEST = 1000.0
FEE = 0.001  # Binance VIP 0, maker and taker
DAY = 1440  # minutes
WEEK = 7 * DAY


def minute_of(date):
    return (date - dt.date(1970, 1, 1)).days * DAY


def date_of(minute):
    return dt.date(1970, 1, 1) + dt.timedelta(days=int(minute // DAY))


TRAIN_FIRST = {"BTC": dt.date(2020, 1, 6), "ETH": dt.date(2020, 1, 6), "SOL": dt.date(2021, 2, 8)}
TRAIN_LAST = dt.date(2024, 11, 25)
TRAIN_CUTOFF = minute_of(dt.date(2024, 12, 2))
TEST_FIRST = dt.date(2024, 12, 2)
TEST_LAST = dt.date(2026, 11, 23)


def mondays(first, last):
    out, d = [], first
    while d <= last:
        out.append(d)
        d += dt.timedelta(days=7)
    return out


# ---------------------------------------------------------------- data


def _tick(prices):
    u = np.unique(np.round(prices[np.isfinite(prices)], 8))
    d = np.diff(u)
    d = d[d > 5e-9]
    return float(np.round(d.min(), 8)) if len(d) else 1e-8


class Coin:
    """1-minute bars (ts in minutes, o h l c, tick per bar) and daily bars (day number, o h l c)."""

    def __init__(self, coin):
        sym = coin + "USDT"
        files = sorted(glob.glob(os.path.join(ARRAYS, f"{sym}-1m-*.npz")))
        parts = {k: [] for k in ("ts", "o", "h", "l", "c", "tk")}
        for f in files:
            z = np.load(f)
            n = len(z["ts"])
            for k in ("ts", "o", "h", "l", "c"):
                parts[k].append(z[k])
            parts["tk"].append(np.full(n, _tick(np.concatenate([z["o"], z["h"], z["l"], z["c"]]))))
        a = {k: np.concatenate(v) for k, v in parts.items()}
        order = np.argsort(a["ts"], kind="stable")
        a = {k: v[order] for k, v in a.items()}
        keep = np.concatenate([[True], np.diff(a["ts"]) > 0])  # drop duplicate minutes, if any
        self.dup = int((~keep).sum())
        a = {k: np.ascontiguousarray(v[keep]) for k, v in a.items()}
        self.coin, self.sym = coin, sym
        self.ts, self.o, self.h, self.l, self.c, self.tk = a["ts"], a["o"], a["h"], a["l"], a["c"], a["tk"]
        self.end = int(self.ts[-1]) + 1  # data end (minute after the last bar)
        # daily bars from the minutes
        day = self.ts // DAY
        starts = np.concatenate([[0], np.nonzero(np.diff(day))[0] + 1])
        ends = np.concatenate([starts[1:], [len(day)]])
        dd = day[starts]
        do = self.o[starts]
        dh = np.maximum.reduceat(self.h, starts)
        dl = np.minimum.reduceat(self.l, starts)
        dc = self.c[ends - 1]
        # earlier daily bars from the 1-day files (BTC, ETH before Dec 2019)
        old = sorted(glob.glob(os.path.join(ARRAYS, f"{sym}-1d-*.npz")))
        if old:
            z = [np.load(f) for f in old]
            od = np.concatenate([x["ts"] for x in z]) // DAY
            m = od < dd[0]
            dd = np.concatenate([od[m], dd])
            do = np.concatenate([np.concatenate([x["o"] for x in z])[m], do])
            dh = np.concatenate([np.concatenate([x["h"] for x in z])[m], dh])
            dl = np.concatenate([np.concatenate([x["l"] for x in z])[m], dl])
            dc = np.concatenate([np.concatenate([x["c"] for x in z])[m], dc])
        self.dd, self.do, self.dh, self.dl, self.dc = dd, do, dh, dl, dc

    def idx(self, minute):
        return int(np.searchsorted(self.ts, minute))

    def didx(self, daynum):
        return int(np.searchsorted(self.dd, daynum))


# ---------------------------------------------------------------- C simulators

_lib = None


def lib():
    global _lib
    if _lib is None:
        so = os.path.join(SCRATCH, "sim.so")
        src = os.path.join(HERE, "sim.c")
        if not os.path.exists(so) or os.path.getmtime(so) < os.path.getmtime(src):
            os.makedirs(SCRATCH, exist_ok=True)
            subprocess.check_call(["gcc", "-O2", "-shared", "-fPIC", "-o", so, src, "-lm"])
        L = ctypes.CDLL(so)
        dp, lg, ip, db = ctypes.POINTER(ctypes.c_double), ctypes.c_long, ctypes.c_int, ctypes.c_double
        L.grid_run.argtypes = [dp] * 5 + [lg, lg, dp, ip, db, db, db, dp]
        L.inf_run.argtypes = [dp] * 5 + [lg, lg, db, db, db, db, db, dp]
        L.dca_run.argtypes = [dp] * 5 + [lg, lg, db, db, db, ip, db, db, db, dp]
        _lib = L
    return _lib


def _p(a):
    return a.ctypes.data_as(ctypes.POINTER(ctypes.c_double))


def _bars(C):
    return [_p(C.o), _p(C.h), _p(C.l), _p(C.c), _p(C.tk)]


def run_grid(C, i0, i1, levels, fm=FEE, ft=FEE):
    out = np.zeros(10)
    lv = np.ascontiguousarray(levels, dtype=np.float64)
    lib().grid_run(*_bars(C), i0, i1, _p(lv), len(lv) - 1, INVEST, fm, ft, _p(out))
    return out


def run_inf(C, i0, i1, g, floor_frac, fm=FEE, ft=FEE):
    out = np.zeros(10)
    lib().inf_run(*_bars(C), i0, i1, g, floor_frac, INVEST, fm, ft, _p(out))
    return out


def run_dca(C, i0, i1, dev, vscale, tp, nso=6, fm=FEE, ft=FEE):
    out = np.zeros(10)
    lib().dca_run(*_bars(C), i0, i1, dev, vscale, tp, nso, INVEST, fm, ft, _p(out))
    return out


# ---------------------------------------------------------------- grid range (Binance AI parameters)


def ai_range(C, start_minute, n):
    """Binance's AI range: Bollinger bands (MA +- 3 SD, population SD) on the n daily closes before the start day,
    the average price of the last complete hour before the start, and the min/max/default range rules."""
    d0 = C.didx(start_minute // DAY)
    closes = C.dc[d0 - n:d0]
    if d0 - n < 0 or len(closes) < n:
        return None
    ma, sd = closes.mean(), closes.std()
    ub, lb = ma + 3 * sd, ma - 3 * sd
    a, b = C.idx(start_minute - 60), C.idx(start_minute)
    if b - a < 1:
        return None
    avg = (C.o[a] + C.h[a:b].max() + C.l[a:b].min() + C.c[b - 1]) / 4
    dr = (avg - ma) / ma
    r = n ** (1 / 3)
    lo_r, hi_r, def_r = 0.01 * r, 0.15 * r, 0.05 * r
    up = (1 + dr) * ub if lo_r < ub / avg - 1 <= hi_r else avg * (1 + def_r)
    lo = (1 + dr) * lb if lo_r < 1 - lb / avg <= hi_r else avg * (1 - def_r)
    return lo, up


def grid_levels(lo, up, step, kind):
    if kind == "geo":
        n = int(round(np.log(up / lo) / np.log(1 + step)))
        n = min(max(n, 2), 170)
        return lo * (up / lo) ** (np.arange(n + 1) / n)
    n = int(round((up - lo) / (step * (up + lo) / 2)))
    n = min(max(n, 2), 170)
    return lo + (up - lo) * np.arange(n + 1) / n


# ---------------------------------------------------------------- daily bots and benchmarks
# A run covers the days [d0, d1): bought at day d0's open, valued at day d1-1's close.


def hold(C, d0, d1, ft=FEE):
    return INVEST / (C.do[d0] * (1 + ft)) * C.dc[d1 - 1]


def mix5050(C, d0, d1, ft=FEE):
    coins = 0.5 * INVEST / (C.do[d0] * (1 + ft))
    cash, fees, trades = 0.5 * INVEST, 0.5 * INVEST * ft / (1 + ft), 1
    for d in range(d0 + 1, d1):
        p = C.do[d]
        v = cash + coins * p
        dq = v / 2 / p - coins
        if dq > 0:
            cash -= dq * p * (1 + ft)
        else:
            cash += -dq * p * (1 - ft)
        fees += abs(dq) * p * ft
        coins += dq
        trades += 1
    return cash + coins * C.dc[d1 - 1], fees, trades


def recurring(C, d0, d1, every=7, nbuys=13, ft=FEE):
    cash, coins, fees = INVEST, 0.0, 0.0
    per = INVEST / nbuys
    for j in range(nbuys):
        d = d0 + j * every
        if d >= d1:
            break
        coins += per / (C.do[d] * (1 + ft))
        cash -= per
        fees += per * ft / (1 + ft)
    return cash + coins * C.dc[d1 - 1], fees


def dip(C, d0, d1, x, hold_days, ft=FEE):
    """Buy with all the cash at the next open after a day that closed x or more below the previous close; sell at
    the open hold_days later."""
    cash, coins, fees, trades, exit_day, days_in = INVEST, 0.0, 0.0, 0, -1, 0
    for d in range(d0, d1):
        if coins > 0 and d == exit_day:
            fee = coins * C.do[d] * ft
            cash, coins, fees, trades = coins * C.do[d] - fee, 0.0, fees + fee, trades + 1
        if coins > 0:
            days_in += 1
        if coins == 0 and d + 1 < d1 and d >= 1 and C.dc[d] / C.dc[d - 1] - 1 <= -x:
            p = C.do[d + 1]
            coins = cash / (p * (1 + ft))
            fees += cash - cash / (1 + ft)
            cash, trades, exit_day = 0.0, trades + 1, d + 1 + hold_days
    return cash + coins * C.dc[d1 - 1], fees, trades, days_in


# ---------------------------------------------------------------- statistics


def block_boot_p(x, block=13, n=20000, seed=6):
    """One-sided P that the mean of x is > 0: moving-block bootstrap of the centred series."""
    x = np.asarray(x, dtype=float)
    m = len(x)
    if m < 2:
        return float("nan")
    rng = np.random.default_rng(seed)
    b = min(block, m)
    nb = int(np.ceil(m / b))
    starts = rng.integers(0, m - b + 1, size=(n, nb))
    idx = (starts[:, :, None] + np.arange(b)[None, None, :]).reshape(n, -1)[:, :m]
    xc = x - x.mean()
    means = xc[idx].mean(axis=1)
    return float((1 + (means >= x.mean()).sum()) / (n + 1))
