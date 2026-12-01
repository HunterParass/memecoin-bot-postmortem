"""Data checks before any return is computed (PLAN section 1): writes checks.json. python -I checks.py

Prints and stores only coverage counts, the rebuild check's agreement statistics and the modal HL hourly rate (a
units check); no average funding, gap or return.
"""
import json
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
from common import HERE, panel_dir
from prepare import coins, hl_funding

FIT_START, FIT_END = pd.Timestamp("2023-05-12"), pd.Timestamp("2025-09-30")
SCORE_START, LAST_DAY = pd.Timestamp("2025-10-01"), pd.Timestamp("2026-11-29")


def rebuild_check(sym):
    fa = pd.read_csv(panel_dir() / f"{sym}_funding_actual.csv", parse_dates=["t"])
    rb = pd.read_csv(panel_dir() / f"{sym}_funding_rebuilt.csv", parse_dates=["t"])
    lo, hi = pd.Timestamp("2026-09-01"), pd.Timestamp("2026-11-01")
    fa = fa[(fa["t"] > lo) & (fa["t"] <= hi)]
    rb = rb[(rb["t"] > lo) & (rb["t"] <= hi)] if len(rb) else rb
    if len(fa) == 0 or len(rb) == 0:
        return {"passes": None, "note": "no data in Sep-Oct 2026"}
    m = fa.merge(rb, on="t", suffixes=("_a", "_r"))
    day = lambda t: (t - pd.Timedelta(minutes=1)).dt.normalize()  # noqa: E731
    j = pd.concat([fa.groupby(day(fa["t"]))["rate"].sum(), rb.groupby(day(rb["t"]))["rate"].sum()],
                  axis=1, keys=["a", "r"]).dropna()
    corr = float(j["a"].corr(j["r"])) if len(j) > 2 else None
    med = float((m["rate_a"] - m["rate_r"]).abs().median() * 100) if len(m) else None
    ok = corr is not None and corr >= 0.95 and med is not None and med <= 0.0005
    return {"settlements_matched": int(len(m)), "actual_in_window": int(len(fa)), "daily_corr": corr,
            "median_abs_err_pp": med, "passes": bool(ok), "last_actual": str(fa["t"].max())}


def share_missing(mask, lo, hi):
    m = mask[(mask.index >= lo) & (mask.index <= hi)]
    return round(float(m.mean()), 4) if len(m) else None


def main():
    out = {"coins": {}, "deribit": {}, "rates": {}}
    for c in coins():
        p = pd.read_csv(panel_dir() / f"{c}_daily.csv", index_col="day", parse_dates=["day"])
        both = p["hl_close"].notna() & p["bn_close"].notna() & p["hl_fund"].notna() & p["bn_fund"].notna()
        first = both.idxmax() if both.any() else None
        span = p.loc[first:] if first is not None else p.iloc[:0]
        hl_ok = span["hl_n"].fillna(0) >= 22
        bn_ok = span["bn_cover_h"].fillna(0) >= 23.5
        bad = ~(hl_ok & bn_ok & span["hl_close"].notna() & span["bn_close"].notna())
        gap = (span["hl_close"] / span["bn_close"] - 1).abs()
        f = pd.read_csv(panel_dir() / f"{c}USDT_funding_actual.csv")
        hlr = hl_funding(c)["rate"]  # raw hourly rates, for the units check only
        rec = {
            "first_shared_day": str(first.date()) if first is not None else None,
            "days_in_span": int(len(span)),
            "hl_settlements_per_day": {str(k): int(v) for k, v in
                                       span["hl_n"].fillna(0).astype(int).value_counts().sort_index().items()},
            "bn_coverage_hours_per_day": {str(k): int(v) for k, v in
                                          span["bn_cover_h"].fillna(0).round(1).value_counts().sort_index().items()},
            "bn_interval_hours_seen": sorted({int(h) for h in f["hours"].dropna()}),
            "missing_candles": {k: int(span[k].isna().sum()) for k in ("hl_close", "hl_high", "hl_low", "bn_close",
                                                                        "bn_high", "bn_low")},
            "days_with_zero_hl_trades": int((span["hl_trades"].fillna(0) == 0).sum()),
            "incomplete_days_share_fit": share_missing(bad, FIT_START, FIT_END),
            "incomplete_days_share_score": share_missing(bad, SCORE_START, LAST_DAY),
            "incomplete_days_list": [str(d.date()) for d in bad[bad].index][:40],
            "days_hl_vs_bn_close_over_2pct": int((gap > 0.02).sum()),
            "max_hl_vs_bn_close_gap": float(gap.max()) if len(gap) else None,
            "rebuilt_bn_days": int((span["bn_src"] == "rebuilt").sum()),
            "rebuild_check": rebuild_check(c + "USDT"),
            "hl_modal_hourly_rate": float(hlr.round(9).mode().iloc[0]),
            "hl_share_at_modal": round(float((hlr.round(9) == hlr.round(9).mode().iloc[0]).mean()), 3),
        }
        out["coins"][c] = rec
        print(c, rec["first_shared_day"], "incomplete fit/score", rec["incomplete_days_share_fit"],
              rec["incomplete_days_share_score"], "rebuild", rec["rebuild_check"].get("passes"),
              "modal", rec["hl_modal_hourly_rate"], flush=True)
    for c in ("BTC", "ETH"):
        p = pd.read_csv(panel_dir() / f"DERIBIT_{c}_daily.csv", index_col="day", parse_dates=["day"])
        out["deribit"][c] = {"hours_per_day": {str(k): int(v) for k, v in
                                               p["n_hours"].fillna(0).astype(int).value_counts().sort_index().items()}}
    r = pd.read_csv(panel_dir() / "rates_daily.csv", index_col="day", parse_dates=["day"])
    out["rates"] = {"tbill_missing": int(r["tbill_pct"].isna().sum()),
                    "lend_missing_score": int(r.loc[SCORE_START:LAST_DAY, "lend_apy_pct"].isna().sum()),
                    "btc_spot_missing": int(r["btc_spot"].isna().sum()),
                    "sol_spot_missing": int(r["sol_spot"].isna().sum())}
    print("rates", out["rates"])
    (HERE / "checks.json").write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    main()
