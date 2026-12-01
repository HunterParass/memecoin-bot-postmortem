"""The engine: price panel, total-return index with dividends, costs, trades, the seasoned null and the bootstrap."""
import json
import os

import numpy as np

from common import raw

# ---------- costs (plan section 4) ----------


def side_cost(cap, move, mult=1.0):
    """Per-side cost: 0.10% / 0.20% / 0.30% by size (>= $2B, $300M-$2B, below or unknown), + 0.05% slippage,
    all doubled on a day the stock moved more than 4%. mult = the stress multiplier."""
    cap = np.asarray(cap, dtype=float)
    base = np.where(cap >= 2e9, 0.001, np.where(cap >= 3e8, 0.002, 0.003))
    c = base + 0.0005
    c = np.where(np.abs(np.asarray(move, dtype=float)) > 0.04, 2 * c, c)
    return c * mult


# ---------- panel ----------


class Panel:
    """Split-adjusted closes on SPY's trading days (carried forward), with a dividend-inclusive total-return index."""

    def __init__(self):
        z = np.load(raw("work", "panel.npz"))
        self.close = z["close"]
        self.cal = z["cal"]
        self.syms = [str(s) for s in z["syms"]]
        self.col = {s: j for j, s in enumerate(self.syms)}
        self.first = z["first"]
        self.last = z["last"]
        self.open1 = z["open1"]
        self.T = len(self.cal)
        self.tr = {}
        self.div_stats = {"payments": 0, "dropped_over_15pct": 0, "dropped_list": []}

    def day(self, yyyymmdd):
        """Index of the first trading day on or after a date (int YYYYMMDD)."""
        return int(np.searchsorted(self.cal, yyyymmdd))

    def load_dividends(self):
        self.divs = {}
        p = raw("dividends", "dividends.jsonl")
        if os.path.exists(p):
            for x in open(p):
                d = json.loads(x)
                self.divs[d["symbol"]] = d["divs"]
        # amendment 9: Nasdaq gives no dividend history for symbols listed elsewhere; SPY, IPO and IWM (NYSE Arca)
        # take theirs from Yahoo's chart reply (ex-dates and cash amounts; these ETFs never split)
        from datetime import datetime, timezone
        for s in ("SPY", "IPO", "IWM"):
            q = raw("yahoo", f"{s}.json")
            if os.path.exists(q) and not self.divs.get(s):
                res = json.load(open(q))["chart"]["result"][0]
                ev = (res.get("events") or {}).get("dividends") or {}
                self.divs[s] = [[datetime.fromtimestamp(int(v["date"]), tz=timezone.utc).strftime("%Y-%m-%d"),
                                 float(v["amount"]), "Cash", "USD"] for v in ev.values()]

    def total_return(self, sym):
        """TR[t] / TR[t-1] = close[t] / close[t-1] + dividend / close[t-1] on ex-dates (reinvested)."""
        if sym in self.tr:
            return self.tr[sym]
        c = self.close[:, self.col[sym]].astype(np.float64)
        g = np.ones(self.T)
        g[1:] = c[1:] / c[:-1]
        g[~np.isfinite(g)] = 1.0
        for ex, amt, typ, cur in self.divs.get(sym, []):
            if typ not in (None, "Cash") or (cur not in (None, "USD")):
                continue
            t = self.day(int(ex.replace("-", "")))
            if t <= 0 or t >= self.T or self.cal[t] != int(ex.replace("-", "")) or not np.isfinite(c[t - 1]):
                continue
            y = amt / c[t - 1]
            self.div_stats["payments"] += 1
            if y > 0.15:
                self.div_stats["dropped_over_15pct"] += 1
                if len(self.div_stats["dropped_list"]) < 40:
                    self.div_stats["dropped_list"].append([sym, ex, amt])
                continue
            g[t] += y
        tr = np.cumprod(g)
        tr[~np.isfinite(c)] = np.nan
        self.tr[sym] = tr
        return tr

    def move(self, sym, t):
        c = self.close[:, self.col[sym]]
        if t <= 0:
            return 0.0
        a, b = c[t - 1], c[t]
        return float(b / a - 1) if np.isfinite(a) and np.isfinite(b) and a > 0 else 0.0


