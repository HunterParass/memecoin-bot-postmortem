"""Data checks from PLAN.md section 2 (prices and dates only; no rule or signal outcome is computed).
Writes checks.json; exits 1 if a stop rule trips. Usage: python -I checks.py"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
import common as C  # noqa: E402


def gaps(idx, limit):
    d = pd.Series(idx[1:]) - pd.Series(idx[:-1])
    return [(str(idx[i].date()), str(idx[i + 1].date())) for i in np.flatnonzero(d.dt.days.to_numpy() > limit)]


def main():
    out, stop = {}, []
    cl = {t: C.nasdaq_close(t) for t in ("SPY", "IEF", "TLT")}
    dv = {"SPY": C.yahoo_spy_divs(), "IEF": C.nasdaq_divs("IEF"), "TLT": C.nasdaq_divs("TLT")}
    lim = {"SPY": 0.20, "IEF": 0.08, "TLT": 0.20}
    for t, s in cl.items():
        pr = s.pct_change().dropna()
        tr = C.total_return(s, dv[t])
        g = gaps(s.index, 5)
        big = pr[pr.abs() > lim[t]]
        unexplained = [str(d.date()) for d in big.index if abs(tr.loc[d]) > lim[t]]
        nd = dv[t][(dv[t].index > s.index[0]) & (dv[t].index <= s.index[-1])]
        per_year = 4 if t == "SPY" else 12
        years = (s.index[-1] - s.index[0]).days / 365.25
        out[t] = {"rows": len(s), "first": str(s.index[0].date()), "last": str(s.index[-1].date()),
                  "gaps_over_5_days": g, "max_abs_price_move_pct": float(pr.abs().max() * 100),
                  "moves_beyond_limit_unexplained": unexplained, "dividends_in_span": int(len(nd)),
                  "dividends_expected": round(per_year * years, 1)}
        if unexplained:
            stop.append(f"{t}: unexplained big moves {unexplained}")
        if len(nd) < 0.9 * per_year * years:
            stop.append(f"{t}: too few dividends ({len(nd)})")
    same = len(cl["SPY"].index.intersection(cl["IEF"].index).intersection(cl["TLT"].index)) / len(cl["SPY"])
    out["shared_dates_share"] = same
    if same < 0.995:
        stop.append("funds' dates differ")
    # Known closures inside the span (Bush funeral Dec 5, 2018; Carter funeral Jan 9, 2025) make 1-day gaps only;
    # a >5-day gap would be a hole.
    if any(out[t]["gaps_over_5_days"] for t in cl):
        stop.append("gap over 5 days")

    # SPY dividends: Yahoo vs stockanalysis where both exist.
    y, sa = C.yahoo_spy_divs(), C.sa_spy_divs()
    common_d = y.index.intersection(sa.index)
    rel = (y.loc[common_d] / sa.loc[common_d] - 1).abs()
    out["spy_div_yahoo_vs_stockanalysis"] = {"stockanalysis_rows": len(sa), "common_ex_dates": len(common_d),
                                            "sa_dates_missing_in_yahoo": [str(d.date()) for d in sa.index
                                                                          if d not in y.index],
                                            "max_rel_gap": float(rel.max()) if len(rel) else None}
    if len(common_d) < 0.95 * len(sa) or (len(rel) and rel.max() > 0.005):
        stop.append("SPY dividends: Yahoo and stockanalysis disagree")

    # Treasury 4-week bills.
    tb = C.treasury_4w()
    out["treasury_4w"] = {"rows": len(tb), "first": str(tb.index[0].date()), "last": str(tb.index[-1].date()),
                          "gaps_over_7_days": gaps(tb.index, 7)}
    if out["treasury_4w"]["gaps_over_7_days"]:
        stop.append("treasury gap")

    # GSW 10-year par note and the French market.
    r, p0 = C.gsw_par10()
    out["gsw"] = {"rows": len(r) + 1, "first": str(p0.index[0].date()), "last": str(r.index[-1].date()),
                  "median_abs_par_price_error": float((p0 - 1).abs().median()),
                  "p99_abs_par_price_error": float((p0 - 1).abs().quantile(0.99)),
                  "max_abs_daily_return_pct": float(r.abs().max() * 100)}
    f = C.french_daily()
    out["french"] = {"rows": len(f), "first": str(f.index[0].date()), "last": str(f.index[-1].date())}

    # Proxies against the ETFs on the overlap (daily returns only).
    sc = C.scored_frame()
    px = C.proxies()
    j = sc.merge(px, left_index=True, right_index=True, suffixes=("", "_p"))
    out["overlap"] = {"days": len(j), "first": str(j.index[0].date()), "last": str(j.index[-1].date()),
                      "corr_market_vs_spy": float(j["s"].corr(j["s_p"])),
                      "corr_gsw10_vs_ief": float(j["b"].corr(j["b_p"])),
                      "corr_rf_vs_tbill": float(j["c"].corr(j["c_p"]))}
    key = j.index.year * 100 + j.index.month
    mo = np.log1p(j[["s", "s_p", "b", "b_p"]]).groupby(key).sum()
    out["overlap"]["monthly_mean_abs_gap_stock_pts"] = float((np.expm1(mo["s"]) - np.expm1(mo["s_p"])).abs().mean()
                                                             * 100)
    out["overlap"]["monthly_mean_abs_gap_bond_pts"] = float((np.expm1(mo["b"]) - np.expm1(mo["b_p"])).abs().mean()
                                                            * 100)
    out["overlap"]["monthly_corr_signal_inputs_stock"] = float(mo["s"].corr(mo["s_p"]))
    out["overlap"]["monthly_corr_signal_inputs_bond"] = float(mo["b"].corr(mo["b_p"]))
    if out["overlap"]["corr_market_vs_spy"] < 0.97:
        stop.append("market proxy vs SPY correlation under 0.97")
    if out["overlap"]["corr_gsw10_vs_ief"] < 0.90:
        stop.append("GSW 10-year vs IEF correlation under 0.90")
    out["scored_frame"] = {"rows": len(sc), "first": str(sc.index[0].date()), "last": str(sc.index[-1].date()),
                           "nan_cells": int(sc.isna().sum().sum())}
    if out["scored_frame"]["nan_cells"]:
        stop.append("NaN in the scored frame")

    # BTC (context only).
    btc = json.load(open(f"{C.SCRATCH}/coinmetrics/btc.json"))["data"]
    out["btc"] = {"rows": len(btc), "first": btc[0]["time"][:10], "last": btc[-1]["time"][:10]}

    out["stop"] = stop
    with open(os.path.join(C.HERE, "checks.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps(out, indent=1))
    sys.exit(1 if stop else 0)


if __name__ == "__main__":
    main()
