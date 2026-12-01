"""The study's computations (PLAN.md sections 2-8): coin panels on a regular grid, pattern detection, trades,
calendar-time portfolios, the random-entry null, the block bootstrap and the paper's KS / decile tests.

Everything takes a period (start, end dates, inclusive) and only uses bars up to its end.
"""
import numpy as np
import pandas as pd
from scipy import stats

import common as C
import patterns as P

FREQS = {"1d": pd.Timedelta(days=1), "4h": pd.Timedelta(hours=4)}
BARS_PER_DAY = {"1d": 1, "4h": 6}
REVERSAL = {"HS": -1, "IHS": 1, "DTOP": -1, "DBOT": 1}
BREAKOUT = ("BTOP", "BBOT", "TTOP", "TBOT", "RTOP", "RBOT")
TESTS = {
    "T1": {"name": "Head-and-shoulders family", "freq": "1d", "patterns": ("HS", "IHS")},
    "T2": {"name": "Double tops and bottoms", "freq": "1d", "patterns": ("DTOP", "DBOT")},
    "T3": {"name": "Triangle and rectangle breakouts", "freq": "1d", "patterns": ("TTOP", "TBOT", "RTOP", "RBOT")},
    "T4": {"name": "All ten patterns pooled", "freq": "1d", "patterns": tuple(P.PATTERNS)},
    "T5": {"name": "All ten patterns pooled, 4-hour", "freq": "4h", "patterns": tuple(P.PATTERNS)},
}


# ---------------------------------------------------------------- panels

def load_all_4h():
    """Every member's 4h bars, loaded once (both panels are built from them)."""
    out = {}
    for b in sorted(C.membership(C.load_universe())):
        df = C.load_4h(b)
        if df is not None:
            out[b] = df
    return out


class Panel:
    """Coins x bars on a regular grid (bar open times, UTC), up to `end` (inclusive date)."""

    def __init__(self, freq, end, data4h, h=P.H_FIXED):
        self.freq = freq
        self.uni = C.load_universe()
        spans = C.membership(self.uni)
        self.coins = sorted(spans)
        end_ts = pd.Timestamp(end, tz="UTC") + pd.Timedelta(days=1)
        start_ts = pd.Timestamp("2017-10-01", tz="UTC")
        self.grid = pd.date_range(start_ts, end_ts - FREQS[freq], freq=FREQS[freq])
        n, m = len(self.coins), len(self.grid)
        self.close = np.full((n, m), np.nan)
        self.adv = np.full((n, m), np.nan)        # average daily quote volume over the 30 days before the bar
        self.member = np.zeros((n, m), dtype=bool)
        self.filled = {}
        self.partial_days = {}
        for i, b in enumerate(self.coins):
            df4 = data4h.get(b)
            if df4 is None:
                continue
            df4 = df4[df4.index < end_ts]
            nf = 0
            for seg, n_fill in C.segments(df4, "4h"):
                nf += n_fill
                if freq == "4h":
                    bars = seg
                    adv = seg["qvol"].rolling(180, min_periods=1).sum().shift(1) / 30.0
                else:
                    d = C.to_daily(seg)
                    self.partial_days[b] = self.partial_days.get(b, 0) + int((d["n4h"] < 6).sum())
                    bars = d
                    adv = d["qvol"].rolling(30, min_periods=1).mean().shift(1)
                idx = self.grid.get_indexer(bars.index)
                ok = idx >= 0
                self.close[i, idx[ok]] = bars["close"].to_numpy()[ok]
                self.adv[i, idx[ok]] = adv.to_numpy()[ok]
            self.filled[b] = nf
            for s, e in spans[b]:
                self.member[i, (self.grid >= s) & (self.grid < e)] = True
        with np.errstate(invalid="ignore", divide="ignore"):
            self.ret = np.full((n, m), np.nan)
            self.ret[:, 1:] = self.close[:, 1:] / self.close[:, :-1] - 1.0
            self.logret = np.log1p(self.ret)
        self.h = h
        self._patterns = None

    def bar_index(self, date, side):
        """First bar of a date (side='start') or last bar of a date (side='end')."""
        t = pd.Timestamp(date, tz="UTC")
        if side == "start":
            return int(self.grid.searchsorted(t))
        return int(self.grid.searchsorted(t + pd.Timedelta(days=1))) - 1

    def runs(self, i):
        """Contiguous runs of non-missing closes of coin i: [(a, b_exclusive)]."""
        ok = ~np.isnan(self.close[i])
        d = np.diff(np.concatenate([[0], ok.astype(int), [0]]))
        return list(zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]))

    def patterns(self):
        """Every pattern of every coin (global bar indices), computed once on all data up to the panel's end."""
        if self._patterns is not None:
            return self._patterns
        out = []
        self.windows = 0
        self.ext_per_window = []
        for i in range(len(self.coins)):
            for a, b in self.runs(i):
                recs, st = P.detect(self.close[i, a:b], self.h)
                self.windows += st["windows"]
                if st["windows"]:
                    self.ext_per_window.append((st["windows"], st["extrema_per_window"]))
                for r in recs:
                    r = dict(r)
                    r["coin"] = i
                    r["seen"] += a
                    r["start"] += a
                    r["run_end"] = b
                    r["ext"] = [(e + a, p) for e, p in r["ext"]]
                    out.append(r)
        self._patterns = out
        return out