def trade_net(P, sym, e, x, cap_e, cap_x, move_e=None, mult=1.0):
    """Net return of buying at the close of day e and selling at the close of day x, with costs on both sides."""
    tr = P.total_return(sym)
    g = tr[x] / tr[e] - 1
    me = P.move(sym, e) if move_e is None else move_e
    ce = side_cost(cap_e, me, mult)
    cx = side_cost(cap_x, P.move(sym, x), mult)
    return float((1 + g) * (1 - ce) * (1 - cx) - 1), float(g)


# ---------- the seasoned pool and the null ----------


class Pool:
    """Today's screener stocks (pool.csv) placed in the panel, with size on any day = today's cap x price ratio."""

    def __init__(self, P, pool_rows, only=None):
        rows = [r for r in pool_rows if r["symbol"] in P.col and (only is None or r["symbol"] in only)]
        self.sym = [r["symbol"] for r in rows]
        self.j = np.array([P.col[s] for s in self.sym])
        self.sector = np.array([r["sector"] for r in rows])
        self.mcap = np.array([float(r["mcap"]) for r in rows])
        c = P.close[:, self.j]
        lastc = c[-1]
        self.scale = self.mcap / lastc  # cap on day t = scale * close[t]
        self.first = P.first[self.j]
        self.P = P

    def candidates(self, t, sector):
        c = self.P.close[t, self.j]
        d = int(self.P.cal[t])
        seasoned = (self.first <= d - 30000) | (self.first <= 20070110)
        ok = seasoned & np.isfinite(c) & (c >= 1.0) & np.isfinite(self.scale) & (self.scale > 0)
        cap = self.scale * c
        same = ok & (self.sector == sector)
        return ok, same, cap

    def nearest(self, t, sector, cap0, exclude=(), k=10):
        """The k pool stocks in the same sector with the nearest log size on day t (plan section 6)."""
        ok, same, cap = self.candidates(t, sector)
        for s in exclude:
            m = np.array([x == s for x in self.sym])
            ok &= ~m
            same &= ~m
        how = "sector"
        cand = np.where(same)[0]
        if len(cand) < 3:
            cand = np.where(ok)[0]
            how = "whole-pool"
        if not np.isfinite(cap0) or cap0 <= 0 or len(cand) == 0:
            return [], how
        dist = np.abs(np.log(cap[cand]) - np.log(cap0))
        pick = cand[np.argsort(dist, kind="stable")[:k]]
        return [int(i) for i in pick], how


# ---------- bootstrap over months ----------


def month_of(cal_int):
    y = np.asarray(cal_int) // 10000
    m = (np.asarray(cal_int) // 100) % 100
    return y * 12 + m - 1


def boot_p(month_of_trade, x, month_lo, month_hi, rng, B=10000, block=3):
    """P = share of moving-block resamples of calendar months whose mean (over trades) is 0 or below.

    Months from month_lo to month_hi inclusive are resampled, months without trades included.
    Returns (mean, P, 5th and 95th percentile of the resampled means).
    """
    month_of_trade = np.asarray(month_of_trade)
    x = np.asarray(x, dtype=float)
    ok = np.isfinite(x)
    m = month_of_trade[ok] - month_lo
    x = x[ok]
    M = month_hi - month_lo + 1
    if len(x) == 0:
        return np.nan, np.nan, np.nan, np.nan
    block = max(1, min(block, M))
    S = np.bincount(m, weights=x, minlength=M)
    C = np.bincount(m, minlength=M).astype(float)
    nb = int(np.ceil(M / block))
    starts = rng.integers(0, M - block + 1, size=(B, nb))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]).reshape(B, -1)[:, :M]
    s, c = S[idx].sum(1), C[idx].sum(1)
    stat = np.where(c > 0, s / np.maximum(c, 1), 0.0)
    return float(x.mean()), float((stat <= 0).mean()), float(np.percentile(stat, 5)), float(np.percentile(stat, 95))
