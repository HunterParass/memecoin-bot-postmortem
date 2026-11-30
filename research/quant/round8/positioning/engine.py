"""Signals, rules, costs, metrics, the bootstrap and the random-timing null (PLAN sections 3-7)."""
import os
import sys

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
from common import SCRATCH

FIT_END = pd.Timestamp("2023-11-30")
SCORE_START = pd.Timestamp("2023-12-01")
SPOT_COST = 0.0015  # 0.10% fee + 0.05% slippage, a side
PERP_COST = 0.0010  # 0.05% fee + 0.05% slippage, a side
WINDOW, MIN_N, ETF_MIN_N, Q = 365, 180, 120, 0.90
FAMILIES = ("FUND", "OI", "BASIS", "ETF")
GRID = {
    "FUND": [{"kind": k, "H": h} for k in ("level", "change") for h in (1, 7)],
    "OI": [{"N": n, "H": h} for n in (1, 7) for h in (1, 7)],
    "BASIS": [{"kind": k, "H": h} for k in ("close", "avg7") for h in (1, 7)],
    "ETF": [{"H": 7}],
}
DEFAULT = {"FUND": {"kind": "level", "H": 7}, "OI": {"N": 7, "H": 7}, "BASIS": {"kind": "avg7", "H": 7},
           "ETF": {"H": 7}}
PAIRS = [(f, c) for f in ("FUND", "OI", "BASIS") for c in ("BTC", "ETH", "SOL")] + [("ETF", "BTC"), ("ETF", "ETH")]


def vname(v):
    return ",".join(f"{k}={v[k]}" for k in sorted(v))


def load_panel(coin, cut=None):
    """The daily panel; with cut, every row after that day is dropped before anything is computed."""
    p = pd.read_csv(SCRATCH / "panel" / f"{coin}_daily.csv", parse_dates=["day"], index_col="day")
    if cut is not None:
        p = p[p.index <= cut]
    return p


def load_etf(coin, cut=None):
    e = pd.read_csv(SCRATCH / "panel" / f"{coin}_etf.csv", parse_dates=["day"], index_col="day")
    if cut is not None:
        e = e[e.index <= cut]
    return e


def trailing_pct(x, window=WINDOW, min_n=MIN_N, by_time=True):
    """Percentile of x_t among the values of the previous `window` days (ties split evenly), and the 90% cut.

    x has a DatetimeIndex. Values on days t-window .. t-1 form the reference set; at least min_n non-missing.
    """
    idx = x.index
    vals = x.values.astype(float)
    pct = np.full(len(x), np.nan)
    cut = np.full(len(x), np.nan)
    t = idx.values.astype("datetime64[D]").astype(np.int64)
    lo = 0
    for i in range(len(x)):
        while t[lo] < t[i] - window:
            lo += 1
        ref = vals[lo:i]
        ref = ref[~np.isnan(ref)]
        if len(ref) < min_n or np.isnan(vals[i]):
            continue
        below = (ref < vals[i]).sum()
        eq = (ref == vals[i]).sum()
        pct[i] = (below + 0.5 * eq) / len(ref)
        cut[i] = np.quantile(ref, Q)
    return pd.Series(pct, idx), pd.Series(cut, idx)


def signal(family, v, panel, etf=None, q=Q):
    """Return (x, pct, crowded) on calendar days; crowded_t uses only what is known at the close of day t."""
    if family == "FUND":
        f = panel["fund_day"]
        x = f if v["kind"] == "level" else f - f.shift(1).rolling(7, min_periods=7).mean()
    elif family == "BASIS":
        b = panel["perp_close"] / panel["spot_close"] - 1
        x = b if v["kind"] == "close" else b.rolling(7, min_periods=7).mean()
    elif family == "OI":
        n = v["N"]
        x = panel["oi_coin"] / panel["oi_coin"].shift(n) - 1
    elif family == "ETF":
        xd = etf["total"].dropna().rolling(5, min_periods=5).sum().dropna()  # US trading days
        pct_d, cut_d = trailing_pct(xd, min_n=ETF_MIN_N)
        if q != Q:
            cut_d = _quantile_cut(xd, q, ETF_MIN_N)
        crowded_d = ((xd > cut_d) & cut_d.notna()).astype(float)

        def lagged(s):  # flows of US trading day d are used from the close of calendar day d+1
            return s.reindex(panel.index - pd.Timedelta(days=1), method="ffill").set_axis(panel.index)

        return lagged(xd), lagged(pct_d), lagged(crowded_d).fillna(0).astype(bool)
    else:
        raise ValueError(family)
    pct, cut = trailing_pct(x)
    if q != Q:
        cut = _quantile_cut(x, q, MIN_N)
    crowded = (x > cut) & cut.notna()
    if family == "OI":
        up = panel["spot_close"] / panel["spot_close"].shift(v["N"]) - 1 > 0
        crowded &= up
    return x, pct, crowded


