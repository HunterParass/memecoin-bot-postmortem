"""Step 4: the rules, the nulls and the bootstrap (PLAN.md sections 3-10).

  python -I study.py --period fit       # 2018-01-01 .. 2023-11-27 weeks; writes results_fit.json
  python -I study.py --freeze           # picks one variant per rule from results_fit.json -> frozen.json
  python -I study.py --period scored    # 2023-12-04 .. 2026-11-23 weeks (needs frozen.json); results_scored.json
  python -I study.py --context          # after scoring: publication windows, calendar years, robustness

Weekly marks are Sunday closes (= Monday 00:00 UTC). Each period starts from cash and ends by selling everything.
"""
import argparse
import json
import math
import sys
from datetime import date, timedelta

import numpy as np
import pandas as pd

sys.path.insert(0, __import__("os").path.dirname(__file__))
from common import HERE, SCRATCH  # noqa: E402

WORK = SCRATCH / "work"
FEE = 0.001
SEED = 20261130
DRAWS = 1000
BOOT = 10_000
BLOCK = 4
WPY = 365.25 / 7
FLOOR = 5e6
MIN_AGE = 35
PERIODS = {"fit": ("2018-01-01", "2023-11-27"), "scored": ("2023-12-04", "2026-11-23")}
LISTING_PERIODS = {"fit": ("2018-01-01", "2023-11-30"), "scored": ("2023-12-01", "2026-10-16")}
XS_GRID = [(n, L) for n in (5, 10, 20) for L in (1, 2, 3, 4)]
TS_GRID = [(u, L) for u in ("btc", "pool") for L in (1, 2, 3, 4)]
REV_GRID = [(h, n) for h in ("d1", "w1") for n in (5, 10, 20)]
ALT_GRID = [1, 2, 4, 13, "index"]
NL_GRID = [(e, h) for e in ("h1", "c1", "c2") for h in (1, 7, 30)]
FAMILIES = ["xs", "ts", "rev", "alt", "nl"]


def slip_of(med):
    """Per-side slippage by 30-day median daily USDT volume (PLAN 6)."""
    return np.where(med >= 1e8, 0.0005, np.where(med >= 2e7, 0.0010, np.where(med >= 5e6, 0.0025, 0.0050)))


# ----------------------------------------------------------------------------------------------------- the panel

class Panel:
    def __init__(self, cost_mult=1.0, delay_days=0):
        self.pairs = json.loads((WORK / "pairs.json").read_text())
        C = pd.read_parquet(WORK / "close.parquet")
        Q = pd.read_parquet(WORK / "qvol.parquet")
        self.syms = list(C.columns)
        self.ix = {s: i for i, s in enumerate(self.syms)}
        days = C.index
        self.days = days
        last = pd.to_datetime(pd.Series({s: self.pairs[s]["last"] for s in self.syms}))[self.syms].values
        # forward fill over gaps up to 7 days, never past the last candle
        Cf = C.ffill(limit=7)
        after_last = days.values[:, None] > last[None, :]
        Cf = Cf.mask(after_last)
        # segment starts (first candle, or the first candle after a gap of more than 7 days)
        has = C.notna().values
        seg_start = np.full(C.shape, np.datetime64("NaT"), dtype="datetime64[ns]")
        for j, s in enumerate(self.syms):
            col = has[:, j]
            idx = np.flatnonzero(col)
            if len(idx) == 0:
                continue
            starts = [idx[0]] + [b for a, b in zip(idx[:-1], idx[1:]) if b - a > 8]
            cur = np.datetime64("NaT")
            k = 0
            for t in range(len(days)):
                if k < len(starts) and t == starts[k]:
                    cur = days.values[t]
                    k += 1
                seg_start[t, j] = cur
        age = (days.values[:, None] - seg_start).astype("timedelta64[D]").astype(float) + 1
        age[np.isnat(seg_start)] = np.nan
        med30 = Q.fillna(0).rolling(30, min_periods=30).median().values
        self.C, self.Cf, self.med30, self.last = C.values, Cf.values, med30, last
        self.elig_day = (age >= MIN_AGE) & (med30 >= FLOOR) & ~np.isnan(Cf.values)
        self.slip_day = slip_of(np.nan_to_num(med30)) * cost_mult
        self.fee = FEE * cost_mult
        self.btc = self.ix["BTCUSDT"]
        self.sol = self.ix.get("SOLUSDT")
        self.delay = delay_days
        self._weekly()

    def _weekly(self):
        """Weekly marks: Sundays from 2017-09-03; arrays [mark, coin]."""
        days = self.days
        sundays = [d for d in days if d.day_of_week == 6 and d >= pd.Timestamp("2017-09-03")]
        self.marks = pd.DatetimeIndex(sundays)
        pos = days.get_indexer(self.marks)
        self.mpos = pos
        K, N = len(pos), len(self.syms)
        Cf, last = self.Cf, self.last
        d = self.delay
        P = Cf[np.minimum(pos + d, len(days) - 1)]  # trade price (delay days after the mark)
        R = np.zeros((K, N))
        DL = np.zeros((K, N), dtype=bool)
        for k in range(K - 1):
            p0, p1 = P[k], P[k + 1]
            r = p1 / p0 - 1
            # delisted (or a long gap) during the week: sold at the last close
            t1 = days[min(pos[k + 1] + d, len(days) - 1)]
            gone = (last < t1.to_datetime64()) | np.isnan(p1)
            lastpx = np.array([self._last_close(j, pos[k] + d, pos[k + 1] + d) if gone[j] and not np.isnan(p0[j])
                               else np.nan for j in range(N)])
            r = np.where(gone, lastpx / p0 - 1, r)
            R[k] = np.nan_to_num(r)
            DL[k] = gone & ~np.isnan(p0)
        self.R, self.DL = R, DL
        self.Pmark = Cf[pos]  # signal prices at the mark (Sunday close)
        self.elig = self.elig_day[pos] & ~np.isnan(P)
        self.slip = self.slip_day[np.minimum(pos + d, len(days) - 1)]
        self.medw = np.nan_to_num(self.med30[pos])
        self.week_of = {m.strftime("%Y-%m-%d"): k for k, m in enumerate(self.marks)}

    def _last_close(self, j, a, b):
        col = self.C[a:b + 1, j]
        ok = np.flatnonzero(~np.isnan(col))
        return col[ok[-1]] if len(ok) else np.nan

    def mom(self, L):
        """Past L-week return at each mark (Sunday close to Sunday close)."""
        out = np.full(self.Pmark.shape, np.nan)
        out[L:] = self.Pmark[L:] / self.Pmark[:-L] - 1
        return out

    def k_range(self, period):
        a, b = PERIODS[period] if isinstance(period, str) else period
        ka = self.week_of[(pd.Timestamp(a) - timedelta(days=1)).strftime("%Y-%m-%d")]
        kb = self.week_of[(pd.Timestamp(b) - timedelta(days=1)).strftime("%Y-%m-%d")]
        return ka, kb + 1  # weeks ka .. kb inclusive


