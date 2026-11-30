"""The fit years (before Sep 2016) only: every series is cut at 2016-08-31 before anything is computed.
Estimates each fund's borrowing spread and the same-risk leverage L, freezes them in frozen.json, and writes the
fit-year results of every strategy to train_results.json. Run: nice -n 10 python -I train.py   (a few minutes)"""
import json
import os
import sys

import numpy as np
import pandas as pd
from scipy.optimize import brentq

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

N_RAND = 2000
cal_full = C.calendar()
cal = cal_full[cal_full <= C.FIT_END]


def cut(s):
    return s[s.index <= C.FIT_END]


bill = cut(C.bill_returns(cal))
sp, _, _ = C.sp_tr(cal)
ndx, ndx_src = C.ndx_tr(cal)
IDX = {"SP": cut(sp).dropna(), "NDX": cut(ndx).dropna()}
gspc = cut(C.load_yahoo("^GSPC")["close"])
ndxp = cut(C.load_yahoo("^NDX")["close"])
PRICE = {"SP": gspc, "NDX": ndxp}


def days_of(idx):
    return pd.Series(idx, index=idx).diff().dt.days.fillna(1).values


def real_tr(t):
    df = C.load_yahoo(t)
    df = df[df.index <= C.FIT_END]
    close = df["close"].reindex(cal[cal >= df.index[0]]).ffill()
    dv = df["div"].reindex(close.index).fillna(0.0)
    return ((close + dv) / close.shift(1) - 1).iloc[1:]


# ---- 1. the borrowing spread of each fund, on its real days before Sep 2016
frozen = {"made": pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%d %H:%M UTC"), "sim_fee": C.SIM_FEE,
          "bill_fee": C.BILL_FEE, "side": C.SIDE, "sma": C.SMA_N, "lag": C.LAG, "ndx_tr_source_fit": ndx_src,
          "spread": {}}
train = {"tracking_in_sample": {}}
for f, (ix, k) in C.FUNDS.items():
    real = real_tr(f)
    r_idx = IDX[ix].reindex(real.index)
    common = real.index[r_idx.notna().values & bill.reindex(real.index).notna().values]
    real, r_idx = real[common], r_idx[common]
    target = np.log1p(real).sum()

    def gap(s):
        return np.log1p(C.sim_fund(r_idx, bill, k, s)).sum() - target

    s = brentq(gap, -0.2, 0.3)
    frozen["spread"][f] = float(s)
    sim = C.sim_fund(r_idx, bill, k, s)
    d = sim - real
    yrs = (1 + sim).groupby(common.year).prod() - (1 + real).groupby(common.year).prod()
    train["tracking_in_sample"][f] = {
        "days": int(len(common)), "first": str(common[0].date()), "spread_a_year": float(s),
        "tracking_error_a_year": float(d.std() * np.sqrt(252)), "daily_corr": float(np.corrcoef(sim, real)[0, 1]),
        "yearly_gap_pct": {int(y): float(v * 100) for y, v in yrs.items()},
        "mean_abs_yearly_gap_pct": float(yrs.abs().mean() * 100)}
    print(f, "spread", round(s * 100, 3), "% a year; TE", round(d.std() * np.sqrt(252) * 100, 2), "%")

