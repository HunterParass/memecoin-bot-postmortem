"""The year-end engine (PLAN.md sections 3-7): dates, eligibility, picks, net returns, the nulls and the bar.

Imported by fit.py, test.py, paths.py and rule3.py. Uses round8/cef's daily panel (<root>/panel/panel.npz, built by
its prepare.py through panel.py) and its Panel class, read-only.
"""
import bisect
import datetime as dt
import itertools
import json
import os
import sys

import numpy as np

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get("CEFJAN_OUT") or HERE   # where results live (another folder only for dry runs)
CEF = os.path.join(os.path.dirname(HERE), "cef")
sys.path.insert(0, CEF)
import core  # noqa: E402  (round8/cef's engine, read-only)

SEED = 20261201
NBOOT = 10_000
NRAND = 2_000
TOPN = 10
ALPHA = 0.05 / 5
FIT_YEARS = list(range(2002, 2016))    # year-end Y: entry in Dec Y, exit at the end of Jan Y+1 (Jan 2003 - Jan 2016)
TEST_YEARS = list(range(2016, 2026))   # Dec 2016 - Jan 2017 ... Dec 2025 - Jan 2026
VARIANTS = {
    "V1_widening_all": {"signal": "widening", "types": None, "entry": "near20", "label": "V1 widening, all CEFs"},
    "V2_widest_all": {"signal": "widest", "types": None, "entry": "near20", "label": "V2 widest, all CEFs"},
    "V3_widening_equity": {"signal": "widening", "types": ("equity",), "entry": "near20",
                           "label": "V3 widening, equity CEFs"},
    "V4_widening_muni": {"signal": "widening", "types": ("muni",), "entry": "near20",
                         "label": "V4 widening, muni CEFs"},
    "V5_widening_lastday": {"signal": "widening", "types": None, "entry": "last",
                            "label": "V5 widening, entry last day of Dec"},
}


