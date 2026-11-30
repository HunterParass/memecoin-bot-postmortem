"""The scored period (2016-09-01 to 2026-11-27, real funds), computed once with frozen.json. Writes results.json.
Run: nice -n 10 python -I score.py   (several minutes: 4 x 10,000 random timings)"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

N_RAND = 10000
with open(os.path.join(C.HERE, "frozen.json")) as f:
    FZ = json.load(f)
L = FZ["L"]
cal = C.calendar()
bill = C.bill_returns(cal)
sp, _, _ = C.sp_tr(cal)
ndx, ndx_src = C.ndx_tr(cal)
IDX = {"SP": sp.dropna(), "NDX": ndx.dropna()}
PRICE = {"SP": C.load_yahoo("^GSPC")["close"], "NDX": C.load_yahoo("^NDX")["close"]}
dates = cal[(cal >= C.SCORE_START) & (cal <= C.END)]
rb = bill.reindex(dates).values
mrf = C.monthly(rb, dates)
assert not np.isnan(rb).any()


def real_tr(t, on=dates):
    """A real fund's total return on the scored days (a missing day's move lands on the next day it trades)."""
    df = C.load_yahoo(t)
    close = df["close"].reindex(cal[cal >= df.index[0]]).ffill()
    dv = df["div"].reindex(close.index).fillna(0.0)
    r = ((close + dv) / close.shift(1) - 1).reindex(on)
    assert not r.isna().any(), t
    return r.values


F = {t: real_tr(t) for t in ["SPY", "QQQ", "SSO", "UPRO", "QLD", "TQQQ", "BIL"]}
missing = {t: int(len(dates.difference(C.load_yahoo(t).index))) for t in F}
res = {"period": [str(dates[0].date()), str(dates[-1].date())], "days": int(len(dates)), "months": int(len(mrf)),
       "frozen": FZ, "ndx_tr_source": ndx_src, "fund_days_missing": missing, "tests": {}, "shown": {}}
H = {}
for ix in ["SP", "NDX"]:
    r_idx = IDX[ix]
    lvl = pd.Series(np.cumprod(1 + r_idx.values), index=r_idx.index)
    sig = C.sma_signal(lvl.values)
    sig_p = C.sma_signal(PRICE[ix].reindex(r_idx.index).values)
    for lag in (0, 1, 2):
        H[(ix, lag)] = pd.Series(C.held_from_signal(sig, lag), index=r_idx.index).reindex(dates).values
    H[(ix, "p")] = pd.Series(C.held_from_signal(sig_p, 1), index=r_idx.index).reindex(dates).values
    assert not np.isnan(H[(ix, 1)]).any()


def same_vol_mix(target_vol, ix):
    """A fixed monthly-rebalanced mix along T-bills -> base fund -> 2x -> 3x with the given daily volatility."""
    base, f2, f3 = C.BASE[ix], ("SSO", "QLD")[ix == "NDX"], ("UPRO", "TQQQ")[ix == "NDX"]
    chain = [F["BIL"], F[base], F[f2], F[f3]]

    def build(e):
        i = min(int(e), 2)
        a = e - i
        return C.mix_returns([1 - a, a], [chain[i], chain[i + 1]], dates), i, a

    def vol(e):
        return np.std(build(e)[0], ddof=1)

    lo, hi = 0.0, 3.0
    for _ in range(40):
        mid = (lo + hi) / 2
        if vol(mid) < target_vol:
            lo = mid
        else:
            hi = mid
    r, i, a = build((lo + hi) / 2)
    names = ["BIL", base, f2, f3]
    return r, {"mix": {names[i]: float(1 - a), names[i + 1]: float(a)}, "exposure": float((lo + hi) / 2)}


def p_rand(held, r_in, r_out, g, sh, seed):
    rng = np.random.default_rng(seed)
    st_r, st_s = [], []
    for _ in range(N_RAND // 500):
        Hm = C.random_held(held, rng, 500)
        R = C.switch_returns_matrix(Hm, r_in, r_out)
        M = C.monthly(R, dates)
        st_r.append(C.stat_return(M))
        st_s.append(C.stat_sharpe(M, mrf))
    st_r, st_s = np.concatenate(st_r), np.concatenate(st_s)
    return (float((1 + np.sum(st_r >= g)) / (N_RAND + 1)), float((1 + np.sum(st_s >= sh)) / (N_RAND + 1)),
            float(np.median(st_r)), float(np.median(st_s)), float(np.percentile(st_r, 99)),
            float(np.percentile(st_s, 99)))


holds = {}
for b in ["SPY", "QQQ"]:
    holds[b] = F[b]
    res["shown"]["hold_" + b] = C.describe(F[b], dates, rb)
for f in ["SSO", "UPRO", "QLD", "TQQQ", "BIL"]:
    res["shown"]["hold_" + f] = C.describe(F[f], dates, rb)

for tn, (ix, f) in C.TESTS.items():
    base = C.BASE[ix]
    held = H[(ix, 1)]
    rule = C.switch_returns(held, F[f], F["BIL"])
    d = C.describe(rule, dates, rb, held, F[f])
    m = C.monthly(rule, dates)
    mh = C.monthly(F[base], dates)
    d["vs"] = "hold_" + base
    d["p_boot_return"], d["p_boot_sharpe"] = C.boot_p(m, mh, mrf, B=10000, seed=7)
    g, sh = float(C.stat_return(m)), float(C.stat_sharpe(m, mrf))
    (d["p_rand_return"], d["p_rand_sharpe"], d["rand_median_return"], d["rand_median_sharpe"],
     d["rand_p99_return"], d["rand_p99_sharpe"]) = p_rand(held, F[f], F["BIL"], g, sh, seed=101 * int(tn[1]))
    d["hold_growth_monthly"] = float(C.stat_return(mh))
    d["hold_sharpe"] = float(C.stat_sharpe(mh, mrf))
    ps = [d["p_boot_return"], d["p_boot_sharpe"], d["p_rand_return"], d["p_rand_sharpe"]]
    ahead_r, ahead_s = g > d["hold_growth_monthly"], sh > d["hold_sharpe"]
    d["passes"] = bool(max(ps) < 0.05 / 5 and ahead_r and ahead_s)
    d["verdict"] = ("passes" if d["passes"] else "more return, not more per unit of risk" if ahead_r and not ahead_s
                    else "no evidence")
    # same-risk mix with the rule's own volatility
    mix, info = same_vol_mix(np.std(rule, ddof=1), ix)
    dm = C.describe(mix, dates, rb)
    dm.update(info)
    dm["p_rule_beats_mix_return"], dm["p_rule_beats_mix_sharpe"] = C.boot_p(m, C.monthly(mix, dates), mrf,
                                                                            B=10000, seed=8)
    res["shown"][tn + "_same_vol_mix"] = dm
    res["tests"][tn] = d
    # sensitivities
    sh_ = {}
    sh_["same_close"] = C.describe(C.switch_returns(H[(ix, 0)], F[f], F["BIL"]), dates, rb, H[(ix, 0)])
    sh_["day_late"] = C.describe(C.switch_returns(H[(ix, 2)], F[f], F["BIL"]), dates, rb, H[(ix, 2)])
    sh_["cost0"] = C.describe(C.switch_returns(held, F[f], F["BIL"], 0.0), dates, rb, held)
    sh_["cost2x"] = C.describe(C.switch_returns(held, F[f], F["BIL"], 2 * C.SIDE), dates, rb, held)
    sh_["price_signal"] = C.describe(C.switch_returns(H[(ix, "p")], F[f], F["BIL"]), dates, rb, H[(ix, "p")])
    res["shown"][tn + "_sensitivity"] = sh_
    print(tn, f, "done", d["verdict"])

for ix in ["SP", "NDX"]:
    base = C.BASE[ix]
    res["shown"]["filter_1x_" + base] = C.describe(C.switch_returns(H[(ix, 1)], F[base], F["BIL"]), dates, rb,
                                                   H[(ix, 1)], F[base])

# T5: the fixed same-risk leverage, no timing
mix = C.mix_returns([2 - L, L - 1], [F["SPY"], F["SSO"]], dates)
d = C.describe(mix, dates, rb)
m5 = C.monthly(mix, dates)
mh = C.monthly(F["SPY"], dates)
d["vs"] = "hold_SPY"
d["p_boot_return"], d["p_boot_sharpe"] = C.boot_p(m5, mh, mrf, B=10000, seed=9)
g5, s5 = float(C.stat_return(m5)), float(C.stat_sharpe(m5, mrf))
d["hold_growth_monthly"], d["hold_sharpe"] = float(C.stat_return(mh)), float(C.stat_sharpe(mh, mrf))
d["passes"] = bool(max(d["p_boot_return"], d["p_boot_sharpe"]) < 0.01 and g5 > d["hold_growth_monthly"]
                   and s5 > d["hold_sharpe"])
d["verdict"] = ("passes" if d["passes"] else "more return, not more per unit of risk"
                if g5 > d["hold_growth_monthly"] and s5 <= d["hold_sharpe"] else "no evidence")
d["L"] = L
res["tests"]["T5"] = d
m1 = C.monthly(C.switch_returns(H[("SP", 1)], F["SSO"], F["BIL"]), dates)
res["shown"]["T1_vs_T5"] = dict(zip(["p_T1_beats_T5_return", "p_T1_beats_T5_sharpe"], C.boot_p(m1, m5, mrf, seed=10)))

# volatility decay and costs of each fund: log growth a year
yrs = (dates[-1] - (dates[0] - pd.Timedelta(days=1))).days / 365.25
dec = {}
for f, (ix, k) in C.FUNDS.items():
    ri = IDX[ix].reindex(dates).values
    g_idx = np.log1p(ri).sum() / yrs
    g_free = np.log1p(k * ri).sum() / yrs
    g_f = np.log1p(F[f]).sum() / yrs
    sim = C.sim_fund(IDX[ix].reindex(dates), bill, k, FZ["spread"][f]).values
    g_sim = np.log1p(sim).sum() / yrs
    te = float(np.std(sim - F[f], ddof=1) * np.sqrt(252))
    yg = pd.Series(sim, index=dates).add(1).groupby(dates.year).prod() - pd.Series(F[f], index=dates).add(
        1).groupby(dates.year).prod()
    dec[f] = {"k": k, "index_log_growth": float(g_idx), "k_times_index": float(k * g_idx),
              "cost_free_kx_log_growth": float(g_free), "fund_log_growth": float(g_f),
              "decay": float(k * g_idx - g_free), "costs": float(g_free - g_f),
              "index_vol": float(np.std(ri, ddof=1) * np.sqrt(252)),
              "decay_formula": float((k * k - k) / 2 * np.var(ri, ddof=1) * 252),
              "fund_yearly": float(np.expm1(g_f)), "k_times_index_yearly_simple": float(k * np.expm1(g_idx)),
              "sim_log_growth": float(g_sim), "sim_gap_a_year": float(g_sim - g_f), "sim_tracking_error": te,
              "sim_yearly_gap_pct": {int(y): float(v * 100) for y, v in yg.items()}}
res["decay"] = dec

# comparison: BTC and SOL held (Yahoo, daily, to the same last day)
cmp_ = {}
for t, start in [("BTC-USD", C.SCORE_START), ("SOL-USD", None)]:
    c = C.load_yahoo(t)["close"]
    c = c[(c.index <= C.END)]
    if start is not None:
        c = c[c.index >= start - pd.Timedelta(days=1)]
    r = c.pct_change().iloc[1:]
    v = 2000 * (1 + r).prod()
    yr = (r.index[-1] - c.index[0]).days / 365.25
    cmp_[t] = {"first": str(c.index[0].date()), "end_value": float(v), "cagr": float((v / 2000) ** (1 / yr) - 1),
               "max_dd": C.max_dd(r.values)}
    if start is None:
        sw = dates[dates >= c.index[0]]
        spy = pd.Series(F["SPY"], index=dates)[sw]
        cmp_[t]["spy_same_span_end_value"] = float(2000 * (1 + spy).prod())
res["crypto_hold"] = cmp_

with open(os.path.join(C.HERE, "results.json"), "w") as f:
    json.dump(res, f, indent=1)
print(json.dumps({k: {kk: v[kk] for kk in ("end_value", "cagr", "sharpe", "max_dd", "verdict", "p_boot_return",
                                             "p_boot_sharpe") if kk in v} for k, v in res["tests"].items()},
                 indent=1))
