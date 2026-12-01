"""The fit period only (data truncated at Dec 31, 2023 23:59 UTC; nothing later is loaded). Computes the in-sample
statistics for every candidate in PLAN.md section 5, picks the frozen choices and writes fit_results.json and
frozen.json.

  python -I fit.py
"""
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import engine as E  # noqa: E402
import study as S  # noqa: E402

N_BOOT_FIT = 2000
T12_DAYS = S.period_days("2017-01-01", "2023-12-31")
PORT_DAYS = S.period_days("2018-01-01", "2023-12-31")
PORT_START = np.datetime64("2018-01-01T00:00")


def summarize_touch(tab, grids):
    out = {}
    for name, gs in grids.items():
        o = np.concatenate([tab[g]["touch"]["out"] for g in gs])
        d = np.concatenate([tab[g]["touch"]["dir"] for g in gs])
        b, c = int((o == 1).sum()), int((o == 0).sum())
        bs, cs = int(((o == 1) & (d == -1)).sum()), int(((o == 0) & (d == -1)).sum())
        out[name] = {"touches": int(len(o)), "bounces": b, "crosses": c, "unresolved": int((o < 0).sum()),
                     "bounce_rate": b / (b + c) if b + c else None,
                     "support_bounce_rate": bs / (bs + cs) if bs + cs else None,
                     "resistance_bounce_rate": (b - bs) / (b - bs + c - cs) if (b - bs + c - cs) else None}
    return out


def summarize_cross(tab, grids, A):
    out = {}
    for name, gs in grids.items():
        out[name] = {"crosses": int(sum(len(tab[g]["cross"]["bar"]) for g in gs))}
        for h in S.horizons(A):
            v = np.concatenate([tab[g]["cross"]["cont"][h] for g in gs])
            v = v[np.isfinite(v)]
            out[name][f"cont_{h}"] = float(v.mean()) if len(v) else None
            vv = np.concatenate([np.abs(tab[g]["cross"]["cont"][h]) for g in gs])
            vv = vv[np.isfinite(vv)]
            out[name][f"abs_{h}"] = float(vv.mean()) if len(vv) else None
    return out


def ath_g(A, end):
    z = np.load(os.path.join(common.scratch(), "prepared", f"{A.name}.npz"))
    days, sd = z["days"], z["sig_day"]
    first = A.day[A.first_event]
    sel = (days >= first) & (days < end.astype("datetime64[D]")) & np.isfinite(sd)
    return 0.5 * float(np.median(sd[sel]))


