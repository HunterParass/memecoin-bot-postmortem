"""Data checks on the panel, before any return is computed (PLAN section 2). Writes checks.json.

Also decides the November 2026 funding rule: the rebuild from the premium index is used only if, on Sep 1 - Oct 31,
2026, the daily sums correlate >= 0.95 with the real ones and the median absolute error per settlement is
<= 0.0005 percentage points (5e-6), for every coin; otherwise every scored period ends on 2026-10-31.
"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
from common import COINS, HERE, SCRATCH

LAST_DAY = pd.Timestamp("2026-11-29")


def missing(series, start, end):
    s = series.loc[start:end]
    return int(s.isna().sum()), int(len(s))


def main():
    out = {"coins": {}, "etf": {}, "november_funding": {}}
    rebuild_ok = True
    for c in COINS:
        p = pd.read_csv(SCRATCH / "panel" / f"{c}_daily.csv", parse_dates=["day"], index_col="day")
        first_perp = p["perp_close"].first_valid_index()
        first_oi = p["oi_coin"].first_valid_index()
        basis = p["perp_close"] / p["spot_close"] - 1
        d = {
            "first_spot_day": str(p["spot_close"].first_valid_index().date()),
            "first_perp_day": str(first_perp.date()),
            "first_oi_day": str(first_oi.date()),
            "spot_missing_days": missing(p["spot_close"], first_perp, LAST_DAY),
            "perp_missing_days": missing(p["perp_close"], first_perp, LAST_DAY),
            "funding_missing_days": missing(p["fund_day"], first_perp, LAST_DAY),
            "settlements_per_day": {str(k): int(v) for k, v in
                                    p.loc[first_perp:LAST_DAY, "n_settle"].value_counts(dropna=False).items()},
            "days_rebuilt_funding": int((p["fund_src"] == "rebuilt").sum()),
            "basis_abs_over_2pct_days": int((basis.abs() > 0.02).sum()),
            "basis_median_abs": float(basis.abs().median()),
            "oi_missing_days": missing(p["oi_coin"], first_oi, LAST_DAY),
            "oi_rows_per_day_not_288": int((p.loc[first_oi:LAST_DAY, "oi_rows"] != 288).sum()),
            "oi_rows_per_day_min": float(p.loc[first_oi:LAST_DAY, "oi_rows"].min()),
            "oi_last_row_time_mode": str(pd.to_datetime(p["oi_last_t"]).dt.time.mode().iloc[0]),
        }
        fa = pd.read_csv(SCRATCH / "panel" / f"{c}_funding_actual.csv", parse_dates=["t"])
        d["funding_interval_hours_by_year"] = {
            str(y): sorted(int(h) for h in g["hours"].dropna().unique()) for y, g in fa.groupby(fa["t"].dt.year)}
        # the rebuild against the real settlements, Sep 1 - Oct 31, 2026
        rb = pd.read_csv(SCRATCH / "panel" / f"{c}_funding_rebuilt.csv", parse_dates=["t"])
        fa["tr"] = fa["t"].dt.round("min")
        rb["tr"] = rb["t"].dt.round("min")
        m = rb.merge(fa[["tr", "rate"]], on="tr", suffixes=("_rb", "_act"))
        m = m[(m["tr"] > pd.Timestamp("2026-09-01")) & (m["tr"] <= pd.Timestamp("2026-11-01"))]
        day = (m["tr"] - pd.Timedelta(minutes=1)).dt.normalize()
        ds = m.groupby(day)[["rate_rb", "rate_act"]].sum()
        corr = float(np.corrcoef(ds["rate_rb"], ds["rate_act"])[0, 1]) if len(ds) > 2 else float("nan")
        mae = float((m["rate_rb"] - m["rate_act"]).abs().median()) if len(m) else float("nan")
        ok = bool(len(m) >= 150 and corr >= 0.95 and mae <= 5e-6)
        rebuild_ok &= ok
        out["november_funding"][c] = {"settlements_compared": int(len(m)), "daily_sum_corr": corr,
                                      "median_abs_error": mae, "mean_abs_error": float(
                                          (m["rate_rb"] - m["rate_act"]).abs().mean()) if len(m) else None,
                                      "passes": ok}
        out["coins"][c] = d
    out["november_funding"]["decision"] = "rebuilt" if rebuild_ok else "end_2026_10_31"
    out["score_end"] = "2026-11-29" if rebuild_ok else "2026-10-31"
    for c in ("BTC", "ETH"):
        e = pd.read_csv(SCRATCH / "panel" / f"{c}_etf.csv", parse_dates=["day"], index_col="day")
        diff = (e["total"] - e["issuer_sum"]).abs()
        out["etf"][c] = {
            "rows": int(len(e)), "first_day": str(e.index[0].date()), "last_day": str(e.index[-1].date()),
            "total_missing": int(e["total"].isna().sum()),
            "days_total_vs_issuers_off_by_over_1m": int((diff > 1.0).sum()),
            "empty_issuer_cells_share": float(e["n_empty"].sum() / (e["n_issuers"].sum() or 1)),
            "weekend_rows": int((e.index.day_of_week >= 5).sum()),
        }
    (HERE / "checks.json").write_text(json.dumps(out, indent=1, default=str) + "\n")
    print(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main()
