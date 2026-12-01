"""The one scored run (PLAN.md section 6): frozen choices from frozen.json, events from Jan 1, 2024 to the last data
day, the five tests with their bootstraps, placebo positions and random entries, plus the descriptive tables and the
benchmarks. Writes results.json.

  python -I score.py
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

NP = common.N_RANDOM_LEVELS
PLAC = tuple(f"P{j}" for j in range(NP))
ATH_CTRL = tuple(f"A{m}" for m in range(1, 7))
ATH_PLAC = tuple(f"Q{j}" for j in range(NP))


def touch_counts(tab, g, lo_day):
    t = tab[g]["touch"]
    s = t["day"] >= lo_day
    o, d = t["out"][s], t["dir"][s]
    return {"b": int((o == 1).sum()), "c": int((o == 0).sum()), "u": int((o < 0).sum()),
            "bs": int(((o == 1) & (d == -1)).sum()), "cs": int(((o == 0) & (d == -1)).sum())}


def cross_sums(tab, g, lo_day, h):
    x = tab[g]["cross"]
    s = x["day"] >= lo_day
    v = x["cont"][h][s]
    ok = np.isfinite(v)
    return {"s": float(v[ok].sum()), "k": int(ok.sum()), "abs": float(np.abs(v[ok]).sum()),
            "up_s": float(v[ok & (x["dir"][s] == 1)].sum()), "up_k": int((ok & (x["dir"][s] == 1)).sum())}


def pooled_rate(cs):
    b = sum(c["b"] for c in cs)
    c = sum(c["c"] for c in cs)
    return b / (b + c) if b + c else np.nan


def main():
    t0 = time.time()
    # --dry: a code check on fit-period data only (data cut at the split, "scored" = 2022-2023); writes
    # results_dry.json and never loads anything after Dec 31, 2023.
    dry = "--dry" in sys.argv
    end = common.SPLIT if dry else None
    split = np.datetime64("2022-01-01T00:00") if dry else common.SPLIT
    fz = json.load(open(os.path.join(common.HERE, "frozen.json")))
    k1, k2, h2 = fz["T1"]["kappa"], fz["T2"]["kappa"], fz["T2"]["crypto_h"]
    k3, k4, k5 = fz["T3"]["kappa"], fz["T4"]["kappa"], fz["T5"]["kappa"]
    kappas = sorted({k1, k2, k3, k4})
    lo_day = split.astype("datetime64[D]")
    last = (common.SPLIT - np.timedelta64(1, "m")) if dry else \
        max(np.load(os.path.join(common.scratch(), "prepared", f"{a}.npz"))["t"][-1] for a in common.ASSETS)
    days = S.period_days(str(lo_day), str(last.astype("datetime64[D]")))
    rf = S.rf_for(days)
    rng = np.random.default_rng(common.SEED_ENTRIES)
    out = {"frozen": fz, "days": [str(days[0]), str(days[-1]), len(days)], "assets": {}}
    t1a, t2a = {}, {}
    t1p = {g: {} for g in PLAC}
    t2p = {g: {} for g in PLAC}
    sl = {}            # (test, grid) -> list of daily arrays (one per asset)
    sl_cost = {}       # (test, variant) -> list
    rand = {t: np.zeros((common.N_RANDOM_ENTRIES, len(days))) for t in ("T3", "T4", "T5")}
    trade_info = {}
    hold = {}
    for a in common.ASSETS:
        A = E.load(a, end=end)
        info = {"bars": A.n, "last_bar": str(A.t[-1])}
        h = common.CRYPTO_H[h2] * 5 if A.crypto else 1
        tabs = {}
        for k in kappas:
            tabs[k] = S.event_tables(A, k, S.fine_grids(a, placebo=NP, coarse=True))
            print(a, "kappa", k, f"{time.time() - t0:.0f}s", flush=True)
        # T1 / T2 (+ placebo totals and descriptive tables)
        t1a[a] = S.t1_arrays(tabs[k1], days, ["R"], list(S.CTRL))
        t2a[a] = S.t2_arrays(tabs[k2], days, ["R"], list(S.CTRL), h)
        for g in PLAC:
            t1p[g][a] = touch_counts(tabs[k1], g, lo_day)
            t2p[g][a] = cross_sums(tabs[k2], g, lo_day, h)
        desc = {}
        for k in kappas:
            dk = {}
            for name, gs in (("R", ["R"]), ("C", list(S.CTRL)), ("RC", ["RC"]), ("CC", [f"CC{i}" for i in range(6)]),
                             ("P", list(PLAC))):
                tc = [touch_counts(tabs[k], g, lo_day) for g in gs]
                b, c, u = sum(x["b"] for x in tc), sum(x["c"] for x in tc), sum(x["u"] for x in tc)
                bs, cs = sum(x["bs"] for x in tc), sum(x["cs"] for x in tc)
                dk[name] = {"touches": b + c + u, "bounces": b, "crosses": c, "unresolved": u,
                            "bounce_rate": b / (b + c) if b + c else None,
                            "support_bounce_rate": bs / (bs + cs) if bs + cs else None,
                            "resistance_bounce_rate": (b - bs) / (b - bs + c - cs) if b - bs + c - cs else None,
                            "n_grids": len(gs)}
                for hh in S.horizons(A):
                    xs = [cross_sums(tabs[k], g, lo_day, hh) for g in gs]
                    kk = sum(x["k"] for x in xs)
                    dk[name][f"crosses_{hh}"] = kk
                    dk[name][f"cont_{hh}"] = sum(x["s"] for x in xs) / kk if kk else None
                    dk[name][f"abs_{hh}"] = sum(x["abs"] for x in xs) / kk if kk else None
            desc[str(k)] = dk
        info["describe"] = desc
        # T3 / T4: fade the touch, follow the cross (round, controls, placebo; random entries; cost variants)
        for test, rule, k in (("T3", "R1", k3), ("T4", "R2", k4)):
            for g in ("R",) + S.CTRL + PLAC:
                r, ti = S.sleeve(A, k, S.rule_entries(tabs[k][g], rule), days, rf, common.COST[a], split)
                sl.setdefault((test, g), []).append(r)
                if g == "R":
                    trade_info[f"{test}|{a}"] = ti
                    for var, cost in (("gross", 0.0), ("low", common.COST_LOW[a])):
                        r2, _ = S.sleeve(A, k, S.rule_entries(tabs[k][g], rule), days, rf, cost, split)
                        sl_cost.setdefault((test, var), []).append(r2)
            nsig = trade_info[f"{test}|{a}"]["signals"]
            rand[test] += S.random_entry_sleeves(A, k, nsig, days, rf, common.COST[a], split,
                                                 common.N_RANDOM_ENTRIES, rng) / len(common.ASSETS)
            print(a, test, f"{time.time() - t0:.0f}s", flush=True)
        del tabs
        # T5: all-time high breakout
        g = fz["ath_g"][a]
        mults = (0.0,) + tuple(float(m) for m in range(1, 7)) + common.random_ath_mults()
        names = ("ATH",) + ATH_CTRL + ATH_PLAC
        ev = E.ath_events(A, k5, mults, g)
        for m, nm in zip(mults, names):
            r, ti = S.sleeve(A, k5, ev[m], days, rf, common.COST[a], split)
            sl.setdefault(("T5", nm), []).append(r)
            if nm == "ATH":
                trade_info[f"T5|{a}"] = ti
                for var, cost in (("gross", 0.0), ("low", common.COST_LOW[a])):
                    r2, _ = S.sleeve(A, k5, ev[m], days, rf, cost, split)
                    sl_cost.setdefault(("T5", var), []).append(r2)
        rand["T5"] += S.random_entry_sleeves(A, k5, trade_info[f"T5|{a}"]["signals"], days, rf, common.COST[a],
                                             split, common.N_RANDOM_ENTRIES, rng) / len(common.ASSETS)
        hold[a] = S.hold_sleeve(A, days, rf, common.COST[a], split)
        out["assets"][a] = info
        print(a, "done", f"{time.time() - t0:.0f}s", flush=True)
        del A

    starts = E.boot_starts(len(days))
    tests = {}
    # T1
    st = S.t1_stat(t1a)
    p = E.pvals(st, S.t1_boot(t1a, starts))
    per = {a: {"round": S.rate(v["R"][0].sum(), v["R"][1].sum()), "ctrl": S.rate(v["C"][0].sum(), v["C"][1].sum()),
               "round_n": int(v["R"][0].sum() + v["R"][1].sum()), "ctrl_n": int(v["C"][0].sum() + v["C"][1].sum())}
           for a, v in t1a.items()}
    plac = []
    for g in PLAC:
        d = [(t1p[g][a]["b"] / (t1p[g][a]["b"] + t1p[g][a]["c"]) if t1p[g][a]["b"] + t1p[g][a]["c"] else np.nan)
             - per[a]["ctrl"] for a in common.ASSETS]
        plac.append(np.nanmean(d))
    p["placebo_position"] = S.placebo_position(st, plac)
    p["placebo_stats"] = [float(x) for x in np.percentile(plac, [5, 50, 95])]
    p["per_asset"] = per
    n_ev = sum(v["round_n"] for v in per.values())
    p["events"] = n_ev
    p["passes"] = bool(st > 0 and p["p_centred"] < common.ALPHA and p["placebo_position"] <= 0.05
                       and n_ev >= common.MIN_EVENTS)
    tests["T1"] = p
    # T2
    st = S.t2_stat(t2a)
    p = E.pvals(st, S.t2_boot(t2a, starts))
    per = {a: {"round": v["R"][0].sum() / v["R"][1].sum() if v["R"][1].sum() else None,
               "ctrl": v["C"][0].sum() / v["C"][1].sum() if v["C"][1].sum() else None,
               "round_n": int(v["R"][1].sum()), "ctrl_n": int(v["C"][1].sum())} for a, v in t2a.items()}
    plac = []
    for g in PLAC:
        d = [(t2p[g][a]["s"] / t2p[g][a]["k"] if t2p[g][a]["k"] else np.nan) - (per[a]["ctrl"] or np.nan)
             for a in common.ASSETS]
        plac.append(np.nanmean(d))
    p["placebo_position"] = S.placebo_position(st, plac)
    p["placebo_stats"] = [float(x) for x in np.percentile(plac, [5, 50, 95])]
    p["per_asset"] = per
    n_ev = sum(v["round_n"] for v in per.values())
    p["events"] = n_ev
    p["passes"] = bool(st > 0 and p["p_centred"] < common.ALPHA and p["placebo_position"] <= 0.05
                       and n_ev >= common.MIN_EVENTS)
    tests["T2"] = p
    # T3-T5
    for test, rg, cg, pg in (("T3", "R", S.CTRL, PLAC), ("T4", "R", S.CTRL, PLAC), ("T5", "ATH", ATH_CTRL, ATH_PLAC)):
        pr = E.portfolio(sl[(test, rg)])
        ctrl = np.mean([E.portfolio(sl[(test, g)]) for g in cg], axis=0)
        ex, dif = pr - rf, pr - ctrl
        pa = E.pvals(ex.mean(), E.boot_sum(ex, starts) / E.boot_days(starts))
        pb = E.pvals(dif.mean(), E.boot_sum(dif, starts) / E.boot_days(starts))
        tot = E.perf(pr, rf)["total"]
        plac_tot = [E.perf(E.portfolio(sl[(test, g)]), rf)["total"] for g in pg]
        rnd_tot = [float(np.prod(1 + rand[test][i]) - 1) for i in range(common.N_RANDOM_ENTRIES)]
        n_tr = sum(trade_info[f"{test}|{a}"]["trades"] for a in common.ASSETS)
        res = {"a_excess": pa, "b_vs_nonround": pb, "perf": E.perf(pr, rf), "ctrl_perf": E.perf(ctrl, rf),
               "placebo_position": S.placebo_position(tot, plac_tot),
               "placebo_total_pct": [float(x) for x in np.percentile(plac_tot, [5, 50, 95])],
               "random_entry_position": S.placebo_position(tot, rnd_tot),
               "random_entry_total_pct": [float(x) for x in np.percentile(rnd_tot, [5, 50, 95])],
               "trades": n_tr,
               "gross_perf": E.perf(E.portfolio(sl_cost[(test, "gross")]), rf),
               "low_cost_perf": E.perf(E.portfolio(sl_cost[(test, "low")]), rf),
               "per_asset": {}}
        for a, sa, sc in zip(common.ASSETS, sl[(test, rg)], [np.mean([sl[(test, g)][i] for g in cg], axis=0)
                                                             for i in range(len(common.ASSETS))]):
            ti = trade_info[f"{test}|{a}"]
            net = ti["net"]
            res["per_asset"][a] = {"trades": ti["trades"], "signals": ti["signals"],
                                   "win_rate": float((net > 0).mean()) if len(net) else None,
                                   "mean_net": float(net.mean()) if len(net) else None,
                                   "median_hold_hours": float(np.median(ti["hold_bars"]) *
                                                              (5 / 60 if common.is_crypto(a) else 24))
                                   if len(net) else None,
                                   "sleeve": E.perf(sa, rf), "ctrl_sleeve": E.perf(sc, rf)}
        res["passes"] = bool(pa["stat"] > 0 and pa["p_centred"] < common.ALPHA and pb["stat"] > 0
                             and pb["p_centred"] < common.ALPHA and res["placebo_position"] <= 0.05
                             and n_tr >= common.MIN_EVENTS)
        tests[test] = res
    out["tests"] = tests
    bench = {a: E.perf(hold[a], rf) for a in common.ASSETS}
    bench["basket"] = E.perf(E.portfolio([hold[a] for a in common.ASSETS]), rf)
    bench["tbills"] = E.perf(rf, rf)
    out["bench"] = bench
    for t in ("T3", "T4", "T5"):
        tests[t]["practical"] = bool(tests[t]["passes"] and tests[t]["perf"]["sharpe"] > bench["basket"]["sharpe"])
    out["runtime_s"] = round(time.time() - t0)
    with open(os.path.join(common.HERE, "results_dry.json" if dry else "results.json"), "w") as f:
        json.dump(out, f, indent=1, default=float)
    for t in ("T1", "T2"):
        x = tests[t]
        print(t, round(x["stat"], 4), "P", x["p_centred"], "unc", x["uncentred_share_le0"], "placebo",
              round(x["placebo_position"], 3), "pass", x["passes"])
    for t in ("T3", "T4", "T5"):
        x = tests[t]
        print(t, "trades", x["trades"], "total", round(x["perf"]["total"], 4), "a P", x["a_excess"]["p_centred"],
              "b P", x["b_vs_nonround"]["p_centred"], "placebo", round(x["placebo_position"], 3), "random",
              round(x["random_entry_position"], 3), "pass", x["passes"])
    print(f"done {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
