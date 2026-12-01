"""Checks run AFTER the test was scored (they do not change the verdict): does rule 3's edge survive trading a day
later, double costs, a higher liquidity floor, leaving out energy/MLP funds, 20 funds instead of 10, and the
fit-period years? Also rule 5 a day later. Writes robust.json here.

Usage: python -I robust.py <scratch-root>
"""
import json
import os
import re
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core  # noqa: E402

ENERGY = re.compile(r"energy|mlp|midstream|natural resources|infrastructure", re.I)


def score(p, picks, ew, k0, k1, narrowing=False):
    o = core.simulate(p, picks, k0, k1)
    e = core.simulate(p, ew, k0, k1)
    if narrowing:
        s = o["net"] - o["nav"]
        db, dn = s - (e["net"] - e["nav"]), s
    else:
        db, dn = o["net"] - e["net"], o["net"] - o["nav"]
    tb = p.tbm[k0:k1]
    return {"a_year": core.summary(o["net"], tb)["a_year"], "end_2000": core.summary(o["net"], tb)["end_2000"],
            "vs_basket_a_year": float(db.mean() * 12), "p_basket": core.boot_p(db),
            "vs_nav_a_year": float(dn.mean() * 12), "p_nav": core.boot_p(dn),
            "cost_a_year": float(o["cost"].mean() * 12)}


def shift_returns(p, lag):
    """Holding returns from lag trading days after each decision date to lag days after the next one."""
    K = len(p.dec)
    for k in range(K - 1):
        a = min(p.dec[k] + lag, p.T - 1)
        b = min(p.dec[k + 1] + lag, p.T - 1)
        p.ret[k] = p.PTR[:, b] / p.PTR[:, a] - 1
        p.navret[k] = p.ANAVff[:, b] / p.ANAVff[:, a] - 1
        p.tbm[k] = p.TBI[b] / p.TBI[a] - 1


def main(root):
    p = core.Panel(root)
    fz = core.load_frozen()
    names = json.load(open(os.path.join(core.HERE, "results.json")))  # noqa: F841  (the scored run, for reference)
    import csv
    uni = {r["ticker"]: r["nav_name"] + " " + r["listed_name"] for r in csv.DictReader(open(os.path.join(core.HERE,
                                                                                                           "universe.csv")))}
    energy = np.array([bool(ENERGY.search(uni[t])) for t in p.tickers])
    K = len(p.dec)
    k0, k1 = core.k_index(p, core.TEST_FIRST_DECISION), K - 1
    kc = core.k_index(p, "2003-01-31")
    kF = core.k_index(p, "2016-11-30") + 1
    ew = [core.sel_ew(p, k) for k in range(K)]
    base = [core.sel_abs(p, k) for k in range(K)]
    z = p.zscore(fz["L"])
    out = {"note": "post-hoc checks, run after the test score; not part of the bar"}
    out["rule3_as_scored"] = score(p, base, ew, k0, k1)
    out["rule3_fit_years_2003_2016"] = score(p, base, ew, kc, kF)
    top20 = [core.pool(p, k)[np.argsort(p.delta[k, core.pool(p, k)], kind="stable")[:20]] for k in range(K)]
    out["rule3_top20"] = score(p, top20, ew, k0, k1)
    noen = []
    for k in range(K):
        pl = np.array([i for i in core.pool(p, k) if not energy[i]], dtype=int)
        noen.append(pl[np.argsort(p.delta[k, pl], kind="stable")[:10]])
    ew_noen = [np.array([i for i in ew[k] if not energy[i]], dtype=int) for k in range(K)]
    out["rule3_without_energy_infrastructure_funds"] = score(p, noen, ew_noen, k0, k1)
    out["energy_funds_excluded"] = [t for t, e in zip(p.tickers, energy) if e]
    liq = []
    for k in range(K):
        pl = core.pool(p, k)
        j = p.dec[k] - 1
        dv = p.DV[pl, max(0, j - 62):j + 1]
        med = np.nanmedian(np.where(dv > 0, dv, 0.0), axis=1)
        pl = pl[med >= 500_000]
        liq.append(pl[np.argsort(p.delta[k, pl], kind="stable")[:10]])
    out["rule3_only_funds_trading_500k_a_day"] = score(p, liq, ew, k0, k1)
    cost = p.cost.copy()
    p.cost = 2 * cost
    out["rule3_double_costs"] = score(p, base, ew, k0, k1)
    p.cost = cost
    r5 = [core.sel_decile(p, k, z) for k in range(K)]
    shift_returns(p, 1)
    out["rule3_trade_one_day_later"] = score(p, base, ew, k0, k1)
    out["rule5_trade_one_day_later"] = score(p, r5, ew, k0, k1, narrowing=True)
    json.dump(out, open(os.path.join(core.OUT, "robust.json"), "w"), indent=1)
    for k, v in out.items():
        if isinstance(v, dict):
            print(k, {a: round(b, 4) for a, b in v.items()})


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