def main():
    t0 = time.time()
    grids_desc = {"R": ["R"], "C": list(S.CTRL), "RC": ["RC"], "CC": [f"CC{i}" for i in range(6)]}
    rf_port = S.rf_for(PORT_DAYS)
    t1 = {k: {} for k in common.KAPPAS}
    t2 = {(k, h): {} for k in common.KAPPAS for h in common.CRYPTO_H}
    sleeves = {}   # (rule, kappa, grid) -> [daily arrays per asset]
    desc = {}
    trade_desc = {}
    g_ath = {}
    for a in common.ASSETS:
        A = E.load(a, end=common.SPLIT)
        assert A.t[-1] < common.SPLIT
        g_ath[a] = ath_g(A, common.SPLIT)
        desc[a] = {"first_event": str(A.t[A.first_event]), "last_bar": str(A.t[-1]), "kappa": {}}
        for k in common.KAPPAS:
            tab = S.event_tables(A, k, S.fine_grids(a, coarse=True))
            desc[a]["kappa"][str(k)] = {"touch": summarize_touch(tab, grids_desc),
                                        "cross": summarize_cross(tab, grids_desc, A)}
            t1[k][a] = S.t1_arrays(tab, T12_DAYS, ["R"], list(S.CTRL))
            for hname, hbars in common.CRYPTO_H.items():
                h = hbars * 5 if A.crypto else 1
                t2[(k, hname)][a] = S.t2_arrays(tab, T12_DAYS, ["R"], list(S.CTRL), h)
            for rule in ("R1", "R2"):
                for g in ("R",) + S.CTRL:
                    r, info = S.sleeve(A, k, S.rule_entries(tab[g], rule), PORT_DAYS, rf_port, common.COST[a],
                                       PORT_START)
                    sleeves.setdefault((rule, k, g), []).append(r)
                    if g == "R":
                        trade_desc[f"{rule}|{k}|{a}"] = {
                            "trades": info["trades"], "signals": info["signals"],
                            "mean_net": float(info["net"].mean()) if info["trades"] else None,
                            "win_rate": float((info["net"] > 0).mean()) if info["trades"] else None}
            ath = E.ath_events(A, k, (0.0,) + tuple(range(1, 7)), g_ath[a])
            for m, bars in ath.items():
                g = "ATH" if m == 0 else f"A{int(m)}"
                r, info = S.sleeve(A, k, bars, PORT_DAYS, rf_port, common.COST[a], PORT_START)
                sleeves.setdefault(("R3", k, g), []).append(r)
                if m == 0:
                    trade_desc[f"R3|{k}|{a}"] = {
                        "trades": info["trades"], "signals": info["signals"],
                        "mean_net": float(info["net"].mean()) if info["trades"] else None,
                        "win_rate": float((info["net"] > 0).mean()) if info["trades"] else None}
        print(a, f"{time.time() - t0:.0f}s", flush=True)
        del A

    starts12 = E.boot_starts(len(T12_DAYS), n_boot=N_BOOT_FIT)
    startsP = E.boot_starts(len(PORT_DAYS), n_boot=N_BOOT_FIT)
    res = {"T1": {}, "T2": {}, "T3": {}, "T4": {}, "T5": {}}
    for k in common.KAPPAS:
        p = E.pvals(S.t1_stat(t1[k]), S.t1_boot(t1[k], starts12))
        p["per_asset"] = {a: S.rate(v["R"][0].sum(), v["R"][1].sum()) - S.rate(v["C"][0].sum(), v["C"][1].sum())
                          for a, v in t1[k].items()}
        res["T1"][str(k)] = p
        for hname in common.CRYPTO_H:
            arr = t2[(k, hname)]
            p = E.pvals(S.t2_stat(arr), S.t2_boot(arr, starts12))
            p["per_asset"] = {a: (v["R"][0].sum() / v["R"][1].sum() - v["C"][0].sum() / v["C"][1].sum())
                              if v["R"][1].sum() and v["C"][1].sum() else None for a, v in arr.items()}
            res["T2"][f"{k}|{hname}"] = p
    for test, rule, rg, cg in (("T3", "R1", "R", S.CTRL), ("T4", "R2", "R", S.CTRL),
                               ("T5", "R3", "ATH", tuple(f"A{m}" for m in range(1, 7)))):
        for k in common.KAPPAS:
            pr = E.portfolio(sleeves[(rule, k, rg)])
            ctrl = np.mean([E.portfolio(sleeves[(rule, k, g)]) for g in cg], axis=0)
            ex = pr - rf_port
            dif = pr - ctrl
            pa = E.pvals(ex.mean(), E.boot_sum(ex, startsP) / E.boot_days(startsP))
            pb = E.pvals(dif.mean(), E.boot_sum(dif, startsP) / E.boot_days(startsP))
            res[test][str(k)] = {"a": pa, "b": pb, "min_z": min(pa["z"], pb["z"]), "perf": E.perf(pr, rf_port),
                                 "ctrl_perf": E.perf(ctrl, rf_port)}
    hold = []
    for a in common.ASSETS:
        A = E.load(a, end=common.SPLIT)
        hold.append(S.hold_sleeve(A, PORT_DAYS, rf_port, common.COST[a], PORT_START))
        del A
    res["hold_basket"] = E.perf(E.portfolio(hold), rf_port)

    frozen = {}
    c1 = [(k, res["T1"][str(k)]["z"]) for k in common.KAPPAS]
    k1, z1 = max(c1, key=lambda kv: (kv[1], kv[0] == 0.5))
    frozen["T1"] = {"kappa": k1 if z1 > 0 else 0.5, "fit_z": z1}
    c2 = [((k, h), res["T2"][f"{k}|{h}"]["z"]) for k in common.KAPPAS for h in common.CRYPTO_H]
    (k2, h2), z2 = max(c2, key=lambda kv: (kv[1], kv[0] == (0.5, "1h")))
    frozen["T2"] = {"kappa": k2 if z2 > 0 else 0.5, "crypto_h": h2 if z2 > 0 else "1h", "fit_z": z2}
    for test in ("T3", "T4", "T5"):
        c = [(k, res[test][str(k)]["min_z"]) for k in common.KAPPAS]
        kk, zz = max(c, key=lambda kv: (kv[1], kv[0] == 0.5))
        frozen[test] = {"kappa": kk if zz > 0 else 0.5, "fit_min_z": zz}
    frozen["ath_g"] = g_ath
    frozen["frozen_at_utc"] = time.strftime("%Y-%m-%d %H:%M", time.gmtime())
    with open(os.path.join(common.HERE, "fit_results.json"), "w") as f:
        json.dump({"tests": res, "describe": desc, "trades": trade_desc}, f, indent=1, default=float)
    with open(os.path.join(common.HERE, "frozen.json"), "w") as f:
        json.dump(frozen, f, indent=1)
    print(json.dumps(frozen, indent=1))
    print(f"done {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
