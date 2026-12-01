"""Signals, rules, costs, metrics, the bootstrap and the random-timing null (PLAN.md sections 1, 2, 5-7)."""
import math
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import COINS, PERP_COST, SPOT_COST, WARM_START, daily_mean, premium, usd_per_usdt  # noqa: E402

HOUR = pd.Timedelta(hours=1)
DAY = pd.Timedelta(days=1)

# ---------- the grids (PLAN section 5) ----------
THRESH = [("level", -0.0005), ("level", 0.0), ("level", 0.0005), ("level", 0.001), ("rel", 0.0), ("rel", 0.0005)]


def grid(variant):
    if variant == "V1":
        return [{"form": f, "L": L, "kind": k, "X": x} for f in ("spot", "perp") for L in (1, 6, 24) for k, x in THRESH]
    if variant == "V2":
        return [{"form": f, "L": L, "kind": k, "X": x} for f in ("spot", "perp") for L in (1, 7) for k, x in THRESH]
    if variant == "V3":
        return [{"form": f, "L": L, "kind": k, "X": x, "source": s}
                for s in ("own", "BTC") for f in ("spot", "perp") for L in (1, 7) for k, x in THRESH]
    if variant == "V4":
        return [{"form": "spot", "L": L, "Y": y, "Z": z} for L in (1, 24, 168) for y in (0.0, 0.0005, 0.001)
                for z in (0.0, 0.0005)]
    raise ValueError(variant)


def name(c):
    return ",".join(f"{k}={c[k]}" for k in sorted(c))


# ---------- the premium on a full hourly grid ----------
def premia(d, end):
    """Adjusted and raw hourly premia for each coin on the hourly grid [WARM_START, end) (NaN where missing),
    plus U and its source."""
    hours = pd.date_range(WARM_START, end - HOUR, freq="h", tz="UTC")
    u, usrc = usd_per_usdt(d["cb_usdt"], d["bn_usdc"], hours)
    out = {"U": u, "U_src": usrc}
    for c in COINS:
        out[c] = premium(d[f"cb_{c}"], d[f"bn_{c}"], u).reindex(hours)
        out[f"{c}_raw"] = premium(d[f"cb_{c}"], d[f"bn_{c}"], pd.Series(1.0, index=hours)).reindex(hours)
    return out


# ---------- signals ----------
def sig_hourly(p, L, kind):
    """S_L(h) = mean of p over h-L+1..h (at least half present); 'rel' subtracts the median of the 720 hours before
    the window (at least 480 present). p is on a full hourly grid."""
    s = p.rolling(L, min_periods=math.ceil(L / 2)).mean()
    if kind == "rel":
        s = s - p.shift(L).rolling(720, min_periods=480).median()
    return s


def sig_daily(P, L, kind):
    """D_L(d) = mean of the daily premium over d-L+1..d (at least half present); 'rel' subtracts the median of the
    90 days before the window (at least 60 present). P is on a full daily grid."""
    s = P.rolling(L, min_periods=math.ceil(L / 2)).mean()
    if kind == "rel":
        s = s - P.shift(L).rolling(90, min_periods=60).median()
    return s


def threshold_state(S, X, form):
    """State after each decision time: 1 while S > X, else 0 (spot) or -1 (perp); a missing S keeps the last state;
    before the first signal: 0."""
    lo = 0.0 if form == "spot" else -1.0
    st = pd.Series(np.where(S > X, 1.0, lo), index=S.index).where(S.notna())
    return st.ffill().fillna(0.0)


def exit_state(S, Y, Z):
    """Variant 4: in by default; out when S < -Y; back in when S > Z; else keep the last state."""
    st = pd.Series(np.where(S < -Y, 0.0, np.where(S > Z, 1.0, np.nan)), index=S.index)
    return st.ffill().fillna(1.0)


def positions(state, periods, step):
    """The position held over each period t in `periods` is the state decided at t - step (one period earlier)."""
    return state.reindex(periods - step).to_numpy()


# ---------- prices, returns, funding ----------
def price_path(open_s, close_s, start, end, step):
    """Prices at start, start+step, ..., end: the kline open at each instant (a missing one takes the last earlier
    open); at `end`, the open if known, else the last close before it (the fit run is cut at `end`)."""
    times = pd.date_range(start, end, freq=step, tz="UTC")
    o = open_s.reindex(open_s.index.union(times)).ffill().reindex(times)
    if end not in open_s.index:
        o.iloc[-1] = close_s[close_s.index < end].iloc[-1]
    return o


def period_returns(prices):
    """r[t] = price(t+step) / price(t) - 1, indexed by t."""
    return (prices.shift(-1) / prices - 1).iloc[:-1]


def funding_per_period(fund, periods, step):
    """Sum of funding settlements charged to the position held over each period: a settlement at t_f belongs to the
    period that ends at t_f (or contains it)."""
    if fund is None or len(fund) == 0:
        return np.zeros(len(periods))
    bucket = (fund.index - pd.Timedelta(minutes=1)).floor("h" if step == HOUR else "D")
    s = pd.Series(fund.to_numpy(), index=bucket).groupby(level=0).sum()
    return s.reindex(periods).fillna(0.0).to_numpy()


