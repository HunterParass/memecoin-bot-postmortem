"""Data checks before any return (PLAN section 1): counts, gaps, timing and price agreement only. Writes checks.json.
Prints nothing but counts and shares (no data line, no price level, no return)."""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I leaves the script's folder off the path
import common as C  # noqa: E402


def r4(x):
    return None if x is None or (isinstance(x, float) and not np.isfinite(x)) else round(float(x), 4)


def gaps(idx, start=None, end=None):
    idx = pd.DatetimeIndex(idx)
    full = pd.date_range(start or idx.min(), end or idx.max(), freq="D")
    miss = full.difference(idx)
    return {"first": str(idx.min().date()), "last": str(idx.max().date()), "rows": len(idx),
            "missing_days": len(miss), "missing_sample": [str(d.date()) for d in miss[:12]]}


def price_agree(a, b, start, end):
    j = pd.concat([a, b], axis=1, sort=True, keys=["a", "b"]).loc[start:end].dropna()
    rel = (j["a"] / j["b"] - 1).abs()
    by_year = rel.groupby(rel.index.year).apply(lambda x: r4((x > 0.01).mean())).to_dict()
    return {"days": len(j), "median_abs_diff": r4(rel.median()), "share_over_1pct": r4((rel > 0.01).mean()),
            "share_over_1pct_by_year": {str(k): v for k, v in by_year.items()}}


