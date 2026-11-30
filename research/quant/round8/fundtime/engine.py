"""The rules, the nulls and the statistics (PLAN.md sections 3-5). Times are minute indexes on the grid from T0."""
import json
import os
import sys
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
from common import FIT_END, HERE, N_MIN, T0, T_END, raw_dir
from prepare import arrays

# Costs fixed in PLAN section 3 (per side)
COST = {"perp": 0.0005 + 0.0002, "spot": 0.0010 + 0.0002}
MAKER = {"perp": 0.0002, "spot": 0.00075}
K = 5
ALPHA = 0.05 / K
SCORE_LAST = pd.Timestamp("2026-11-29 16:00")
GRID_V1 = [(m, hi, lo) for m in (60, 30, 15, 5) for hi in (0.0002, 0.0003, 0.0005, 0.0010)
           for lo in (None, 0.0, -0.0001, -0.0003)]
GRID_V2 = [(h, hi) for h in (15, 30, 60) for hi in (0.0002, 0.0003, 0.0005, 0.0010)]
DAY = 1440
WEEK_OFFSET = (T0.weekday())  # T0 is a Wednesday: Monday-based week = (day + 2) // 7


def tmin(ts):
    return int((pd.Timestamp(ts) - T0) / pd.Timedelta(minutes=1))