# ---------------------------------------------------------------------------------------------- the engine

def engine(pn, weights_iter, ka, kb, R=None, DL=None, slip=None):
    """Run target weights (D, N) for marks ka..kb-1. Returns dict of arrays (D, T)."""
    R = pn.R if R is None else R
    DL = pn.DL if DL is None else DL
    slip = pn.slip if slip is None else slip
    fee = pn.fee
    out_log, out_cost, out_turn, out_n = [], [], [], []
    wd = None
    for k, w in zip(range(ka, kb), weights_iter):
        w = np.atleast_2d(w)
        if wd is None:
            wd = np.zeros_like(w)
        rate = fee + slip[k]
        dw = np.abs(w - wd)
        c = (dw * rate).sum(1)
        r = R[k]
        gross = (w * r).sum(1)
        grown = w * (1 + r)
        dlc = (grown * DL[k] * (fee + 0.005 * fee / FEE)).sum(1)  # forced sale: worst slippage bucket
        tot = 1 + gross - dlc
        f = (1 - c) * tot
        wd = np.where(DL[k], 0.0, grown) / np.maximum(tot, 1e-12)[:, None]
        if k == kb - 1:  # sell everything at the end
            f = f * (1 - (wd * (fee + slip[min(k + 1, len(slip) - 1)])).sum(1))
        out_log.append(np.log(np.maximum(f, 1e-12)))
        out_cost.append(c)
        out_turn.append(dw.sum(1))  # buys plus sells, as a share of the money
        out_n.append((w > 0).sum(1))
    st = lambda x: np.stack(x, 1)  # noqa: E731
    return {"log": st(out_log), "cost": st(out_cost), "turn": st(out_turn), "n": st(out_n)}


