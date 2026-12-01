"""The event-rule engine (PLAN.md sections 4-6): entry and exit days, eligibility, net returns, the two nulls, the
bootstrap and the uncentred check. Imported by fit.py, test.py, paths.py and rule3.py.

Uses round8/cef's daily panel (<root>/panel/panel.npz, built by its prepare.py through panel.py) and its Panel class.
"""
import bisect
import csv
import datetime as dt
import json
import os
import sys

import numpy as np

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get("CEFEV_OUT") or HERE   # where inputs (events.csv, frozen.json) and results live; dry runs only
CEF = os.path.join(os.path.dirname(HERE), "cef")
sys.path.insert(0, CEF)
import core  # noqa: E402  (round8/cef's engine, read-only)

HOLD = 63                 # trading days, about 90 calendar days
PRE, POST = 60, 126       # random non-event days stay this far from any event of the fund
SEED = 20261201
NBOOT = 10_000
NRAND = 2_000
BLOCK = 6
ALPHA = 0.05 / 4
MIN_EVENTS = 20
FIT = ("2005-01-01", "2016-12-31", "2016-12-30")   # entries from, entries to, exits cut at
TEST = ("2017-01-01", "2026-11-25", "2026-11-25")
RULES = {"R1_tender": ("T",), "R2_settlement": ("S",), "R3_activist_13d": ("A",), "R4_pooled": ("T", "S", "A")}
X_CHOICES = (None, -0.03, -0.06)


class Days:
    """Daily arrays on top of round8/cef's panel: eligibility, discount at entry, cost, extended total-return index."""

    def __init__(self, root):
        p = core.Panel(root)
        self.p = p
        self.days = p.days
        N, T = p.N, p.T
        self.tix = {t: i for i, t in enumerate(p.tickers)}
        # discount known at a close: that day's price over the last published NAV (the day before, <= 3 days old)
        navprev = np.full((N, T), np.nan)
        navprev[:, 1:] = p.NAVff[:, :-1]
        ageprev = np.full((N, T), np.inf)
        ageprev[:, 1:] = p.NAVage[:, :-1]
        with np.errstate(all="ignore"):
            D = p.P / navprev - 1
        okD = ~np.isnan(D) & (ageprev <= core.NAV_MAX_AGE) & ~p.bad & (D >= -0.6) & (D <= 1.5)
        self.D = np.where(okD, D, np.nan)
        # median dollar volume and traded days over the previous 63 trading days
        dv = np.where(p.DV > 0, p.DV, 0.0)
        dv = np.where(np.isnan(p.DV), 0.0, dv)
        med = np.full((N, T), np.nan)
        traded = np.zeros((N, T))
        for j in range(63, T):
            w = dv[:, j - 63:j]
            med[:, j] = np.median(w, axis=1)
            traded[:, j] = np.sum(w > 0, axis=1)
        sa = p.start_after
        age = np.arange(T)[None, :] - p.first_px[:, None]
        jump = (sa[:, None] >= 0) & (np.arange(T)[None, :] < sa[:, None] + core.JUMP_BAN_DAYS)
        self.E = (~np.isnan(self.D) & (p.P >= core.MIN_PRICE) & (p.first_px[:, None] >= 0) & (age >= core.MIN_AGE_DAYS)
                  & (med >= core.MIN_DV) & (traded >= core.MIN_TRADED_DAYS) & ~jump)
        self.C = np.where(med >= 5e6, 0.0010, np.where(med >= 1e6, 0.0020, np.where(med >= 2.5e5, 0.0035, 0.0050)))
        self.C = self.C + core.SLIP
        # total-return index extended with T-bills after a fund's last price
        X = p.PTR.copy()
        for i in range(N):
            last = p.last_px[i]
            if 0 <= last < T - 1:
                X[i, last + 1:] = p.PTR[i, last] * p.TBI[last + 1:] / p.TBI[last]
        self.X = X
        self._basket = {}

    def idx_after(self, date):
        """Index of the first trading day strictly after `date`."""
        return bisect.bisect_right(self.days, date)

    def idx_on_or_after(self, date):
        return bisect.bisect_left(self.days, date)

    def idx_before(self, date):
        """Index of the last trading day strictly before `date`."""
        return bisect.bisect_left(self.days, date) - 1

    def basket(self, h):
        """B[a]: equal-weight buy-and-hold return of all funds eligible on day a, held h trading days (no costs)."""
        if h not in self._basket:
            T = len(self.days)
            B = np.full(T, np.nan)
            with np.errstate(all="ignore"):
                r = self.X[:, h:] / self.X[:, :-h] - 1 if h > 0 else np.zeros_like(self.X)
            if h > 0:
                m = self.E[:, :-h] & ~np.isnan(r)
                B[:-h] = np.where(m.sum(0) > 0, np.where(m, r, 0).sum(0) / np.maximum(m.sum(0), 1), np.nan)
            self._basket[h] = B
        return self._basket[h]

    def net(self, i, a, b):
        c = self.C[i, a]
        return (1 - c) * (self.X[i, b] / self.X[i, a]) * (1 - c) - 1

    def spy(self, a, b):
        s = self.p.SPY
        return s[b] / s[a] - 1 if s[a] > 0 and s[b] > 0 else np.nan


