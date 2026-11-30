"""The engine for the CEF discount test (PLAN.md sections 3-8): monthly signals, eligibility, portfolios, costs, stats.

Imported by fit.py, test.py and describe.py. Reads <root>/panel/panel.npz (from prepare.py), frozen.json and
filings_13d.csv here.
"""
import csv
import datetime as dt
import json
import os
import warnings

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get("CEF_OUT") or HERE   # where results and frozen.json live (CEF_OUT only for dry runs)
FIT_LAST_HOLD_END = "2016-12-30"   # the last fit holding month ends here
TEST_FIRST_DECISION = "2016-12-30"
SEED = 20261130
NBOOT = 10_000
NRAND = 2_000
BLOCK = 6
TOPN = 10
SLIP = 0.0005
MIN_PRICE = 2.0
MIN_DV = 100_000.0
MIN_TRADED_DAYS = 50
MIN_AGE_DAYS = 126       # about 6 months since the first price
NAV_MAX_AGE = 3          # trading days
JUMP_BAN_DAYS = 273      # about 13 months
BOND_TYPES = ("muni", "bond")


class Panel:
    def __init__(self, root):
        z = np.load(os.path.join(root, "panel", "panel.npz"), allow_pickle=False)
        self.days = [str(d) for d in z["days"]]
        self.tickers = [str(t) for t in z["tickers"]]
        self.types = np.array([str(t) for t in z["types"]])
        for k in ("P", "DV", "NAV", "ANAV", "DIST", "DISC", "first_px", "start_after", "tb_daily", "SPY", "AGG",
                  "MUB"):
            setattr(self, k, z[k])
        self.N, self.T = self.P.shape
        self._build()

    def _build(self):
        N, T = self.N, self.T
        # month-end decision dates (the last trading day of each month)
        ym = [d[:7] for d in self.days]
        self.dec = [j for j in range(T - 1) if ym[j] != ym[j + 1]] + [T - 1]
        self.dec_dates = [self.days[j] for j in self.dec]
        # price total-return index: distributions reinvested on the ex-date; missing prices carry the index
        self.PTR = np.full((N, T), np.nan)
        self.last_px = np.full(N, -1)
        for i in range(N):
            p, dist = self.P[i], self.DIST[i]
            idx, last, pend = np.nan, np.nan, 0.0
            for t in range(T):
                if not np.isnan(p[t]):
                    if np.isnan(last):
                        idx = 1.0
                    else:
                        idx *= (p[t] + dist[t] + pend) / last
                    pend = 0.0
                    last = p[t]
                    self.last_px[i] = t
                elif not np.isnan(last):
                    pend += dist[t]
                self.PTR[i, t] = idx
        # forward-filled NAV (with its age) and adjusted NAV
        self.NAVff = self.NAV.copy()
        self.NAVage = np.where(np.isnan(self.NAV), np.inf, 0.0)
        self.ANAVff = self.ANAV.copy()
        for t in range(1, T):
            m = np.isnan(self.NAVff[:, t])
            self.NAVff[m, t] = self.NAVff[m, t - 1]
            self.NAVage[m, t] = self.NAVage[m, t - 1] + 1
            m2 = np.isnan(self.ANAVff[:, t])
            self.ANAVff[m2, t] = self.ANAVff[m2, t - 1]
        # bad prints flagged in prepare.py: price and NAV both there but no discount
        self.bad = ~np.isnan(self.P) & ~np.isnan(self.NAV) & np.isnan(self.DISC)
        # T-bill growth index
        self.TBI = np.cumprod(1 + self.tb_daily)
        self._monthly()

    def discount_at(self, j):
        """Discount of every fund known on day j (price and NAV of day j; NAV at most 3 trading days old)."""
        d = self.P[:, j] / self.NAVff[:, j] - 1
        ok = ~np.isnan(d) & (self.NAVage[:, j] <= NAV_MAX_AGE) & ~self.bad[:, j] & (d >= -0.6) & (d <= 1.5)
        sa = self.start_after
        ok &= ~((sa >= 0) & (j < sa))
        return np.where(ok, d, np.nan)

    def _monthly(self):
        K = len(self.dec)
        N = self.N
        self.delta = np.full((K, N), np.nan)       # discount known at decision k (from day d-1)
        self.elig = np.zeros((K, N), bool)
        self.cost = np.zeros((K, N))               # cost per unit traded at decision k
        for k, d in enumerate(self.dec):
            j = d - 1
            dl = self.discount_at(j)
            self.delta[k] = dl
            lo = max(0, j - 62)
            dv = self.DV[:, lo:j + 1]
            with np.errstate(all="ignore"):
                med = np.nanmedian(np.where(dv > 0, dv, 0.0), axis=1)
            traded = np.sum(dv > 0, axis=1)
            px = self.P[:, j]
            age = j - self.first_px
            sa = self.start_after
            e = (~np.isnan(dl) & (px >= MIN_PRICE) & (self.first_px >= 0) & (age >= MIN_AGE_DAYS)
                 & (med >= MIN_DV) & (traded >= MIN_TRADED_DAYS) & ~((sa >= 0) & (j < sa + JUMP_BAN_DAYS)))
            self.elig[k] = e
            tier = np.where(med >= 5e6, 0.0010, np.where(med >= 1e6, 0.0020, np.where(med >= 2.5e5, 0.0035, 0.0050)))
            self.cost[k] = tier + SLIP
        # holding-month returns (decision k to k+1)
        self.ret = np.full((K - 1, N), np.nan)
        self.navret = np.full((K - 1, N), np.nan)
        self.tbm = np.zeros(K - 1)
        for k in range(K - 1):
            a, b = self.dec[k], self.dec[k + 1]
            self.tbm[k] = self.TBI[b] / self.TBI[a] - 1
            r = self.PTR[:, b] / self.PTR[:, a] - 1
            ended = (self.last_px < b - 5) & (self.last_px >= a)  # price series stopped inside the month
            if ended.any():
                e = self.last_px[ended]
                r[ended] = (self.PTR[ended, e] / self.PTR[ended, a]) * (self.TBI[b] / self.TBI[e]) - 1
            self.ret[k] = r
            self.navret[k] = self.ANAVff[:, b] / self.ANAVff[:, a] - 1
        self.bench = {}
        for nm in ("SPY", "AGG", "MUB"):
            s = getattr(self, nm)
            v = s[self.dec]
            self.bench[nm] = v[1:] / v[:-1] - 1

    def zscore(self, L):
        """z[k, i]: (delta - mean) / sd over the fund's previous L month-end discounts (>= 80% present)."""
        K, N = self.delta.shape
        z = np.full((K, N), np.nan)
        for k in range(L, K):
            h = self.delta[k - L:k]
            n = np.sum(~np.isnan(h), axis=0)
            with np.errstate(all="ignore"), warnings.catch_warnings():
                warnings.simplefilter("ignore", RuntimeWarning)
                mu = np.nanmean(h, axis=0)
                sd = np.nanstd(h, axis=0, ddof=1)
            ok = (n >= 0.8 * L) & (sd > 0)
            with np.errstate(all="ignore"):
                z[k] = np.where(ok, (self.delta[k] - mu) / sd, np.nan)
        return z