def week_of(t):
    return (np.asarray(t) // DAY + WEEK_OFFSET) // 7


def px(arr, t):
    """Price at time t = close of the bar opening at t - 1 (NaN outside the grid)."""
    t = np.asarray(t)
    i = t - 1
    ok = (i >= 0) & (i < len(arr))
    out = np.full(t.shape, np.nan)
    out[ok] = arr[i[ok]]
    return out


class Coin:
    """Per-coin data: closes, volumes, predicted funding at every minute, settlements, and the signal source."""

    def __init__(self, coin, use_last_settled=None):
        pan = raw_dir("panel")
        self.coin = coin
        self.spot, self.spot_v = arrays(coin, "spot")
        self.perp, self.perp_v = arrays(coin, "perp")
        self.fhat = np.load(pan / f"fhat_{coin}.npy")
        ev = pd.read_parquet(pan / f"events_{coin}.parquet")
        chk = json.loads((HERE / "checks.json").read_text())[coin]
        self.rebuild_ok = chk["rebuild_fit"]["passes"]
        if use_last_settled is None:
            use_last_settled = not self.rebuild_ok
        self.use_last_settled = use_last_settled
        if not self.rebuild_ok:  # PLAN section 2: November events are dropped when the rebuild fails
            ev = ev[ev["src"] == "file"]
        # the settled rate known right after T: the file's, or the rebuilt one in November 2026
        ev["F8_known"] = np.where(ev["src"] == "file", ev["F8"], ev["F_rebuilt8"])
        ev["F8_prev_known"] = ev["F8_known"].shift(1)
        self.ev = ev.reset_index(drop=True)
        self.st = self.ev["t"].to_numpy()
        # last settled rate (known) at every minute: for the post-settlement null and the last-settled signal
        self.last_rate = np.full(N_MIN + 1, np.nan)
        idx = np.searchsorted(self.st, np.arange(N_MIN + 1), side="right") - 1  # last settlement <= t
        okk = idx >= 0
        self.last_rate[okk] = self.ev["F8_known"].to_numpy()[idx[okk]]
        # distance from every minute to the nearest settlement
        r = np.arange(N_MIN + 1)
        j = np.searchsorted(self.st, r)
        d1 = np.abs(r - self.st[np.clip(j, 0, len(self.st) - 1)])
        d0 = np.abs(r - self.st[np.clip(j - 1, 0, len(self.st) - 1)])
        self.dist = np.minimum(d0, d1)

    def signal_pre(self, t_entry):
        """The funding signal known at entry before a settlement: F^ (or the last settled rate if the rebuild fails)."""
        t_entry = np.asarray(t_entry)
        if self.use_last_settled:
            return self.last_rate[np.clip(t_entry - 1, 0, N_MIN)]
        return self.fhat[np.clip(t_entry, 0, N_MIN)]

    def events(self, period):
        ev = self.ev
        if period == "fit":
            return ev[ev["time"] < FIT_END]
        if period == "score":
            return ev[(ev["time"] >= FIT_END) & (ev["time"] <= SCORE_LAST)]
        return ev[ev["time"] <= SCORE_LAST]


def sides_pre(sig, hi, lo):
    side = np.zeros(len(sig))
    side[sig >= hi] = -1.0
    if lo is not None:
        side[(sig < 0) if lo == 0.0 else (sig <= lo)] = 1.0
    return side


def v1_trades(c, anchors, m, hi, lo, cost=None, signal=None):
    """Pre-anchor rule on the perp: entry at anchor - m, exit at the anchor (just before it)."""
    cost = COST["perp"] if cost is None else cost
    anchors = np.asarray(anchors)
    sig = c.signal_pre(anchors - m) if signal is None else signal
    side = sides_pre(sig, hi, lo)
    p0, p1 = px(c.perp, anchors - m), px(c.perp, anchors)
    gross = side * (p1 / p0 - 1)
    keep = (side != 0) & np.isfinite(gross)
    return pd.DataFrame({"coin": c.coin, "t": anchors[keep], "side": side[keep], "gross": gross[keep],
                         "net": gross[keep] - 2 * cost, "sig": sig[keep]})


def v2_trades(c, anchors, rates, h, hi, cost=None):
    """Post-settlement rebound on spot: buy at anchor + 1, sell at anchor + 1 + h, when the settled rate >= hi."""
    cost = COST["spot"] if cost is None else cost
    anchors = np.asarray(anchors)
    rates = np.asarray(rates, dtype=float)
    p0, p1 = px(c.spot, anchors + 1), px(c.spot, anchors + 1 + h)
    gross = p1 / p0 - 1
    keep = (rates >= hi) & np.isfinite(gross)
    return pd.DataFrame({"coin": c.coin, "t": anchors[keep], "side": 1.0, "gross": gross[keep],
                         "net": gross[keep] - 2 * cost, "sig": rates[keep]})


def tstat(x):
    x = np.asarray(x)
    if len(x) < 2 or np.std(x, ddof=1) == 0:
        return np.nan
    return float(np.mean(x) / (np.std(x, ddof=1) / np.sqrt(len(x))))


def week_bootstrap(trades, B=10_000, seed=1):
    """One-sided P for mean net per trade > 0 by resampling ISO weeks (centred), plus the uncentred share <= 0."""
    w = week_of(trades["t"].to_numpy())
    g = pd.DataFrame({"w": w, "x": trades["net"].to_numpy()}).groupby("w")["x"].agg(["sum", "count"])
    S, C = g["sum"].to_numpy(), g["count"].to_numpy()
    obs = S.sum() / C.sum()
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(S), size=(B, len(S)))
    boot = S[idx].sum(1) / C[idx].sum(1)
    return {"mean": float(obs), "p_centred": float(np.mean(boot - obs >= obs)),
            "share_boot_le_0": float(np.mean(boot <= 0)), "weeks": int(len(S)),
            "ci95": [float(np.quantile(boot, 0.025)), float(np.quantile(boot, 0.975))]}


def _eligible_sorted(c, cond, need_prices):
    base = (c.dist >= 90) & cond
    for arr, off in need_prices:
        base &= np.isfinite(px(arr, np.arange(N_MIN + 1) + off))
    return np.flatnonzero(base)