def n_hold(N, pool):
    return N if pool >= 2 * N else max(1, pool // 2)


def pick(score, mask, N, med, top=True):
    """Indices of the N best (or worst) scores among mask; ties by volume."""
    idx = np.flatnonzero(mask)
    if len(idx) == 0:
        return idx, 0
    n = n_hold(N, len(idx))
    s = score[idx] if top else -score[idx]
    order = np.lexsort((-med[idx], -s))
    return idx[order[:n]], len(idx)


def holdings_xs(pn, ka, kb, N, L, top=True):
    m = pn.mom(L)
    m4 = pn.mom(4)
    H, pools, halfweeks = [], [], 0
    for k in range(ka, kb):
        mask = pn.elig[k] & ~np.isnan(m[k]) & ~np.isnan(m4[k])
        idx, pool = pick(m[k], mask, N, pn.medw[k], top)
        h = np.zeros(len(pn.syms), dtype=bool)
        h[idx] = True
        H.append(h)
        pools.append(pool)
        halfweeks += pool < 2 * N
    return np.array(H), np.array(pools), halfweeks


def pool_mask(pn, k):
    m4 = pn.mom(4) if not hasattr(pn, "_m4") else pn._m4
    pn._m4 = m4
    return pn.elig[k] & ~np.isnan(m4[k])


def eq_weights(H):
    n = H.sum(1, keepdims=True)
    return np.where(H, 1.0 / np.maximum(n, 1), 0.0)


def matched_null(pn, H, ka, kb, wper=None, draws=DRAWS, seed=SEED, pools=None):
    """Random portfolios with the rule's count and number of new entries each week, from the same pool.
    wper: per-week weight per held coin (default 1/count)."""
    rng = np.random.default_rng(seed)
    N = len(pn.syms)
    held = np.zeros((draws, N), dtype=bool)
    prev = np.zeros(N, dtype=bool)
    for t, k in enumerate(range(ka, kb)):
        pm = pools[t] if pools is not None else pool_mask(pn, k)
        n_t = int(H[t].sum())
        e_t = int((H[t] & ~prev).sum())
        prev = H[t]
        keep = held & pm[None, :]
        nk = keep.sum(1)
        e = np.clip(e_t, n_t - nk, n_t)  # (draws,)
        retain = n_t - e
        # retain `retain` random coins of keep
        key = np.where(keep, rng.random((draws, N)), -1.0)
        order = np.argsort(-key, 1)
        rank = np.empty_like(order)
        np.put_along_axis(rank, order, np.arange(N)[None, :].repeat(draws, 0), 1)
        kept = keep & (rank < retain[:, None])
        cand = pm[None, :] & ~kept
        # coins not held last week first; just-dropped coins only if the pool runs short
        key2 = np.where(cand & ~held, rng.random((draws, N)), np.where(cand, rng.random((draws, N)) - 2, -9.0))
        order2 = np.argsort(-key2, 1)
        rank2 = np.empty_like(order2)
        np.put_along_axis(rank2, order2, np.arange(N)[None, :].repeat(draws, 0), 1)
        new = cand & (rank2 < e[:, None])
        held = kept | new
        if wper is None:
            w = np.where(held, 1.0 / max(n_t, 1), 0.0)
        else:
            w = np.where(held, wper[t], 0.0)
        yield w


def shuffled_states(states, draws=DRAWS, seed=SEED):
    rng = np.random.default_rng(seed + 1)
    return np.array([rng.permutation(states) for _ in range(draws)])  # (draws, T)


# ------------------------------------------------------------------------------------------------ statistics

def block_boot_p(x, B=BOOT, block=BLOCK, seed=SEED):
    """One-sided P that the mean of x is > 0: circular block bootstrap of the centred series."""
    x = np.asarray(x, float)
    T = len(x)
    if T < 2:
        return float("nan")
    rng = np.random.default_rng(seed + 7)
    x0 = x - x.mean()
    nb = math.ceil(T / block)
    starts = rng.integers(0, T, (B, nb))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]).reshape(B, -1)[:, :T] % T
    means = x0[idx].mean(1)
    return float((1 + (means >= x.mean()).sum()) / (B + 1))


def group_boot_p(x, groups, B=BOOT, seed=SEED):
    """One-sided P for mean(x) > 0, resampling whole groups (listing months)."""
    x = np.asarray(x, float)
    g = pd.Series(x - x.mean()).groupby(np.asarray(groups))
    sums, cnts = g.sum().values, g.count().values
    G = len(sums)
    if G < 2:
        return float("nan")
    rng = np.random.default_rng(seed + 11)
    pick_ = rng.integers(0, G, (B, G))
    means = sums[pick_].sum(1) / cnts[pick_].sum(1)
    return float((1 + (means >= x.mean()).sum()) / (B + 1))


def summarize(lg, cost=None, turn=None, nheld=None):
    lg = np.asarray(lg, float)
    T = len(lg)
    w = np.exp(np.cumsum(lg))
    peak = np.maximum.accumulate(np.concatenate([[1.0], w]))[1:]
    dd = float((w / peak - 1).min())
    cut = max(1, math.ceil(0.01 * T))
    wo = np.sort(lg)[:-cut]
    out = {"weeks": T, "ann_return": float(math.exp(lg.mean() * WPY) - 1),
           "ann_return_without_best_1pct_weeks": float(math.exp(wo.mean() * WPY) - 1),
           "worst_drawdown": dd, "usd_from_2000": float(2000 * math.exp(lg.sum())),
           "mean_weekly_log": float(lg.mean())}
    if cost is not None:
        out["cost_drag_per_year"] = float(np.mean(cost) * WPY)
        out["traded_weekly_buys_plus_sells"] = float(np.mean(turn))
        out["coins_held_median"] = float(np.median(nheld))
        out["coins_held_min_max"] = [int(np.min(nheld)), int(np.max(nheld))]
    return out