def load_events():
    return list(csv.DictReader(open(os.path.join(OUT, "events.csv"))))


def event_day_index(dd, e):
    """Day 0 of an event for paths and exclusion zones: the announcement day (or the next trading day)."""
    return dd.idx_on_or_after(e["announce"] or e["complete"])


def exclusion(dd, events):
    """{fund index: sorted event day indices} for every event of any type (incl. rights ex-dates)."""
    out = {}
    for e in events:
        i = dd.tix.get(e["ticker"])
        if i is None:
            continue
        for d in (e["announce"], e["complete"] if e["type"] == "R" else ""):
            if d:
                out.setdefault(i, []).append(dd.idx_on_or_after(d))
    return {i: np.array(sorted(v)) for i, v in out.items()}


def build_trades(dd, events, types, period, X):
    """Trades of one rule in one period: [{fund, ticker, type, entry, exit, ...}], plus counts of dropped events."""
    a0, a1, cut = period
    jcut = bisect.bisect_right(dd.days, cut) - 1   # the last trading day on or before the cut
    trades, drop = [], {"not_in_panel": 0, "not_eligible": 0, "filter_X": 0, "fund_already_held": 0,
                        "no_days_left": 0}
    open_until = {}
    for e in sorted(events, key=lambda e: (e["announce"], e["ticker"])):
        if e["type"] not in types or not e["announce"] or not (a0 <= e["announce"] <= a1):
            continue
        i = dd.tix.get(e["ticker"])
        if i is None:
            drop["not_in_panel"] += 1
            continue
        j0 = dd.idx_after(e["announce"])
        if j0 >= jcut:
            drop["no_days_left"] += 1
            continue
        if open_until.get(i, -1) >= j0:
            drop["fund_already_held"] += 1
            continue
        if not dd.E[i, j0]:
            drop["not_eligible"] += 1
            continue
        if X is not None and not (dd.D[i, j0] <= X):
            drop["filter_X"] += 1
            continue
        x = j0 + HOLD
        if e["type"] == "T" and e["complete"]:
            xc = dd.idx_before(e["complete"])
            if xc > j0:
                x = min(x, xc)
        x = min(x, jcut)
        if x <= j0:
            drop["no_days_left"] += 1
            continue
        open_until[i] = x
        trades.append({"fund": i, "ticker": e["ticker"], "type": e["type"], "announce": e["announce"],
                       "entry": j0, "exit": x, "hold": x - j0, "disc_entry": float(dd.D[i, j0])})
    return trades, drop, jcut


def score(dd, trades, excl, period, X, jcut, seed=SEED):
    """Per-event net return, excess over the basket (e), excess over the fund's random non-event days (d), the
    bootstrap P's and the uncentred share (PLAN.md section 5)."""
    a0, a1, _ = period
    j_lo, j_hi = dd.idx_on_or_after(a0), bisect.bisect_right(dd.days, a1)
    rows = []
    for tr in trades:
        i, a, b, h = tr["fund"], tr["entry"], tr["exit"], tr["hold"]
        net = dd.net(i, a, b)
        bk = dd.basket(h)[a]
        e = net - bk
        # null 2: the same fund, same hold, on days of the same period away from its events
        cand = np.arange(j_lo, min(j_hi, jcut - h + 1))
        ok = dd.E[i, cand]
        if X is not None:
            ok &= dd.D[i, cand] <= X
        ev = excl.get(i, np.array([], int))
        if len(ev):
            pos = np.searchsorted(ev, cand)
            near = np.zeros(len(cand), bool)
            for k in (pos - 1, pos):
                kk = np.clip(k, 0, len(ev) - 1)
                dlt = cand - ev[kk]
                near |= (dlt >= -PRE) & (dlt <= POST)
            ok &= ~near
        cand = cand[ok]
        if len(cand):
            c = dd.C[i, cand]
            rn = (1 - c) ** 2 * (dd.X[i, cand + h] / dd.X[i, cand]) - 1 - dd.basket(h)[cand]
            rn = rn[~np.isnan(rn)]
        else:
            rn = np.array([])
        rows.append({**tr, "date": dd.days[a], "exit_date": dd.days[b], "net": float(net), "basket": float(bk),
                     "e": float(e), "spy": float(dd.spy(a, b)), "null2_n": int(len(rn)),
                     "null2_mean": float(rn.mean()) if len(rn) else None, "_rn": rn})
    return summarize(rows, period, seed)


