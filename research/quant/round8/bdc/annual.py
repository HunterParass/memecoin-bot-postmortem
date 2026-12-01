"""Information only (PLAN.md section 9): the annual look with fiscal-year-end NAVs, 2019 - 2026. Writes annual.json.

Usage: python -I annual.py <scratch-root>
Each year on the first trading day on or after Apr 1, from the first April when at least 80% of the alive members
whose fiscal year ends in Sep - Jan have a discount: the 10 widest discounts to the latest fiscal-year-end NAV
(period end at most 214 days old), held a year; against the equal-weight basket of the same pool, own NAV and SPY.
No P from here counts toward the bar.
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core  # noqa: E402
import test  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def main(root):
    fz = json.load(open(os.path.join(HERE, "frozen.json")))
    panel = core.Panel(root)
    decs = panel.decision_days(months=(4,), dom=1)
    sig = panel.signals(decs, fy_only=True, max_age=core.ANNUAL_NAV_MAX_AGE)
    fyend = np.array([int(x[:2]) if x else 0 for x in panel.fyend])
    can = np.isin(fyend, [9, 10, 11, 12, 1])
    cover = {}
    k0 = None
    for k, d in enumerate(decs):
        alive = np.array([panel.member_from[i] <= d < panel.member_to[i] and not np.isnan(panel.P[i, d - 1])
                          and not np.isnan(panel.P[i, d]) for i in range(panel.N)]) & can
        have = alive & ~np.isnan(sig["delta"][k])
        cover[panel.days[d]] = [int(have.sum()), int(alive.sum())]
        if k0 is None and alive.sum() and have.sum() >= 0.8 * alive.sum():
            k0 = k
    nav_cut = max(j for j, d in enumerate(panel.days) if d <= fz["nav_cutoff"])
    ks = list(range(k0, len(decs)))
    ew = [core.pool(sig, k) for k in ks]
    res = test.score(panel, sig, ks, [core.widest(sig, k, 10) for k in ks], ew, ew, "annual_widest10", False,
                     nav_cut)
    res["coverage"] = cover
    res["median_discount"] = {panel.days[decs[k]]: float(np.nanmedian(sig["delta"][k][sig["elig"][k]]))
                              for k in ks if sig["elig"][k].any()}
    res["note"] = "information only; not part of the bar"
    res["run_at"] = core.date_now()
    json.dump(res, open(os.path.join(HERE, "annual.json"), "w"), indent=1)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