def compare(lg, bench_lg, null_lg=None):
    d = np.asarray(lg) - np.asarray(bench_lg)
    out = {"vs_btc_mean_weekly_log": float(d.mean()), "P_vs_btc": block_boot_p(d)}
    if null_lg is not None:
        e = np.asarray(lg) - np.asarray(null_lg)
        out.update({"vs_null_mean_weekly_log": float(e.mean()), "P_vs_null": block_boot_p(e),
                    "null_ann_return": float(math.exp(np.mean(null_lg) * WPY) - 1)})
    return out


# ------------------------------------------------------------------------------------------------- the rules

def holds_btc(pn, ka, kb):
    N = len(pn.syms)
    w = np.zeros(N)
    w[pn.btc] = 1.0
    return engine(pn, (w for _ in range(ka, kb)), ka, kb)


def holds_sym(pn, j, ka, kb):
    N = len(pn.syms)
    ws = []
    for k in range(ka, kb):
        w = np.zeros(N)
        if not np.isnan(pn.Pmark[k, j]):
            w[j] = 1.0
        ws.append(w)
    return engine(pn, iter(ws), ka, kb)


def ew_pool(pn, ka, kb):
    H = np.array([pool_mask(pn, k) for k in range(ka, kb)])
    return engine(pn, iter(eq_weights(H)), ka, kb), H


def run_holdings_rule(pn, H, ka, kb, wper=None, null=True, pools=None):
    W = eq_weights(H) if wper is None else np.where(H, wper[:, None], 0.0)
    res = engine(pn, iter(W), ka, kb)
    nl = None
    if null:
        nres = engine(pn, matched_null(pn, H, ka, kb, wper=wper, pools=pools), ka, kb)
        nl = nres["log"].mean(0)
    return res, nl


def alt_basket(pn, k, size=10):
    mask = pool_mask(pn, k).copy()
    mask[pn.btc] = False
    idx = np.flatnonzero(mask)
    idx = idx[np.argsort(-pn.medw[k][idx], kind="stable")[:size]]
    return idx


def alt_states(pn, ka, kb, v):
    """1 = hold the alt basket, 0 = hold BTC, for marks ka..kb-1."""
    K = len(pn.marks)
    A = np.zeros(K)
    for k in range(K - 1):
        idx = alt_basket(pn, k)
        A[k] = pn.R[k, idx].mean() if len(idx) else 0.0
    B = pn.R[:, pn.btc]
    st = []
    if v == "index":
        state = 0
        for k in range(ka, kb):
            mask = pool_mask(pn, k).copy()
            mask[pn.btc] = False
            age_ok = ~np.isnan(pn.Cf[pn.mpos[k] - 90]) if pn.mpos[k] >= 90 else np.zeros_like(mask)
            idx = np.flatnonzero(mask & age_ok)
            idx = idx[np.argsort(-pn.medw[k][idx], kind="stable")[:50]]
            p0 = pn.Cf[pn.mpos[k] - 90]
            r90 = pn.Pmark[k] / p0 - 1
            share = np.mean(r90[idx] > r90[pn.btc]) if len(idx) else 0.5
            if share >= 0.75:
                state = 1
            elif share <= 0.25:
                state = 0
            st.append(state)
    else:
        L = v
        for k in range(ka, kb):
            a = np.prod(1 + A[k - L:k])
            b = np.prod(1 + B[k - L:k])
            st.append(int(a > b))
    return np.array(st)


def alt_weights(pn, k, state):
    w = np.zeros(len(pn.syms))
    if state:
        idx = alt_basket(pn, k)
        w[idx] = 1.0 / len(idx)
    else:
        w[pn.btc] = 1.0
    return w


def run_states(pn, ka, kb, states, wfn, null=True):
    """wfn(k, state) gives the weights for state 0 or 1 at mark k; the null shuffles which weeks are 1."""
    W0 = [wfn(k, 0) for k in range(ka, kb)]
    W1 = [wfn(k, 1) for k in range(ka, kb)]
    res = engine(pn, (W1[t] if s else W0[t] for t, s in enumerate(states)), ka, kb)
    nl = None
    if null:
        S = shuffled_states(states)

        def gen():
            for t in range(len(states)):
                yield np.where(S[:, t][:, None] == 1, W1[t][None, :], W0[t][None, :])
        nl = engine(pn, gen(), ka, kb)["log"].mean(0)
    return res, nl


# ---- the daily reversal

