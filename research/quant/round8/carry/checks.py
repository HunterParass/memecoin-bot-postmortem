"""Data checks before any return is computed (PLAN section 2): writes checks.json. python -I checks.py"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
from common import FIT_END, HERE, LAST_DAY, SCORE_START, panel_dir, universe

FIT_START = pd.Timestamp("2020-02-01")


def missing_share(s, lo, hi):
    s = s[(s.index >= lo) & (s.index <= hi)]
    return float(s.isna().mean()) if len(s) else None


def rebuild_check(sym):
    fa = pd.read_csv(panel_dir() / f"{sym}_funding_actual.csv", parse_dates=["t"])
    rb = pd.read_csv(panel_dir() / f"{sym}_funding_rebuilt.csv", parse_dates=["t"])
    lo, hi = pd.Timestamp("2026-09-01"), pd.Timestamp("2026-11-01")
    fa = fa[(fa["t"] > lo) & (fa["t"] <= hi)]
    rb = rb[(rb["t"] > lo) & (rb["t"] <= hi)] if len(rb) else rb
    if len(fa) == 0 or len(rb) == 0:
        return {"settlements_matched": 0, "actual_in_window": int(len(fa)), "daily_corr": None,
                "median_abs_err_pp": None, "passes": None, "last_actual": str(fa["t"].max()),
                "note": "no data in Sep-Oct 2026 (the symbol no longer trades): no rebuild needed"}
    m = fa.merge(rb, on="t", suffixes=("_a", "_r"))
    day = lambda t: (t - pd.Timedelta(minutes=1)).dt.normalize()  # noqa: E731
    da = fa.groupby(day(fa["t"]))["rate"].sum()
    dr = rb.groupby(day(rb["t"]))["rate"].sum()
    j = pd.concat([da, dr], axis=1, keys=["a", "r"]).dropna()
    corr = float(j["a"].corr(j["r"])) if len(j) > 2 else None
    med = float((m["rate_a"] - m["rate_r"]).abs().median() * 100) if len(m) else None
    ok = corr is not None and corr >= 0.95 and med is not None and med <= 0.0005
    return {"settlements_matched": int(len(m)), "actual_in_window": int(len(fa)), "daily_corr": corr,
            "median_abs_err_pp": med, "passes": bool(ok), "last_actual": str(fa["t"].max())}


def main():
    out = {"binance": {}, "deribit": {}, "rates": {}}
    for u in universe():
        sym = u["binance"]
        p = pd.read_csv(panel_dir() / f"{sym}_daily.csv", index_col="day", parse_dates=["day"])
        both = p["spot_close"].notna() & p["perp_close"].notna()
        first, last = both.idxmax(), both[::-1].idxmax()
        span = p.loc[first:last]
        gap = (span["perp_close"] / span["spot_close"] - 1).abs()
        n_set = span["n_settle"].value_counts(dropna=False).sort_index()
        fa = pd.read_csv(panel_dir() / f"{sym}_funding_actual.csv")
        rec = {
            "span": [str(first.date()), str(last.date())],
            "missing_in_span": {c: int(span[c].isna().sum()) for c in ("spot_close", "perp_close", "perp_high",
                                                                        "fund_day")},
            "missing_share_fit": {c: missing_share(span[c], max(first, FIT_START), FIT_END)
                                  for c in ("spot_close", "perp_close", "fund_day")},
            "missing_share_score": {c: missing_share(span[c], max(first, SCORE_START), LAST_DAY)
                                    for c in ("spot_close", "perp_close", "fund_day")},
            "days_perp_vs_spot_over_2pct": int((gap > 0.02).sum()),
            "max_perp_vs_spot_gap": float(gap.max()),
            "settlements_per_day": {str(k): int(v) for k, v in n_set.items()},
            "interval_hours_seen": sorted({int(h) for h in fa["hours"].dropna()}) if "hours" in fa else [],
            "rebuilt_days": int((span["fund_src"] == "rebuilt").sum()),
            "rebuild_check": rebuild_check(sym),
        }
        out["binance"][u["symbol"]] = rec
        print(u["symbol"], rec["span"], rec["missing_in_span"], rec["days_perp_vs_spot_over_2pct"],
              rec["rebuild_check"]["passes"], flush=True)
    for c in ("BTC", "ETH"):
        p = pd.read_csv(panel_dir() / f"DERIBIT_{c}_daily.csv", index_col="day", parse_dates=["day"])
        p = p[p.index >= pd.Timestamp("2020-01-01")]
        gap = (p["perp_close"] / p["index_close"] - 1).abs()
        out["deribit"][c] = {
            "hours_per_day": {str(k): int(v) for k, v in p["n_hours"].value_counts(dropna=False).sort_index().items()},
            "missing": {k: int(p[k].isna().sum()) for k in ("index_close", "perp_close", "perp_high", "fund_day")},
            "hourly_candles_per_day": {str(k): int(v) for k, v in p["n_candles"].value_counts().sort_index().items()},
            "last_candle_hours": sorted({int(h) for h in p["last_candle_hour"].dropna()}),
            "days_perp_vs_index_over_2pct": int((gap > 0.02).sum()),
            "max_perp_vs_index_gap": float(gap.max()),
        }
        print("deribit", c, out["deribit"][c], flush=True)
    r = pd.read_csv(panel_dir() / "rates_daily.csv", index_col="day", parse_dates=["day"])
    sc = r[(r.index >= SCORE_START) & (r.index <= LAST_DAY)]
    fit = r[(r.index >= FIT_START) & (r.index <= FIT_END)]
    out["rates"] = {
        "tbill_missing_fit": int(fit["tbill_pct"].isna().sum()), "tbill_missing_score": int(sc["tbill_pct"].isna().sum()),
        "lend_missing_score": int(sc["lend_apy_pct"].isna().sum()),
        "lend_sources_score": {k: int(v) for k, v in sc["lend_src"].fillna("").value_counts().items()},
        "susde_first_day": str(r["susde_apy_pct"].first_valid_index()),
    }
    print("rates", out["rates"])
    (HERE / "checks.json").write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    main()
