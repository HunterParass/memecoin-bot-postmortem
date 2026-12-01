"""The scored period, once (Mar 2024 - Oct 2026): the five frozen tests at every cost level, the bootstrap, both nulls
and the descriptive extras (PLAN.md sections 4-8). Writes results.json.

Usage: python -I score.py spot   (T1, T2, T4, T5 and the descriptive extras)
       python -I score.py perp   (T3, once the perpetual months are downloaded)
"""
import json
import os
import sys
import time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
import engine as E  # noqa: E402
from common import HERE  # noqa: E402
from fetch import PERP_MONTHS, SCORED_MONTHS  # noqa: E402
from fit import GRID1, GRID5  # noqa: E402

SEED = 20261201
SCENS = ("gross", "low", "base", "stress")
N1_DRAWS = 10000
N2_DRAWS = 1000
BOOT_DRAWS = 20000


def summary(trades_by_month, days_by_month):
    tr = [t for v in trades_by_month.values() for t in v]
    d = E.daily(trades_by_month, days_by_month)
    nd = len(d)
    cum = np.cumsum(d)
    eq = np.exp(cum)
    dd = float(np.min(eq / np.maximum.accumulate(np.maximum(eq, 1.0)) - 1)) if nd else 0.0
    years = {}
    k = 0
    for month, n in days_by_month:
        y = month[:4]
        years[y] = years.get(y, 0.0) + float(d[k:k + n].sum())
        k += n
    n = len(tr)
    return {"trades": n, "days": nd, "trades_per_day": n / nd,
            "gross_mean_pct": 100 * float(np.mean([t[2] for t in tr])) if n else None,
            "net_mean_pct": 100 * float(np.mean([np.expm1(t[1]) for t in tr])) if n else None,
            "win_share": float(np.mean([t[1] > 0 for t in tr])) if n else None,
            "total_net_log": float(cum[-1]) if nd else 0.0,
            "annual_simple_pct": 100 * float(np.expm1(cum[-1] / nd * 365)) if nd else 0.0,
            "usd_2000_end": 2000 * float(np.exp(cum[-1])) if nd else 2000.0,
            "worst_drawdown_pct": 100 * dd, "net_log_by_year": years,
            "short_share": float(np.mean([t[4] < 0 for t in tr])) if n else None,
            "mean_altcoins_per_trade": float(np.mean([t[3] for t in tr])) if n else None}


