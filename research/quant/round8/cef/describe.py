"""Descriptive results (PLAN.md section 9), run after the test: the average discount over time, how often wide
discounts narrowed within 6 and 12 months, 2008 and 2020, fund counts by year. Writes describe.json here.

Usage: python -I describe.py <scratch-root>
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core  # noqa: E402


def narrowing_table(panel, mask, ks):
    """For fund-months in mask (K x N) at decisions ks: share whose discount is narrower (higher) 6 and 12
    months later, the average change, and the count."""
    out = {}
    D = panel.delta
    K = D.shape[0]
    for h in (6, 12):
        ch = []
        for k in ks:
            if k + h >= K:
                continue
            i = np.where(mask[k] & ~np.isnan(D[k]) & ~np.isnan(D[k + h]))[0]
            ch.extend((D[k + h, i] - D[k, i]).tolist())
        ch = np.array(ch)
        out[f"{h}m"] = {"n": int(len(ch)), "share_narrower": float(np.mean(ch > 0)) if len(ch) else None,
                        "avg_change_pts": float(np.mean(ch) * 100) if len(ch) else None,
                        "median_change_pts": float(np.median(ch) * 100) if len(ch) else None}
    return out


def window(panel, r, k0, a, b):
    """Return and worst fall of monthly series r (starting at decision k0) over holding months ending in [a, b]."""
    ks = [m for m in range(len(r)) if a <= panel.dec_dates[k0 + m + 1][:7] <= b]
    if not ks:
        return None
    g = np.cumprod(1 + r[ks])
    dd = g / np.maximum.accumulate(np.concatenate([[1.0], g]))[1:] - 1
    return {"total": float(g[-1] - 1), "worst_fall": float(dd.min())}


def main(root):
    panel = core.Panel(root)
    fz = core.load_frozen()
    L, H = fz["L"], fz["H"]
    K = len(panel.dec)
    D = panel.delta
    out = {"L": L, "H": H}
    # average discount over time (every fund with a valid discount, eligible or not)
    month = {}
    for k in range(K):
        row = {}
        for nm, types in (("all", None), ("equity", ["equity"]), ("bond", list(core.BOND_TYPES)),
                          ("muni", ["muni"]), ("taxable_bond", ["bond"]), ("other", ["other"])):
            m = ~np.isnan(D[k])
            if types:
                m &= np.isin(panel.types, types)
            if m.sum() >= 5:
                row[nm] = {"mean": float(np.mean(D[k, m])), "median": float(np.median(D[k, m])), "n": int(m.sum()),
                           "share_below_-10%": float(np.mean(D[k, m] <= -0.10))}
        month[panel.dec_dates[k]] = row
    out["monthly_discount"] = month
    yr = {}
    for d, row in month.items():
        if "all" in row:
            yr.setdefault(d[:4], []).append((row["all"]["mean"], row["all"]["median"], row["all"]["n"],
                                             row.get("equity", {}).get("median"), row.get("bond", {}).get("median")))
    out["yearly_discount"] = {y: {"mean": float(np.mean([v[0] for v in vs])),
                                  "median": float(np.mean([v[1] for v in vs])),
                                  "funds_end": vs[-1][2],
                                  "equity_median": float(np.nanmean([v[3] if v[3] is not None else np.nan
                                                                     for v in vs])),
                                  "bond_median": float(np.nanmean([v[4] if v[4] is not None else np.nan
                                                                   for v in vs]))}
                              for y, vs in yr.items()}
    # how often wide discounts narrowed
    z = panel.zscore(L)
    alls = range(K)
    test = [k for k in range(K) if panel.dec_dates[k] >= core.TEST_FIRST_DECISION]
    valid = ~np.isnan(D)
    masks = {"all fund-months": valid, "discount <= -10%": valid & (D <= -0.10),
             "discount <= -15%": valid & (D <= -0.15), f"z <= -2 (L={L})": valid & (z <= -2),
             "eligible, discount <= -10%": valid & panel.elig & (D <= -0.10)}
    picks = {"rule 1 picks": [core.sel_z(panel, k, z, ["equity"]) for k in range(K)],
             "rule 2 picks": [core.sel_z(panel, k, z, list(core.BOND_TYPES)) for k in range(K)],
             "rule 3 picks": [core.sel_abs(panel, k) for k in range(K)]}
    for nm, p in picks.items():
        m = np.zeros_like(valid)
        for k in range(K):
            m[k, p[k]] = True
        masks[nm] = m
    out["narrowing_all_years"] = {nm: narrowing_table(panel, m, alls) for nm, m in masks.items()}
    out["narrowing_test_years"] = {nm: narrowing_table(panel, m, test) for nm, m in masks.items()}
    # 2008 and 2020: discount paths and the rules' falls (same frozen rules, all months)
    k0 = 0
    while k0 < K and len(core.sel_z(panel, k0, z, ["equity"])) == 0:
        k0 += 1
    filings = core.load_13d(panel)
    ew_all = [core.sel_ew(panel, k) for k in range(K)]
    series = {"rule 1": picks["rule 1 picks"], "rule 2": picks["rule 2 picks"], "rule 3": picks["rule 3 picks"],
              "rule 4": [core.sel_13d(panel, k, filings, H) for k in range(K)],
              "rule 5": [core.sel_decile(panel, k, z) for k in range(K)],
              "ew all": ew_all, "ew equity": [core.sel_ew(panel, k, ["equity"]) for k in range(K)],
              "ew bond": [core.sel_ew(panel, k, list(core.BOND_TYPES)) for k in range(K)]}
    crises = {"2008": ("2008-09", "2009-03"), "2020": ("2020-01", "2020-06"), "2022": ("2022-01", "2022-12")}
    cr = {c: {} for c in crises}
    for nm, p in series.items():
        o = core.simulate(panel, p, k0, K - 1, fallback=ew_all if nm == "rule 4" else None)
        for c, (a, b) in crises.items():
            cr[c][nm] = {"price": window(panel, o["net"], k0, a, b), "own_nav": window(panel, o["nav"], k0, a, b)}
    spy = panel.bench["SPY"][k0:K - 1]
    for c, (a, b) in crises.items():
        cr[c]["SPY"] = window(panel, spy, k0, a, b) if not np.isnan(spy).any() else None
        cr[c]["discount_path_all_median"] = {d: row["all"]["median"] for d, row in month.items()
                                             if a <= d[:7] <= b and "all" in row}
        cr[c]["discount_path_bond_median"] = {d: row["bond"]["median"] for d, row in month.items()
                                              if a <= d[:7] <= b and "bond" in row}
    out["crises"] = cr
    out["first_decision_all_rules"] = panel.dec_dates[k0]
    out["run_at"] = core.date_now()
    json.dump(out, open(os.path.join(core.HERE, "describe.json"), "w"), indent=1)
    print(json.dumps({"yearly_discount": out["yearly_discount"]}, indent=0)[:3000])


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
