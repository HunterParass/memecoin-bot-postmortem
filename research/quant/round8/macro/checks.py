"""Data checks before any rule return (PLAN.md section 1). Writes checks.json next to this file.

Usage: python -I checks.py <scratch-root>
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402


def main(root):
    res = {}
    h15 = C.load_h15(root)
    res["h15_span"] = {c: [str(h15[c].first_valid_index()), str(h15[c].last_valid_index())] for c in h15}
    tc = C.load_treasury_curve(root)
    res["treasury_curve_span"] = [str(tc.index[0].date()), str(tc.index[-1].date()), int(len(tc))]
    tm = tc.groupby(tc.index.to_period("M")).mean()
    tm = tm[tm.index <= h15.index[-1]]
    both = h15.join(tm, rsuffix="_t", how="inner")
    both["be3"] = C.bond_equivalent(both.tb3)
    gaps = {}
    for a, b in (("y10", "y10_t"), ("y2", "y2_t"), ("be3", "m3")):
        x = (both[a] - both[b]).dropna()
        gaps[a] = {"months": int(len(x)), "mean_abs": round(float(x.abs().mean()), 4), "max_abs": round(float(x.abs().max()), 4),
                   "mean": round(float(x.mean()), 4)}
    res["h15_vs_treasury_monthly"] = gaps
    s_h = pd.DataFrame({"s3m": both.y10 - both.be3, "s2y": both.y10 - both.y2})
    s_t = pd.DataFrame({"s3m": both.y10_t - both.m3, "s2y": both.y10_t - both.y2_t})
    sign = {}
    for c in ("s3m", "s2y"):
        ok = s_h[c].notna() & s_t[c].notna()
        dis = ok & ((s_h[c] < 0) != (s_t[c] < 0))
        sign[c] = {"months": int(ok.sum()), "disagree": int(dis.sum()), "share": round(float(dis.sum() / ok.sum()), 4),
                   "which": [str(m) for m in dis[dis].index]}
    res["spread_sign_agreement"] = sign
    res["spread_sign_rule_ok"] = all(v["share"] <= 0.05 for v in sign.values())

    vint = C.load_philly(root)
    res["philly_shape"] = [int(vint.shape[0]), int(vint.shape[1]), str(vint.index[0]), str(vint.index[-1]),
                           str(vint.columns[0].date()), str(vint.columns[-1].date())]
    lag = {}
    odd = []
    for c in vint.columns:
        last = vint[c].last_valid_index()
        k = (pd.Period(c, "M") - last).n
        lag[k] = lag.get(k, 0) + 1
        if k != 1:
            odd.append([str(c.date()), str(last)])
    res["philly_last_obs_lag_months"] = {str(k): v for k, v in sorted(lag.items())}
    res["philly_vintages_not_lag1"] = odd
    first_obs = {str(c.date()): str(vint[c].first_valid_index()) for c in vint.columns[:3]}
    res["philly_first_obs_first_vintages"] = first_obs
    latest = vint[vint.columns[-1]]
    holes = [str(m) for m in pd.period_range(latest.first_valid_index(), latest.last_valid_index(), freq="M")
             if pd.isna(latest.get(m, np.nan))]
    res["philly_latest_vintage_missing_months"] = holes
    # revision sizes: each month's first appearance vs the latest vintage
    first_val = vint.apply(lambda row: row.dropna().iloc[0] if row.notna().any() else np.nan, axis=1)
    rev = (latest - first_val).dropna()
    rev = rev[rev.index >= pd.Period("1965-10", "M")]
    res["philly_first_vs_latest"] = {"months": int(len(rev)), "mean_abs": round(float(rev.abs().mean()), 4),
                                     "max_abs": round(float(rev.abs().max()), 4),
                                     "share_changed": round(float((rev.abs() > 1e-9).mean()), 4)}
    bls = C.load_bls(root)
    res["bls_span"] = [str(bls.index[0]), str(bls.index[-1]), int(len(bls))]
    common_m = bls.index.intersection(latest.dropna().index)
    diff = (bls[common_m] - latest[common_m]).abs()
    res["bls_vs_latest_vintage"] = {"months": int(len(common_m)), "max_abs": round(float(diff.max()), 4),
                                    "n_over_0.1": int((diff > 0.1 + 1e-9).sum()),
                                    "which_over_0.1": [str(m) for m in diff[diff > 0.1 + 1e-9].index]}
    res["bls_missing_months"] = [str(m) for m in pd.period_range(bls.index[0], bls.index[-1], freq="M")
                                 if m not in bls.index]
    res["unemployment_rule_ok"] = res["bls_vs_latest_vintage"]["n_over_0.1"] == 0

    fr = C.load_french(root)
    spy = C.load_spy(root)
    res["french_span"] = [str(fr.index[0].date()), str(fr.index[-1].date()), int(len(fr))]
    res["spy_span"] = [str(spy.index[0].date()), str(spy.index[-1].date()), int(len(spy))]
    res["spy_dividends"] = int((spy["div"] > 0).sum())
    res["spy_missing_close"] = int(spy.close.isna().sum())
    common_d = fr.index.intersection(spy.index)
    res["french_days_not_in_spy_since_1993_02"] = int(((fr.index >= pd.Timestamp("1993-02-01")) & ~fr.index.isin(spy.index)).sum())
    res["spy_days_not_in_french_to_its_end"] = int(((spy.index <= fr.index[-1]) & ~spy.index.isin(fr.index)).sum())
    per = common_d.to_period("M")
    fm = (1 + fr.mkt[common_d]).groupby(per).prod() - 1
    sm = (1 + spy.ret[common_d]).groupby(per).prod() - 1
    ok = fm.index[1:]
    res["french_vs_spy_monthly"] = {"months": int(len(ok)), "corr": round(float(np.corrcoef(fm[ok], sm[ok])[0, 1]), 5),
                                    "mean_abs_gap": round(float((fm[ok] - sm[ok]).abs().mean()), 5)}
    j = json.loads((Path(root) / "yahoo" / "SPY.json").read_text())["chart"]["result"][0]["meta"]
    res["yahoo_meta"] = {k: j.get(k) for k in ("regularMarketTime", "exchangeTimezoneName", "dataGranularity")}
    res["yahoo_last_bar_ts"] = int(json.loads((Path(root) / "yahoo" / "SPY.json").read_text())["chart"]["result"][0]["timestamp"][-1])
    bills = C.load_treasury_bills(root)
    res["bills_span"] = [str(bills.index[0].date()), str(bills.index[-1].date()), int(len(bills))]
    res["nber_since_1945"] = [[str(p), str(t)] for p, t in C.load_nber(root)]
    res["fred_alfred"] = "refused (no reply through this network); not used"
    res["bls_flat_files"] = "HTTP 403 to automated readers; not used (BLS API v1 used for the cross-check)"
    out = Path(__file__).resolve().parent / "checks.json"
    out.write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res, indent=1)[:6000])


if __name__ == "__main__":
    main(sys.argv[1])