def months_of(period):
    a0, a1, _ = period
    y, m = int(a0[:4]), int(a0[5:7])
    out = []
    while f"{y:04d}-{m:02d}" <= a1[:7]:
        out.append(f"{y:04d}-{m:02d}")
        m += 1
        if m > 12:
            y, m = y + 1, 1
    return out


def boot_events(vals, months, all_months, n=NBOOT, block=BLOCK, seed=SEED):
    """One-sided centred P that the mean per event is > 0: circular block bootstrap over calendar months."""
    M = len(all_months)
    pos = {m: k for k, m in enumerate(all_months)}
    S, C = np.zeros(M), np.zeros(M)
    for v, m in zip(vals, months):
        S[pos[m]] += v
        C[pos[m]] += 1
    obs = S.sum() / C.sum()
    rng = np.random.default_rng(seed)
    nb = -(-M // block)
    starts = rng.integers(0, M, size=(n, nb))
    idx = ((starts[:, :, None] + np.arange(block)) % M).reshape(n, -1)[:, :M]
    cs = C[idx].sum(1)
    st = np.where(cs > 0, S[idx].sum(1) / np.maximum(cs, 1), 0.0)
    return float((1 + np.sum(st - obs >= obs)) / (n + 1))


def summarize(rows, period, seed=SEED):
    out = {"n": len(rows)}
    if not rows:
        return out, rows
    allm = months_of(period)
    e = np.array([r["e"] for r in rows])
    mo = [r["date"][:7] for r in rows]
    out.update({"mean_net": float(np.mean([r["net"] for r in rows])), "mean_basket": float(np.mean([r["basket"]
                for r in rows])), "mean_e": float(e.mean()), "median_e": float(np.median(e)),
                "share_e_pos": float(np.mean(e > 0)), "mean_hold_days": float(np.mean([r["hold"] for r in rows])),
                "mean_spy": float(np.nanmean([r["spy"] for r in rows])),
                "mean_disc_entry": float(np.mean([r["disc_entry"] for r in rows])),
                "p_basket": boot_events(e, mo, allm, seed=seed)})
    w = [r for r in rows if r["null2_n"] > 0]
    out["null2_events"] = len(w)
    out["null2_dropped"] = len(rows) - len(w)
    if w:
        d = np.array([r["e"] - r["null2_mean"] for r in w])
        out["mean_null2"] = float(np.mean([r["null2_mean"] for r in w]))
        out["mean_d"] = float(d.mean())
        out["p_random"] = boot_events(d, [r["date"][:7] for r in w], allm, seed=seed)
        rng = np.random.default_rng(seed + 1)
        draws = np.zeros(NRAND)
        for r in w:
            draws += r["_rn"][rng.integers(0, len(r["_rn"]), NRAND)]
        draws /= len(w)
        obs = float(np.mean([r["e"] for r in w]))
        out["uncentred_share"] = float((1 + np.sum(draws >= obs)) / (NRAND + 1))
        out["random_draws_mean"] = float(draws.mean())
        out["random_draws_p95"] = float(np.quantile(draws, 0.95))
    passed = (out["n"] >= MIN_EVENTS and out["mean_e"] > 0 and out["p_basket"] < ALPHA and out.get("mean_d", -1) > 0
              and out.get("p_random", 1) < ALPHA and out.get("uncentred_share", 1) < ALPHA)
    out["pass"] = bool(passed)
    return out, rows


def public(rows):
    return [{k: (round(v, 6) if isinstance(v, float) else v) for k, v in r.items() if not k.startswith("_")}
            for r in rows]


def now():
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def dump(obj, name):
    json.dump(obj, open(os.path.join(OUT, name), "w"), indent=1, default=str)
