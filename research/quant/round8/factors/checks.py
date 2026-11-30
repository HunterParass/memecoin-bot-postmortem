"""Data checks before any comparison (PLAN.md section 2): rows, gaps and missing values per file; Yahoo's adjusted
close against close-plus-dividends; stockanalysis.com against Yahoo day by day; ^IRX against French RF; French files
against each other. Writes checks.json. Prints agreement statistics only, never a fund's or a factor's performance.

Run: /home/user/ClaudeBot/.venv/bin/python -I checks.py
"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

TICKERS = ["SPY", "VTI", "VT", "VTV", "IWD", "RPV", "VBR", "IJS", "AVUV", "DFSV", "MTUM", "QUAL", "USMV", "SPLV",
           "RSP", "LRGF"]


def yahoo_checks():
    out = {}
    for t in TICKERS + ["^IRX", "BTC-USD", "SOL-USD"]:
        df = C.load_yahoo(t)
        gaps = df.index.to_series().diff().dt.days
        row = {"first": str(df.index[0].date()), "last": str(df.index[-1].date()), "rows": int(len(df)),
               "dropped_null_rows": int(df.attrs["dropped"]), "max_gap_days": int(gaps.max()),
               "dividends": int((df["div"] > 0).sum())}
        if t in TICKERS:
            tr = (1.0 + C.tr_daily(df)).cumprod()
            adj = df["adj"] / df["adj"].iloc[0]
            years = (df.index[-1] - df.index[0]).days / 365.25
            row["tr_vs_adj_drift_pct_a_year"] = float(((tr.iloc[-1] / adj.iloc[-1]) ** (1 / years) - 1) * 100)
            dr = C.tr_daily(df) - df["adj"].pct_change().fillna(0.0)
            row["days_tr_vs_adj_over_0.5pct"] = int((dr.abs() > 0.005).sum())
            row["first_full_month"] = str(C.first_full_month(t))
        out[t] = row
    return out


def stockanalysis_checks():
    out = {}
    for t in ["spy", "vtv", "vbr", "mtum", "qual", "usmv"]:
        with open(os.path.join(C.RAW, "stockanalysis", f"{t}.json")) as f:
            d = json.load(f)["data"]
        sa = pd.DataFrame(d)
        sa.index = pd.to_datetime(sa["t"])
        sa = sa.sort_index()
        sa = sa[sa.index <= C.END]
        y = C.load_yahoo(t.upper())
        common = sa.index.intersection(y.index)
        c_diff = (sa.loc[common, "c"].astype(float) / y.loc[common, "close"] - 1.0).abs()
        ra = sa.loc[common, "a"].astype(float).pct_change().dropna()
        ry = y.loc[common, "adj"].pct_change().dropna()
        r_diff = (ra - ry.reindex(ra.index)).abs()
        out[t.upper()] = {"common_days": int(len(common)), "first": str(common[0].date()),
                          "last": str(common[-1].date()),
                          "close_days_over_0.5pct": int((c_diff > 0.005).sum()),
                          "share_close_over_0.5pct": float((c_diff > 0.005).mean()),
                          "adj_return_days_over_0.5pct": int((r_diff > 0.005).sum()),
                          "share_adj_return_over_0.5pct": float((r_diff > 0.005).mean()),
                          "median_abs_close_diff_pct": float(c_diff.median() * 100)}
    return out


def rf_checks():
    ff = C.french_monthly("F-F_Research_Data_Factors")["RF"]
    irx = C.monthly_from_daily(C.rf_daily())
    common = ff.index.intersection(irx.index)
    common = common[common >= pd.Period("1993-02", "M")]
    a, b = ff.reindex(common) * 1200, irx.reindex(common) * 1200
    return {"months": int(len(common)), "first": str(common[0]), "last": str(common[-1]),
            "corr": float(np.corrcoef(a, b)[0, 1]), "mean_abs_diff_pct_a_year": float((a - b).abs().mean()),
            "share_months_over_0.5pct_a_year": float(((a - b).abs() > 0.5).mean())}


def french_checks():
    ff3 = C.french_monthly("F-F_Research_Data_Factors")
    ff5 = C.french_monthly("F-F_Research_Data_5_Factors_2x3")
    mom = C.french_monthly("F-F_Momentum_Factor")
    out = {}
    for name in ["F-F_Research_Data_Factors", "F-F_Research_Data_5_Factors_2x3", "F-F_Momentum_Factor",
                 "Portfolios_Formed_on_VAR", "6_Portfolios_2x3", "6_Portfolios_ME_Prior_12_2",
                 "6_Portfolios_ME_OP_2x3", "6_Portfolios_ME_INV_2x3"]:
        df = C.french_monthly(name)
        full = pd.period_range(df.index[0], df.index[-1], freq="M")
        out[name] = {"first": str(df.index[0]), "last": str(df.index[-1]), "months": int(len(df)),
                     "missing_months": int(len(full) - len(df)), "missing_values": int(df.isna().sum().sum()),
                     "columns": list(df.columns)}
    c = ff3.index.intersection(ff5.index)
    for k in ["Mkt-RF", "SMB", "HML", "RF"]:
        out[f"ff3_vs_ff5_{k}"] = {"corr": float(np.corrcoef(ff3.loc[c, k], ff5.loc[c, k])[0, 1]),
                                  "mean_abs_diff_pct_month": float((ff3.loc[c, k] - ff5.loc[c, k]).abs().mean() * 100)}

    def rebuild(name, hi, lo, target):
        p = C.french_monthly(name)
        f = 0.5 * (p[f"SMALL {hi}"] + p[f"BIG {hi}"]) - 0.5 * (p[f"SMALL {lo}"] + p[f"BIG {lo}"])
        cc = f.index.intersection(target.index)
        return {"corr": float(np.corrcoef(f[cc], target[cc])[0, 1]),
                "mean_abs_diff_pct_month": float((f[cc] - target[cc]).abs().mean() * 100)}
    out["rebuild_HML_from_6_2x3"] = rebuild("6_Portfolios_2x3", "HiBM", "LoBM", ff3["HML"])
    out["rebuild_UMD_from_6_prior"] = rebuild("6_Portfolios_ME_Prior_12_2", "HiPRIOR", "LoPRIOR", mom.iloc[:, 0])
    out["rebuild_RMW_from_6_OP"] = rebuild("6_Portfolios_ME_OP_2x3", "HiOP", "LoOP", ff5["RMW"])
    out["rebuild_CMA_from_6_INV"] = rebuild("6_Portfolios_ME_INV_2x3", "LoINV", "HiINV", ff5["CMA"])
    return out


def main():
    res = {"yahoo": yahoo_checks(), "stockanalysis_vs_yahoo": stockanalysis_checks(), "irx_vs_french_rf": rf_checks(),
           "french": french_checks()}
    sa = res["stockanalysis_vs_yahoo"]
    res["data_rule_tripped"] = [t for t, v in sa.items()
                                if v["share_close_over_0.5pct"] > 0.01 or v["share_adj_return_over_0.5pct"] > 0.01]
    with open(os.path.join(C.HERE, "checks.json"), "w") as f:
        json.dump(res, f, indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