class Data:
    """Daily arrays on top of round8/cef's panel."""

    def __init__(self, root):
        p = core.Panel(root)
        self.p = p
        self.days = p.days
        N, T = p.N, p.T
        self.tix = {t: i for i, t in enumerate(p.tickers)}
        # discount known on day j (price and NAV of day j, NAV at most 3 trading days old): core.discount_at, all days
        with np.errstate(all="ignore"):
            D = p.P / p.NAVff - 1
        ok = ~np.isnan(D) & (p.NAVage <= core.NAV_MAX_AGE) & ~p.bad & (D >= -0.6) & (D <= 1.5)
        sa = p.start_after
        ok &= ~((sa[:, None] >= 0) & (np.arange(T)[None, :] < sa[:, None]))
        self.D = np.where(ok, D, np.nan)
        # total-return index extended with T-bills after a fund's last price (round8/cefevents' convention)
        X = p.PTR.copy()
        for i in range(N):
            last = p.last_px[i]
            if 0 <= last < T - 1:
                X[i, last + 1:] = p.PTR[i, last] * p.TBI[last + 1:] / p.TBI[last]
        self.X = X
        self.month = np.array([d[:7] for d in self.days])

    # ---------- dates ----------
    def last_on_or_before(self, date):
        return bisect.bisect_right(self.days, date) - 1

    def month_days(self, ym):
        a = bisect.bisect_left(self.days, ym + "-01")
        b = bisect.bisect_left(self.days, ym + "-32")
        return a, b   # indices a .. b-1 lie in that month

    def complete_month(self, ym):
        """True if the panel holds the whole month (some trading day exists after it)."""
        a, b = self.month_days(ym)
        return b > a and b < len(self.days)

    def dates(self, y, m, entry="near20"):
        """(r, e, x) day indices for the window whose entry is in month m of year y, or None if out of the data."""
        pm = (y, m - 1) if m > 1 else (y - 1, 12)
        nm = (y, m + 1) if m < 12 else (y + 1, 1)
        ym, nym = f"{y:04d}-{m:02d}", f"{nm[0]:04d}-{nm[1]:02d}"
        r = self.last_on_or_before(f"{pm[0]:04d}-{pm[1]:02d}-15")
        a, b = self.month_days(ym)
        if r < 1 or b <= a or not self.complete_month(nym):
            return None
        if entry == "last":
            e = b - 1
        else:
            target = dt.date(y, m, 20)
            gaps = [(abs((dt.date.fromisoformat(self.days[j]) - target).days), j) for j in range(a, b)]
            e = min(gaps)[1]   # nearest; a tie goes to the earlier day
        x = self.month_days(nym)[1] - 1
        return r, e, x

    # ---------- eligibility at an entry day (round8/cef's screens on day e-1) ----------
    def eligible(self, e):
        p = self.p
        j = e - 1
        dl = self.D[:, j]
        lo = max(0, j - 62)
        dv = p.DV[:, lo:j + 1]
        with np.errstate(all="ignore"):
            med = np.nanmedian(np.where(dv > 0, dv, 0.0), axis=1)
        traded = np.sum(dv > 0, axis=1)
        px = p.P[:, j]
        age = j - p.first_px
        sa = p.start_after
        with np.errstate(invalid="ignore"):
            el = (~np.isnan(dl) & (px >= core.MIN_PRICE) & (p.first_px >= 0) & (age >= core.MIN_AGE_DAYS)
                  & (med >= core.MIN_DV) & (traded >= core.MIN_TRADED_DAYS)
                  & ~((sa >= 0) & (j < sa + core.JUMP_BAN_DAYS)))
        cost = np.where(med >= 5e6, 0.0010, np.where(med >= 1e6, 0.0020, np.where(med >= 2.5e5, 0.0035, 0.0050)))
        return el, dl, cost + core.SLIP

    def type_mask(self, types):
        return np.ones(self.p.N, bool) if types is None else np.isin(self.p.types, types)

    # ---------- one window ----------
    def window(self, y, m, spec):
        """Everything about one rule in one window: picks, pool, returns, benchmarks."""
        dts = self.dates(y, m, spec["entry"])
        if dts is None:
            return None
        r, e, x = dts
        el, dl, cost = self.eligible(e)
        tm = self.type_mask(spec["types"])
        dr = self.D[:, r]
        w = dl - dr
        if spec["signal"] == "widening":
            pool = np.where(el & tm & (dl < 0) & ~np.isnan(dr))[0]
            key = w[pool]
        else:
            pool = np.where(el & tm)[0]
            key = dl[pool]
        picks = pool[np.argsort(key, kind="stable")[:TOPN]]
        with np.errstate(all="ignore"):
            ret = self.X[:, x] / self.X[:, e] - 1
            navr = self.p.ANAVff[:, x] / self.p.ANAVff[:, e] - 1
        navr = np.where(np.isnan(navr), ret, navr)
        net_i = (1 - cost) * (1 + ret) * (1 - cost) - 1
        bpool = np.where(el & tm & ~np.isnan(ret))[0]
        apool = np.where(el & ~np.isnan(ret))[0]
        p = self.p
        out = {"year": y, "month": m, "ref": self.days[r], "entry": self.days[e], "exit": self.days[x],
               "eligible_all": int(el.sum()), "pool": int(len(pool)), "n": int(len(picks)),
               "net": float(np.mean(net_i[picks])) if len(picks) else float(p.TBI[x] / p.TBI[e] - 1),
               "gross": float(np.mean(ret[picks])) if len(picks) else float(p.TBI[x] / p.TBI[e] - 1),
               "own_nav": float(np.mean(navr[picks])) if len(picks) else float(p.TBI[x] / p.TBI[e] - 1),
               "cost_round_trip": float(np.mean(1 - (1 - cost[picks]) ** 2)) if len(picks) else 0.0,
               "basket": float(np.mean(ret[bpool])), "basket_all": float(np.mean(ret[apool])),
               "basket_nav": float(np.mean(navr[bpool])),
               "spy": float(p.SPY[x] / p.SPY[e] - 1) if p.SPY[e] > 0 and p.SPY[x] > 0 else None,
               "tbill": float(p.TBI[x] / p.TBI[e] - 1),
               # discount changes of the basket's funds (median, in points): widening phase and entry to exit
               "basket_disc_entry_median": float(np.nanmedian(dl[bpool])),
               "basket_widening_median": float(np.nanmedian(w[bpool])),
               "basket_change_to_exit_median": float(np.nanmedian(self.D[bpool, x] - dl[bpool])),
               "picks": [{"ticker": p.tickers[i], "type": str(p.types[i]), "disc_entry": float(dl[i]),
                          "disc_ref": None if np.isnan(dr[i]) else float(dr[i]),
                          "widening": None if np.isnan(w[i]) else float(w[i]), "cost_side": float(cost[i]),
                          "ret": float(ret[i]), "net": float(net_i[i]), "own_nav": float(navr[i]),
                          "disc_exit": None if np.isnan(self.D[i, x]) else float(self.D[i, x])} for i in picks]}
        out["_pool"] = pool
        out["_net_pool"] = net_i[pool]
        return out


# ---------------- statistics ----------------
def boot_p(d, n=NBOOT, seed=SEED):
    """One-sided P that mean(d) > 0: centred i.i.d. bootstrap over years."""
    d = np.asarray(d, float)
    rng = np.random.default_rng(seed)
    mb = d[rng.integers(0, len(d), size=(n, len(d)))].mean(axis=1)
    obs = d.mean()
    return float((1 + np.sum(mb - obs >= obs)) / (n + 1))


def signflip_p(d):
    """Exact one-sided sign-flip P: the share of all 2^n sign patterns whose mean is at least the observed."""
    d = np.asarray(d, float)
    s = np.array(list(itertools.product((1, -1), repeat=len(d))))
    return float(np.mean((s * d).mean(axis=1) >= d.mean() - 1e-12))