def daily_reversal(pn, ka, kb, N, null=True):
    """Hold the N eligible coins with the lowest past-1-day return, close to close, daily; weekly logs."""
    m0, m1 = pn.mpos[ka], pn.mpos[kb]  # holding days end in (m0, m1]
    days = range(m0, m1)
    Cf = pn.Cf
    Nn = len(pn.syms)
    Rd = np.zeros((len(pn.days), Nn))
    DLd = np.zeros((len(pn.days), Nn), dtype=bool)
    for d in range(max(m0 - 1, 1), m1):
        p0, p1 = Cf[d], Cf[d + 1]
        gone = np.isnan(p1) & ~np.isnan(p0)
        Rd[d] = np.nan_to_num(np.where(gone, 0.0, p1 / p0 - 1))
        DLd[d] = gone
    H, pools = [], []
    for d in days:
        r1 = Cf[d] / Cf[d - 1] - 1
        mask = pn.elig_day[d] & ~np.isnan(r1) & ~np.isnan(Cf[d - 28])
        idx, pool = pick(r1, mask, N, np.nan_to_num(pn.med30[d]), top=False)
        h = np.zeros(Nn, dtype=bool)
        h[idx] = True
        H.append(h)
        pools.append(mask)
    H = np.array(H)
    res = engine(pn, iter(eq_weights(H)), m0, m1, R=Rd, DL=DLd, slip=pn.slip_day)
    nl = None
    if null:
        nres = engine(pn, matched_null(pn, H, m0, m1, pools=pools), m0, m1, R=Rd, DL=DLd, slip=pn.slip_day)
        nl = nres["log"]
    # weekly aggregation: holding day d (close d -> close d+1) belongs to week t with mark index ka+t
    wk = (np.arange(m0, m1) - m0) // 7
    T = kb - ka
    agg = lambda x: np.array([x[..., wk == t].sum(-1) for t in range(T)]).T  # noqa: E731
    out = {"log": agg(res["log"]), "cost": agg(res["cost"]), "turn": agg(res["turn"]),
           "n": np.array([[np.median(res["n"][0, wk == t]) for t in range(T)]])}
    return out, (agg(nl).mean(0) if null else None), np.array([p.sum() for p in pools])


# ---------------------------------------------------------------------------------------------- new listings

def listing_trades(pn, period):
    a, b = LISTING_PERIODS[period]
    cands = json.loads((WORK / "listing_candidates.json").read_text())
    ren = json.loads((HERE / "renames.json").read_text())
    drop = set(ren["not_new_listings_reasons"])
    btc_h = pd.DataFrame(json.loads((SCRATCH / "api_klines_1h" / "BTCUSDT.json").read_text())).iloc[:, [0, 4]]
    btc_h.columns = ["t", "c"]
    btc_h = btc_h.assign(t=pd.to_datetime(btc_h["t"], unit="ms"), c=btc_h["c"].astype(float)).set_index("t")["c"]
    first_hour = json.loads((WORK / "first_hour.json").read_text())
    days = pn.days
    lastpos_all = days.get_indexer(pd.to_datetime([pn.pairs[x]["last"] for x in pn.syms]))
    rows = []
    for c in cands:
        s, D = c["symbol"], c["first_day"]
        if not (a <= D <= b) or s in drop or s not in pn.ix:
            continue
        j = pn.ix[s]
        d0 = days.get_loc(pd.Timestamp(D))
        lastpos = days.get_loc(pd.Timestamp(pn.pairs[s]["last"]))
        fh = first_hour.get(s)
        for e, h in NL_GRID:
            if e == "h1":
                if not fh:
                    continue
                pin, tin = fh["close"], pd.Timestamp(fh["close_time"])
                bin_ = btc_h.asof(tin - pd.Timedelta(seconds=1))
                s_in, mark = 0.005, d0 - 1
                ex = d0 + h
            elif e == "c1":
                pin, bin_ = pn.C[d0, j], pn.Cf[d0, pn.btc]
                s_in, mark = float(slip_of(np.array([pn.C_q(d0, j)]))[0]), d0
                ex = d0 + h
            else:
                if d0 + 1 > lastpos:
                    continue
                pin, bin_ = pn.C[d0 + 1, j], pn.Cf[d0 + 1, pn.btc]
                s_in, mark = float(slip_of(np.array([np.median([pn.C_q(d0, j), pn.C_q(d0 + 1, j)])]))[0]), d0 + 1
                ex = d0 + 1 + h
            ex = min(ex, lastpos, len(days) - 1)
            if ex <= mark or np.isnan(pin):
                continue
            pout = pn.Cf[ex, j]
            vols = [pn.C_q(x, j) for x in range(max(d0, ex - 29), ex + 1)]
            s_out = float(slip_of(np.array([np.median(vols)]))[0]) * (pn.fee / FEE)
            s_in *= pn.fee / FEE
            net = (1 - pn.fee - s_in) * (pout / pin) * (1 - pn.fee - s_out)
            lg = math.log(net)
            blg = math.log(pn.Cf[ex, pn.btc] / bin_)
            # the pool's average coin over the same days (bought at the mark's close)
            pm = pn.elig_day[mark].copy()
            pm[j] = False
            idx = np.flatnonzero(pm)
            p0 = pn.Cf[mark, idx]
            lastc = pn.Cf[np.minimum(ex, lastpos_all[idx]), idx]
            sl = pn.slip_day[mark, idx]
            sl_out = pn.slip_day[ex, idx]
            pnet = (1 - pn.fee - sl) * (lastc / p0) * (1 - pn.fee - sl_out)
            plg = float(np.nanmean(np.log(pnet))) if len(idx) else float("nan")
            rows.append({"symbol": s, "day": D, "entry": e, "hold": h, "log": lg, "btc_log": blg,
                         "pool_log": plg, "ret": net - 1, "btc_ret": math.exp(blg) - 1,
                         "first_print_ret": (1 - pn.fee - 0.005) * (pout / pn.O_first(s)) * (1 - pn.fee - s_out) - 1
                         if e == "h1" else None})
    return pd.DataFrame(rows)


