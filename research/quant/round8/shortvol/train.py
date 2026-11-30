"""The fit years only (Jul 31, 2006 base close to Dec 30, 2016): validates the simulated -1x fund against the real
SVXY, then freezes H3's margin c and the H4 sleeve's rule (PLAN.md section 4). Every input is cut at Dec 30, 2016
before anything is computed. Writes train_results.json and frozen.json.

Run: nice -n 10 /home/user/ClaudeBot/.venv/bin/python -I train.py
"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402


def main():
    df = C.inputs(C.FIT_END)
    assert df.index[-1] <= C.FIT_END
    out = {"fit_base": str(C.FIT_BASE.date()), "fit_end": str(C.FIT_END.date())}

    # 1. validation of the simulated fund against the real SVXY, Oct 5, 2011 - Dec 30, 2016 (-1x era)
    v = df[(df.index > C.SVXY_START)][["sim", "svxy_real"]].dropna()
    wk = (1 + v).groupby(pd.Grouper(freq="W-FRI")).prod() - 1
    yrs = C.years_between(C.SVXY_START, v.index[-1])
    val = {"days": int(len(v)), "daily_corr": float(v.corr().iloc[0, 1]), "weekly_corr": float(wk.corr().iloc[0, 1]),
           "cagr_sim": C.cagr(v["sim"], yrs), "cagr_real": C.cagr(v["svxy_real"], yrs)}
    val["cagr_gap"] = val["cagr_sim"] - val["cagr_real"]
    val["passed"] = bool(val["weekly_corr"] >= 0.97 and abs(val["cagr_gap"]) <= 0.03)
    val["by_year"] = {int(y): {"sim": float(np.prod(1 + g["sim"]) - 1), "real": float(np.prod(1 + g["svxy_real"]) - 1)}
                      for y, g in v.groupby(v.index.year)}
    out["validation"] = val
    out["shortvol_days_missing_on_calendar"] = int(df.loc[df.index > C.FIT_BASE, "shortvol_missing"].sum())

    # 2. the SVXY series of the fit: simulated before Oct 5, 2011, real after (or real only if validation failed)
    if val["passed"]:
        base = C.FIT_BASE
        svxy = df["sim"].where(df.index <= C.SVXY_START, df["svxy_real"])
    else:
        base = C.SVXY_START
        svxy = df["svxy_real"]
    out["fit_base_used"] = str(base.date())
    w = C.window(df.index, base, C.FIT_END)
    sig_all = {c: (df["ratio"] < c).astype(float).where(df["ratio"].notna()) for c in [1.0] + C.C_GRID}
    rf = df.loc[w, "rf"].values
    f = svxy.reindex(w).values
    assert not np.isnan(f).any() and not np.isnan(df.loc[w, "spy"].values).any()

    rows = {"SPY": C.summary(C.hold_returns(df.loc[w, "spy"].values, C.COST_SPY), w, rf, base, C.FIT_END),
            "SVXY always (H1)": C.summary(C.hold_returns(f, C.COST_VIX), w, rf, base, C.FIT_END)}
    held, daily = {}, {}
    for c in [1.0] + C.C_GRID:
        h = C.held_from_signal(sig_all[c], w, lag=1)
        d = C.switch_returns(h, f, rf, C.COST_VIX)
        name = f"c={c:.2f}"
        held[name], daily[name] = h, d
        rows[name] = C.summary(d, w, rf, base, C.FIT_END)
        rows[name].update(C.held_stats(h, w))
    out["fit"] = rows

    # the same on the real SVXY only (Oct 2011 - 2016), context
    wr = C.window(df.index, C.SVXY_START, C.FIT_END)
    fr = df.loc[wr, "svxy_real"].values
    rfr = df.loc[wr, "rf"].values
    ctx = {"SPY": C.summary(C.hold_returns(df.loc[wr, "spy"].values, C.COST_SPY), wr, rfr, C.SVXY_START,
                            C.FIT_END)["sharpe"],
           "SVXY always": C.summary(C.hold_returns(fr, C.COST_VIX), wr, rfr, C.SVXY_START, C.FIT_END)["sharpe"]}
    for c in [1.0] + C.C_GRID:
        h = C.held_from_signal(sig_all[c], wr, lag=1)
        ctx[f"c={c:.2f}"] = C.summary(C.switch_returns(h, fr, rfr, C.COST_VIX), wr, rfr, C.SVXY_START,
                                      C.FIT_END)["sharpe"]
    out["sharpe_real_svxy_only_2011_2016"] = ctx

    # blowups in the fit years
    rules = {name: (held[name], daily[name]) for name in held}
    rules["SVXY always"] = (np.ones(len(w), dtype=int), C.hold_returns(f, C.COST_VIX))
    eps = C.blowup_episodes(pd.Series(f, index=w), rules)
    out["blowups"] = eps
    out["blowup_counts"] = {name: C.episode_counts(eps, name) for name in rules}

    # 3. the frozen choices
    grid = {c: rows[f"c={c:.2f}"]["sharpe"] for c in C.C_GRID}
    best = max(grid.values())
    c_star = max(c for c, s in grid.items() if s >= best - 0.02)
    sh2, sh3 = rows["c=1.00"]["sharpe"], rows[f"c={c_star:.2f}"]["sharpe"]
    sleeve_rule = "H3" if sh3 > sh2 + 0.02 else "H2"
    frozen = {"c_H3": c_star, "sleeve_rule": sleeve_rule, "sleeve_c": c_star if sleeve_rule == "H3" else 1.0,
              "fit_sharpe": {f"c={c:.2f}": rows[f"c={c:.2f}"]["sharpe"] for c in [1.0] + C.C_GRID},
              "rule": "c: highest fit Sharpe in {0.80, 0.85, 0.90, 0.95}, the largest within 0.02 of the best; "
                      "sleeve: H3 only if its fit Sharpe beats H2's by more than 0.02",
              "simulation_validated": val["passed"], "fit_base_used": out["fit_base_used"]}
    with open(os.path.join(C.HERE, "train_results.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    with open(os.path.join(C.HERE, "frozen.json"), "w") as fh:
        json.dump(frozen, fh, indent=1)
    print(json.dumps({k: v for k, v in val.items() if k != "by_year"}, indent=1))
    print("by year:", {y: (round(b["sim"], 3), round(b["real"], 3)) for y, b in val["by_year"].items()})
    for k, r in rows.items():
        extra = f" in {r['time_in']:.0%} sw/yr {r['switches_per_year']:.1f}" if "time_in" in r else ""
        print(f"{k:18s} cagr {r['cagr']:+.1%} vol {r['vol']:.1%} sharpe {r['sharpe']:.2f} maxdd {r['max_dd']:.1%} "
              f"worst day {r['worst_day']:.1%} {r['worst_day_date']}{extra}")
    print("real-only Sharpe:", {k: round(v, 2) for k, v in ctx.items()})
    print("blowups:", out["blowup_counts"])
    print(json.dumps(frozen, indent=1))


if __name__ == "__main__":
    main()
