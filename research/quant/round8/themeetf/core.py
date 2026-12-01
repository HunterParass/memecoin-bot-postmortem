"""Shared computation: the price panel, launches, hold returns, calendar-time series, nulls and bootstraps.

Everything follows PLAN.md sections 3-6. The panel is built from the raw downloads in $R8THEME_RAW.
"""
import csv
import glob
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
from common import HERE, SEED, raw  # noqa: E402

START_LAUNCH, FIT_END, SCORE_END = 20080101, 20191231, 20251128
COST_FUND, COST_SPY = 0.0025, 0.0002
HOLDS = {12: 252, 36: 756, 60: 1260}
DIV_FROM = 201701  # dividends counted from this month on, for every fund (SPY included)


def load_list():
    return {r["symbol"]: r for r in csv.DictReader(open(os.path.join(HERE, "lists.csv")))}


def _clean(dates, close, volume, checks):
    """Drop zero-volume days before the first traded day and lone 3x bad prints (PLAN section 2)."""
    ok = np.isfinite(close) & (close > 0)
    dates, close, volume = dates[ok], close[ok], volume[ok]
    traded = np.where(np.nan_to_num(volume, nan=0.0) > 0)[0]
    if len(traded) == 0:
        return dates[:0], close[:0]
    k = traded[0]
    checks["zero_volume_lead_days"] += int(k)
    dates, close = dates[k:], close[k:]
    # a gap of more than 60 calendar days without prices: a reused ticker or a relaunch; keep the part after it
    import datetime as dt
    od = np.array([dt.date(int(d) // 10000, int(d) // 100 % 100, int(d) % 100).toordinal() for d in dates])
    gaps = np.where(np.diff(od) > 60)[0]
    if len(gaps):
        checks["series_cut_at_gap"] = checks.get("series_cut_at_gap", 0) + 1
        dates, close = dates[gaps[-1] + 1:], close[gaps[-1] + 1:]
    keep = np.ones(len(close), bool)
    for i in range(1, len(close) - 1):
        a, b = close[i] / close[i - 1], close[i + 1] / close[i]
        if (a >= 3 and b <= 1 / 3) or (a <= 1 / 3 and b >= 3):
            keep[i] = False
            checks["bad_prints"] += 1
    return dates[keep], close[keep]


def _ratio_by_month(months, ratio):
    out = {}
    for m, r in zip(months, ratio):
        if np.isfinite(r) and r > 0:
            out[int(m)] = float(r)  # the last value seen in the month
    return out


def _div_factors(rbm, checks):
    """Month -> dividend factor from the adjusted/raw ratio (PLAN section 2), months from DIV_FROM only."""
    f = {}
    ms = sorted(rbm)
    for a, b in zip(ms[:-1], ms[1:]):
        if b < DIV_FROM:
            continue
        ya, ma = divmod(a, 100)
        if (ya * 12 + ma) + 1 != (b // 100) * 12 + b % 100:
            continue
        x = rbm[b] / rbm[a]
        if x > 1.10:
            checks["div_factor_capped"] += 1
            x = 1.0
        f[b] = max(1.0, x)
    return f


class Panel:
    """Daily total-return index (dividends from 2017) for every fund, on SPY's trading days."""

    def __init__(self):
        self.lst = load_list()
        self.checks = {"zero_volume_lead_days": 0, "bad_prints": 0, "div_factor_capped": 0, "no_dividend_data": [],
                       "closed_from_yahoo": [], "closed_rejected": [], "sa_close_mismatch_months": 0,
                       "sa_close_months_compared": 0, "big_moves": []}
        spy = np.load(raw("nasdaq", "SPY.npz"))
        self.cal = spy["date"].astype(np.int64)
        self.n = len(self.cal)
        self.month = self.cal // 100
        self.is_me = np.r_[self.month[1:] != self.month[:-1], True]  # last trading day of each month
        self.me_idx = np.where(self.is_me)[0]
        self.me_month = self.month[self.me_idx]
        self.bill = self._bills()
        self.syms, self.first, self.last, self.closed = [], [], [], []
        rows = []
        meta_n = {json.loads(x)["symbol"]: json.loads(x) for x in open(raw("nasdaq", "meta.jsonl"))}
        for s, r in list(self.lst.items()) + [(s, None) for s in self._extra()]:
            if r is not None and r["kind"] not in ("specialized", "broad"):
                continue
            if r is not None and r["note"].startswith("renamed"):
                continue
            src = None
            if meta_n.get(s, {}).get("n", 0) > 0:
                d = np.load(raw("nasdaq", f"{s}.npz"))
                dates, close, vol = d["date"].astype(np.int64), d["close"], d["volume"]
                src = "nasdaq"
            if r is not None and r["listed_now"] == "0":
                ok = False
                if src == "nasdaq":
                    ok = dates[0] <= int(r["first_seen"].replace("-", "")) and dates[-1] < 20261101
                if not ok:
                    y = raw("yahoo", f"{s}.json")
                    src = None
                    if os.path.exists(y):
                        dates, close, vol, adj = self._yahoo(y)
                        if len(dates) and dates[0] <= int(r["first_seen"].replace("-", "")) and dates[-1] < 20261101:
                            src = "yahoo"
                if src is None:
                    self.checks["closed_rejected"].append(s)
                    continue
                if src == "yahoo":
                    self.checks["closed_from_yahoo"].append(s)
            if src is None:
                continue
            dates, close = _clean(dates, close, np.nan_to_num(vol, nan=1.0) if src == "yahoo" else vol, self.checks)
            if len(dates) < 20:
                continue
            rbm = self._sa_ratio(s) if src == "nasdaq" else self._yahoo_ratio(raw("yahoo", f"{s}.json"))
            if not rbm:
                self.checks["no_dividend_data"].append(s)
            if src == "nasdaq":
                self._compare_sa(s, dates, close)
            rows.append((s, dates, close, _div_factors(rbm, self.checks), src))
        self.tr = np.full((len(rows), self.n), np.nan)
        self.price = np.full((len(rows), self.n), np.nan)
        for j, (s, dates, close, divf, src) in enumerate(rows):
            pos = np.searchsorted(self.cal, dates)
            inside = (pos < self.n) & (self.cal[np.minimum(pos, self.n - 1)] == dates)
            p = np.full(self.n, np.nan)
            p[pos[inside]] = close[inside]
            a, b = pos[inside][0], pos[inside][-1]
            seg = p[a:b + 1]
            # carry the last close over days the fund did not trade
            idx = np.where(np.isfinite(seg), np.arange(len(seg)), 0)
            np.maximum.accumulate(idx, out=idx)
            seg = seg[idx]
            p[a:b + 1] = seg
            ret = np.ones(self.n)
            ret[a + 1:b + 1] = seg[1:] / seg[:-1]
            for i in range(a + 1, b + 1):
                if self.is_me[i] and divf.get(int(self.month[i])):
                    ret[i] *= divf[int(self.month[i])]
            big = np.where(np.abs(np.log(seg[1:] / seg[:-1])) > np.log(1.4))[0]
            for k in big[:3]:
                self.checks["big_moves"].append([s, int(self.cal[a + 1 + k])])
            t = np.full(self.n, np.nan)
            t[a:b + 1] = np.cumprod(ret[a:b + 1])
            self.tr[j], self.price[j] = t, p
            self.syms.append(s)
            self.first.append(a)
            self.last.append(b)
            r = self.lst.get(s)
            self.closed.append(r is not None and r["listed_now"] == "0")
        self.first, self.last = np.array(self.first), np.array(self.last)
        self.closed = np.array(self.closed)
        self.j = {s: k for k, s in enumerate(self.syms)}
        self.spy = self.tr[self.j["SPY"]]
        self.bill_idx = np.cumprod(1 + self.bill)

    # ---- loaders ----
    def _extra(self):
        from fetch_prices import FAMOUS
        return [s for s in ["SPY"] + FAMOUS
                if s not in self.lst or self.lst[s]["kind"] not in ("specialized", "broad")]

    def _yahoo(self, path):
        d = json.load(open(path))
        t = np.array(d["t"], np.int64)
        import datetime as dt
        dates = np.array([int(dt.datetime.fromtimestamp(x - 4 * 3600, dt.timezone.utc).strftime("%Y%m%d"))
                          for x in t], np.int64)
        close = np.array([np.nan if v is None else v for v in d["close"]], float)
        vol = np.array([np.nan if v is None else v for v in (d.get("volume") or [None] * len(t))], float)
        adj = np.array([np.nan if v is None else v for v in (d.get("adjclose") or [None] * len(t))], float)
        return dates, close, vol, adj

    def _yahoo_ratio(self, path):
        dates, close, _, adj = self._yahoo(path)
        return _ratio_by_month(dates // 100, adj / close)

    def _sa_ratio(self, s):
        p = raw("stockanalysis", f"{s}.json")
        if not os.path.exists(p):
            return {}
        rows = json.load(open(p))
        months = [int(r["t"][:4] + r["t"][5:7]) for r in rows]
        return _ratio_by_month(months, [r["a"] / r["c"] if r["c"] else np.nan for r in rows])

    def _compare_sa(self, s, dates, close):
        p = raw("stockanalysis", f"{s}.json")
        if not os.path.exists(p):
            return
        last = {}
        for d, c in zip(dates, close):
            last[int(d // 100)] = c
        for r in json.load(open(p)):
            m = int(r["t"][:4] + r["t"][5:7])
            if m in last and m < 202611 and r["c"]:
                self.checks["sa_close_months_compared"] += 1
                if abs(last[m] / r["c"] - 1) > 0.01:
                    self.checks["sa_close_mismatch_months"] += 1

    def _bills(self):
        """Daily T-bill return on SPY's trading days: 13-week coupon-equivalent rate / 252."""
        rate = {}
        for f in sorted(glob.glob(raw("treasury", "bills_*.csv"))):
            for r in csv.DictReader(open(f)):
                v = r.get("13 WEEKS COUPON EQUIVALENT") or r.get("13 WEEKS BANK DISCOUNT")
                try:
                    m, d, y = r["Date"].split("/")
                    rate[int(y) * 10000 + int(m) * 100 + int(d)] = float(v) / 100
                except (ValueError, TypeError, KeyError):
                    continue
        keys = np.array(sorted(rate))
        vals = np.array([rate[k] for k in keys])
        pos = np.clip(np.searchsorted(keys, self.cal, side="right") - 1, 0, len(keys) - 1)
        return vals[pos] / 252

    # ---- per-fund helpers ----
    def value_at(self, j, i):
        """Fund j's total-return value on day i; after a closed fund's last day its money earns T-bills."""
        b = self.last[j]
        if i <= b:
            return self.tr[j, i]
        if self.closed[j] or b < self.n - 5:
            return self.tr[j, b] * self.bill_idx[i] / self.bill_idx[b]
        return self.tr[j, b]

    def launch_ok(self, j):
        a = self.first[j]
        return self.cal[a] >= START_LAUNCH and self.cal[0] < self.cal[a]

    def hold(self, j, months, cost=COST_FUND):
        """(net fund return, SPY return) from the first close over HOLDS[months] trading days; None if unfinished."""
        a = self.first[j]
        e = a + HOLDS[months]
        if e >= self.n:
            return None
        f = self.value_at(j, e) / self.tr[j, a] * (1 - cost) ** 2 - 1
        s = self.spy[e] / self.spy[a] * (1 - COST_SPY) ** 2 - 1
        return f, s

    def month_rets(self, j):
        """Fund j's month returns (month-end to month-end) and SPY's, for months 1.. after its launch month.

        Returns (months list, fund returns, spy returns); a closed fund stops after the month of its last price.
        """
        a, b = self.first[j], self.last[j]
        ends = self.me_idx[self.me_idx >= a]
        out_m, fr, sr = [], [], []
        for k in range(1, len(ends)):
            i0, i1 = ends[k - 1], ends[k]
            if i0 >= b and (self.closed[j] or b < self.n - 5):
                break
            v1 = self.tr[j, min(i1, b)]
            fr.append(v1 / self.tr[j, i0] - 1)
            sr.append(self.spy[i1] / self.spy[i0] - 1)
            out_m.append(int(self.month[i1]))
        return out_m, np.array(fr), np.array(sr)

    def me_value(self, j, mon):
        """Fund j's value at the end of month `mon` (YYYYMM), NaN if it had no price then."""
        k = np.searchsorted(self.me_month, mon)
        if k >= len(self.me_month) or self.me_month[k] != mon:
            return np.nan
        i = self.me_idx[k]
        if i < self.first[j] or i > self.last[j]:
            return np.nan
        return self.tr[j, i]

    def spy_me(self, mon):
        k = np.searchsorted(self.me_month, mon)
        return self.spy[self.me_idx[k]]


def add_months(m, k):
    y, mm = divmod(m, 100)
    t = y * 12 + (mm - 1) + k
    return (t // 12) * 100 + t % 12 + 1


def launches(P, lo, hi):
    """Launch records (symbol, j, kind, group, why, launch day, launch month) for first closes in [lo, hi]."""
    out = []
    for s, j in P.j.items():
        r = P.lst.get(s)
        if r is None or r["kind"] not in ("specialized", "broad") or not P.launch_ok(j):
            continue
        d = int(P.cal[P.first[j]])
        if lo <= d <= hi:
            out.append({"sym": s, "j": j, "kind": r["kind"], "group": r["group"], "why": r["why"], "day": d,
                        "month": d // 100, "closed": bool(P.closed[j])})
    return out


def runup(P, rec, members):
    """Theme run-up for a specialized launch (PLAN section 3): mean 12-month excess over SPY of other same-group ETFs
    with prices over the whole 12 months to the end of the month before launch."""
    m1 = add_months(rec["month"], -1)
    m0 = add_months(rec["month"], -13)
    xs = []
    for j in members.get(rec["group"], []):
        if j == rec["j"]:
            continue
        v0, v1 = P.me_value(j, m0), P.me_value(j, m1)
        if np.isfinite(v0) and np.isfinite(v1):
            xs.append(v1 / v0 - P.spy_me(m1) / P.spy_me(m0))
    return (float(np.mean(xs)), len(xs)) if xs else (None, 0)


def group_members(P):
    g = {}
    for s, j in P.j.items():
        r = P.lst.get(s)
        if r is not None and r["kind"] == "specialized":
            g.setdefault(r["group"], []).append(j)
    return g


# ---- statistics ----

def month_range(lo, hi):
    out, m = [], lo
    while m <= hi:
        out.append(m)
        m = add_months(m, 1)
    return out


def boot_launch_months(gaps, months, lo, hi, block=12, n=10000, seed=SEED):
    """Moving-block bootstrap over calendar months of launch; P = share of resampled mean gaps <= 0."""
    allm = month_range(lo, hi)
    pos = {m: i for i, m in enumerate(allm)}
    M = len(allm)
    s = np.zeros(M)
    c = np.zeros(M)
    for g, m in zip(gaps, months):
        s[pos[m]] += g
        c[pos[m]] += 1
    rng = np.random.default_rng(seed)
    b = min(block, M)
    nb = int(np.ceil(M / b))
    starts = rng.integers(0, M - b + 1, size=(n, nb))
    idx = (starts[:, :, None] + np.arange(b)[None, None, :]).reshape(n, -1)[:, :M]
    ss, cc = s[idx].sum(1), c[idx].sum(1)
    means = np.where(cc > 0, ss / np.maximum(cc, 1), 0.0)
    return float(np.mean(means <= 0)), means


def boot_series(x, block=6, n=10000, seed=SEED):
    """Circular block bootstrap of a monthly series; P = share of resampled means <= 0."""
    x = np.asarray(x, float)
    T = len(x)
    rng = np.random.default_rng(seed)
    nb = int(np.ceil(T / block))
    starts = rng.integers(0, T, size=(n, nb))
    idx = ((starts[:, :, None] + np.arange(block)[None, None, :]) % T).reshape(n, -1)[:, :T]
    means = x[idx].mean(1)
    return float(np.mean(means <= 0)), means


def calendar_series(P, recs, H, m_lo, m_hi, borrow=0.0, cost=COST_FUND):
    """Monthly equal-weight mean over open positions (months 1..H after launch month) of SPY minus fund return,
    minus borrow/12 and entry/exit trading costs (for the short rule). Months with no position count as 0."""
    months = month_range(m_lo, m_hi)
    pos = {m: i for i, m in enumerate(months)}
    tot = np.zeros(len(months))
    cnt = np.zeros(len(months))
    for r in recs:
        ms, fr, sr = P.month_rets(r["j"])
        ms, fr, sr = ms[:H], fr[:H], sr[:H]
        for k, (m, f, s) in enumerate(zip(ms, fr, sr)):
            if m not in pos:
                continue
            c = cost if k == 0 else 0.0
            if k == len(ms) - 1:
                c += cost
            tot[pos[m]] += (s - f) - c
            cnt[pos[m]] += 1
    x = np.where(cnt > 0, tot / np.maximum(cnt, 1) - borrow / 12 * (cnt > 0), 0.0)
    nz = np.where(cnt > 0)[0]
    if len(nz):  # the series runs from the first to the last month with an open position
        sl = slice(nz[0], nz[-1] + 1)
        return months[sl], x[sl], cnt[sl]
    return months, x, cnt


def null_draws(spec, broad_by_month, n=10000, seed=SEED, window=3):
    """For each specialized launch month, the pool of broad launches to draw from (same month, else the nearest
    month within `window` on either side that has some). Returns per-spec-launch pools (lists of broad record idx)."""
    pools = []
    for r in spec:
        pool = None
        for k in range(0, window + 1):
            for m in ([r["month"]] if k == 0 else [add_months(r["month"], -k), add_months(r["month"], k)]):
                if broad_by_month.get(m):
                    pool = (pool or []) + broad_by_month[m]
            if pool:
                break
        pools.append(pool)
    return pools


def get_panel(rebuild=False):
    """Build the panel once and cache it in the scratch folder (raw data only, never committed)."""
    import pickle
    path = raw("panel", "panel.pkl")
    if os.path.exists(path) and not rebuild:
        return pickle.load(open(path, "rb"))
    P = Panel()
    pickle.dump(P, open(path, "wb"))
    return P


def null_mean_gaps(pools, broad_gap, n=10000, seed=SEED):
    """Means of randomly drawn broad gaps (one draw per specialized launch with a pool)."""
    rng = np.random.default_rng(seed)
    use = [p for p in pools if p]
    out = np.zeros(n)
    for p in use:
        arr = np.array([broad_gap[i] for i in p])
        out += arr[rng.integers(0, len(arr), size=n)]
    return out / max(len(use), 1), len(use)