def listing_summary(df, e, h):
    x = df[(df.entry == e) & (df.hold == h)]
    if x.empty:
        return {"trades": 0}
    ex = x["log"] - x["btc_log"]
    ep = x["log"] - x["pool_log"]
    months = x["day"].str[:7]
    cut = max(1, math.ceil(0.01 * len(x)))
    wo = (ex.sort_values().iloc[:-cut]).mean()
    years = (pd.Timestamp(x["day"].max()) - pd.Timestamp(x["day"].min())).days / 365.25 or 1
    out = {"trades": int(len(x)), "trades_per_year": float(len(x) / max(years, 0.5)),
           "mean_ret": float(x["ret"].mean()), "median_ret": float(x["ret"].median()),
           "mean_btc_ret": float(x["btc_ret"].mean()),
           "mean_log_excess_btc": float(ex.mean()), "median_excess_btc_simple": float((x["ret"] - x["btc_ret"])
                                                                                      .median()),
           "share_beating_btc": float((ex > 0).mean()), "P_vs_btc": group_boot_p(ex.values, months.values),
           "mean_log_excess_pool": float(ep.mean()), "P_vs_null": group_boot_p(ep.values, months.values),
           "mean_log_excess_btc_without_best_1pct": float(wo),
           "usd_100_each_total_profit": float(100 * x["ret"].sum()),
           "usd_100_each_btc_profit": float(100 * x["btc_ret"].sum())}
    if e == "h1":
        out["context_first_print_mean_ret"] = float(x["first_print_ret"].mean())
    return out


# ----------------------------------------------------------------------------------------------- run a period

