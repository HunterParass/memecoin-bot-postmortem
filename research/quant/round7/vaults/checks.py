"""Data checks of PLAN.md section 7, written to checks.json. Prints counts and error statistics only: no vault's
return, no ranking, no strategy result.

Usage: python -I checks.py --raw <scratch>/r7vaults/raw
"""
import argparse
import collections
import datetime as dt
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import HLP, Vault, growth_index, interp_index, interval_returns, load_details, load_list, window  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    a = ap.parse_args()
    meta = load_list(a.raw)
    start_ms = json.load(open(os.path.join(a.raw, "hl_details", "_started_at.json")))["details_started_ms"]
    out = {"details_started_utc": dt.datetime.fromtimestamp(start_ms / 1000, dt.timezone.utc).isoformat()}

    # 1. completeness and isClosed agreement
    missing, mismatch, comm = [], 0, collections.Counter()
    dets = {}
    for m in meta:
        d = load_details(a.raw, m["addr"])
        if d is None:
            missing.append(m["addr"])
            continue
        dets[m["addr"]] = d
        mismatch += bool(d.get("isClosed")) != m["is_closed"]
        if m["rel"] == "normal":
            comm[str(d.get("leaderCommission"))] += 1
    out["1_listed"] = len(meta)
    out["1_details_missing"] = len(missing)
    out["1_isclosed_mismatch"] = mismatch
    out["1_user_vault_leader_commission"] = dict(comm)

    # 2. survivorship: closed vaults present; creation months without gaps after Nov 2023
    out["2_closed_in_list"] = sum(m["is_closed"] for m in meta)
    months = collections.Counter(dt.datetime.fromtimestamp(m["create_ms"] / 1000, dt.timezone.utc).strftime("%Y-%m")
                                 for m in meta)
    gaps = []
    d = dt.date(2023, 11, 1)
    while d <= dt.date(2026, 11, 1):
        if months.get(d.strftime("%Y-%m"), 0) == 0:
            gaps.append(d.strftime("%Y-%m"))
        d = dt.date(d.year + (d.month == 12), d.month % 12 + 1, 1)
    out["2_months_without_new_vaults_since_2023_11"] = gaps
    allow = collections.Counter((m["is_closed"], dets[m["addr"]].get("allowDeposits")) for m in meta
                                if m["addr"] in dets and m["rel"] == "normal")
    out["2_user_vaults_by_closed_and_allowDeposits"] = {f"closed={k[0]} allowDeposits={k[1]}": c
                                                        for k, c in sorted(allow.items(), key=str)}

    # 3. method accuracy: the "month" window's dense points vs the allTime points over the same span
    errs = {"10k": [], "100k": []}
    guards = {}
    for m in meta:
        if m["addr"] not in dets or m["rel"] != "normal":
            continue
        d = dets[m["addr"]]
        ts_m, av_m, pn_m = window(d, "month")
        keep = ts_m <= start_ms
        ts_m, av_m, pn_m = ts_m[keep], av_m[keep], pn_m[keep]
        if len(ts_m) < 5 or av_m[0] < 10_000:
            continue
        dense = growth_index(interval_returns(av_m, pn_m, guards))
        r_dense = dense[-1] / dense[0] - 1
        v = Vault(m, d, cut_ms=start_ms)
        a0, a1 = interp_index(v.ts, v.idx, ts_m[0]), interp_index(v.ts, v.idx, ts_m[-1])
        if np.isnan(a0) or a0 <= 1e-12:
            continue
        r_sparse = a1 / a0 - 1
        e = abs(r_sparse - r_dense)
        errs["10k"].append(e)
        if av_m[0] >= 100_000:
            errs["100k"].append(e)
    for k, e in errs.items():
        e = np.array(e)
        has = len(e) > 0
        out[f"3_abs_error_month_TVL_ge_{k}"] = {"vaults": int(len(e)),
                                                 "median_pts": round(100 * float(np.median(e)), 3) if has else None,
                                                 "p90_pts": round(100 * float(np.quantile(e, 0.9)), 3) if has else None}
    med100 = out["3_abs_error_month_TVL_ge_100k"]["median_pts"]
    out["3_data_rule_ok"] = bool(med100 is not None and med100 <= 1.0)

    # 4. the APR stand-in: rank correlation of the list's apr with the trailing 30-day return (open, TVL >= $10k)
    a_apr, a_tr = [], []
    for m in meta:
        if m["addr"] not in dets or m["rel"] != "normal" or m["is_closed"] or m["tvl_now"] < 10_000:
            continue
        v = Vault(m, dets[m["addr"]], cut_ms=None)
        tr = v.trailing(v.ts[-1] if len(v.ts) else 0, 30)
        if not np.isnan(tr):
            a_apr.append(m["apr_now"])
            a_tr.append(tr)
    if len(a_apr) > 5:
        ra = np.argsort(np.argsort(a_apr))
        rt = np.argsort(np.argsort(a_tr))
        out["4_spearman_apr_vs_trailing30"] = {"vaults": len(a_apr), "rho": round(float(np.corrcoef(ra, rt)[0, 1]), 3)}

    # 5. HLP: the parent's history vs the list's TVL and its children
    hl = next(m for m in meta if m["addr"] == HLP)
    ts, av, _ = window(dets[HLP], "allTime")
    kids = [m for m in meta if m["rel"] == "child"]
    kid_av = sum(window(dets[k["addr"]], "allTime")[1][-1] for k in kids if k["addr"] in dets)
    out["5_hlp"] = {"list_tvl": round(hl["tvl_now"]), "parent_last_account_value": round(float(av[-1])),
                    "children": len(kids), "children_last_account_value_sum": round(float(kid_av)),
                    "first_point_utc": dt.datetime.fromtimestamp(ts[0] / 1000, dt.timezone.utc).isoformat(),
                    "points": int(len(ts))}
    out["guards_month_window"] = guards
    json.dump(out, open(os.path.join(HERE, "checks.json"), "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