# ---------------------------------------------------------------- signals and trades

def signals(panel, pats, lo, hi):
    """Candidate entries (coin, entry_bar, direction, pattern) for patterns seen in [lo, hi] while the coin is a
    member. Reversal patterns enter at the seen bar; the others on a breakout within BREAKOUT_BARS bars."""
    out = []
    for r in panel.patterns():
        if r["pattern"] not in pats:
            continue
        i, s = r["coin"], r["seen"]
        if s < lo or s > hi or not panel.member[i, s]:
            continue
        if r["pattern"] in REVERSAL:
            out.append((i, s, REVERSAL[r["pattern"]], r["pattern"]))
            continue
        up, dn = P.boundary_lines(r)
        last = min(s + C.BREAKOUT_BARS, hi, r["run_end"] - 1)
        for j in range(s, last + 1):
            u, d = up(j), dn(j)
            if u <= d:
                break
            c = panel.close[i, j]
            if c > u:
                if panel.member[i, j]:
                    out.append((i, j, 1, r["pattern"]))
                break
            if c < d:
                if panel.member[i, j]:
                    out.append((i, j, -1, r["pattern"]))
                break
    out.sort(key=lambda x: (x[1], x[0]))
    return out


def make_trades(panel, sigs, H, lo, hi, borrow=C.BORROW_YEAR, cost_mult=1.0):
    """One position per coin at a time; exit after H bars, at the coin's last bar, or at the period's end."""
    busy_until = {}
    trades = []
    bars_year = 365 * BARS_PER_DAY[panel.freq]
    for i, e, s, pat in sigs:
        if busy_until.get(i, -1) >= e:
            continue
        run_end = _run_end(panel, i, e)
        x = min(e + H, hi, run_end - 1)
        if x <= e:
            continue
        busy_until[i] = x
        adv = panel.adv[i, e]
        c_in = cost_mult * C.side_cost(adv if np.isfinite(adv) else 0.0)
        adv_x = panel.adv[i, x]
        c_out = cost_mult * C.side_cost(adv_x if np.isfinite(adv_x) else 0.0)
        b = borrow / bars_year if s < 0 else 0.0
        p0, p1 = panel.close[i, e], panel.close[i, x]
        gross = s * (p1 / p0 - 1.0)
        net = gross - c_in - c_out - b * (x - e)
        trades.append({"coin": i, "entry": e, "exit": x, "dir": s, "pattern": pat, "c_in": c_in, "c_out": c_out,
                       "borrow": b, "gross": gross, "net": net})
    return trades


def _run_end(panel, i, e):
    ok = np.isnan(panel.close[i, e:])
    k = np.argmax(ok) if ok.any() else len(ok)
    return e + int(k)


def portfolio(panel, trades, lo, hi):
    """Calendar-time equal-weight portfolio: bar returns on [lo, hi] (cash = 0 when nothing is open)."""
    m = hi - lo + 1
    tot = np.zeros(m)
    cnt = np.zeros(m)
    for t in trades:
        i, e, x, s = t["coin"], t["entry"], t["exit"], t["dir"]
        bars = np.arange(e + 1, x + 1)
        r = s * panel.ret[i, bars] - t["borrow"]
        r[0] -= t["c_in"]
        r[-1] -= t["c_out"]
        np.add.at(tot, bars - lo, r)
        np.add.at(cnt, bars - lo, 1)
    out = np.where(cnt > 0, tot / np.maximum(cnt, 1), 0.0)
    return out, cnt


