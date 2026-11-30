"""The one scoring run on the test year (PLAN.md sections 4-5), with the choices frozen in frozen.json.

Test: holds from Dec 1, 2025 to the data's common end (the time the details download started, Nov 30, 2026).
Also builds the descriptive pieces that read test-year data (HLP's whole history, the universe, the picks).
Writes results.json, test_monthly.csv, test_picks.csv, hlp_monthly.csv.

Usage: python -I score.py --raw <scratch>/r7vaults/raw
"""
import argparse
import csv
import datetime as dt
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
from common import HLP, MONTHLY_COST, TEST_START, block_boot_p, max_drawdown, month_starts, ms  # noqa: E402
from rules import build_panel, jitosol_usd_monthly, kamino_monthly, load_vaults, random_paths, run_rule, summarize  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
K = 5
ALPHA = 0.05 / K


def day(t_ms):
    return dt.datetime.fromtimestamp(t_ms / 1000, dt.timezone.utc).date().isoformat()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    a = ap.parse_args()
    fz = json.load(open(os.path.join(HERE, "frozen.json")))
    end = json.load(open(os.path.join(a.raw, "hl_details", "_started_at.json")))["details_started_ms"]
    # amendment 1: holds run between each vault's own points, so the last month ends at its first point at or
    # after `end` (the live point recorded during the download, Nov 30 15:55-18:58 UTC); nothing later exists
    vaults, missing, guards = load_vaults(a.raw, None)
    starts = month_starts(TEST_START, dt.datetime(2026, 11, 1, tzinfo=dt.timezone.utc))
    labels = [s.strftime("%Y-%m") for s in starts]
    p = build_panel(vaults, starts, end)
    km, kapy, _ = kamino_monthly(a.raw, starts, end)
    jito = jitosol_usd_monthly(a.raw, starts, end)
    hlp = next(v for v in vaults if v.addr == HLP)
    T = [ms(s) for s in starts] + [end]
    hl = [hlp.hold(x, y) - MONTHLY_COST for x, y in zip(T[:-1], T[1:])]

    specs = {"B": ("tr30", 5, 30, 100_000, None),
             "P": ("tvl", 5, 30, 0, 100_000),
             "T30": ("tr30", fz["T30"]["n"], fz["T30"]["min_age"], fz["T30"]["min_tvl"], None),
             "T90": ("tr90", fz["T90"]["n"], fz["T90"]["min_age_used"], fz["T90"]["min_tvl"], None)}
    res = {"end_utc": dt.datetime.fromtimestamp(end / 1000, dt.timezone.utc).isoformat(), "months": labels,
           "k": K, "alpha": ALPHA, "frozen": fz, "guards": guards, "missing_details": len(missing)}
    monthly = {"month": labels, "kamino_usdc": km, "kamino_apy_pct": kapy, "jitosol_usd": jito, "HLP": hl}
    strat = {}
    # HLP: test 1 only
    p1, d1 = block_boot_p(np.array(hl) - np.array(km))
    strat["HLP"] = summarize(hl) | {"vs_kamino": {"mean_diff_pct_month": 100 * d1, "p": p1},
                                    "pass": bool(p1 < ALPHA and d1 > 0)}
    allow = np.array([bool(v.allow_deposits) for v in p["vaults"]])
    closed_now = np.array([v.meta["is_closed"] for v in p["vaults"]])
    pick_rows = []
    for name, (rank, n, age, tvl, ntvl) in specs.items():
        o = run_rule(p, rank, n, age, tvl, null_min_tvl=ntvl)
        net, null = np.array(o["net"]), np.array(o["null"])
        pk, dk = block_boot_p(net - np.array(km))
        pn, dn = block_boot_p(net - null)
        sims, big = random_paths(p, rank, n, age, tvl, null_min_tvl=ntvl)
        sim_c = np.prod(1 + sims, axis=1)
        rule_c = float(np.prod(1 + net))
        allp = [x for mo in o["picks"] for x in mo]
        s = summarize(net, o["picks"]) | {
            "params": {"rank": rank, "n": n, "min_age": age, "min_tvl": tvl, "null_min_tvl": ntvl},
            "vs_kamino": {"mean_diff_pct_month": 100 * dk, "p": pk},
            "vs_null": {"mean_diff_pct_month": 100 * dn, "p": pn},
            "pass": bool(pk < ALPHA and pn < ALPHA and dk > 0 and dn > 0),
            "null": summarize(null),
            "random_paths": {"median_yearly_pct": 100 * (float(np.median(sim_c)) ** (12 / len(net)) - 1),
                             "p05_dollars_on_2000": 2000 * float(np.quantile(sim_c, 0.05)),
                             "p95_dollars_on_2000": 2000 * float(np.quantile(sim_c, 0.95)),
                             "share_random_at_least_rule": float(np.mean(sim_c >= rule_c)),
                             "share_random_paths_losing": float(np.mean(sim_c < 1)),
                             "random_picks_lost_over_20pct_share": big},
            "picks_closed_now": int(sum(closed_now[x["i"]] for x in allp)),
            "mean_eligible": float(np.mean(o["n_elig"])), "eligible_by_month": o["n_elig"],
        }
        # not scored: only vaults that allow deposits today (a beginner can't enter the others)
        o2 = run_rule(p, rank, n, age, tvl, null_min_tvl=ntvl, mask=allow)
        s["sens_allow_deposits_now"] = summarize(o2["net"], o2["picks"]) | {"null": summarize(o2["null"])}
        strat[name] = s
        monthly[name] = list(net)
        monthly[name + "_null"] = list(null)
        for j, mo in enumerate(o["picks"]):
            for x in mo:
                v = p["vaults"][x["i"]]
                pick_rows.append({"rule": name, "month": labels[j], "vault": v.meta["name"], "address": v.addr,
                                  "tvl_at_pick": round(float(p["tvl"][x["i"], j])),
                                  "trailing30_pct": round(100 * float(p["tr30"][x["i"], j]), 2),
                                  "trailing90_pct": round(100 * float(p["tr90"][x["i"], j]), 2),
                                  "gross_pct": round(100 * x["gross"], 2), "net_pct": round(100 * x["net"], 2),
                                  "emptied_in_month": x["emptied"], "closed_now": bool(closed_now[x["i"]]),
                                  "allow_deposits_now": bool(allow[x["i"]])})
    res["strategies"] = strat
    res["benchmarks"] = {"kamino_usdc": summarize(km), "jitosol_usd": summarize(jito)}

    # the universe: user vaults with TVL >= $10k / $100k at each test month start, and how many are closed now
    uni = {}
    for j, lab in enumerate(labels):
        row = {}
        for thr in (10_000, 100_000, 1_000_000):
            el = np.nonzero((p["tvl"][:, j] >= thr) & (p["age"][:, j] >= 30))[0]
            row[f"tvl_ge_{thr}"] = int(len(el))
            row[f"tvl_ge_{thr}_closed_now"] = int(closed_now[el].sum())
            row[f"tvl_ge_{thr}_lost_over_20pct"] = int((p["hold"][el, j] < -0.20).sum())
            row[f"tvl_ge_{thr}_median_gross_pct"] = (round(100 * float(np.median(p["hold"][el, j])), 2)
                                                     if len(el) else None)
        uni[lab] = row
    res["universe"] = uni

    # HLP's whole history: calendar months (first full month Jun 2023) and its 1-2-week points
    hs = month_starts(dt.datetime(2023, 6, 1, tzinfo=dt.timezone.utc), dt.datetime(2026, 11, 1, tzinfo=dt.timezone.utc))
    HT = [ms(s) for s in hs] + [end]
    hl_all = [hlp.hold(x, y) for x, y in zip(HT[:-1], HT[1:])]
    km_all, kapy_all, ksrc_all = kamino_monthly(a.raw, hs, end)
    pts_r = hlp.idx[1:] / hlp.idx[:-1] - 1
    worst_pts = np.argsort(pts_r)[:5]
    res["HLP_history"] = {
        "monthly": summarize(hl_all), "kamino_same_months": summarize(km_all),
        "months_beating_kamino": int(sum(h > k for h, k in zip(hl_all, km_all))),
        "point_drawdown_pct": 100 * max_drawdown(pts_r),
        "worst_point_intervals": [{"from": day(hlp.ts[i]), "to": day(hlp.ts[i + 1]),
                                   "pct": round(100 * float(pts_r[i]), 3)} for i in worst_pts],
        "by_year": {},
    }
    for y in (2023, 2024, 2025, 2026):
        idx = [i for i, s in enumerate(hs) if s.year == y]
        res["HLP_history"]["by_year"][str(y)] = {
            "months": len(idx), "return_pct": 100 * (float(np.prod([1 + hl_all[i] for i in idx])) - 1),
            "kamino_pct": 100 * (float(np.prod([1 + km_all[i] for i in idx])) - 1)}
    with open(os.path.join(HERE, "hlp_monthly.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["month", "hlp_return_pct", "hlp_tvl_musd_at_start", "kamino_usdc_apy_pct", "kamino_source"])
        for i, s in enumerate(hs):
            w.writerow([s.strftime("%Y-%m"), round(100 * hl_all[i], 3), round(hlp.tvl_at(HT[i]) / 1e6, 1),
                        round(kapy_all[i], 2), ksrc_all[i]])
    with open(os.path.join(HERE, "test_monthly.csv"), "w", newline="") as f:
        w = csv.writer(f)
        keys = list(monthly)
        w.writerow(keys)
        for j in range(len(labels)):
            w.writerow([monthly[k][j] if k == "month" else round(100 * monthly[k][j], 3) if k != "kamino_apy_pct"
                        else round(monthly[k][j], 2) for k in keys])
    with open(os.path.join(HERE, "test_picks.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(pick_rows[0]))
        w.writeheader()
        w.writerows(pick_rows)

    # sensitivity, not scored (amendment 3): the plan's original capital floor for the return formula
    common.FORMULA["mode"] = "registered"
    v2, _, _ = load_vaults(a.raw, None)
    p2 = build_panel(v2, starts, end)
    h2 = next(v for v in v2 if v.addr == HLP)
    sens = {"HLP": summarize([h2.hold(x, y) - MONTHLY_COST for x, y in zip(T[:-1], T[1:])])}
    for name, (rank, n, age, tvl, ntvl) in specs.items():
        o = run_rule(p2, rank, n, age, tvl, null_min_tvl=ntvl)
        sens[name] = summarize(o["net"], o["picks"]) | {"null": summarize(o["null"])}
    res["sens_registered_formula"] = sens
    common.FORMULA["mode"] = "main"
    json.dump(res, open(os.path.join(HERE, "results.json"), "w"), indent=1, default=float)
    for k, s in strat.items():
        print(k, "pass" if s["pass"] else "no", round(s["yearly_pct"], 2), "% a year; worst month",
              round(s["worst_month_pct"], 2), "; $2,000 ->", round(s["dollars_on_2000"]))
    print("kamino", round(res["benchmarks"]["kamino_usdc"]["yearly_pct"], 2))


if __name__ == "__main__":
    main()
