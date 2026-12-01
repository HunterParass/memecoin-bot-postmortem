"""The engine for the BDC discount test (PLAN.md sections 4-8): signals, eligibility, portfolios, costs, statistics.

Imported by test.py, annual.py and describe.py. Reads <root>/panel/panel.npz and <root>/panel/reports.json (from
prepare.py).
"""
import bisect
import datetime as dt
import json
import os
import warnings

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SEED = 20261201
NBOOT = 10_000
NRAND = 2_000
BLOCK = 6
SLIP = 0.0005
MIN_PRICE = 2.0
MIN_DV = 100_000.0
MIN_TRADED_DAYS = 50
MIN_AGE_DAYS = 126
NAV_MAX_AGE = 200          # calendar days from the NAV's period end to the decision
ANNUAL_NAV_MAX_AGE = 214
DISC_LO, DISC_HI = -0.70, 1.00
LAST_GAP = 20              # a decision is traded only if at least this many trading days before the data end
Z_LOOKBACK, Z_MIN = 8, 4
NAVCHG_MIN = -0.01


def day(s):
    return dt.date.fromisoformat(s)


class Panel:
    def __init__(self, root):
        z = np.load(os.path.join(root, "panel", "panel.npz"), allow_pickle=False)
        self.days = [str(d) for d in z["days"]]
        self.tickers = [str(t) for t in z["tickers"]]
        self.ciks = [str(c) for c in z["ciks"]]
        self.fyend = [str(c) for c in z["fyend"]] if "fyend" in z else [""] * len(self.ciks)
        for k in ("P", "DV", "DIV", "SF", "member_from", "member_to", "tb_daily", "SPY"):
            setattr(self, k, z[k])
        self.N, self.T = self.P.shape
        rep = json.load(open(os.path.join(root, "panel", "reports.json")))
        self.reports = [rep["reports"].get(c, []) for c in self.ciks]      # [(period_end, published)]
        self.navs = [{e: v for e, v, _p, _k in rep["navs"].get(c, [])} for c in self.ciks]
        self.navinfo = [rep["navs"].get(c, []) for c in self.ciks]           # [(end, nav, published, kind)]
        self.didx = {d: j for j, d in enumerate(self.days)}
        self._price_index()
        self._nav_index()
        self.TBI = np.cumprod(1 + self.tb_daily)

    # ---------------- indices ----------------
    def _price_index(self):
        N, T = self.N, self.T
        self.TR = np.full((N, T), np.nan)
        self.first_px = np.full(N, -1)
        self.last_px = np.full(N, -1)
        for i in range(N):
            p, dv = self.P[i], self.DIV[i]
            idx, last, pend = np.nan, np.nan, 0.0
            for t in range(T):
                if not np.isnan(p[t]):
                    if np.isnan(last):
                        idx = 1.0
                        self.first_px[i] = t
                    else:
                        idx *= (p[t] + dv[t] + pend) / last
                    pend = 0.0
                    last = p[t]
                    self.last_px[i] = t
                elif not np.isnan(last):
                    pend += dv[t]
                self.TR[i, t] = idx

    def _nav_index(self):
        """NI[i, t]: NAV total-return index, log-linear between period ends (calendar days), flat NAV plus
        dividends after the last one; NaN before the first."""
        N, T = self.N, self.T
        self.NI = np.full((N, T), np.nan)
        dnum = np.array([day(d).toordinal() for d in self.days], float)
        for i in range(N):
            pts = sorted((e, v) for e, v in self.navs[i].items())
            if len(pts) == 0:
                continue
            eo = np.array([day(e).toordinal() for e, _ in pts], float)
            nav = np.array([v for _, v in pts])
            # dividends between period ends (ex-dates are trading days; a period end on a weekend is fine)
            divs = [(dnum[t], self.DIV[i, t]) for t in np.nonzero(self.DIV[i] > 0)[0]]
            lvl = np.zeros(len(pts))
            for k in range(1, len(pts)):
                dsum = sum(a for o, a in divs if eo[k - 1] < o <= eo[k])
                lvl[k] = lvl[k - 1] + np.log((nav[k] + dsum) / nav[k - 1])
            for t in range(T):
                x = dnum[t]
                if x < eo[0]:
                    continue
                k = bisect.bisect_right(eo, x) - 1
                if k < len(pts) - 1:
                    f = (x - eo[k]) / (eo[k + 1] - eo[k])
                    self.NI[i, t] = np.exp(lvl[k] + f * (lvl[k + 1] - lvl[k]))
                else:
                    extra = sum(np.log1p(a / nav[-1]) for o, a in divs if eo[-1] < o <= x)
                    self.NI[i, t] = np.exp(lvl[-1] + extra)

    # ---------------- decisions and signals ----------------
    def decision_days(self, months=(3, 5, 8, 11), dom=20, first=None):
        """Trading-day indices of the scheduled decisions (first trading day on or after the date) that are at least
        LAST_GAP trading days before the data end."""
        out = []
        y0, y1 = int(self.days[0][:4]), int(self.days[-1][:4])
        for y in range(y0, y1 + 1):
            for m in months:
                s = f"{y}-{m:02d}-{dom:02d}"
                j = bisect.bisect_left(self.days, s)
                if 0 < j < self.T - LAST_GAP and (first is None or self.days[j] >= first):
                    out.append(j)
        return out

    def latest_nav(self, i, j, fy_only=False, max_age=NAV_MAX_AGE):
        """(NAV, period end) known on day j: the company's latest report published by day j (by period end) must
        have its NAV in the data (fy_only: the latest fiscal-year-end NAV instead). None if not."""
        d = self.days[j]
        if fy_only:
            cand = [(e, v) for e, v, p, k in self.navinfo[i] if k == "FY" and p <= d]
            if not cand:
                return None
            e, v = max(cand)
        else:
            rs = [e for e, p in self.reports[i] if p <= d]
            if not rs:
                return None
            e = max(rs)
            v = self.navs[i].get(e)
            if v is None:
                return None
        if (day(self.days[j + 1] if j + 1 < self.T else d) - day(e)).days > max_age:
            return None
        return v, e

    def signals(self, decs, fy_only=False, max_age=NAV_MAX_AGE):
        """Per decision k (trading day d = decs[k]): delta, eligibility, cost per unit traded, NAV change."""
        K, N = len(decs), self.N
        delta = np.full((K, N), np.nan)
        elig = np.zeros((K, N), bool)
        cost = np.zeros((K, N))
        navchg = np.full((K, N), np.nan)
        navend = [[None] * N for _ in range(K)]
        for k, d in enumerate(decs):
            j = d - 1
            lo = max(0, j - 62)
            dv = self.DV[:, lo:j + 1]
            with np.errstate(all="ignore"), warnings.catch_warnings():
                warnings.simplefilter("ignore", RuntimeWarning)
                med = np.nanmedian(np.where(dv > 0, dv, 0.0), axis=1)
            traded = np.sum(dv > 0, axis=1)
            tier = np.where(med >= 5e6, 0.0010, np.where(med >= 1e6, 0.0020, np.where(med >= 2.5e5, 0.0035, 0.0050)))
            cost[k] = tier + SLIP
            for i in range(N):
                if not (self.member_from[i] <= d < self.member_to[i]):
                    continue
                if np.isnan(self.P[i, j]) or np.isnan(self.P[i, d]):
                    continue
                ln = self.latest_nav(i, j, fy_only, max_age)
                if ln is None:
                    continue
                v, e = ln
                navend[k][i] = e
                x = self.P[i, j] / v - 1
                if not (DISC_LO <= x <= DISC_HI):
                    continue
                delta[k, i] = x
                if not fy_only:
                    prev = [(pe, pv) for pe, pv in self.navs[i].items() if pe < e]
                    if prev:
                        pe, pv = max(prev)
                        pub = dict(self.reports[i]).get(pe)
                        gap = (day(e) - day(pe)).days
                        if 70 <= gap <= 120 and (pub is None or pub <= self.days[j]):
                            navchg[k, i] = v / pv - 1
                asis = self.P[i, j] * self.SF[i, j]
                elig[k, i] = (asis >= MIN_PRICE and self.first_px[i] >= 0 and d - self.first_px[i] >= MIN_AGE_DAYS
                              and med[i] >= MIN_DV and traded[i] >= MIN_TRADED_DAYS)
        return {"decs": list(decs), "delta": delta, "elig": elig, "cost": cost, "navchg": navchg, "navend": navend}

    def zscore(self, sig, lookback=Z_LOOKBACK, zmin=Z_MIN):
        delta = sig["delta"]
        K, N = delta.shape
        z = np.full((K, N), np.nan)
        for k in range(K):
            h = delta[max(0, k - lookback):k]
            if len(h) == 0:
                continue
            n = np.sum(~np.isnan(h), axis=0)
            with np.errstate(all="ignore"), warnings.catch_warnings():
                warnings.simplefilter("ignore", RuntimeWarning)
                mu = np.nanmean(h, axis=0)
                sd = np.nanstd(h, axis=0, ddof=1)
            ok = (n >= zmin) & (sd > 0)
            with np.errstate(all="ignore"):
                z[k] = np.where(ok, (delta[k] - mu) / sd, np.nan)
        return z


