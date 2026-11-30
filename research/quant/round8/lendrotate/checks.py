"""Data checks before any return is computed: coverage, bad values, eligible lenders per week, gas/T-bill/JitoSOL
coverage. Prints no rate level. Writes checks.json.

Usage: .venv/bin/python -I research/quant/round8/lendrotate/checks.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (  # noqa: E402
    GROUPS,
    SCORE_END,
    SCORE_START,
    load_gas_daily,
    load_jito,
    load_market,
    load_tbills,
    mondays,
    save_json,
    stay_start,
)


def main() -> None:
    out = {"pools": {}, "groups": {}}
    for g in GROUPS:
        m = load_market(g)
        for p, df in m.pools.items():
            live = df[df["live"]]
            out["pools"][p] = {
                "first": str(live.index.min().date()), "last": str(live.index.max().date()),
                "days_live": int(len(live)), "days_missing_row": int((~live["has_row"]).sum()),
                "days_missing_rate": int(live["base_raw"].isna().sum()),
                "bad_values_removed": int(df["bad"].sum()),
                "pps_present_days": int(live["pps"].notna().sum()),
                "longest_gap_days": int((~live["has_row"]).astype(int).groupby(live["has_row"].cumsum()).sum().max()),
            }
        start = stay_start(m, SCORE_END)
        fit_w = mondays(start, pd.Timestamp("2024-12-01"))
        sc_w = mondays(SCORE_START, SCORE_END)
        n_el = {str(w.date()): sorted(m.eligible(w)) for w in fit_w + sc_w}
        counts = pd.Series({k: len(v) for k, v in n_el.items()})
        out["groups"][g] = {
            "fit_start": str(start.date()), "fit_weeks": len(fit_w), "score_weeks": len(sc_w),
            "eligible_count_fit": counts.iloc[:len(fit_w)].value_counts().sort_index().to_dict(),
            "eligible_count_score": counts.iloc[len(fit_w):].value_counts().sort_index().to_dict(),
            "weeks_eligible_by_pool_score": {p: int(sum(p in n_el[str(w.date())] for w in sc_w)) for p in m.pools},
            "weeks_eligible_by_pool_fit": {p: int(sum(p in n_el[str(w.date())] for w in fit_w)) for p in m.pools},
            "stay_eligible_score_weeks": int(sum(GROUPS[g]["stay"] in n_el[str(w.date())] for w in sc_w)),
        }
    gas = load_gas_daily()
    days = pd.date_range("2023-01-01", "2026-11-29")
    out["gas"] = {"days_present": int(gas.index.isin(days).sum()), "days_expected": len(days),
                  "windows_with_256_blocks": int((gas["blocks"] < 1024).sum()),
                  "days_tip_estimated": int(gas["tip_estimated"].sum()),
                  "weeks_with_no_sample": int(sum(
                      gas.index.isin(pd.date_range(w, w + pd.Timedelta(days=6))).sum() == 0
                      for w in pd.date_range("2023-01-02", "2026-11-23", freq="W-MON")))}
    tb = load_tbills()
    out["tbills"] = {"first": str(tb.first_valid_index().date()), "nan_days_2023_2026":
                     int(tb.loc["2023-01-01":"2026-11-29"].isna().sum())}
    jr = load_jito()
    out["jitosol"] = {"first": str(jr.first_valid_index().date()), "last": str(jr.last_valid_index().date()),
                      "missing_days_scored": int(jr.loc["2024-11-30":"2026-11-29"].isna().sum())}
    save_json("checks.json", out)
    for g, v in out["groups"].items():
        print(g, v["fit_start"], "fit weeks", v["fit_weeks"], "eligible counts fit", v["eligible_count_fit"],
              "score", v["eligible_count_score"])
        print("   weeks eligible (fit):", {k: n for k, n in v["weeks_eligible_by_pool_fit"].items() if n})
        print("   weeks eligible (score):", {k: n for k, n in v["weeks_eligible_by_pool_score"].items() if n})
    for p, v in out["pools"].items():
        print(p, v)
    print("gas", out["gas"], "tbills", out["tbills"], "jito", out["jitosol"])


if __name__ == "__main__":
    main()
