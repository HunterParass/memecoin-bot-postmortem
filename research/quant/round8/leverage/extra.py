"""Descriptive extras, computed after the one scoring run (no test, nothing changed): when each worst fall started
and ended, the dates of the worst days while in, and each rule's switch dates in the scored years.
Writes extra.json. Run: python -I extra.py"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

cal = C.calendar()
bill = C.bill_returns(cal)
sp, _, _ = C.sp_tr(cal)
ndx, _ = C.ndx_tr(cal)
IDX = {"SP": sp.dropna(), "NDX": ndx.dropna()}
with open(os.path.join(C.HERE, "frozen.json")) as f:
    FZ = json.load(f)


def dd_dates(r, dates):
    v = np.r_[1.0, np.cumprod(1 + np.asarray(r, float))]
    dd = v / np.maximum.accumulate(v) - 1
    t = int(np.argmin(dd))
    pk = int(np.argmax(v[:t + 1]))
    rec = next((i for i in range(t, len(v)) if v[i] >= v[pk]), None)
    d = lambda i: str(dates[i - 1].date()) if i > 0 else "start"  # noqa: E731
    return {"max_dd": float(dd[t]), "peak": d(pk), "trough": d(t), "recovered": d(rec) if rec else "not yet"}


out = {"fit": {}, "scored": {}}
# fit years (simulated), S&P and Nasdaq
for ix, funds in [("SP", ["SSO", "UPRO"]), ("NDX", ["QLD", "TQQQ"])]:
    r_idx = IDX[ix][IDX[ix].index <= C.FIT_END]
    sig = C.sma_signal(np.cumprod(1 + r_idx.values))
    start = C.SMA_N - 1 + 3
    dates = r_idx.index[start:]
    days = pd.Series(r_idx.index, index=r_idx.index).diff().dt.days.fillna(1).values[start:]
    cash = bill.reindex(dates).values - C.BILL_FEE * days / 365
    held = C.held_from_signal(sig, 1)[start:]
    base = C.BASE[ix]
    hold = r_idx.values[start:] - C.HOLD_FEE[base] * days / 365
    out["fit"]["hold_" + base] = dd_dates(hold, dates)
    for f in funds:
        sim = C.sim_fund(r_idx, bill, C.FUNDS[f][1], FZ["spread"][f]).values[start:]
        out["fit"]["filter_" + f] = dd_dates(C.switch_returns(held, sim, cash), dates)
        out["fit"]["hold_" + f] = dd_dates(sim, dates)
    # was the filter in on Black Monday? (lag 1 and same close)
    bm = pd.Timestamp("1987-10-19")
    if bm in dates:
        i = dates.get_loc(bm)
        out["fit"][ix + "_in_on_1987-10-19"] = {"next_close": float(held[i]),
                                                "same_close": float(C.held_from_signal(sig, 0)[start:][i])}

# scored years, real funds
dates = cal[(cal >= C.SCORE_START) & (cal <= C.END)]


def real_tr(t):
    df = C.load_yahoo(t)
    close = df["close"].reindex(cal[cal >= df.index[0]]).ffill()
    dv = df["div"].reindex(close.index).fillna(0.0)
    return ((close + dv) / close.shift(1) - 1).reindex(dates).values


F = {t: real_tr(t) for t in ["SPY", "QQQ", "SSO", "UPRO", "QLD", "TQQQ", "BIL"]}
for b in ["SPY", "QQQ", "SSO", "UPRO", "QLD", "TQQQ"]:
    out["scored"]["hold_" + b] = dd_dates(F[b], dates)
for tn, (ix, f) in C.TESTS.items():
    r_idx = IDX[ix]
    held_all = pd.Series(C.held_from_signal(C.sma_signal(np.cumprod(1 + r_idx.values)), 1), index=r_idx.index)
    held = held_all.reindex(dates).values
    rule = C.switch_returns(held, F[f], F["BIL"])
    rec = dd_dates(rule, dates)
    ri = np.where(held == 1, rule, np.inf)
    order = np.argsort(ri)[:3]
    rec["worst_days_in"] = [[str(dates[i].date()), float(rule[i])] for i in order]
    ch = np.flatnonzero(np.diff(held)) + 1
    # a switch shows on the first day the new position earns; the trade was at the previous close
    rec["switches"] = [[str(dates[i - 1].date()), "in" if held[i] == 1 else "out"] for i in ch]
    rec["n_switches"] = int(len(ch))
    exits = [i for i in ch if held[i] == 0]
    # whipsaws: an exit followed by a re-entry within 20 trading days
    back = sum(1 for i in exits if any((j > i) and (j - i <= 20) and held[j] == 1 for j in ch))
    rec["exits"], rec["exits_back_in_20_days"] = len(exits), back
    out["scored"][tn] = rec

with open(os.path.join(C.HERE, "extra.json"), "w") as f:
    json.dump(out, f, indent=1)
print(json.dumps(out, indent=1))