# ---------------- selections ----------------
def pool(sig, k, need_disc=False, z=None, navfilter=False):
    e = sig["elig"][k].copy()
    if need_disc:
        e &= sig["delta"][k] < 0
    if z is not None:
        e &= ~np.isnan(z[k])
    if navfilter:
        e &= sig["navchg"][k] >= NAVCHG_MIN
    return np.where(e)[0]


def widest(sig, k, n, **kw):
    p = pool(sig, k, **kw)
    return p[np.argsort(sig["delta"][k, p], kind="stable")[:n]]


def lowest_z(sig, k, z, n):
    p = pool(sig, k, need_disc=True, z=z)
    return p[np.argsort(z[k, p], kind="stable")[:n]]


# ---------------- simulation ----------------
def sample_points(panel, start, end):
    """Trading-day indices of the monthly marks: start, every month's last trading day in (start, end), end."""
    pts = [start]
    for j in range(start + 1, end):
        if panel.days[j][:7] != panel.days[j + 1][:7]:
            pts.append(j)
    pts.append(end)
    return pts


class Book:
    """Precomputed growth factors for fast simulation: for each holding period k (decs[k] -> decs[k+1] or the
    data end), each BDC's price and NAV growth from the decision close to every mark inside the period."""

    def __init__(self, panel, decs):
        self.panel = panel
        self.decs = list(decs)
        T = panel.T
        self.ends = self.decs[1:] + [T - 1]
        self.marks = sample_points(panel, self.decs[0], T - 1)
        self.per = []
        for k, (a, b) in enumerate(zip(self.decs, self.ends)):
            mk = [m for m in self.marks if a < m <= b]
            if not mk or mk[-1] != b:
                mk.append(b)
            gp = np.full((panel.N, len(mk)), np.nan)
            gn = np.full((panel.N, len(mk)), np.nan)
            for i in range(panel.N):
                if np.isnan(panel.TR[i, a]):
                    continue
                lp = panel.last_px[i]
                for c, m in enumerate(mk):
                    if lp >= m:
                        gp[i, c] = panel.TR[i, m] / panel.TR[i, a]
                    else:  # prices ended: the last price, then T-bills
                        gp[i, c] = panel.TR[i, lp] / panel.TR[i, a] * panel.TBI[m] / panel.TBI[lp]
                    if not np.isnan(panel.NI[i, a]) and not np.isnan(panel.NI[i, m]):
                        gn[i, c] = panel.NI[i, m] / panel.NI[i, a]
            tb = np.array([panel.TBI[m] / panel.TBI[a] for m in mk])
            self.per.append((mk, gp, gn, tb))

    def run(self, picks, cost):
        """picks[k]: BDC indices bought at decision k (equal weight). cost[k, i]: cost per unit traded.
        Returns marks (day indices), value and own-NAV value at the marks (start = 1), and per-period stats."""
        vals, navs, marks = [1.0], [1.0], [self.decs[0]]
        v, nv = 1.0, 1.0
        w_prev = {}
        turn, csts, counts = [], [], []
        for k, (mk, gp, gn, tb) in enumerate(self.per):
            s = [int(i) for i in picks[k]]
            tgt = {i: 1.0 / len(s) for i in s} if s else {}
            traded = sum(abs(tgt.get(i, 0.0) - w_prev.get(i, 0.0)) for i in set(tgt) | set(w_prev))
            cst = sum(abs(tgt.get(i, 0.0) - w_prev.get(i, 0.0)) * cost[k, i] for i in set(tgt) | set(w_prev)
                      if i >= 0)
            v *= (1 - cst)
            turn.append(traded / 2)
            csts.append(cst)
            counts.append(len(s))
            idx = np.array(s, dtype=int)
            for c in range(len(mk)):
                if len(idx):
                    g = gp[idx, c]
                    gnav = np.where(np.isnan(gn[idx, c]), g, gn[idx, c])
                    pv = float(np.mean(g))
                    pn = float(np.mean(gnav))
                else:
                    pv = pn = float(tb[c])
                vals.append(v * pv)
                navs.append(nv * pn)
                marks.append(mk[c])
            v, nv = vals[-1], navs[-1]
            # drifted weights going into the next decision (a BDC whose prices ended is cash: index -1)
            if len(idx):
                g = gp[idx, -1]
                tot = float(np.sum(g))
                w_prev = {}
                for ii, gg in zip(idx, g):
                    key = int(ii) if self.panel.last_px[ii] >= mk[-1] else -1 - int(ii)
                    w_prev[key] = w_prev.get(key, 0.0) + gg / tot
            else:
                w_prev = {}
        # report month ends (and the start and the data end) only: decision days inside a month are internal marks
        # (merge duplicates: a decision day that is also a month end)
        keep = set(self.marks)
        out_m, out_v, out_n = [], [], []
        for m, a, b in zip(marks, vals, navs):
            if m not in keep:
                continue
            if out_m and out_m[-1] == m:
                out_v[-1], out_n[-1] = a, b
            else:
                out_m.append(m)
                out_v.append(a)
                out_n.append(b)
        return {"marks": out_m, "value": np.array(out_v), "nav": np.array(out_n), "turn": np.array(turn),
                "cost": np.array(csts), "count": np.array(counts)}