def run_test(name, months, kw, kind, alt_ok_fn=None, seed=0):
    t0 = time.time()
    days_by_month = [(mo, m["n"] // 1440) for mo, m in months.items()]
    out = {"rule": {k: v for k, v in kw.items()}, "kind": kind, "months": list(months)}
    base_trades = None
    for sc in SCENS:
        tbm = {mo: E.run_rule(m, kind=kind, scen=sc, alt_ok=alt_ok_fn(m) if alt_ok_fn else None,
                              with_detail=(sc == "base"), **kw) for mo, m in months.items()}
        out[sc] = summary(tbm, days_by_month)
        if sc == "base":
            base_trades = tbm
    d = E.daily(base_trades, days_by_month)
    tl = [{"entry_utc": str(pd.Timestamp(mo + "-01") + pd.Timedelta(minutes=t[0])), "side": t[4],
           "altcoins": [months[mo]["syms"][j] for j in t[5]], "gross_pct": round(100 * t[2], 4),
           "net_pct": round(100 * float(np.expm1(t[1])), 4)} for mo, v in base_trades.items() for t in v]
    out["trades_base"] = tl if len(tl) <= 400 else tl[:400]
    pc, pu = E.block_boot(d, block=7, draws=BOOT_DRAWS, seed=seed)
    obs = float(d.sum())
    flat = [(mo, t[0], t[5], t[4]) for mo, v in base_trades.items() for t in v]
    n1 = E.null_random_times(months, flat, kw["M"], kw.get("delay", 0), kind, "base", draws=N1_DRAWS, seed=seed + 1)
    rkw = dict(kw, kind=kind, scen="base")
    n2 = E.null_shuffled_btc(months, rkw, draws=N2_DRAWS, seed=seed + 2, alt_ok_fn=alt_ok_fn)
    p1 = float((1 + np.sum(n1 >= obs)) / (N1_DRAWS + 1))
    p2 = float((1 + np.sum(n2 >= obs)) / (N2_DRAWS + 1))
    g = out["gross"]["total_net_log"]
    out["bar"] = {"mean_daily_net_log": float(d.mean()), "boot_p_centred": pc, "boot_p_uncentred": pu,
                  "p_n1_random_times": p1, "n1_mean_total": float(n1.mean()),
                  "n1_p95_total": float(np.quantile(n1, 0.95)),
                  "p_n2_shuffled_btc": p2, "n2_mean_total": float(n2.mean()),
                  "n2_p95_total": float(np.quantile(n2, 0.95)), "observed_total": obs,
                  "fees_eat_pct_of_gross": (100 * (g - obs) / g) if g > 0 else None,
                  "passes": bool(d.mean() > 0 and pc < 0.01 and pu < 0.01 and p1 < 0.01 and p2 < 0.01)}
    out["seconds"] = round(time.time() - t0)
    print(name, json.dumps(out["base"]), json.dumps(out["bar"]), flush=True)
    return out


def main():
    fz = json.loads((HERE / "frozen.json").read_text())
    k1 = {k: fz["T1"][k] for k in ("X", "M", "K", "N", "step")}
    k2 = {k: fz["T2"][k] for k in ("X", "M", "K", "N", "step")}
    t4set = set(fz["T4_altcoins"])
    spot = {mo: E.load_month(mo, "spot") for mo in SCORED_MONTHS}
    print("loaded", len(spot), "scored months", flush=True)
    res = {"frozen": fz}
    res["T1"] = run_test("T1", spot, dict(k1, sides="long", delay=0), "spot", seed=SEED + 1)
    res["T2"] = run_test("T2", spot, dict(k2, sides="long", delay=0), "spot", seed=SEED + 2)
    res["T4"] = run_test("T4", spot, dict(k1, sides="long", delay=0), "spot",
                         alt_ok_fn=lambda m: np.array([s in t4set for s in m["syms"]]), seed=SEED + 4)
    res["T5"] = run_test("T5", spot, dict(k1, sides="long", delay=1), "spot", seed=SEED + 5)
    (HERE / "results.json").write_text(json.dumps(res, indent=1, default=float))
    # descriptive (no P values): both sides at perp costs on spot prices, and every grid point
    days_by_month = [(mo, m["n"] // 1440) for mo, m in spot.items()]
    desc = {}
    for name, kw in (("T1_both_sides_perpcost_spotprices", k1), ("T2_both_sides_perpcost_spotprices", k2)):
        desc[name] = {sc: summary({mo: E.run_rule(m, kind="perp", scen=sc, sides="both", **kw)
                                   for mo, m in spot.items()}, days_by_month) for sc in ("gross", "base")}
    grids = {"grid_1min": [], "grid_5min": []}
    for gname, grid, N in (("grid_1min", GRID1, 1), ("grid_5min", GRID5, 5)):
        for (X, M, K) in grid:
            s = summary({mo: E.run_rule(m, X, M, K, N=N, step=N, sides="long", kind="spot", scen="base")
                         for mo, m in spot.items()}, days_by_month)
            grids[gname].append({"X_pct": 100 * X, "M": M, "K": K, "trades": s["trades"],
                                 "net_mean_pct": s["net_mean_pct"], "gross_mean_pct": s["gross_mean_pct"],
                                 "annual_simple_pct": s["annual_simple_pct"]})
    res["descriptive"] = dict(desc, **grids)
    (HERE / "results.json").write_text(json.dumps(res, indent=1, default=float))
    print("spot done", flush=True)


def main_perp():
    fz = json.loads((HERE / "frozen.json").read_text())
    k1 = {k: fz["T1"][k] for k in ("X", "M", "K", "N", "step")}
    res = json.loads((HERE / "results.json").read_text())
    perp = {mo: E.load_month(mo, "perp") for mo in PERP_MONTHS}
    print("loaded", len(perp), "perp months", flush=True)
    res["T3"] = run_test("T3", perp, dict(k1, sides="both", delay=0), "perp", seed=SEED + 3)
    res["T3"]["funding_note"] = "funding settlements strictly inside a hold are charged at their archived rates"
    (HERE / "results.json").write_text(json.dumps(res, indent=1, default=float))
    print("perp done", flush=True)


if __name__ == "__main__":
    {"spot": main, "perp": main_perp}[sys.argv[1]]()
