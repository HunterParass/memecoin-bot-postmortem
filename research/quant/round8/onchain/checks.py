"""Data checks before any return (PLAN section 1): prices and metrics compared with each other only.
Writes checks.json. Usage: python -I checks.py"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402


def pct(a):
    return round(float(a) * 100, 3)


def main():
    out = {}
    cm = C.load_cm("btc")
    cols = ["PriceUSD", "CapMrktCurUSD", "CapMVRVCur", "SplyCur", "IssTotUSD", "AssetEODCompletionTime"]
    out["coinmetrics_btc"] = {
        "rows": len(cm), "first": str(cm.index[0].date()), "last": str(cm.index[-1].date()),
        "first_valid": {c: str(cm[c].first_valid_index().date()) for c in cols},
        "missing_days_after_first_valid": {
            c: int(len(pd.date_range(cm[c].first_valid_index(), cm.index[-1])) - cm[c].loc[
                cm[c].first_valid_index():].notna().sum()) for c in cols},
    }
    sol = C.load_cm("sol")
    out["coinmetrics_sol"] = {"rows": int(sol["PriceUSD"].notna().sum()),
                              "first": str(sol["PriceUSD"].first_valid_index().date()),
                              "last": str(sol.index[-1].date())}

    # market cap = price x supply
    k = (cm["CapMrktCurUSD"] / (cm["PriceUSD"] * cm["SplyCur"]) - 1).dropna()
    out["mcap_over_price_x_supply_minus_1"] = {"median_pct": pct(k.median()), "max_abs_pct": pct(k.abs().max()),
                                              "days_abs_gt_0.1pct": int((k.abs() > 0.001).sum()), "days": len(k)}

    # Coin Metrics PriceUSD(d) against Binance BTCUSDT's open and close of d (and open of d+1)
    bn = C.load_binance()
    p = cm["PriceUSD"]
    common = p.index.intersection(bn.index)
    res = {}
    for name, ref in [("close_d", bn["close"]), ("open_d", bn["open"]), ("open_d+1", bn["open"].shift(-1))]:
        x = (p.loc[common] / ref.loc[common] - 1).dropna()
        res[name] = {"days": len(x), "median_abs_pct": pct(x.abs().median()),
                     "share_abs_gt_1pct": pct((x.abs() > 0.01).mean()),
                     "share_abs_gt_2pct": pct((x.abs() > 0.02).mean())}
    best = min(res, key=lambda n: res[n]["median_abs_pct"])
    big = (p.loc[common] / bn["close"].loc[common] - 1).dropna()
    res["matches_best"] = best
    res["rule_a_tripped"] = bool(res["close_d"]["share_abs_gt_1pct"] > 1.0)
    late_big = big[(big.abs() > 0.01) & (big.index >= "2020-01-01")]
    res["days_abs_gt_1pct_vs_close_2020_on"] = [str(d.date()) for d in late_big.index]
    # rule (a) tripped on the full overlap: by year, raw and with Binance's USDT prices turned into dollars by
    # Coin Metrics' USDT PriceUSD (USDT traded off its peg in 2017-2019)
    with open(os.path.join(C.RAW, "coinmetrics_usdt", "usdt.json")) as f:
        u = pd.DataFrame(json.load(f))
    u = pd.Series(pd.to_numeric(u["PriceUSD"]).values, index=pd.to_datetime(u["time"].str[:10]))
    ju = common.intersection(u.index)
    adj = (p.loc[ju] / (bn["close"].loc[ju] * u.loc[ju]) - 1).dropna()
    res["by_year"] = {
        str(y): {"days": int((big.index.year == y).sum()),
                 "share_abs_gt_1pct_raw": pct((big[big.index.year == y].abs() > 0.01).mean()),
                 "share_abs_gt_1pct_usdt_adjusted": pct((adj[adj.index.year == y].abs() > 0.01).mean())}
        for y in range(2017, 2027)}
    res["share_abs_gt_1pct_raw_2020_on"] = pct((big[big.index >= "2020-01-01"].abs() > 0.01).mean())
    res["share_abs_gt_1pct_raw_scored_period"] = pct((big[big.index >= "2020-12-01"].abs() > 0.01).mean())
    res["binance_rows"] = len(bn)
    res["binance_first_last"] = [str(bn.index[0].date()), str(bn.index[-1].date())]
    out["price_alignment"] = res

    # when was day d's data complete, against the close of d+1 (00:00 UTC of d+2)
    eod = pd.to_datetime(cm["AssetEODCompletionTime"], unit="s")
    deadline = cm.index + pd.Timedelta(days=2)
    late = eod > deadline
    by_year = {}
    for y in range(2019, 2027):
        m = cm.index.year == y
        e = eod[m]
        by_year[str(y)] = {"days": int(m.sum()), "share_late": pct(late[m].mean()),
                           "median_hours_after_day_end": round(float(
                               ((e - (cm.index[m] + pd.Timedelta(days=1))).dt.total_seconds() / 3600).median()), 2)}
    out["eod_completion"] = {
        "by_year": by_year,
        "distinct_completion_times_before_2021": int(eod[cm.index < "2021-01-01"].nunique()),
        "note": "completion times of old days reflect when the history was (re)computed, not when it was first "
                "known; only recent years show the publication lag",
        "share_late_2022_on": pct(late[cm.index >= "2022-01-01"].mean()),
    }
    out["rule_b_tripped"] = bool(late[cm.index >= "2022-01-01"].mean() > 0.05)

    # T-bills: Yahoo ^IRX against the Treasury's 13-week bank discount
    irx, tre = C.load_irx(), C.load_treasury()
    j = irx.index.intersection(tre.index)
    dif = (irx.loc[j] - tre.loc[j])
    out["tbills"] = {"irx_days": len(irx), "irx_first": str(irx.index[0].date()), "irx_last": str(irx.index[-1].date()),
                     "treasury_days": len(tre), "treasury_first": str(tre.index[0].date()),
                     "common_days": len(j), "median_abs_diff_points": round(float(dif.abs().median()), 4),
                     "share_abs_gt_0.25": pct((dif.abs() > 0.25).mean()),
                     "rule_c_tripped": bool((dif.abs() > 0.25).mean() > 0.02)}

    # signal coverage (no levels reported here)
    sg = C.signals(cm)
    out["signal_first_valid"] = {c: str(sg[c].first_valid_index().date()) for c in ["mvrv", "rp", "z", "puell"]}
    out["signal_nan_in_score_period"] = {c: int(sg.loc["2020-11-01":, c].isna().sum()) for c in sg.columns}

    with open(os.path.join(C.HERE, "checks.json"), "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    np.seterr(all="ignore")
    main()