def strategy_returns(pos, r, cost, f=None, start_pos=0.0):
    """Net return of holding `pos` over each period: (1 - cost |pos_t - pos_t-1|) (1 + pos_t r_t - pos_t f_t) - 1."""
    pos = np.asarray(pos, float)
    r = np.asarray(r, float)
    f = np.zeros_like(r) if f is None else np.asarray(f, float)
    prev = np.concatenate([[start_pos], pos[:-1]])
    return (1 - cost * np.abs(pos - prev)) * (1 + pos * r - pos * f) - 1


def hold_returns(r, cost=SPOT_COST):
    out = np.asarray(r, float).copy()
    out[0] = (1 - cost) * (1 + out[0]) - 1
    return out


def weekly(r, per_week):
    r = np.asarray(r, float)
    n = len(r) // per_week
    assert n * per_week == len(r), "the period must be whole weeks"
    return np.prod(1 + r.reshape(n, per_week), axis=1) - 1


def cagr(w, per_year=52):
    w = np.asarray(w, float)
    return float(np.prod(1 + w) ** (per_year / len(w)) - 1)


def sharpe(w, per_year=52):
    w = np.asarray(w, float)
    sd = w.std(ddof=1)
    return float(w.mean() / sd * np.sqrt(per_year)) if sd > 0 else 0.0


def max_drawdown(r):
    v = np.concatenate([[1.0], np.cumprod(1 + np.asarray(r, float))])
    return float((v / np.maximum.accumulate(v) - 1).min())


def switches(pos, start_pos=0.0):
    pos = np.asarray(pos, float)
    prev = np.concatenate([[start_pos], pos[:-1]])
    return int((pos != prev).sum())


# ---------- statistics (PLAN section 7) ----------
def block_indices(n, B, block, rng):
    nb = int(np.ceil(n / block))
    starts = rng.integers(0, n, size=(B, nb))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]) % n
    return idx.reshape(B, nb * block)[:, :n]