def activist(filer, fz=None):
    """True unless the filer is on frozen.json's list of non-activist 13D filers (Amendment 3: banks, insurers and
    other buyers of a fund's preferred shares or notes; the fund's own sponsor and its insiders)."""
    fz = fz or load_frozen()
    f = filer.upper()
    return not any(w in f for w in fz["non_activist_filers"])


def load_13d(panel):
    """{fund index: sorted list of initial-13D filing dates by activists}."""
    pos = {t: i for i, t in enumerate(panel.tickers)}
    fz = load_frozen()
    out = {}
    p = os.path.join(HERE, "filings_13d.csv")
    for r in csv.DictReader(open(p)):
        if r["ticker"] in pos and activist(r["filer"], fz):
            out.setdefault(pos[r["ticker"]], []).append(r["date"])
    return {i: sorted(v) for i, v in out.items()}


def months_back(date, h):
    y, m, d = map(int, date.split("-"))
    m -= h
    while m <= 0:
        m += 12
        y -= 1
    return f"{y:04d}-{m:02d}-{min(d, 28):02d}"


# ---------------- selections (each returns a list over decisions of fund-index arrays, or None) ----------------
def pool(panel, k, types=None, need_disc=False, z=None):
    e = panel.elig[k].copy()
    if types is not None:
        e &= np.isin(panel.types, types)
    if need_disc:
        e &= panel.delta[k] < 0
    if z is not None:
        e &= ~np.isnan(z[k])
    return np.where(e)[0]


def sel_ew(panel, k, types=None):
    return pool(panel, k, types)


def sel_z(panel, k, z, types, n=TOPN):
    p = pool(panel, k, types, need_disc=True, z=z)
    return p[np.argsort(z[k, p], kind="stable")[:n]]


def sel_abs(panel, k, n=TOPN):
    p = pool(panel, k)
    return p[np.argsort(panel.delta[k, p], kind="stable")[:n]]


def sel_decile(panel, k, z):
    p = pool(panel, k, None, need_disc=True, z=z)
    allz = pool(panel, k, None, z=z)
    n = max(TOPN, int(round(0.1 * len(allz))))
    return p[np.argsort(z[k, p], kind="stable")[:n]]


def sel_13d(panel, k, filings, H):
    d1 = panel.days[panel.dec[k] - 1]
    lo = months_back(d1, H)
    p = pool(panel, k)
    return np.array([i for i in p if any(lo < f <= d1 for f in filings.get(i, []))], dtype=int)