def rets(x):
    x = np.asarray(x, float)
    return x[1:] / x[:-1] - 1


def replacements(picks):
    out, prev = [], set()
    for k, s in enumerate(picks):
        cur = set(int(i) for i in s)
        out.append(len(cur - prev) if k else len(cur))
        prev = cur
    return out


def random_null(book, picks, pools, cost, n_paths=NRAND, seed=SEED, stat=None):
    """stat(result) -> number, for random portfolios from the same pools with the same count and the same number
    of replacements at each decision; same costs."""
    rng = np.random.default_rng(seed)
    reps = replacements(picks)
    out = np.zeros(n_paths)
    for p in range(n_paths):
        hold, rp = [], []
        for k in range(len(picks)):
            n = len(picks[k])
            pl = [int(i) for i in pools[k]]
            if n == 0 or not pl:
                rp.append(np.zeros(0, int))
                hold = []
                continue
            pls = set(pl)
            keep = [i for i in hold if i in pls]
            add = min(max(reps[k], n - len(keep)), len(pl))
            nkeep = max(0, min(len(keep), n - add))
            kept = [int(i) for i in rng.choice(keep, nkeep, replace=False)] if nkeep else []
            cand = [i for i in pl if i not in set(kept)]
            new = [int(i) for i in rng.choice(cand, min(n - nkeep, len(cand)), replace=False)] if cand else []
            hold = kept + new
            rp.append(np.array(hold, int))
        out[p] = stat(book.run(rp, cost))
    return out


# ---------------- statistics ----------------
def boot_p(d, block=BLOCK, n=NBOOT, seed=SEED):
    """One-sided P that mean(d) > 0: centred circular block bootstrap over months."""
    d = np.asarray(d, float)
    M = len(d)
    rng = np.random.default_rng(seed)
    nb = -(-M // block)
    starts = rng.integers(0, M, size=(n, nb))
    idx = ((starts[:, :, None] + np.arange(block)) % M).reshape(n, -1)[:, :M]
    mb = d[idx].mean(axis=1)
    obs = d.mean()
    return float((1 + np.sum(mb - obs >= obs)) / (n + 1))


def summary(r, tb, months_per_year=12):
    r = np.asarray(r, float)
    g = np.cumprod(1 + r)
    years = len(r) / months_per_year
    ex = r - tb
    dd = g / np.maximum.accumulate(np.concatenate([[1.0], g]))[1:] - 1
    sd = ex.std(ddof=1)
    return {"a_year": float(g[-1] ** (1 / years) - 1), "end_2000": float(2000 * g[-1]),
            "sharpe": float(ex.mean() / sd * np.sqrt(months_per_year)) if sd > 0 else None,
            "worst_fall": float(dd.min()), "periods": len(r)}


def date_now():
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
