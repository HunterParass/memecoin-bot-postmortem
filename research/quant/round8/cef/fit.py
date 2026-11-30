"""The fit period (PLAN.md section 7): choose the z-score window L and the activist holding time H on holding months
up to Dec 2016 only. Writes train_results.json and adds L and H to frozen.json. No test-period return is aggregated.

Usage: python -I fit.py <scratch-root>
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core  # noqa: E402

LS = (6, 12, 36)
HS = (6, 12)


def run(panel, picks, k0, k1, ew):
    o = core.simulate(panel, picks, k0, k1)
    e = core.simulate(panel, ew, k0, k1)
    d = o["net"] - e["net"]
    dn = o["net"] - o["nav"]
    tb = panel.tbm[k0:k1]
    return {"first_hold_end": panel.dec_dates[k0 + 1], "months": k1 - k0,
            "mean_excess_vs_basket_a_year": float(d.mean() * 12), "p_vs_basket": core.boot_p(d),
            "mean_excess_vs_own_nav_a_year": float(dn.mean() * 12), "p_vs_own_nav": core.boot_p(dn),
            "rule": core.summary(o["net"], tb), "basket": core.summary(e["net"], tb),
            "turnover_a_year": float(o["turn"].mean() * 12), "cost_a_year": float(o["cost"].mean() * 12),
            "avg_count": float(o["count"].mean())}, d


def main(root):
    panel = core.Panel(root)
    fz = core.load_frozen()
    kF = core.k_index(panel, "2016-11-30")
    assert panel.dec_dates[kF + 1] == core.FIT_LAST_HOLD_END
    K = len(panel.dec)
    k1 = kF + 1   # simulate decisions k0..kF (holding months end <= Dec 30, 2016)
    eq, bd = ["equity"], list(core.BOND_TYPES)
    ew_eq = [core.sel_ew(panel, k, eq) for k in range(K)]
    ew_bd = [core.sel_ew(panel, k, bd) for k in range(K)]
    ew_all = [core.sel_ew(panel, k) for k in range(K)]
    zs = {L: panel.zscore(L) for L in LS}
    # common start: the first decision where all three windows give picks in both rules
    def first_ok(L, types):
        for k in range(K):
            if len(core.sel_z(panel, k, zs[L], types)) >= 1:
                return k
        return K
    kc = max(first_ok(L, t) for L in LS for t in (eq, bd))
    out = {"common_first_decision": panel.dec_dates[kc], "fit_last_decision": panel.dec_dates[kF], "L": {}, "H": {}}
    score_L = {}
    for L in LS:
        p1 = [core.sel_z(panel, k, zs[L], eq) for k in range(K)]
        p2 = [core.sel_z(panel, k, zs[L], bd) for k in range(K)]
        r1, d1 = run(panel, p1, kc, k1, ew_eq)
        r2, d2 = run(panel, p2, kc, k1, ew_bd)
        score_L[L] = (d1.mean() + d2.mean()) / 2
        out["L"][L] = {"rule1_equity": r1, "rule2_bond": r2, "score_avg_monthly_excess": float(score_L[L])}
    best_L = max(LS, key=lambda L: (round(score_L[L], 12), L))
    filings = core.load_13d(panel)
    k13 = 0
    first13 = min((f for v in filings.values() for f in v), default="2100")
    while k13 < K and panel.dec_dates[k13] < first13:
        k13 += 1
    score_H = {}
    for H in HS:
        p4 = [core.sel_13d(panel, k, filings, H) for k in range(K)]
        o = core.simulate(panel, p4, k13, k1, fallback=ew_all)
        e = core.simulate(panel, ew_all, k13, k1)
        d = o["net"] - e["net"]
        score_H[H] = d.mean()
        out["H"][H] = {"first_decision": panel.dec_dates[k13], "months": k1 - k13,
                       "mean_excess_vs_basket_a_year": float(d.mean() * 12), "p_vs_basket": core.boot_p(d),
                       "months_with_targets": int(sum(1 for k in range(k13, k1) if len(p4[k]))),
                       "avg_targets_when_any": float(np.mean([len(p4[k]) for k in range(k13, k1) if len(p4[k])]
                                                              or [0])),
                       "rule": core.summary(o["net"], panel.tbm[k13:k1])}
    best_H = max(HS, key=lambda H: (round(score_H[H], 12), H))
    # rules 3 and 5 in the fit period, for information (nothing chosen from them)
    p3 = [core.sel_abs(panel, k) for k in range(K)]
    out["rule3_abs"], _ = run(panel, p3, kc, k1, ew_all)
    p5 = [core.sel_decile(panel, k, zs[best_L]) for k in range(K)]
    r5, _ = run(panel, p5, kc, k1, ew_all)
    out["rule5_decile_with_chosen_L"] = r5
    out["chosen"] = {"L": best_L, "H": best_H}
    out["eligible_counts_at_fit_decisions"] = {panel.dec_dates[k]: {"equity": int(len(ew_eq[k])),
                                                                     "bond": int(len(ew_bd[k])),
                                                                     "all": int(len(ew_all[k]))}
                                                for k in range(0, k1 + 1, 12)}
    out["run_at"] = core.date_now()
    json.dump(out, open(os.path.join(core.HERE, "train_results.json"), "w"), indent=1)
    fz["L"] = best_L
    fz["H"] = best_H
    fz["note_L_H"] = f"Chosen in the fit period by fit.py at {out['run_at']}, before any test-period return."
    json.dump(fz, open(os.path.join(core.HERE, "frozen.json"), "w"), indent=2)
    print(json.dumps({"chosen": out["chosen"], "common_first_decision": out["common_first_decision"],
                      "score_L_a_year": {L: round(score_L[L] * 12, 4) for L in LS},
                      "score_H_a_year": {H: round(score_H[H] * 12, 4) for H in HS}}, indent=1))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
