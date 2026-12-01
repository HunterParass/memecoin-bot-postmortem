"""Average discount paths around events (PLAN.md section 8): days -60 to +120 around the announcement (rights also
around the ex-date), by type; raw and minus the basket's median discount change.

Usage: python -I -B paths.py <scratch-root> fit|all
  fit: events announced 2005-2016 only (may be looked at during the fit); all: every event (after the test score).
Writes paths_<which>.json here.
"""
import json
import os
import sys

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import study  # noqa: E402

OFFS = list(range(-60, 121))
SHOW = [-60, -40, -20, -10, -5, -1, 0, 1, 2, 5, 10, 20, 40, 63, 90, 120]
CHG = [1, 5, 20, 63, 120]


def main(root, which):
    dd = study.Days(root)
    p = dd.p
    with np.errstate(all="ignore"):
        Ds = p.P / p.NAVff - 1
    ok = ~np.isnan(Ds) & (p.NAVage <= 3) & ~p.bad & (Ds >= -0.6) & (Ds <= 1.5)
    Ds = np.where(ok, Ds, np.nan)
    elig_any = dd.E
    with np.errstate(all="ignore"):
        bmed = np.array([np.nanmedian(np.where(elig_any[:, j], Ds[:, j], np.nan)) if elig_any[:, j].any() else np.nan
                         for j in range(len(dd.days))])
    events = study.load_events()
    last = "2016-12-30" if which == "fit" else dd.days[-1]
    groups = {}
    for e in events:
        i = dd.tix.get(e["ticker"])
        if i is None:
            continue
        anchors = []
        if e["announce"]:
            anchors.append((e["type"] + ("" if e["type"] != "R" else "_announce"), e["announce"]))
        if e["type"] == "R" and e["complete"]:
            anchors.append(("R_exdate", e["complete"]))
        for g, d in anchors:
            if d > last:
                continue
            j = dd.idx_on_or_after(d)
            # in the fit view, no day after 2016-12-30 is read
            jmax = dd.idx_before("2016-12-31") if which == "fit" else len(dd.days) - 1
            row = np.full(len(OFFS), np.nan)
            rel = np.full(len(OFFS), np.nan)
            for k, o in enumerate(OFFS):
                t = j + o
                if 0 <= t <= jmax:
                    row[k] = Ds[i, t]
                    rel[k] = Ds[i, t] - bmed[t]
            groups.setdefault(g, []).append((row, rel, e["announce"] or e["complete"]))
    out = {"which": which, "types": {}}
    k_m1 = OFFS.index(-1)
    for g, lst in sorted(groups.items()):
        A = np.array([r for r, _, _ in lst])
        B = np.array([r for _, r, _ in lst])
        with np.errstate(all="ignore"):
            res = {"events": len(lst), "with_day_minus1": int(np.sum(~np.isnan(A[:, k_m1]))),
                   "mean_path": {o: _r(np.nanmean(A[:, OFFS.index(o)])) for o in SHOW},
                   "median_path": {o: _r(np.nanmedian(A[:, OFFS.index(o)])) for o in SHOW},
                   "n_at": {o: int(np.sum(~np.isnan(A[:, OFFS.index(o)]))) for o in SHOW},
                   "change_from_day_minus1": {}, "change_vs_basket": {}}
            for c in CHG:
                dlt = A[:, OFFS.index(c)] - A[:, k_m1]
                dlr = B[:, OFFS.index(c)] - B[:, k_m1]
                res["change_from_day_minus1"][c] = {"mean": _r(np.nanmean(dlt)), "median": _r(np.nanmedian(dlt)),
                                                    "share_narrower": _r(np.nanmean(dlt[~np.isnan(dlt)] > 0)),
                                                    "n": int(np.sum(~np.isnan(dlt)))}
                res["change_vs_basket"][c] = {"mean": _r(np.nanmean(dlr)), "median": _r(np.nanmedian(dlr))}
            res["full_mean_path"] = [_r(np.nanmean(A[:, k])) for k in range(len(OFFS))]
            res["full_median_path"] = [_r(np.nanmedian(A[:, k])) for k in range(len(OFFS))]
        out["types"][g] = res
        print(g, res["events"], res["with_day_minus1"], res["mean_path"], flush=True)
    json.dump(out, open(os.path.join(study.OUT, f"paths_{which}.json"), "w"), indent=1)


def _r(x):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), 5)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[2] not in ("fit", "all"):
        sys.exit(__doc__)
    main(*sys.argv[1:])
