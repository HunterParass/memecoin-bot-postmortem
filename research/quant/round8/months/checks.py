"""Data checks (PLAN section 2): coverage and agreement between sources. Writes checks.json and stops (exit 1) when a
data rule fails. No rule's return is computed here. Run: python -I checks.py"""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I leaves the script folder off the path
import common as c  # noqa: E402

SCORE_START, SCORE_END = pd.Timestamp("2021-12-01"), pd.Timestamp("2026-11-30")


def binance_checks(sym):
    s = c.load_binance(sym)
    full = pd.date_range(s.index[0], s.index[-1], freq="D")
    missing = full.difference(s.index)
    sc = pd.date_range(SCORE_START - pd.Timedelta(days=1), SCORE_END, freq="D")
    miss_sc = sc.difference(s.index)
    month_end_missing = [str(d.date()) for d in missing if (d + pd.Timedelta(days=1)).day == 1]
    return s, {"first": str(s.index[0].date()), "last": str(s.index[-1].date()), "days": int(len(s)),
               "missing_days": int(len(missing)), "missing_list": [str(d.date()) for d in missing][:40],
               "missing_in_scored": int(len(miss_sc)), "share_missing_scored": float(len(miss_sc) / len(sc)),
               "month_ends_missing": month_end_missing, "nonpositive": int((s <= 0).sum())}


def agree(a, b, tol):
    j = pd.concat([a, b], axis=1, join="inner").dropna()
    gap = (j.iloc[:, 0] / j.iloc[:, 1] - 1).abs()
    worst = gap.sort_values(ascending=False).head(5)
    return {"common": int(len(j)), "share_within": float((gap <= tol).mean()) if len(j) else None,
            "tol": tol, "median_gap": float(gap.median()) if len(j) else None,
            "worst": {str(k.date() if hasattr(k, "date") else k): float(v) for k, v in worst.items()}}


