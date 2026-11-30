"""Build a variant's slot assignment on a run window and summarise a run (shared by fit.py and score.py)."""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
import engine as E
from load import fill_for_engine

GRID3 = [(n, d) for n in (1, 3, 5) for d in (7, 30)]
GRID4 = [(th, d) for th in (0.0, 0.05, 0.10, 0.20) for d in (7, 30)]
DEFAULT3, DEFAULT4 = (3, 30), (0.10, 30)


def window(A, start, end):
    days = A["days"]
    i0 = days.get_loc(start - pd.Timedelta(days=1))
    i1 = days.get_loc(end)
    return i0, i1


def build(variant, params, A, start, end):
    """Slot assignment (P=1) for the run whose day 0 is the close before `start` and whose last day is `end`."""
    i0, i1 = window(A, start, end)
    T = i1 - i0 + 1
    idx = {n: i for i, n in enumerate(A["names"])}
    if variant == "V1":
        return E.fixed_assign([idx["BTC"]], T)
    if variant in ("V2", "V5"):
        return E.fixed_assign([idx["BTC"], idx["ETH"]], T)
    pts_abs = E.decision_points(A["days"][: i1 + 1], start)
    if variant == "V3":
        n, d = params
        last_valid = np.array([s[1] for s in A["span"]])
        return E.topn_assign(A["f"][:, : i1 + 1], A["ok"][:, : i1 + 1], pts_abs, T, i0, n, d, last_valid)
    if variant == "V4":
        th, d = params
        coins = [idx["BTC"], idx["ETH"]]
        st = E.threshold_states(A["f"][coins, : i1 + 1], pts_abs, d, th)
        return E.weekly_states_to_assign(st[None, :, :], [p - i0 for p in pts_abs], T, coins)
    raise ValueError(variant)


def v4_states(params, A, start, end):
    i0, i1 = window(A, start, end)
    idx = {n: i for i, n in enumerate(A["names"])}
    th, d = params
    pts_abs = E.decision_points(A["days"][: i1 + 1], start)
    coins = [idx["BTC"], idx["ETH"]]
    return E.threshold_states(A["f"][coins, : i1 + 1], pts_abs, d, th), [p - i0 for p in pts_abs], coins


def run(variant, params, A, R, start, end, assign=None, lev=E.LEV, cost_mult=1.0, margin_tb=False, mmr=E.MMR,
        high=None, track=True):
    i0, i1 = window(A, start, end)
    S, F, H, f = fill_for_engine(A)
    if high is not None:
        H = high
    sl = slice(i0, i1 + 1)
    cs, cp = E.cost_rates(A["names"], cost_mult)
    a = build(variant, params, A, start, end) if assign is None else assign
    tb = R["tb"][sl]
    res = E.simulate(S[:, sl], F[:, sl], H[:, sl], f[:, sl], tb, a, cs, cp, lev=lev, mmr=mmr, margin_tb=margin_tb,
                     track=track)
    res["days"] = A["days"][sl]
    res["tb"] = tb
    res["lend"] = R["lend"][sl]
    res["assign"] = a
    res["names"] = A["names"]
    return res


def summarise(res, capital=2000.0):
    eq = res["equity"][0]
    days = res["days"]
    r = eq[1:] / eq[:-1] - 1
    d = days[1:]
    n = len(r)
    tb, lend = res["tb"][1:], res["lend"][1:]
    wk, wtb = E.weekly(d, r), E.weekly(d, tb)
    ex = np.log1p(wk.values) - np.log1p(wtb.values)
    peak = np.maximum.accumulate(eq)
    log = res["log"]
    years = n / 365.0
    out = {
        "start": str(d[0].date()), "end": str(d[-1].date()), "days": n,
        "cagr": E.cagr(r, n), "tbill_cagr": E.cagr(tb, n),
        "end_dollars": capital * float(eq[-1]),
        "tbill_end_dollars": capital * float(np.prod(1 + tb)),
        "sharpe_excess_weekly": E.sharpe_weekly(ex),
        "worst_week": float(wk.min()),
        "worst_week_start": str((d[0] + pd.Timedelta(days=7 * int(wk.idxmin()))).date()),
        "losing_weeks": int((wk < 0).sum()), "weeks": int(len(wk)),
        "weeks_below_tbill": int((ex < 0).sum()),
        "max_drawdown": float((eq / peak - 1).min()),
        "funding_a_year": log["funding"] / years, "costs_a_year": log["costs"] / years,
        "rebalances_a_year": log["rebal"] / years, "switches": log["switch"],
        "liquidations": [(str(days[t].date()), res["names"][c]) for t, c in log["liq"]],
        "closest_call": {"buffer": log["min_buffer"][0],
                         "day": str(days[log["min_buffer"][1]].date()) if log["min_buffer"][1] is not None else None,
                         "coin": res["names"][log["min_buffer"][2]] if log["min_buffer"][2] is not None else None},
        "share_slot_days_on": log["slot_days_on"] / (n * res["assign"].shape[1]),
    }
    if np.isfinite(lend).all():
        wl = E.weekly(d, lend)
        out["lend_cagr"] = E.cagr(lend, n)
        out["_ex_lend"] = np.log1p(wk.values) - np.log1p(wl.values)
    out["_ex_tbill"] = ex
    return out


def yearly(res):
    """Calendar-year net returns of the run, T-bills and lending (partial years marked by their day count)."""
    eq = res["equity"][0]
    d = res["days"][1:]
    r = pd.Series(eq[1:] / eq[:-1] - 1, index=d)
    tb = pd.Series(res["tb"][1:], index=d)
    ld = pd.Series(res["lend"][1:], index=d)
    g = lambda s: (1 + s).groupby(s.index.year).prod() - 1  # noqa: E731
    out = pd.DataFrame({"net": g(r), "tbill": g(tb), "days": r.groupby(r.index.year).size()})
    lend_ok = ld.notna().groupby(ld.index.year).all()
    out["lend"] = g(ld.fillna(0)).where(lend_ok)
    return out


def need_mark(results, A):
    """PLAN section 4: a liquidation flagged on a last-price high is decided by the mark-price candle. Returns the
    (Binance symbol, month) pairs still missing their mark-price file."""
    need = set()
    for res in results:
        i0 = A["days"].get_loc(res["days"][0])
        for t, c in res["log"]["liq"]:
            if not A["has_mark"][c, i0 + t]:
                need.add((A["names"][c] + "USDT", str(res["days"][t])[:7]))
    return sorted(need)