# ---- 2. the fit-year strategies
res = {}
rng = np.random.default_rng(11)
for ix in ["SP", "NDX"]:
    r_idx = IDX[ix]
    dates_all = r_idx.index
    level = np.cumprod(1 + r_idx.values)
    sig = C.sma_signal(level)
    pl = PRICE[ix].reindex(dates_all).values
    sig_p = C.sma_signal(pl)
    start = C.SMA_N - 1 + 3                       # the first day every lag version has a position
    dates = dates_all[start:]
    rb = bill.reindex(dates).values
    dd_ = days_of(dates_all)[start:]
    cash = rb - C.BILL_FEE * dd_ / 365
    base = C.BASE[ix]
    hold = r_idx.values[start:] - C.HOLD_FEE[base] * dd_ / 365
    out = {"first": str(dates[0].date()), "last": str(dates[-1].date())}
    out["hold_" + base] = C.describe(hold, dates, rb)
    mh = C.monthly(hold, dates)
    mrf = C.monthly(rb, dates)
    held = {lag: C.held_from_signal(sig, lag)[start:] for lag in (0, 1, 2)}
    held_p = C.held_from_signal(sig_p, 1)[start:]
    out["filter_1x"] = C.describe(C.switch_returns(held[1], hold, cash), dates, rb, held[1], hold)
    sims = {}
    for f, (ixf, k) in C.FUNDS.items():
        if ixf != ix:
            continue
        sim = C.sim_fund(r_idx, bill, k, frozen["spread"][f]).values[start:]
        sims[f] = sim
        out["hold_" + f] = C.describe(sim, dates, rb)
        rule = C.switch_returns(held[1], sim, cash)
        d = C.describe(rule, dates, rb, held[1], sim)
        m = C.monthly(rule, dates)
        d["p_boot_return"], d["p_boot_sharpe"] = C.boot_p(m, mh, mrf, B=10000, seed=3)
        # random timing, 2,000 shuffles in chunks
        st_r, st_s = [], []
        for _ in range(N_RAND // 250):
            H = C.random_held(held[1], rng, 250)
            R = C.switch_returns_matrix(H, sim, cash)
            M = C.monthly(R, dates)
            st_r.append(C.stat_return(M))
            st_s.append(C.stat_sharpe(M, mrf))
        st_r, st_s = np.concatenate(st_r), np.concatenate(st_s)
        g, sh = C.stat_return(m), C.stat_sharpe(m, mrf)
        d["p_rand_return"] = float((1 + np.sum(st_r >= g)) / (N_RAND + 1))
        d["p_rand_sharpe"] = float((1 + np.sum(st_s >= sh)) / (N_RAND + 1))
        d["rand_median_return"], d["rand_median_sharpe"] = float(np.median(st_r)), float(np.median(st_s))
        out["filter_" + f] = d
        out["filter_" + f + "_same_close"] = C.describe(C.switch_returns(held[0], sim, cash), dates, rb, held[0])
        out["filter_" + f + "_day_late"] = C.describe(C.switch_returns(held[2], sim, cash), dates, rb, held[2])
        out["filter_" + f + "_cost0"] = C.describe(C.switch_returns(held[1], sim, cash, 0.0), dates, rb, held[1])
        out["filter_" + f + "_cost2x"] = C.describe(C.switch_returns(held[1], sim, cash, 2 * C.SIDE), dates, rb,
                                                   held[1])
        out["filter_" + f + "_price_signal"] = C.describe(C.switch_returns(held_p, sim, cash), dates, rb, held_p)
        print(ix, f, "done")
    if ix == "SP":
        # ---- 3. L: T1's volatility over holding SPY's, on the fit years
        ratio = out["filter_SSO"]["vol"] / out["hold_SPY"]["vol"]
        L = float(min(2.0, max(1.1, round(ratio, 1))))
        frozen["L"] = L
        frozen["L_ratio_raw"] = float(ratio)
        mix = C.mix_returns([2 - L, L - 1], [hold, sims["SSO"]], dates)
        d = C.describe(mix, dates, rb)
        d["p_boot_return"], d["p_boot_sharpe"] = C.boot_p(C.monthly(mix, dates), mh, mrf, B=10000, seed=3)
        out["T5_fixed_mix"] = d
        print("L", L, "raw ratio", ratio)
    res[ix] = out

# ---- 4. 2008 on the real funds where they existed (SSO, QLD; BIL as cash): a check on the simulation
real08 = {}
a, b = C.WINDOWS["2008"]
for ix, f in [("SP", "SSO"), ("NDX", "QLD")]:
    r_idx = IDX[ix]
    sig = pd.Series(C.held_from_signal(C.sma_signal(np.cumprod(1 + r_idx.values)), 1), index=r_idx.index)
    w = cal[(cal >= pd.Timestamp(a)) & (cal <= pd.Timestamp(b))]
    rf_ = real_tr(f).reindex(w).values
    rbil = real_tr("BIL").reindex(w).values
    rbase = real_tr(C.BASE[ix]).reindex(w).values
    h = sig.reindex(w).values
    real08[f] = {"rule_real_funds": C.max_dd(C.switch_returns(h, rf_, rbil)), "hold_fund_real": C.max_dd(rf_),
                 "hold_base_real": C.max_dd(rbase)}
res["window_2008_real_funds"] = real08
train.update(res)
train["frozen"] = frozen

with open(os.path.join(C.HERE, "frozen.json"), "w") as f:
    json.dump(frozen, f, indent=1)
with open(os.path.join(C.HERE, "train_results.json"), "w") as f:
    json.dump(train, f, indent=1)
print(json.dumps(frozen, indent=1))