def random_share(wins, n_paths=NRAND, seed=SEED):
    """Uncentred position: share of random same-pool picks (same count each year, same costs) whose mean net return
    over the years is at least the rule's. Returns (share, random mean, random 95th and 99th percentiles)."""
    rng = np.random.default_rng(seed)
    tot = np.zeros(n_paths)
    for w in wins:
        pool_net, n = w["_net_pool"], w["n"]
        if n == 0:
            tot += w["net"]
            continue
        for k in range(n_paths):
            tot[k] += pool_net[rng.choice(len(pool_net), n, replace=False)].mean()
    tot /= len(wins)
    obs = float(np.mean([w["net"] for w in wins]))
    return (float((1 + np.sum(tot >= obs - 1e-12)) / (n_paths + 1)), float(tot.mean()),
            float(np.quantile(tot, 0.95)), float(np.quantile(tot, 0.99)))


def score(wins, with_random=True):
    """Per-rule summary over a list of windows (one per year-end): means, P's, the bar."""
    net = np.array([w["net"] for w in wins])
    bk = np.array([w["basket"] for w in wins])
    nav = np.array([w["own_nav"] for w in wins])
    db, dn = net - bk, net - nav
    s = {"years": len(wins), "mean_net": float(net.mean()), "mean_basket": float(bk.mean()),
         "mean_basket_all": float(np.mean([w["basket_all"] for w in wins])), "mean_own_nav": float(nav.mean()),
         "mean_spy": float(np.mean([w["spy"] for w in wins if w["spy"] is not None])),
         "mean_tbill": float(np.mean([w["tbill"] for w in wins])),
         "mean_cost_round_trip": float(np.mean([w["cost_round_trip"] for w in wins])),
         "excess_basket": float(db.mean()), "excess_nav": float(dn.mean()),
         "years_beat_basket": int(np.sum(db > 0)), "years_beat_nav": int(np.sum(dn > 0)),
         "p_basket": boot_p(db), "p_nav": boot_p(dn), "signflip_basket": signflip_p(db),
         "signflip_nav": signflip_p(dn), "excess_basket_all": float(np.mean(net - [w["basket_all"] for w in wins]))}
    if with_random:
        sh, rm, r95, r99 = random_share(wins)
        s.update({"random_share": sh, "random_mean_net": rm, "random_p95": r95, "random_p99": r99})
    s["pass"] = bool(s["excess_basket"] > 0 and s["excess_nav"] > 0 and s["p_basket"] < ALPHA and s["p_nav"] < ALPHA
                     and s["signflip_basket"] < ALPHA and s["signflip_nav"] < ALPHA
                     and s.get("random_share", 1) < ALPHA)
    return s


def run_rule(dd, name, years, with_random=True):
    spec = VARIANTS[name]
    wins = [dd.window(y, 12, spec) for y in years]
    wins = [w for w in wins if w is not None]
    return wins, score(wins, with_random)


def placebo(dd, name, ym_from, ym_to):
    """The rule moved to every month: {month: [windows]} for entries from ym_from to ym_to (YYYY-MM)."""
    spec = dict(VARIANTS[name])
    out = {m: [] for m in range(1, 13)}
    y, m = int(ym_from[:4]), int(ym_from[5:])
    while f"{y:04d}-{m:02d}" <= ym_to:
        w = dd.window(y, m, spec)
        if w is not None:
            out[m].append(w)
        m += 1
        if m > 12:
            y, m = y + 1, 1
    return out


def placebo_table(pl):
    rows = {}
    for m, ws in pl.items():
        if not ws:
            continue
        db = np.array([w["net"] - w["basket"] for w in ws])
        dn = np.array([w["net"] - w["own_nav"] for w in ws])
        rows[m] = {"windows": len(ws), "excess_basket": float(db.mean()), "excess_nav": float(dn.mean()),
                   "share_beat_basket": float(np.mean(db > 0)),
                   "basket_widening_median": float(np.mean([w["basket_widening_median"] for w in ws])),
                   "basket_change_to_exit_median": float(np.mean([w["basket_change_to_exit_median"] for w in ws])),
                   "basket_minus_nav": float(np.mean([w["basket"] - w["basket_nav"] for w in ws]))}
    return rows


def span(dd, wins):
    """T-bill and SPY growth from the first entry to the last exit (for the $2,000 accounts)."""
    a, b = dd.days.index(wins[0]["entry"]), dd.days.index(wins[-1]["exit"])
    p = dd.p
    return {"from": wins[0]["entry"], "to": wins[-1]["exit"], "tbill_growth": float(p.TBI[b] / p.TBI[a]),
            "spy_growth": float(p.SPY[b] / p.SPY[a])}


def public(w):
    return {k: v for k, v in w.items() if not k.startswith("_")}


def now():
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def dump(obj, name):
    json.dump(obj, open(os.path.join(OUT, name), "w"), indent=1, default=str)
