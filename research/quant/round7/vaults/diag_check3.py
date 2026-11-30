"""Why check 3 failed (PLAN.md amendment 1): split the error of the sparse (allTime) monthly return into
(a) the return formula between the vault's own history points and (b) interpolating to dates between points.
Prints error statistics only (no vault's return, no ranking, no strategy result). Writes diag_check3.json.

Usage: python -I diag_check3.py --raw <scratch>/r7vaults/raw
"""
import argparse
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import Vault, growth_index, interp_index, interval_returns, load_details, load_list, window  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def stats(e):
    e = np.abs(np.array(e))
    if not len(e):
        return None
    return {"vaults": int(len(e)), "median_pts": round(100 * float(np.median(e)), 3),
            "p90_pts": round(100 * float(np.quantile(e, 0.9)), 3)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    a = ap.parse_args()
    start_ms = json.load(open(os.path.join(a.raw, "hl_details", "_started_at.json")))["details_started_ms"]
    out = {}
    tot, grid, interp, grid_ns, spans, flowshare = [], [], [], [], [], []
    for m in load_list(a.raw):
        if m["rel"] != "normal":
            continue
        d = load_details(a.raw, m["addr"])
        ts_m, av_m, pn_m = window(d, "month")
        keep = ts_m <= start_ms
        ts_m, av_m, pn_m = ts_m[keep], av_m[keep], pn_m[keep]
        if len(ts_m) < 5 or av_m[0] < 100_000:
            continue
        dense = growth_index(interval_returns(av_m, pn_m))
        v = Vault(m, d, cut_ms=start_ms)
        # (total) the check as registered: the whole month window, sparse interpolated at its ends
        a0, a1 = interp_index(v.ts, v.idx, ts_m[0]), interp_index(v.ts, v.idx, ts_m[-1])
        if np.isnan(a0) or a0 <= 1e-12 or dense[0] <= 1e-12:   # as in checks.py: no starting value
            continue
        r_dense = dense[-1] / dense[0] - 1
        tot.append(a1 / a0 - 1 - r_dense)
        # (a) between the vault's own allTime points inside the window: dense read at those same times
        inside = np.nonzero((v.ts >= ts_m[0]) & (v.ts <= ts_m[-1]))[0]
        if len(inside) >= 2 and v.idx[inside[0]] > 1e-12:
            i0, i1 = inside[0], inside[-1]
            r_sp = v.idx[i1] / v.idx[i0] - 1
            d0, d1 = interp_index(ts_m, dense, v.ts[i0]), interp_index(ts_m, dense, v.ts[i1])
            r_dn = d1 / d0 - 1
            grid.append(r_sp - r_dn)
            grid_ns.append(int(i1 - i0))
            spans.append((v.ts[i1] - v.ts[i0]) / 86_400_000)
            # (b) what interpolation adds: the dense return over the full window minus over the grid sub-span,
            # against the same for the sparse series
            interp.append((a1 / a0) / (v.idx[i1] / v.idx[i0]) - (dense[-1] / dense[0]) / (d1 / d0))
        # size of flows relative to the vault over the month (dense points)
        f = np.abs(np.diff(av_m) - np.diff(pn_m)).sum() / max(av_m[0], 1)
        flowshare.append(f)
    out["total_as_registered"] = stats(tot)
    out["a_formula_between_own_points"] = stats(grid)
    out["a_mean_intervals_and_days"] = [float(np.mean(grid_ns)), float(np.mean(spans))]
    out["b_interpolation_part"] = stats(interp)
    out["signed_mean_total_pts"] = round(100 * float(np.mean(tot)), 3)
    out["signed_mean_formula_pts"] = round(100 * float(np.mean(grid)), 3)
    fs = np.array(flowshare)
    out["monthly_gross_flows_over_start_value_median"] = round(float(np.median(fs)), 3)
    lo = [abs(x) for x, f in zip(tot, flowshare) if f < np.median(fs)]
    hi = [abs(x) for x, f in zip(tot, flowshare) if f >= np.median(fs)]
    out["total_error_low_flow_half"] = stats(lo)
    out["total_error_high_flow_half"] = stats(hi)
    json.dump(out, open(os.path.join(HERE, "diag_check3.json"), "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