def boot_p(a, b, B=10000, block=4, seed=20261201):
    """Paired circular block bootstrap over weeks, centred: one-sided P for 'a beats b' on CAGR and on Sharpe; also
    the uncentred share of resamples where a did not beat b."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    n = len(a)
    idx = block_indices(n, B, block, np.random.default_rng(seed))
    A, Bm = a[idx], b[idx]

    def cg(X):
        return np.prod(1 + X, axis=1) ** (52 / n) - 1

    def sh(X):
        sd = X.std(axis=1, ddof=1)
        return np.where(sd > 0, X.mean(axis=1) / np.where(sd > 0, sd, 1) * np.sqrt(52), 0.0)

    d_c, d_s = cagr(a) - cagr(b), sharpe(a) - sharpe(b)
    dc, ds = cg(A) - cg(Bm), sh(A) - sh(Bm)
    return {"d_cagr": d_c, "d_sharpe": d_s,
            "p_cagr": float((1 + np.sum(dc - d_c >= d_c)) / (B + 1)),
            "p_sharpe": float((1 + np.sum(ds - d_s >= d_s)) / (B + 1)),
            "share_not_better_cagr": float(np.mean(dc <= 0)), "share_not_better_sharpe": float(np.mean(ds <= 0))}


def spells(pos):
    pos = np.asarray(pos, float)
    cut = np.flatnonzero(np.diff(pos) != 0) + 1
    starts = np.concatenate([[0], cut])
    lens = np.diff(np.concatenate([starts, [len(pos)]]))
    return pos[starts], lens


def shuffle_positions(pos, rng):
    """Shuffle the spells of each value separately and alternate them from the same starting value: time in market,
    spell lengths and the number of switches are kept."""
    vals, lens = spells(pos)
    first = vals[0]
    other = [v for v in np.unique(vals) if v != first]
    a = lens[vals == first].copy()
    b = lens[vals != first].copy()
    rng.shuffle(a)
    rng.shuffle(b)
    seq_v = np.empty(len(lens))
    seq_l = np.empty(len(lens), dtype=np.int64)
    seq_v[0::2], seq_l[0::2] = first, a
    if len(b):
        seq_v[1::2], seq_l[1::2] = other[0], b
    return np.repeat(seq_v, seq_l)


def random_timing(pos, r, cost, f, per_week, rule_cagr, rule_sharpe, start_pos=0.0, B=10000, seed=20261202):
    rng = np.random.default_rng(seed)
    cg, sh = np.empty(B), np.empty(B)
    for i in range(B):
        p = shuffle_positions(pos, rng)
        w = weekly(strategy_returns(p, r, cost, f, start_pos), per_week)
        cg[i], sh[i] = cagr(w), sharpe(w)
    return {"p_cagr": float((1 + np.sum(cg >= rule_cagr - 1e-12)) / (B + 1)),
            "p_sharpe": float((1 + np.sum(sh >= rule_sharpe - 1e-12)) / (B + 1)),
            "rand_cagr_median": float(np.median(cg)), "rand_sharpe_median": float(np.median(sh)),
            "rand_cagr_p95": float(np.quantile(cg, 0.95)), "rand_sharpe_p95": float(np.quantile(sh, 0.95))}


# ---------- one market: everything a rule needs on a period ----------
class Market:
    """Premia, prices, returns and funding on [start, end) for hourly and daily decisions."""

    def __init__(self, d, prem, start, end):
        self.start, self.end = start, end
        self.prem = prem
        self.hours = pd.date_range(start, end - HOUR, freq="h", tz="UTC")
        self.days = pd.date_range(start, end - DAY, freq="D", tz="UTC")
        self.r, self.f = {}, {}
        for c in COINS:
            for step, per in ((HOUR, self.hours), (DAY, self.days)):
                k = "h" if step == HOUR else "d"
                sp = price_path(d[f"bn_{c}_open"], d[f"bn_{c}"], start, end, step)
                self.r[(c, "spot", k)] = period_returns(sp).to_numpy()
                pp = price_path(d[f"pp_{c}_open"], d[f"pp_{c}_close"], start, end, step)
                self.r[(c, "perp", k)] = period_returns(pp).to_numpy()
                self.f[(c, k)] = funding_per_period(d[f"fund_{c}"], per, step)
        self.daily = {k: daily_mean(v.dropna()) for k, v in prem.items() if k in COINS or k.endswith("_raw")}

    def state(self, coin, cand, variant, raw=False):
        """The decision state series (indexed by decision time) for a candidate."""
        sc = coin if cand.get("source", "own") == "own" else "BTC"
        key = f"{sc}_raw" if raw else sc
        if variant in ("V1", "V4"):
            p = self.prem[key]
            S = sig_hourly(p, cand["L"], cand.get("kind", "level"))
            if variant == "V4":
                return exit_state(S, cand["Y"], cand["Z"])
            return threshold_state(S, cand["X"], cand["form"])
        P = self.daily[key]
        P = P.reindex(pd.date_range(P.index.min(), self.end - DAY, freq="D", tz="UTC"))
        S = sig_daily(P, cand["L"], cand["kind"])
        return threshold_state(S, cand["X"], cand["form"])

    def run(self, coin, cand, variant, raw=False):
        k = "h" if variant in ("V1", "V4") else "d"
        per, step = (self.hours, HOUR) if k == "h" else (self.days, DAY)
        st = self.state(coin, cand, variant, raw)
        pos = positions(st, per, step)
        assert not np.isnan(pos).any()
        form = cand["form"]
        r = self.r[(coin, form, k)]
        f = self.f[(coin, k)] if form == "perp" else None
        cost = SPOT_COST if form == "spot" else PERP_COST
        net = strategy_returns(pos, r, cost, f)
        return pos, r, f, cost, net, (168 if k == "h" else 7)

    def hold(self, coin, k):
        return hold_returns(self.r[(coin, "spot", k)])

    def hold_perp(self, coin, k):
        r, f = self.r[(coin, "perp", k)], self.f[(coin, k)]
        return strategy_returns(np.ones(len(r)), r, PERP_COST, f)


def summarize(net, pos, per_week, start_pos=0.0, form="spot", f=None):
    w = weekly(net, per_week)
    years = len(net) / per_week / 52.1775
    out = {"cagr": cagr(w), "sharpe": sharpe(w), "end_2000": float(2000 * np.prod(1 + np.asarray(net))),
           "max_dd": max_drawdown(net), "switches": switches(pos, start_pos),
           "switches_per_year": switches(pos, start_pos) / years, "years": years}
    pos = np.asarray(pos, float)
    if form == "spot":
        out["time_in"] = float(np.mean(pos > 0))
    else:
        out["time_short"] = float(np.mean(pos < 0))
        if f is not None:
            out["funding_paid_per_year"] = float(np.sum(pos * np.asarray(f)) / years)
    cost = SPOT_COST if form == "spot" else PERP_COST
    out["costs_per_year"] = float(cost * np.sum(np.abs(np.diff(np.concatenate([[start_pos], pos])))) / years)
    return out, w


def all_candidates():
    out = []
    for v in ("V1", "V2", "V4"):
        out += [("BTC", v, c) for c in grid(v)]
    for coin in ("ETH", "SOL"):
        out += [(coin, "V3", c) for c in grid("V3")]
    return out


def choose(rows):
    """Highest fit Sharpe; a candidate within 0.01 of the best with fewer switches wins the tie."""
    best = max(r["sharpe"] for r in rows)
    near = [r for r in rows if r["sharpe"] >= best - 0.01]
    return min(near, key=lambda r: (r["switches"], -r["sharpe"]))