def _quantile_cut(x, q, min_n):
    t = x.index.values.astype("datetime64[D]").astype(np.int64)
    vals = x.values.astype(float)
    out = np.full(len(x), np.nan)
    lo = 0
    for i in range(len(x)):
        while t[lo] < t[i] - WINDOW:
            lo += 1
        ref = vals[lo:i]
        ref = ref[~np.isnan(ref)]
        if len(ref) >= min_n:
            out[i] = np.quantile(ref, q)
    return pd.Series(out, x.index)


def first_signal_day(pct):
    return pct.first_valid_index()


def positions(crowded, H, lag=0):
    """Out/short on days t+1..t+H after a crowded close t (renewed while crowded). 1 = in/long, 0 = out-flag."""
    out = crowded.astype(float).rolling(H, min_periods=1).max().shift(1 + lag).fillna(0)
    return (1 - out).astype(int)  # 1 = normal (in / long), 0 = stepped aside (out / short)


def rule_returns(panel, normal, rule, start, end, cash=0.0, cost_mult=1.0):
    """Net daily simple returns of a rule over [start, end], plus the position and cost series.

    LO: normal=1 holds spot, 0 is cash. LS: normal=1 is long perp, 0 is short perp (pays/receives funding).
    """
    d = panel.loc[start - pd.Timedelta(days=1):end]
    m = normal.reindex(d.index).fillna(1)
    if rule == "LO":
        r = d["spot_close"].pct_change()
        pos = m.astype(float)
        cost = SPOT_COST * cost_mult
        gross = pos * r + (1 - pos) * ((1 + cash) ** (1 / 365) - 1)
    else:
        q = d["perp_close"].pct_change()
        pos = 2 * m.astype(float) - 1
        cost = PERP_COST * cost_mult
        gross = pos * q - pos * d["fund_day"].fillna(0)
    trade = pos.diff().abs()
    trade.iloc[:2] = 0  # entering the period in its state costs nothing; the first day's position is given
    net = (1 - cost * trade) * (1 + gross) - 1
    sl = slice(start, end)
    return net.loc[sl], pos.loc[sl], (cost * trade).loc[sl], (pos * d["fund_day"].fillna(0)).loc[sl]


def hold_returns(panel, start, end, perp=False):
    d = panel.loc[start - pd.Timedelta(days=1):end]
    if perp:
        r = d["perp_close"].pct_change() - d["fund_day"].fillna(0)
    else:
        r = d["spot_close"].pct_change()
    return r.loc[start:end]


def stats(r, pos=None, costs=None, funding=None, rule="LO"):
    r = r.dropna()
    n = len(r)
    years = n / 365
    v = np.cumprod(1 + r.values)
    out = {
        "days": n,
        "cagr": float(v[-1] ** (1 / years) - 1),
        "end_2000": float(2000 * v[-1]),
        "sharpe": float(r.mean() / r.std() * np.sqrt(365)) if r.std() > 0 else 0.0,
        "max_dd": float((v / np.maximum.accumulate(np.r_[1.0, v])[1:] - 1).min()),
    }
    k = int(np.ceil(0.01 * n))
    rr = r.values.copy()
    rr[np.argsort(rr)[-k:]] = 0.0
    out["cagr_wo_best1pct"] = float(np.prod(1 + rr) ** (1 / years) - 1)
    if pos is not None:
        p = pos.reindex(r.index)
        if rule == "LO":
            out["time_in"] = float(p.mean())
        else:
            out["time_short"] = float((p < 0).mean())
        ch = p.diff().abs().fillna(0)
        out["trades_per_year"] = float(ch.sum() / years)
    if costs is not None:
        out["costs_per_year"] = float(costs.reindex(r.index).sum() / years)
    if funding is not None:
        out["funding_paid_per_year"] = float(funding.reindex(r.index).sum() / years)
    return out


def weekly_log(r):
    lr = np.log1p(r.values)
    w = np.arange(len(lr)) // 7
    return np.bincount(w, weights=lr)


def block_boot_p(rule_r, hold_r, B=10000, block=4, seed=20261130):
    """Paired circular block bootstrap over weeks: P for mean weekly log-return and Sharpe differences."""
    a, b = weekly_log(rule_r), weekly_log(hold_r)
    W = len(a)
    rng = np.random.default_rng(seed)
    nb = int(np.ceil(W / block))
    starts = rng.integers(0, W, size=(B, nb))
    idx = ((starts[:, :, None] + np.arange(block)[None, None, :]) % W).reshape(B, -1)[:, :W]

    def sharpe(x):
        s = np.expm1(x)
        return s.mean(axis=-1) / s.std(axis=-1, ddof=1) * np.sqrt(52)

    d_ret = a.mean() - b.mean()
    d_sh = sharpe(a) - sharpe(b)
    ra, rb = a[idx], b[idx]
    bs_ret = ra.mean(axis=1) - rb.mean(axis=1)
    bs_sh = sharpe(ra) - sharpe(rb)
    p_ret = (1 + np.sum(bs_ret - d_ret >= d_ret)) / (B + 1)
    p_sh = (1 + np.sum(bs_sh - d_sh >= d_sh)) / (B + 1)
    return float(p_ret), float(p_sh), float(d_ret), float(d_sh)