def random_null(c, trades, kind, params, B=2000, seed=7):
    """Each trade redrawn at a random eligible minute of its event's UTC day (else its week). Returns per-draw sums
    and counts (to be pooled across coins)."""
    rng = np.random.default_rng(seed)
    sums, cnts = np.zeros(B), np.zeros(B)
    allr = np.arange(N_MIN + 1)
    if kind == "v1":
        m, hi, lo, cost = params
        sig = c.signal_pre(np.clip(allr - m, 0, None))
        conds = {-1.0: sig >= hi}
        if lo is not None:
            conds[1.0] = (sig < 0) if lo == 0.0 else (sig <= lo)
        need = [(c.perp, -m), (c.perp, 0)]
    else:
        h, hi, cost = params
        lr = c.last_rate[np.clip(allr - 1, 0, None)]  # last settled before r
        conds = {1.0: lr >= hi}
        need = [(c.spot, 1), (c.spot, 1 + h)]
    with np.errstate(invalid="ignore"):
        elig = {s: _eligible_sorted(c, cnd, need) for s, cnd in conds.items()}
    t = trades["t"].to_numpy()
    day = t // DAY
    n_missing = 0
    for s in np.unique(trades["side"]):
        E = elig[s]
        Eday, Ewk = E // DAY, week_of(E)
        sel = trades["side"].to_numpy() == s
        for d in np.unique(day[sel]):
            n = int(np.sum(sel & (day == d)))
            lo_i, hi_i = np.searchsorted(Eday, d), np.searchsorted(Eday, d, side="right")
            pool = E[lo_i:hi_i]
            if len(pool) == 0:
                w = (d + WEEK_OFFSET) // 7
                pool = E[(Ewk == w)]
            if len(pool) == 0:
                n_missing += n
                continue
            r = pool[rng.integers(0, len(pool), size=(n, B))]
            if kind == "v1":
                g = s * (px(c.perp, r) / px(c.perp, r - m) - 1)
            else:
                g = px(c.spot, r + 1 + h) / px(c.spot, r + 1) - 1
            sums += (g - 2 * cost).sum(0)
            cnts += n
    return sums, cnts, n_missing


def null_p(obs_mean, sums, cnts):
    means = sums / cnts
    return {"p_null": float((1 + np.sum(means >= obs_mean)) / (1 + len(means))),
            "null_mean": float(means.mean()), "null_q95": float(np.quantile(means, 0.95)),
            "null_q99": float(np.quantile(means, 0.99))}


def session_anchors(start, end):
    """Weekday 01:30 UTC (Hong Kong/Shanghai open) and 09:30 New York time (NYSE open), as minute indexes."""
    days = pd.date_range(start.normalize(), end.normalize(), freq="D")
    days = days[days.weekday < 5]
    hk = days + pd.Timedelta(hours=1, minutes=30)
    ny = [pd.Timestamp(d.date().isoformat() + " 09:30", tz=ZoneInfo("America/New_York")).tz_convert("UTC")
          .tz_localize(None) for d in days]
    out = pd.DataFrame({"time": list(hk) + ny, "which": ["asia_0130"] * len(hk) + ["ny_open"] * len(ny)})
    out = out[(out["time"] >= start) & (out["time"] <= end)].sort_values("time").reset_index(drop=True)
    out["t"] = ((out["time"] - T0) / pd.Timedelta(minutes=1)).astype("int64")
    return out


def compound(trades, capital):
    x = trades.sort_values("t")["net"].to_numpy()
    return float(capital * np.prod(1 + x)) if len(x) else float(capital)


def summary(trades, days):
    n = len(trades)
    if n == 0:
        return {"n": 0}
    return {"n": int(n), "per_day": round(n / days, 3), "gross_mean": float(trades["gross"].mean()),
            "net_mean": float(trades["net"].mean()), "hit_rate_net": float((trades["net"] > 0).mean()),
            "hit_rate_gross": float((trades["gross"] > 0).mean()), "t": tstat(trades["net"]),
            "shorts": int((trades["side"] < 0).sum()), "longs": int((trades["side"] > 0).sum())}


SCORE_DAYS = (T_END - FIT_END) / pd.Timedelta(days=1)
