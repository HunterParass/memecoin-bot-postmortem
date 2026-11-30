"""The scored years, run once (PLAN.md sections 4-7): returns from Jan 3, 2017 (base close Dec 30, 2016) to
Nov 27, 2026, with the choices frozen in frozen.json. The four tests (H1-H4), then everything reported only.
Writes results.json.

Run: nice -n 10 /home/user/ClaudeBot/.venv/bin/python -I score.py
"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

CHUNK = 1000


def rand_sharpes(held, make_daily, starts, rf_m, nrand, seed):
    """Sharpe of nrand random timings (the rule's own spells shuffled); make_daily maps (m, n) states to daily net
    returns."""
    st = C.shuffled_states(held, nrand, seed=seed)
    out = np.empty(nrand)
    for a in range(0, nrand, CHUNK):
        d = make_daily(st[a:a + CHUNK].astype(float))
        m = C.to_months(d, starts)
        x = m - rf_m[None, :]
        out[a:a + CHUNK] = x.mean(axis=1) / x.std(axis=1, ddof=1) * np.sqrt(12)
    return out


def verdict(row, spy, test):
    if test.get("passed"):
        return "better"
    if row["vol"] < spy["vol"] and row["max_dd"] > spy["max_dd"]:
        return "safer for less"
    if row["cagr"] < spy["cagr"] and row["sharpe"] < spy["sharpe"] and row["max_dd"] < spy["max_dd"]:
        return "worse"
    return "no evidence"


def main():
    frozen = json.load(open(os.path.join(C.HERE, "frozen.json")))
    c3, cs = float(frozen["c_H3"]), float(frozen["sleeve_c"])
    df = C.inputs(C.END)
    base, end = C.FIT_END, C.END
    w = C.window(df.index, base, end)
    rf = df.loc[w, "rf"].values
    spy = df.loc[w, "spy"].values
    svxy = df.loc[w, "svxy_real"].values
    assert not np.isnan(svxy).any() and not np.isnan(spy).any()
    starts, months = C.month_ids(w)
    per = pd.DatetimeIndex(w).to_period("M")
    month_end = np.r_[per[1:] != per[:-1], True]
    rf_m = C.to_months(rf, starts)
    spy_gross_m = C.to_months(spy, starts)
    sig = lambda c: (df["ratio"] < c).astype(float).where(df["ratio"].notna())  # noqa: E731
    res = {"window": {"base": str(base.date()), "end": str(end.date()), "days": int(len(w)),
                      "months": int(len(starts))}, "frozen": frozen}

    # ------------------------------------------------ the strategies
    held = {"H2": C.held_from_signal(sig(1.0), w), "H3": C.held_from_signal(sig(c3), w),
            "H4": C.held_from_signal(sig(cs), w)}
    daily = {"SPY": C.hold_returns(spy, C.COST_SPY), "H1": C.hold_returns(svxy, C.COST_VIX),
             "H2": C.switch_returns(held["H2"], svxy, rf, C.COST_VIX),
             "H3": C.switch_returns(held["H3"], svxy, rf, C.COST_VIX),
             "H4": C.sleeve_returns(held["H4"], svxy, rf, spy, month_end)}
    names = {"SPY": "SPY (hold)", "H1": "H1 SVXY always", "H2": "H2 SVXY when VIX < VIX3M",
             "H3": f"H3 SVXY when VIX/VIX3M < {c3:.2f}", "H4": f"H4 10% {'H3' if cs < 1 else 'H2'} rule + 90% SPY"}
    rows = {}
    for k, d in daily.items():
        rows[k] = C.summary(d, w, rf, base, end)
        rows[k]["name"] = names[k]
        if k in held:
            rows[k].update(C.held_stats(held[k], w))
    monthly = {k: C.to_months(d, starts) for k, d in daily.items()}

    # ------------------------------------------------ the tests
    tests = {}
    makers = {"H2": lambda st: C.switch_returns(st, svxy, rf, C.COST_VIX),
              "H3": lambda st: C.switch_returns(st, svxy, rf, C.COST_VIX),
              "H4": lambda st: C.sleeve_returns(st, svxy, rf, spy, month_end)}
    for i, k in enumerate(["H1", "H2", "H3", "H4"]):
        wm = C.mix_weight(monthly[k], spy_gross_m, rf_m)
        mix_m = C.mix_monthly(spy_gross_m, rf_m, wm)
        t = C.boot_tests(monthly[k], monthly["SPY"], mix_m, rf_m, seed=0)
        t["w_mix"] = wm
        t["mix_cagr"] = C.cagr(mix_m, C.years_between(base, end))
        if k in makers:
            rs = rand_sharpes(held[k], makers[k], starts, rf_m, C.NRAND, seed=10 + i)
            t["rand_sharpe_median"] = float(np.median(rs))
            t["rand_sharpe_p95"] = float(np.quantile(rs, 0.95))
            t["p_rand"] = float((1 + np.sum(rs >= rows[k]["sharpe"])) / (C.NRAND + 1))
        t["passed"] = bool(t["p_return"] < C.LEVEL and t["p_sharpe"] < C.LEVEL
                           and (k not in makers or t["p_rand"] < C.LEVEL))
        t["verdict"] = verdict(rows[k], rows["SPY"], t)
        tests[k] = t
    res["rows"] = rows
    res["tests"] = tests
    res["level"] = C.LEVEL

    # ------------------------------------------------ blowups and gap risk (real SVXY)
    vx = C.load_vx()
    f1, f2 = C.front_second(vx, df.index[df.index >= vx.index[0]])
    fsig = (f1 < f2).astype(float).where(f1.notna() & f2.notna()).reindex(df.index)
    hf = C.held_from_signal(fsig, w)
    df_f = C.switch_returns(hf, svxy, rf, C.COST_VIX)
    rules = {"H1": (np.ones(len(w), dtype=int), daily["H1"]), "H2": (held["H2"], daily["H2"]),
             "H3": (held["H3"], daily["H3"]), "H4": (held["H4"], daily["H4"]), "F1<F2": (hf, df_f)}
    eps = C.blowup_episodes(pd.Series(svxy, index=w), rules)
    res["blowups"] = eps
    res["blowup_counts"] = {k: C.episode_counts(eps, k) for k in rules}
    px = C.load_yahoo("SVXY")
    px = px[px.index <= end]
    gap = (px["open"] / px["close"].shift(1) - 1).reindex(w)
    sv = pd.Series(svxy, index=w)
    g = {"worst_gaps": [{"date": str(d.date()), "gap": float(gap[d]), "close_to_close": float(sv[d]),
                         "H2_in": int(held["H2"][w.get_loc(d)]), "H3_in": int(held["H3"][w.get_loc(d)])}
                        for d in gap.nsmallest(8).index],
         "share_days_gap_below_-5pct": float((gap < -0.05).mean())}
    for k in ["H2", "H3"]:
        s_now = sig(1.0 if k == "H2" else c3).reindex(df.index).ffill()
        prev_sig = s_now.shift(1).reindex(w).values   # the signal at the close before each return day
        h = held[k]
        bl = sv.values <= C.BLOWUP
        g[k] = {"worst_days_while_in": [{"date": str(w[j].date()), "svxy": float(svxy[j])}
                                        for j in np.argsort(np.where(h == 1, svxy, np.inf))[:5]],
                "blowup_days_in": int((bl & (h == 1)).sum()), "blowup_days_total": int(bl.sum()),
                "blowup_days_in_signal_already_out": int((bl & (h == 1) & (prev_sig == 0)).sum()),
                "blowup_days_in_no_warning": int((bl & (h == 1) & (prev_sig == 1)).sum()),
                "worst_gap_while_in": float(np.nanmin(np.where(h == 1, gap.values, np.nan)))}
    res["gap_risk"] = g

    # ------------------------------------------------ reported only
    rep = {}

    def add(key, name, d, b=base, e=end, ww=None, h=None):
        ww = w if ww is None else ww
        r_ = C.summary(d, ww, df.loc[ww, "rf"].values, b, e)
        r_["name"] = name
        if h is not None:
            r_.update(C.held_stats(h, ww))
        rep[key] = r_

    # costs 0x and 3x
    for mult in [0.0, 3.0]:
        cv, cp = C.COST_VIX * mult, C.COST_SPY * mult
        add(f"SPY_cost{mult:g}x", f"SPY, costs x{mult:g}", C.hold_returns(spy, cp))
        add(f"H1_cost{mult:g}x", f"H1, costs x{mult:g}", C.hold_returns(svxy, cv))
        add(f"H2_cost{mult:g}x", f"H2, costs x{mult:g}", C.switch_returns(held["H2"], svxy, rf, cv), h=held["H2"])
        add(f"H3_cost{mult:g}x", f"H3, costs x{mult:g}", C.switch_returns(held["H3"], svxy, rf, cv), h=held["H3"])
        add(f"H4_cost{mult:g}x", f"H4, costs x{mult:g}",
            C.sleeve_returns(held["H4"], svxy, rf, spy, month_end, c_fund=cv, c_spy=cp))
    # every c on the scored years
    for c in C.C_GRID:
        h = C.held_from_signal(sig(c), w)
        add(f"c={c:.2f}", f"SVXY when VIX/VIX3M < {c:.2f}", C.switch_returns(h, svxy, rf, C.COST_VIX), h=h)
    # same-close trading (upper bound)
    for k, c in [("H2", 1.0), ("H3", c3)]:
        h = C.held_from_signal(sig(c), w, lag=0)
        add(f"{k}_sameclose", f"{k}, traded at the signal's own close (upper bound)",
            C.switch_returns(h, svxy, rf, C.COST_VIX), h=h)
    # front < second futures signal
    add("F1<F2", "SVXY when front future < second future", df_f, h=hf)
    # the constant -1x what-if from SHORTVOL (about 12 points a year too kind in 2011-2016)
    sim = df.loc[w, "sim"].values
    add("sim_always", "Simulated constant -1x (XIV-like, never closed), always", C.hold_returns(sim, C.COST_VIX))
    add("sim_H2", "Simulated constant -1x, H2 filter", C.switch_returns(held["H2"], sim, rf, C.COST_VIX), h=held["H2"])
    add("sim_H3", "Simulated constant -1x, H3 filter", C.switch_returns(held["H3"], sim, rf, C.COST_VIX), h=held["H3"])
    # the -0.5x era only (Mar 1, 2018 on)
    b05 = pd.Timestamp("2018-02-28")
    w05 = C.window(df.index, b05, end)
    s05 = df.loc[w05, "svxy_real"].values
    r05 = df.loc[w05, "rf"].values
    add("SPY_since_mar2018", "SPY, Mar 2018 on", C.hold_returns(df.loc[w05, "spy"].values, C.COST_SPY), b05, end, w05)
    add("H1_since_mar2018", "H1 SVXY always, Mar 2018 on (-0.5x era)", C.hold_returns(s05, C.COST_VIX), b05, end, w05)
    for k, c in [("H2", 1.0), ("H3", c3)]:
        h = C.held_from_signal(sig(c), w05)
        add(f"{k}_since_mar2018", f"{k}, Mar 2018 on", C.switch_returns(h, s05, r05, C.COST_VIX), b05, end, w05, h)
    # SVIX (-1x) since its first full month
    bsv = pd.Timestamp("2022-03-31")
    wsv = C.window(df.index, bsv, end)
    svix = C.fund_returns("SVIX", wsv)
    assert not svix.isna().any()
    rsv = df.loc[wsv, "rf"].values
    add("SPY_since_apr2022", "SPY, Apr 2022 on", C.hold_returns(df.loc[wsv, "spy"].values, C.COST_SPY), bsv, end, wsv)
    add("SVXY_since_apr2022", "SVXY always, Apr 2022 on", C.hold_returns(df.loc[wsv, "svxy_real"].values, C.COST_VIX),
        bsv, end, wsv)
    add("SVIX_always", "SVIX (-1x) always, Apr 2022 on", C.hold_returns(svix.values, C.COST_VIX), bsv, end, wsv)
    for k, c in [("H2", 1.0), ("H3", c3)]:
        h = C.held_from_signal(sig(c), wsv)
        add(f"SVIX_{k}", f"SVIX with the {k} filter, Apr 2022 on", C.switch_returns(h, svix.values, rsv, C.COST_VIX),
            bsv, end, wsv, h)
    add("sim_since_apr2022", "Simulated -1x (SHORTVOL-based), Apr 2022 on",
        C.hold_returns(df.loc[wsv, "sim"].values, C.COST_VIX), bsv, end, wsv)
    # the mirror: long VIX (R5)
    vixy = C.fund_returns("VIXY", w).values
    uvxy = C.fund_returns("UVXY", w).values
    add("VIXY_always", "VIXY (long VIX, 1x) always", C.hold_returns(vixy, C.COST_VIX))
    add("UVXY_always", "UVXY (long VIX, 2x then 1.5x) always", C.hold_returns(uvxy, C.COST_VIX))
    hb = 1 - C.held_from_signal(sig(1.0), w)
    add("VIXY_backwardation", "VIXY only when VIX >= VIX3M, else T-bills", C.switch_returns(hb, vixy, rf, C.COST_VIX),
        h=hb)
    add("VIXY_hedge_sleeve", "10% VIXY + 90% SPY (monthly rebalanced)",
        C.sleeve_returns(np.ones(len(w)), vixy, rf, spy, month_end))
    bvx = pd.Timestamp("2018-01-31")
    wvx = C.window(df.index, bvx, end)
    vxx = C.fund_returns("VXX", wvx)
    assert not vxx.isna().any()
    add("VXX_always", "VXX (Series B) always, Feb 2018 on", C.hold_returns(vxx.values, C.COST_VIX), bvx, end, wvx)
    res["reported"] = rep

    # ------------------------------------------------ the premium, described
    allr = df["ratio"].dropna()
    roll = (f2 / f1 - 1).dropna()
    res["premium"] = {
        "share_days_vix_below_vix3m_fit_2011_2016": float((allr[(allr.index > C.SVXY_START) &
                                                                (allr.index <= base)] < 1).mean()),
        "share_days_vix_below_vix3m_scored": float((allr.reindex(w) < 1).mean()),
        "share_days_ratio_below_c3_scored": float((allr.reindex(w) < c3).mean()),
        "share_days_f1_below_f2_scored": float((f1.reindex(w) < f2.reindex(w)).mean()),
        "mean_f2_over_f1_scored": float(roll.reindex(w).mean()),
        "median_f2_over_f1_scored": float(roll.reindex(w).median()),
        "mean_f2_over_f1_2013_2016": float(roll[roll.index <= base].mean()),
        "ratio_on": {d: float(df.at[pd.Timestamp(d), "ratio"]) for d in
                     ["2018-02-01", "2018-02-02", "2018-02-05", "2020-02-21", "2020-02-24", "2024-08-01",
                      "2024-08-02", "2024-08-05", "2025-04-02", "2025-04-03", "2025-04-04"]}}

    # ------------------------------------------------ comparison: BTC and SOL (Yahoo closes, every calendar day)
    comp = {}
    for t, b in [("BTC-USD", base), ("SOL-USD", pd.Timestamp("2020-04-30"))]:
        px_ = C.load_yahoo(t)["close"]
        px_ = px_[(px_.index >= b) & (px_.index <= end)]
        r_ = px_.pct_change().dropna().values
        comp[t] = {"base": str(b.date()), "cagr": C.cagr(r_, C.years_between(b, end)),
                   "end_2000": 2000 * float(px_.iloc[-1] / px_.iloc[0]), "max_dd": C.max_dd(r_)}
    bsol = pd.Timestamp("2020-04-30")
    wsol = C.window(df.index, bsol, end)
    for k, d in daily.items():
        s_ = pd.Series(d, index=w).reindex(wsol).values
        comp[f"{k}_since_may2020"] = {"cagr": C.cagr(s_, C.years_between(bsol, end)),
                                      "end_2000": 2000 * float(np.prod(1 + s_)), "max_dd": C.max_dd(s_)}
    sol = comp["SOL-USD"]
    yrs_sol = C.years_between(bsol, end)
    comp["SOL_staked_5pct"] = {"end_2000": sol["end_2000"] * 1.05 ** yrs_sol,
                               "cagr": (1 + sol["cagr"]) * 1.05 - 1}
    res["comparison"] = comp

    # ------------------------------------------------ data sanity on the scored days
    big = sv[sv.abs() > 0.3]
    res["sanity"] = {"svxy_days_over_30pct": {str(d.date()): float(v) for d, v in big.items()},
                     "svxy_on_split_days": {d: float(sv[pd.Timestamp(d)]) for d in C.splits("SVXY")
                                            if pd.Timestamp(d) in sv.index},
                     "shortvol_days_missing": int(df.loc[w, "shortvol_missing"].sum())}

    with open(os.path.join(C.HERE, "results.json"), "w") as fh:
        json.dump(res, fh, indent=1, default=float)
    for k in ["SPY", "H1", "H2", "H3", "H4"]:
        r_ = rows[k]
        t = tests.get(k, {})
        print(f"{r_['name']:34s} ${r_['end_2000']:>9,.0f} cagr {r_['cagr']:+.1%} vol {r_['vol']:.1%} "
              f"sh {r_['sharpe']:.2f} dd {r_['max_dd']:.1%} wd {r_['worst_day']:.1%} {r_['worst_day_date']} "
              + (f"p_ret {t['p_return']:.4f} p_sh {t['p_sharpe']:.4f} p_rand {t.get('p_rand', float('nan')):.4f} "
                 f"w {t['w_mix']:.2f} -> {t['verdict']}" if t else ""))
    print("blowups:", res["blowup_counts"])


if __name__ == "__main__":
    main()