def spells(pos):
    """Run-length encode a position path: (values, lengths)."""
    p = np.asarray(pos)
    cut = np.flatnonzero(np.diff(p)) + 1
    starts = np.r_[0, cut]
    lens = np.diff(np.r_[starts, len(p)])
    return p[starts], lens


def shuffle_path(pos, rng):
    vals, lens = spells(pos)
    first = vals[0]
    a = lens[vals == first].copy()
    b = lens[vals != first].copy()
    rng.shuffle(a)
    rng.shuffle(b)
    out_lens = np.empty(len(lens), dtype=int)
    out_lens[0::2] = a
    out_lens[1::2] = b
    out_vals = np.empty(len(lens), dtype=vals.dtype)
    out_vals[0::2] = first
    if len(lens) > 1:
        out_vals[1::2] = vals[1]
    return np.repeat(out_vals, out_lens)


def random_timing_p(panel, pos, rule, start, end, B=10000, seed=20261130):
    """Share of random re-orderings of the rule's spells whose total net log return is >= the rule's."""
    d = panel.loc[start - pd.Timedelta(days=1):end]
    if rule == "LO":
        g_in = d["spot_close"].pct_change().loc[start:end].values
        g_out = np.zeros_like(g_in)
    else:
        q = d["perp_close"].pct_change() - d["fund_day"].fillna(0)
        g_in = q.loc[start:end].values  # long
        g_out = -q.loc[start:end].values  # short: -(price move) + funding received
    p = np.asarray(pos.loc[start:end])
    norm = p > 0  # LO: in (1) vs out (0); LS: long (+1) vs short (-1)

    def total(mask):
        return np.log1p(np.where(mask, g_in, g_out)).sum()

    actual = total(norm)  # costs are identical for every shuffle (same trades), so they cancel
    rng = np.random.default_rng(seed)
    cnt = sum(total(shuffle_path(norm, rng)) >= actual - 1e-12 for _ in range(B))
    return float((1 + cnt) / (B + 1))


def evaluate(family, v, panel, etf, start, end, lag=0, cash=0.0, cost_mult=1.0, q=Q):
    """Both rules, holding (spot and perp) and their stats for one variant on [start, end]."""
    x, pct, crowded = signal(family, v, panel, etf, q=q)
    first = pct.first_valid_index()
    if first is None:
        return None
    s = max(start, first + pd.Timedelta(days=1))
    if s > end:
        return None
    normal = positions(crowded, v["H"], lag)
    out = {"start": str(s.date()), "end": str(end.date()), "series": {}}
    for rule in ("LO", "LS"):
        net, pos, costs, fund = rule_returns(panel, normal, rule, s, end, cash if rule == "LO" else 0.0, cost_mult)
        out[rule] = stats(net, pos, costs, fund if rule == "LS" else None, rule)
        out["series"][rule] = (net, pos)
    h = hold_returns(panel, s, end)
    out["hold"] = stats(h)
    out["hold_perp"] = stats(hold_returns(panel, s, end, perp=True))
    out["series"]["hold"] = h
    out["crowded_share"] = float(crowded.loc[s - pd.Timedelta(days=1):end - pd.Timedelta(days=1)].mean())
    return out


def decile_table(panel, pct, crowded, t_first, t_last):
    """Next-day and next-7-day spot returns by the decile of the signal within its previous year."""
    spot = panel["spot_close"]
    df = pd.DataFrame({"pct": pct, "nd": spot.shift(-1) / spot - 1, "nw": spot.shift(-7) / spot - 1,
                       "crowded": crowded}).loc[t_first:t_last].dropna(subset=["pct", "nd", "nw"])
    if df.empty:
        return None
    df["dec"] = np.minimum(np.floor(df["pct"] * 10), 9).astype(int) + 1
    rows = []
    for k, g in df.groupby("dec"):
        rows.append({"decile": int(k), "n": int(len(g)), "next_day_mean": float(g["nd"].mean()),
                     "next_day_up_share": float((g["nd"] > 0).mean()), "next_week_mean": float(g["nw"].mean())})
    top = df["dec"] == 10
    cr = df["crowded"].astype(bool)
    return {
        "from": str(df.index[0].date()), "to": str(df.index[-1].date()), "n": int(len(df)), "deciles": rows,
        "top_minus_rest_day": float(df.loc[top, "nd"].mean() - df.loc[~top, "nd"].mean()),
        "top_minus_rest_week": float(df.loc[top, "nw"].mean() - df.loc[~top, "nw"].mean()),
        "crowded": {"n": int(cr.sum()), "next_day_mean": float(df.loc[cr, "nd"].mean()) if cr.any() else None,
                    "next_week_mean": float(df.loc[cr, "nw"].mean()) if cr.any() else None},
        "not_crowded": {"n": int((~cr).sum()), "next_day_mean": float(df.loc[~cr, "nd"].mean()),
                        "next_week_mean": float(df.loc[~cr, "nw"].mean())},
        "spearman_day": float(spearmanr(df["pct"], df["nd"]).statistic),
        "spearman_week": float(spearmanr(df["pct"], df["nw"]).statistic),
    }