def sol_mismatch(bclose, cms):
    """Data rule (a) follow-up: where Binance's SOLUSDT close and Coin Metrics' SOL price differ by more than 1%.
    Gap sizes, dates and Binance's intraday range only (no return)."""
    import glob
    import io
    import zipfile
    rows = []
    for p in sorted(glob.glob(os.path.join(C.RAW, "binance", "SOLUSDT-1d-*.zip"))):
        with zipfile.ZipFile(p) as z:
            for n in z.namelist():
                rows.append(pd.read_csv(io.BytesIO(z.read(n)), header=None, usecols=[0, 2, 3, 4]))
    k = pd.concat(rows)
    k.columns = ["t", "high", "low", "close"]
    t = k["t"].astype("int64")
    k.index = pd.to_datetime(np.where(t > 10**14, t // 1000, t), unit="ms").normalize()
    k = k[~k.index.duplicated()].sort_index()
    j = pd.concat([bclose, cms, (k["high"] - k["low"]) / k["close"]], axis=1, sort=True,
                  keys=["b", "cm", "range"]).loc["2021-12-01":str(C.DATA_END.date())].dropna()
    gap = j["cm"] / j["b"] - 1
    big = gap.abs() > 0.01
    hi_rng = j["range"] > j["range"].median()
    top = gap.abs().sort_values(ascending=False).head(10)
    return {"mean_signed_gap_cm_over_binance": r4(gap.mean()), "median_signed_gap": r4(gap.median()),
            "share_over_1pct_on_wide_range_days": r4(big[hi_rng].mean()),
            "share_over_1pct_on_narrow_range_days": r4(big[~hi_rng].mean()),
            "largest_gaps": [{"date": str(d.date()), "gap": r4(gap[d])} for d in top.index],
            "days_over_1pct_by_month_top": {str(m): int(v) for m, v in
                                            big.groupby(big.index.to_period("M")).sum().sort_values(
                                                ascending=False).head(6).items()}}


def main():
    out = {}
    # ---- Fear & Greed
    fng = C.load_fng()
    with open(os.path.join(C.RAW, "fng", "fng.json")) as f:
        raw = json.load(f)["data"]
    with open(os.path.join(C.RAW, "fng", "download_time.json")) as f:
        t_dl = json.load(f)["unix"]
    newest = max(raw, key=lambda r: int(r["timestamp"]))
    tuu = newest.get("time_until_update")
    nxt = pd.to_datetime(t_dl + float(tuu), unit="s") if tuu not in (None, "") else None
    hours = fng["ts"].dt.hour * 60 + fng["ts"].dt.minute
    recent = fng.loc["2021-01-01":]
    lab = fng.groupby("label")["value"].agg(["min", "max", "count"])
    ranges = {k: {"min": int(v["min"]), "max": int(v["max"])} for k, v in lab.iterrows()}
    # overlap check: is every value mapped to one label?
    per_value = fng.groupby("value")["label"].nunique()
    out["fng"] = {
        **gaps(fng.index, "2018-02-01", C.DATA_END),
        "timestamps_not_midnight_utc_all": int((hours != 0).sum()),
        "timestamps_not_midnight_utc_2021_on": int(((recent["ts"].dt.hour * 60 + recent["ts"].dt.minute) != 0).sum()),
        "download_utc": str(pd.to_datetime(t_dl, unit="s")),
        "time_until_update_s": tuu,
        "next_update_utc_implied": None if nxt is None else str(nxt),
        "label_ranges": ranges,
        "values_with_more_than_one_label": int((per_value > 1).sum()),
        "label_mismatch_with_25_75": int(((fng["value"] < 25) != (fng["label"] == "Extreme Fear")).sum()
                                         + ((fng["value"] > 75) != (fng["label"] == "Extreme Greed")).sum()),
    }
    rule_c_trips = bool(out["fng"]["timestamps_not_midnight_utc_2021_on"] > 0
                        or nxt is None or not (0 <= nxt.hour < 3))
    out["fng"]["data_rule_c_trips"] = rule_c_trips

    # ---- Coin Metrics BTC
    cm = C.load_cm("btc")
    cmo = {}
    for c in ["PriceUSD", "HashRate", "SplyCur", "IssTotNtv"]:
        s = cm[c].dropna()
        cmo[c] = gaps(s.index, s.index.min(), C.DATA_END)
        cmo[c]["nonpositive"] = int((s <= 0).sum())
    comp = pd.to_datetime(pd.to_numeric(cm["AssetEODCompletionTime"], errors="coerce"), unit="s")
    day_end = cm.index + pd.Timedelta(days=1)
    delay_h = (comp - day_end).dt.total_seconds() / 3600
    late = comp > day_end + pd.Timedelta(days=1)
    w = (cm.index >= "2022-01-01")
    cmo["completion"] = {"days_2022_on": int(w.sum()), "median_hours_after_day_end_2022_on": r4(delay_h[w].median()),
                         "share_after_close_of_d_plus_1_2022_on": r4(late[w].mean()),
                         "missing": int(comp.isna().sum())}
    cmo["data_rule_b_trips"] = bool(late[w].mean() > 0.05)
    supply_vs_iss = (cm["SplyCur"].diff() - cm["IssTotNtv"]).abs().loc["2011":]
    cmo["supply_change_minus_issuance_abs_median"] = r4(supply_vs_iss.median())
    out["coinmetrics_btc"] = cmo

    # ---- prices against each other
    bb = C.load_binance("BTCUSDT")
    bs = C.load_binance("SOLUSDT")
    cms = C.load_cm("sol")["PriceUSD"].dropna()
    out["binance_btc"] = gaps(bb.index, "2020-11-01", C.DATA_END)
    out["binance_sol"] = gaps(bs.index, "2020-08-11", C.DATA_END)
    out["btc_cm_vs_binance_close_score"] = price_agree(cm["PriceUSD"], bb["close"], "2020-12-01", C.DATA_END)
    out["btc_cm_vs_binance_open_score"] = price_agree(cm["PriceUSD"], bb["open"], "2020-12-01", C.DATA_END)
    out["sol_binance_close_vs_cm_score"] = price_agree(bs["close"], cms, "2021-12-01", C.DATA_END)
    out["sol_binance_open_vs_cm_score"] = price_agree(bs["open"], cms, "2021-12-01", C.DATA_END)
    out["sol_binance_close_vs_cm_fit"] = price_agree(bs["close"], cms, "2020-08-11", "2021-11-30")
    out["sol_mismatch_why"] = sol_mismatch(bs["close"], cms)
    out["data_rule_a_trips"] = bool(out["btc_cm_vs_binance_close_score"]["share_over_1pct"] > 0.01
                                    or out["sol_binance_close_vs_cm_score"]["share_over_1pct"] > 0.01)

    # ---- T-bills
    try:
        irx = C.load_irx()
        tr = C.load_treasury()
        j = pd.concat([irx, tr], axis=1, sort=True, keys=["irx", "tr"]).loc["2012":].dropna()
        d = (j["irx"] - j["tr"]).abs()
        out["tbills"] = {"irx": gaps(irx.loc["2012":].index), "treasury": gaps(tr.index),
                         "common_days": len(j), "share_over_0.25pt": r4((d > 0.25).mean()),
                         "median_abs_diff_pt": r4(d.median())}
        out["data_rule_e_trips"] = bool((d > 0.25).mean() > 0.02)
    except FileNotFoundError:
        out["tbills"] = {"irx": "missing"}
        out["data_rule_e_trips"] = True

    with open(os.path.join(C.HERE, "checks.json"), "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