def to_daily_returns(panel, bar_ret, lo):
    """Compound bar returns into UTC-day returns (identity for daily bars)."""
    k = BARS_PER_DAY[panel.freq]
    if k == 1:
        return bar_ret
    n = len(bar_ret) // k
    return np.prod(1.0 + bar_ret[: n * k].reshape(n, k), axis=1) - 1.0


# ---------------------------------------------------------------- benchmarks

def basket_daily(panel_d, lo, hi):
    """Equal-weight basket of the members with data (rebalanced daily, no costs), daily returns on [lo, hi]."""
    r = panel_d.ret[:, lo:hi + 1]
    mem = panel_d.member[:, lo - 1:hi]                 # member at the start of the day's return
    ok = mem & np.isfinite(r)
    return np.where(ok.any(0), np.where(ok, r, 0.0).sum(0) / np.maximum(ok.sum(0), 1), 0.0)


def coin_daily(panel_d, base, lo, hi):
    i = panel_d.coins.index(base)
    r = panel_d.ret[i, lo:hi + 1]
    return np.where(np.isfinite(r), r, 0.0)


# ---------------------------------------------------------------- random entries

def place_entries(e, n_i, H, nr, rng):
    """nr random sets of n_i entry bars from the sorted eligible bars e, at least H + 1 positions apart in e (as the
    one-position rule): placed uniformly among all non-overlapping layouts (compressed time). If they can't fit,
    overlap is allowed."""
    slots = len(e) - (n_i - 1) * H
    if slots < n_i:
        pos = np.sort(rng.integers(0, len(e), size=(nr, n_i)), axis=1)
    else:
        pos = np.sort(np.argsort(rng.random((nr, slots)), axis=1)[:, :n_i], axis=1)
        pos = pos + np.arange(n_i)[None, :] * H
    return e[np.minimum(pos, len(e) - 1)]


def random_portfolios(panel, trades, H, lo, hi, n_rep, seed, chunk=100):
    """End values (growth of 1) of n_rep random-entry portfolios: per coin the same number of trades with the same
    directions and holding H, at random non-overlapping entry bars among the coin's member bars in [lo, hi - H] with
    H bars of data after; the same per-side costs (by each random entry's volume) and borrow."""
    rng = np.random.default_rng(seed)
    bars_year = 365 * BARS_PER_DAY[panel.freq]
    per_coin = {}
    for t in trades:
        per_coin.setdefault(t["coin"], []).append(t["dir"])
    elig, dirs = {}, {}
    for i, ds in per_coin.items():
        cand = np.arange(lo, hi - H + 1)
        okd = panel.member[i, cand]
        fut = np.ones(len(cand), dtype=bool)
        for k in range(H + 1):
            fut &= np.isfinite(panel.close[i, cand + k])
        e = cand[okd & fut]
        if len(e) == 0:
            continue
        elig[i] = e
        dirs[i] = np.array(ds)
    m = hi - lo + 1
    ends = np.empty(n_rep)
    for c0 in range(0, n_rep, chunk):
        nr = min(chunk, n_rep - c0)
        tot = np.zeros(nr * m)
        cnt = np.zeros(nr * m)
        for i, e in elig.items():
            n_i = len(dirs[i])
            ent = place_entries(e, n_i, H, nr, rng)                # (nr, n_i) entry bars
            dd = dirs[i][np.argsort(rng.random((nr, n_i)), axis=1)]
            adv = panel.adv[i, ent]
            c_in = np.vectorize(C.side_cost)(np.where(np.isfinite(adv), adv, 0.0))
            ex = ent + H
            adv_x = panel.adv[i, ex]
            c_out = np.vectorize(C.side_cost)(np.where(np.isfinite(adv_x), adv_x, 0.0))
            bor = np.where(dd < 0, C.BORROW_YEAR / bars_year, 0.0)
            steps = np.arange(1, H + 1)
            bars = ent[:, :, None] + steps[None, None, :]          # (nr, n_i, H)
            r = dd[:, :, None] * panel.ret[i, bars] - bor[:, :, None]
            r[:, :, 0] -= c_in
            r[:, :, -1] -= c_out
            rows = np.arange(nr)[:, None, None] * m + (bars - lo)
            tot += np.bincount(rows.ravel(), weights=r.ravel(), minlength=nr * m)
            cnt += np.bincount(rows.ravel(), minlength=nr * m)
        tot = tot.reshape(nr, m)
        cnt = cnt.reshape(nr, m)
        pr = np.where(cnt > 0, tot / np.maximum(cnt, 1), 0.0)
        ends[c0:c0 + nr] = np.prod(1.0 + pr, axis=1)
    return ends