def run_period(pn, period, families=FAMILIES, only=None, keep_logs=False):
    ka, kb = pn.k_range(period)
    res = {"period": period if isinstance(period, str) else list(period),
           "weeks": [pn.marks[ka].strftime("%Y-%m-%d"), pn.marks[kb - 1].strftime("%Y-%m-%d")]}
    btc = holds_btc(pn, ka, kb)
    blg = btc["log"][0]
    res["btc_hold"] = summarize(blg)
    if pn.sol is not None and not np.isnan(pn.Pmark[ka, pn.sol]):
        res["sol_hold"] = summarize(holds_sym(pn, pn.sol, ka, kb)["log"][0])
    ew, Hpool = ew_pool(pn, ka, kb)
    res["ew_pool"] = summarize(ew["log"][0], ew["cost"][0], ew["turn"][0], ew["n"][0])
    res["ew_pool"].update(compare(ew["log"][0], blg))
    psz = Hpool.sum(1)
    res["pool_size"] = {"min": int(psz.min()), "median": float(np.median(psz)), "max": int(psz.max())}
    V, LOGS = {}, {}

    def add(name, r, nl, extra=None):
        LOGS[name] = r["log"][0]
        s = summarize(r["log"][0], r["cost"][0], r["turn"][0], r["n"][0])
        s.update(compare(r["log"][0], blg, nl))
        if extra:
            s.update(extra)
        V[name] = s
        print(period, name, {k: round(v, 4) if isinstance(v, float) else v for k, v in s.items()
                             if k in ("ann_return", "P_vs_btc", "P_vs_null")}, flush=True)

    want = (lambda n: True) if only is None else (lambda n: n in only)
    if "xs" in families:
        for N, L in XS_GRID:
            name = f"xs_N{N}_L{L}"
            if not want(name):
                continue
            H, pools, half = holdings_xs(pn, ka, kb, N, L)
            r, nl = run_holdings_rule(pn, H, ka, kb)
            add(name, r, nl, {"weeks_top_half_rule": int(half)})
        # context: long-short top quintile minus bottom quintile, equal weight, no borrow fee
        if only is None:
            ls = {}
            for L in (1, 2, 3, 4):
                m = pn.mom(L)
                gross, net = [], []
                wl_prev = ws_prev = None
                for k in range(ka, kb):
                    mask = pool_mask(pn, k) & ~np.isnan(m[k])
                    idx = np.flatnonzero(mask)
                    q = max(1, len(idx) // 5)
                    o = idx[np.argsort(-m[k][idx], kind="stable")]
                    top, bot = o[:q], o[-q:]
                    g = pn.R[k, top].mean() - pn.R[k, bot].mean()
                    wl = np.zeros(len(pn.syms)); wl[top] = 1 / q  # noqa: E702
                    ws = np.zeros(len(pn.syms)); ws[bot] = 1 / q  # noqa: E702
                    rate = pn.fee + pn.slip[k]
                    c = (np.abs(wl - (wl_prev if wl_prev is not None else 0)) * rate).sum() + \
                        (np.abs(ws - (ws_prev if ws_prev is not None else 0)) * rate).sum()
                    wl_prev, ws_prev = wl, ws
                    gross.append(g)
                    net.append(g - c)
                ls[f"L{L}"] = {"mean_weekly_gross": float(np.mean(gross)), "mean_weekly_net": float(np.mean(net)),
                               "P_gross_gt_0": block_boot_p(gross), "P_net_gt_0": block_boot_p(net)}
            res["context_long_short_quintiles"] = ls
    if "ts" in families:
        for u, L in TS_GRID:
            name = f"ts_{u}_L{L}"
            if not want(name):
                continue
            m = pn.mom(L)
            if u == "btc":
                states = np.array([int(m[k, pn.btc] > 0) for k in range(ka, kb)])

                def wfn(k, s):
                    w = np.zeros(len(pn.syms))
                    w[pn.btc] = float(s)
                    return w
                r, nl = run_states(pn, ka, kb, states, wfn)
                add(name, r, nl, {"weeks_invested_share": float(states.mean())})
            else:
                H, wper, pools = [], [], []
                for k in range(ka, kb):
                    pm = pool_mask(pn, k)
                    H.append(pm & (m[k] > 0))
                    wper.append(1.0 / max(pm.sum(), 1))
                    pools.append(pm)
                H, wper = np.array(H), np.array(wper)
                r, nl = run_holdings_rule(pn, H, ka, kb, wper=wper, pools=pools)
                add(name, r, nl, {"mean_invested_share": float((H.sum(1) * wper).mean())})
    if "rev" in families:
        for hz, N in REV_GRID:
            name = f"rev_{hz}_N{N}"
            if not want(name):
                continue
            if hz == "w1":
                H, pools, half = holdings_xs(pn, ka, kb, N, 1, top=False)
                r, nl = run_holdings_rule(pn, H, ka, kb)
                add(name, r, nl, {"weeks_top_half_rule": int(half)})
            else:
                r, nl, psz_d = daily_reversal(pn, ka, kb, N)
                add(name, r, nl, {"daily_pool_median": float(np.median(psz_d))})
    if "alt" in families:
        for v in ALT_GRID:
            name = f"alt_{v if v == 'index' else 'L' + str(v)}"
            if not want(name):
                continue
            states = alt_states(pn, ka, kb, v)
            r, nl = run_states(pn, ka, kb, states, lambda k, s: alt_weights(pn, k, s))
            add(name, r, nl, {"weeks_in_alts_share": float(states.mean())})
        if only is None:
            r = engine(pn, (alt_weights(pn, k, 1) for k in range(ka, kb)), ka, kb)
            res["alt_basket_hold"] = summarize(r["log"][0], r["cost"][0], r["turn"][0], r["n"][0])
    res["variants"] = V
    if keep_logs:
        res["logs"] = LOGS
    if "nl" in families:
        df = listing_trades(pn, period)
        res["listings"] = {f"nl_{e}_h{h}": listing_summary(df, e, h) for e, h in NL_GRID}
        df.to_csv(HERE / f"listing_trades_{period}.csv", index=False, float_format="%.6g")
    return res


def _cq(pn):
    Q = pd.read_parquet(WORK / "qvol.parquet").values
    opn = pd.read_parquet(WORK / "open.parquet")
    pn.C_q = lambda d, j: float(np.nan_to_num(Q[d, j]))
    first_open = {s: float(opn[s].dropna().iloc[0]) for s in opn.columns if opn[s].notna().any()}
    pn.O_first = lambda s: first_open[s]


def freeze():
    fit = json.loads((HERE / "results_fit.json").read_text())
    V = fit["variants"]
    picks = {}
    for fam in ("xs", "ts", "rev", "alt"):
        best = max((n for n in V if n.startswith(fam + "_")), key=lambda n: V[n]["mean_weekly_log"])
        picks[fam] = {"variant": best, "fit_mean_weekly_log": V[best]["mean_weekly_log"],
                      "fit_ann_return": V[best]["ann_return"]}
    L = fit["listings"]
    best = max(L, key=lambda n: L[n]["mean_log_excess_btc"] if L[n].get("trades") else -9)
    picks["nl"] = {"variant": best, "fit_mean_log_excess_btc": L[best]["mean_log_excess_btc"]}
    picks["rule"] = ("highest mean weekly log return after costs on the fit weeks (listings: highest mean per-trade "
                     "log return minus BTC's); bar P < 0.01 vs BTC and vs the random null, scored once")
    (HERE / "frozen.json").write_text(json.dumps(picks, indent=1))
    print(json.dumps(picks, indent=1))


PUB = {  # (working paper, journal) dates; windows run from the first Monday on/after each to Nov 23, 2026
    "ts": [("Liu & Tsyvinski WP", "2018-08-06"), ("Liu & Tsyvinski RFS", "2021-06-07")],
    "xs": [("Liu, Tsyvinski & Wu WP", "2019-05-06"), ("Liu, Tsyvinski & Wu JF", "2022-04-04")],
    "rev": [("Zaremba et al. IRFA", "2021-11-01")],
    "alt": [],
    "nl": [("Li et al. SSRN", "2024-02-05")],
}


def context():
    """After scoring: windows after publication, calendar years, and robustness for the frozen picks."""
    fz = json.loads((HERE / "frozen.json").read_text())
    picks = {fam: fz[fam]["variant"] for fam in FAMILIES}
    out = {"picks": picks, "after_publication": {}, "calendar_years": {}, "robustness": {}}
    pn = Panel()
    _cq(pn)
    for fam, wins in PUB.items():
        for label, start in wins:
            if fam == "nl":
                LISTING_PERIODS[label] = (start, LISTING_PERIODS["scored"][1])
                df = listing_trades(pn, label)
                e, h = picks["nl"].split("_")[1], int(picks["nl"].rsplit("_h", 1)[1])
                out["after_publication"][label] = {picks["nl"]: listing_summary(df, e, h)}
                continue
            r = run_period(pn, (start, PERIODS["scored"][1]), families=[fam], only={picks[fam]})
            out["after_publication"][label] = {"window": r["weeks"], picks[fam]: r["variants"][picks[fam]],
                                               "btc_hold": r["btc_hold"]}
    # calendar years over all weeks, one continuous run each
    ka, kb = pn.k_range(("2018-01-01", PERIODS["scored"][1]))
    years = np.array([m.year for m in pn.marks[ka:kb] + timedelta(days=1)])
    series = {"btc_hold": holds_btc(pn, ka, kb)["log"][0], "ew_pool": ew_pool(pn, ka, kb)[0]["log"][0]}
    for fam in ("xs", "ts", "rev", "alt"):
        r = run_period(pn, ("2018-01-01", PERIODS["scored"][1]), families=[fam], only={picks[fam]}, keep_logs=True)
        series[picks[fam]] = r["logs"][picks[fam]]
    if pn.sol is not None:
        kso = next(k for k in range(ka, kb) if not np.isnan(pn.Pmark[k, pn.sol]))
        sl = holds_sym(pn, pn.sol, kso, kb)["log"][0]
        series["sol_hold"] = np.concatenate([np.full(kso - ka, np.nan), sl])
    for name, lg in series.items():
        out["calendar_years"][name] = {int(y): (float(math.exp(np.nansum(lg[years == y])) - 1)
                                                if not np.isnan(lg[years == y]).all() else None)
                                       for y in sorted(set(years))}
    # robustness on the scored weeks: trade one day later; double costs
    for label, kw in (("trade_one_day_later", {"delay_days": 1}), ("double_costs", {"cost_mult": 2.0})):
        p2 = Panel(**kw)
        _cq(p2)
        rr = {}
        for fam in ("xs", "ts", "rev", "alt"):
            r = run_period(p2, "scored", families=[fam], only={picks[fam]})
            rr[picks[fam]] = r["variants"][picks[fam]]
        if kw.get("cost_mult"):
            df = listing_trades(p2, "scored")
            e, h = picks["nl"].split("_")[1], int(picks["nl"].rsplit("_h", 1)[1])
            rr[picks["nl"]] = listing_summary(df, e, h)
        out["robustness"][label] = rr
    (HERE / "results_context.json").write_text(json.dumps(out, indent=1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--period", choices=["fit", "scored"])
    ap.add_argument("--freeze", action="store_true")
    ap.add_argument("--context", action="store_true")
    ap.add_argument("--families", default=",".join(FAMILIES))
    a = ap.parse_args()
    if a.freeze:
        return freeze()
    if a.context:
        return context()
    if a.period == "scored" and not (HERE / "frozen.json").exists():
        sys.exit("frozen.json must be committed before the scored years are computed")
    pn = Panel()
    _cq(pn)
    fams = a.families.split(",")
    res = run_period(pn, a.period, families=fams)
    f = HERE / f"results_{a.period}.json"
    if f.exists() and set(fams) != set(FAMILIES):  # a partial run: merge into the earlier one
        old = json.loads(f.read_text())
        old["variants"].update(res.pop("variants"))
        old.update(res)
        res = old
    f.write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
    _ = date