# ---------------- portfolio simulation ----------------
def simulate(panel, picks, k0, k1, fallback=None):
    """Equal weight on picks[k] at decision k, held to k+1, for k in [k0, k1). fallback[k] is used when picks[k]
    is empty (else T-bills). Returns dict of monthly arrays: net, gross, cost, turn (one side), nav (own NAV)."""
    n = k1 - k0
    out = {key: np.zeros(n) for key in ("net", "gross", "cost", "turn", "nav", "count")}
    w_prev = {}
    for m, k in enumerate(range(k0, k1)):
        s = picks[k]
        if len(s) == 0 and fallback is not None:
            s = fallback[k]
        r = panel.ret[k]
        nr = panel.navret[k]
        if len(s):
            w = 1.0 / len(s)
            tgt = {int(i): w for i in s}
        else:
            tgt = {}
        names = set(tgt) | set(w_prev)
        traded = 0.0
        cst = 0.0
        for i in names:
            dw = abs(tgt.get(i, 0.0) - w_prev.get(i, 0.0))
            traded += dw
            cst += dw * panel.cost[k, i]
        cash = 1.0 - sum(tgt.values())
        rr = np.array([r[i] if not np.isnan(r[i]) else 0.0 for i in tgt]) if tgt else np.zeros(0)
        nn = np.array([nr[i] if not np.isnan(nr[i]) else (r[i] if not np.isnan(r[i]) else 0.0) for i in tgt]) \
            if tgt else np.zeros(0)
        ws = np.array(list(tgt.values()))
        gross = float(np.sum(ws * rr) + cash * panel.tbm[k])
        navr = float(np.sum(ws * nn) + cash * panel.tbm[k])
        net = (1 - cst) * (1 + gross) - 1
        out["net"][m], out["gross"][m], out["cost"][m] = net, gross, cst
        out["turn"][m], out["nav"][m], out["count"][m] = traded / 2, navr, len(tgt)
        # drifted weights going into the next decision
        grow = {i: tgt[i] * (1 + rr[j]) for j, i in enumerate(tgt)}
        tot = sum(grow.values()) + cash * (1 + panel.tbm[k])
        w_prev = {i: v / tot for i, v in grow.items()} if tot > 0 else {}
    return out


def replacements(picks, k0, k1):
    """Number of new names in picks[k] versus picks[k-1] (all names at k0)."""
    out = []
    prev = set()
    for k in range(k0, k1):
        cur = set(int(i) for i in picks[k])
        out.append(len(cur - prev) if k > k0 else len(cur))
        prev = cur
    return out


def random_null(panel, picks, pools, k0, k1, n_paths=NRAND, seed=SEED, narrowing=False):
    """Mean monthly net return (or narrowing return) of random portfolios: same pool, same count and same number of
    replacements each month as the rule; same costs."""
    rng = np.random.default_rng(seed)
    reps = replacements(picks, k0, k1)
    res = np.zeros(n_paths)
    for p in range(n_paths):
        hold = []
        rp = []
        for m, k in enumerate(range(k0, k1)):
            n = len(picks[k])
            pl = pools[k]
            if n == 0:
                rp.append([])
                hold = []
                continue
            plset = set(int(i) for i in pl)
            keep = [i for i in hold if i in plset]
            add = max(reps[m], n - len(keep))
            add = min(add, len(pl))
            nkeep = max(0, min(len(keep), n - add))
            kept = [int(i) for i in rng.choice(keep, nkeep, replace=False)] if nkeep else []
            ks = set(kept)
            cand = np.array([i for i in pl if int(i) not in ks], dtype=int)
            new = list(rng.choice(cand, min(n - nkeep, len(cand)), replace=False)) if len(cand) else []
            hold = [int(i) for i in kept + new]
            rp.append(np.array(hold, dtype=int))
        full = list(picks)
        for m, k in enumerate(range(k0, k1)):
            full[k] = rp[m]
        o = simulate(panel, full, k0, k1)
        res[p] = np.mean(o["net"] - o["nav"]) if narrowing else np.mean(o["net"])
    return res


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


def summary(r, tb):
    r = np.asarray(r, float)
    g = np.cumprod(1 + r)
    years = len(r) / 12
    ex = r - tb
    dd = g / np.maximum.accumulate(np.concatenate([[1.0], g]))[1:] - 1
    return {"a_year": float(g[-1] ** (1 / years) - 1), "end_2000": float(2000 * g[-1]),
            "sharpe": float(ex.mean() / ex.std(ddof=1) * np.sqrt(12)) if ex.std() > 0 else None,
            "worst_fall": float(dd.min()), "months": len(r)}


def load_frozen():
    return json.load(open(os.path.join(OUT, "frozen.json")))


def k_index(panel, date):
    return panel.dec_dates.index(date)


def date_now():
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