# ---------------------------------------------------------------- statistics

def block_bootstrap(d, n_boot=C.N_BOOT, block=C.BLOCK_DAYS, seed=1):
    """One-sided circular block bootstrap of mean(d) > 0. Returns (mean, P_centred, P_uncentred)."""
    rng = np.random.default_rng(seed)
    n = len(d)
    nb = int(np.ceil(n / block))
    means = np.empty(n_boot)
    for c0 in range(0, n_boot, 1000):
        k = min(1000, n_boot - c0)
        starts = rng.integers(0, n, size=(k, nb))
        idx = (starts[:, :, None] + np.arange(block)[None, None, :]).reshape(k, -1)[:, :n] % n
        means[c0:c0 + k] = d[idx].mean(1)
    mu = float(d.mean())
    p_c = (1 + np.sum(means - mu >= mu)) / (n_boot + 1)
    p_u = (1 + np.sum(means <= 0)) / (n_boot + 1)
    return mu, float(p_c), float(p_u)


def ks_stat_vs_sorted(sample_matrix, ref_sorted):
    """KS distance between each row of sample_matrix and a fixed reference sample (sorted)."""
    x = np.sort(sample_matrix, axis=1)
    n = x.shape[1]
    N = len(ref_sorted)
    f_right = np.searchsorted(ref_sorted, x, side="right") / N
    f_left = np.searchsorted(ref_sorted, x, side="left") / N
    i = np.arange(1, n + 1)[None, :]
    d1 = np.abs(i / n - f_right)
    d2 = np.abs((i - 1) / n - f_left)
    return np.maximum(d1.max(1), d2.max(1))


def ks_and_q(cond, uncond):
    """The paper's KS (eq. 19-20) and decile goodness-of-fit Q (eqs. 15-17)."""
    ref = np.sort(uncond)
    n1, n2 = len(cond), len(ref)
    d = float(ks_stat_vs_sorted(cond[None, :], ref)[0])
    gamma = np.sqrt(n1 * n2 / (n1 + n2)) * d
    p_ks = float(stats.kstwobign.sf(gamma))
    edges = np.quantile(ref, np.linspace(0, 1, 11)[1:-1])
    nj = np.bincount(np.searchsorted(edges, cond, side="right"), minlength=10)
    q = float(np.sum((nj - 0.1 * n1) ** 2 / (0.1 * n1)))
    p_q = float(stats.chi2.sf(q, 9))
    return {"n": n1, "ks_D": d, "ks_gamma": float(gamma), "p_ks": p_ks, "Q": q, "p_q": p_q,
            "decile_shares": (nj / n1).round(4).tolist()}


def max_drawdown(daily):
    v = np.cumprod(1.0 + daily)
    peak = np.maximum.accumulate(np.concatenate([[1.0], v]))[1:]
    return float(np.min(v / peak - 1.0))


def summarize(daily, trades=None):
    v = float(np.prod(1.0 + daily))
    years = len(daily) / 365.0
    sd = float(np.std(daily))
    out = {"end_value_2000": 2000.0 * v, "cagr": v ** (1 / years) - 1 if v > 0 else -1.0,
           "max_dd": max_drawdown(daily), "sharpe": float(np.mean(daily) / sd * np.sqrt(365)) if sd > 0 else 0.0}
    if trades is not None:
        nets = np.array([t["net"] for t in trades]) if trades else np.array([])
        out.update({"trades": len(trades), "trades_per_month": len(trades) / (years * 12),
                    "hit_rate": float(np.mean(nets > 0)) if len(nets) else float("nan"),
                    "avg_net_trade": float(nets.mean()) if len(nets) else float("nan"),
                    "avg_gross_trade": float(np.mean([t["gross"] for t in trades])) if trades else float("nan"),
                    "long_share": float(np.mean([t["dir"] > 0 for t in trades])) if trades else float("nan")})
    return out