def main():
    out, fails = {}, []
    closes = {}
    for sym, cm in (("BTCUSDT", "btc"), ("ETHUSDT", "eth"), ("SOLUSDT", "sol")):
        s, info = binance_checks(sym)
        closes[sym] = s
        if info["share_missing_scored"] > 0.005:
            fails.append(f"{sym}: {info['share_missing_scored']:.2%} of scored days missing")
        cms = c.load_cm(cm)
        me_b = s.groupby(s.index.to_period("M")).last()
        me_c = cms.groupby(cms.index.to_period("M")).last()
        # only months where both have the month's last day (a partial first month would compare different days)
        last_b = s.index.to_series().groupby(s.index.to_period("M")).last()
        full_months = last_b[(last_b + pd.Timedelta(days=1)).dt.day == 1].index
        ag = agree(me_b.reindex(full_months), me_c, 0.01)
        info["vs_coinmetrics_month_end"] = ag
        info["coinmetrics_first"] = str(cms.index[0].date())
        info["coinmetrics_missing_days"] = int(len(pd.date_range(cms.index[0], cms.index[-1]).difference(cms.index)))
        if ag["share_within"] is not None and ag["share_within"] < 0.99:
            fails.append(f"{sym}: Binance vs Coin Metrics month-ends within 1% on only {ag['share_within']:.1%}")
        out[sym] = info

    y = c.load_yahoo_spy()
    nq = c.load_nasdaq_spy()
    sa = c.load_stockanalysis_spy()
    tr = (y["close"] + y["div"]) / y["close"].shift(1) - 1
    adj_tr = y["adjclose"] / y["adjclose"].shift(1) - 1
    divs = y.loc[y["div"] > 0, "div"]
    spy = {"first": str(y.index[0].date()), "last": str(y.index[-1].date()), "days": int(len(y)),
           "null_open": int(y["open"].isna().sum()), "dividends": int(len(divs)),
           "dividends_per_year": {int(k): int(v) for k, v in divs.groupby(divs.index.year).size().items()},
           "big_day_moves_over_15pct": [str(d.date()) for d in tr[tr.abs() > 0.15].index]}
    spy["vs_nasdaq_close"] = agree(y["close"], nq, 0.0005)
    spy["nasdaq_first_last"] = [str(nq.index[0].date()), str(nq.index[-1].date())]
    spy["vs_stockanalysis_close"] = agree(y["close"], sa["close"], 0.0005)
    # total return (the dividend check): Yahoo close + dividends vs stockanalysis's adjusted close, monthly
    sa_m = sa["adj"].groupby(sa.index.to_period("M")).last()
    sa_r = (sa_m / sa_m.shift(1) - 1).dropna()
    y_r = (1 + tr).groupby(tr.index.to_period("M")).prod() - 1
    j = pd.concat([y_r, sa_r], axis=1, join="inner").dropna()
    gap = (j.iloc[:, 0] - j.iloc[:, 1]).abs()
    spy["total_return_vs_stockanalysis_monthly"] = {
        "months": int(len(j)), "share_within_0.05pt": float((gap <= 0.0005).mean()), "max_gap": float(gap.max()),
        "first": str(j.index[0]), "last": str(j.index[-1])}
    gap_adj = (tr - adj_tr).abs().dropna()
    spy["yahoo_close_plus_div_vs_adjclose_daily"] = {"share_within_0.01pt": float((gap_adj <= 1e-4).mean()),
                                                     "max_gap": float(gap_adj.max())}
    if spy["vs_nasdaq_close"]["share_within"] < 0.99:
        fails.append("SPY: Yahoo vs Nasdaq closes")
    if spy["total_return_vs_stockanalysis_monthly"]["share_within_0.05pt"] < 0.95:
        fails.append("SPY: total return vs stockanalysis")
    out["SPY"] = spy

    fm = c.load_french_monthly()
    fd = c.load_french_daily()
    tq = c.load_treasury()
    tq_files = {}
    for yr in range(2016, 2027):
        d = tq[tq.index.year == yr]
        tq_files[yr] = {"days": int(len(d)), "first": str(d.index[0].date()) if len(d) else None,
                        "last": str(d.index[-1].date()) if len(d) else None}
    kf_vs = pd.concat([y_r.rename("spy"), fm["mkt"]], axis=1, join="inner").dropna()
    months = pd.period_range("2016-01", "2026-11", freq="M")
    rf = c.rf_monthly(fm, tq, months)
    tq_m = pd.Series({m: tq[tq.index <= (m - 1).to_timestamp(how="end")].iloc[-1] / 100 / 12
                      for m in months if (tq.index <= (m - 1).to_timestamp(how="end")).any()})
    both = pd.concat([fm["rf"], tq_m], axis=1, join="inner").dropna()
    out["french"] = {"monthly_first_last": [str(fm.index[0]), str(fm.index[-1])],
                     "daily_first_last": [str(fd.index[0].date()), str(fd.index[-1].date())],
                     "spy_vs_market_monthly": {"months": int(len(kf_vs)),
                                               "corr": float(kf_vs.corr().iloc[0, 1]),
                                               "mean_gap_pct_a_year": float((kf_vs["spy"] - kf_vs["mkt"]).mean()
                                                                            * 1200)},
                     "rf_vs_treasury_4wk": {"months": int(len(both)),
                                            "mean_abs_gap_pct_a_year": float((both.iloc[:, 0] - both.iloc[:, 1])
                                                                             .abs().mean() * 1200)},
                     "cash_after_french": {str(m): float(rf[m] * 1200) for m in months if m not in fm.index}}
    out["treasury_files"] = tq_files
    for yr, v in tq_files.items():
        if v["first"] is None or not v["first"].startswith(str(yr)):
            fails.append(f"treasury file {yr} holds other years' dates")
    out["fails"] = fails
    c.dump(out, "checks.json")
    print("fails:", fails or "none")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
