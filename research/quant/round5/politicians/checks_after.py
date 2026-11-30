"""Checks added after the results (reported as such): first-run comparison, concentration, the null vs SPY."""
import csv
import json
import sys

import numpy as np

sys.path.insert(0, sys.argv[1])
import analyze as A  # noqa: E402

work = sys.argv[2]
screener = sys.argv[3]
first = json.load(open(f"{work}/results_first_run.json"))
final = json.load(open(f"{work}/results.json"))
out = {"first_run_vs_final": {}}
for c in ["B", "F1", "F2", "F3", "F4", "S"]:
    for h in ["1m", "3m", "6m", "12m"]:
        a = first["variants"][c][h]["fit"].get("port", {})
        b = final["variants"][c][h]["fit"].get("port", {})
        out["first_run_vs_final"][f"{c} {h}"] = {"first_mean": a.get("mean"), "first_P": a.get("P"),
                                                 "final_mean": b.get("mean"), "final_P": b.get("P"),
                                                 "first_pass": first["variants"][c][h]["fit"].get("passes_bar"),
                                                 "final_pass": final["variants"][c][h]["fit"].get("passes_bar")}

# the null portfolio of B against SPY, full sample, from the monthly file
rows = list(csv.DictReader(open(f"{work}/monthly_B.csv")))
out["null_vs_spy"] = {}
for h in ["1m", "3m", "6m", "12m"]:
    r = [x for x in rows if x["hold"] == h]
    f = np.prod([1 + float(x["follower"]) for x in r])
    s = np.prod([1 + float(x["spy"]) for x in r])
    n = np.prod([1 + float(x["null"]) for x in r])
    yrs = len(r) / 12
    out["null_vs_spy"][h] = {"follower_a_year": f ** (1 / yrs) - 1, "spy_a_year": s ** (1 / yrs) - 1,
                             "null_a_year": n ** (1 / yrs) - 1, "months": len(r)}

# concentration in the scored years for F1 and F3: per-trade mean without the best 3 trades
d = A.Data(f"{work}/panel.npz", screener, f"{work}/meta.csv")
S = A.load_signals(f"{work}/signals.csv", d)
keep = np.isfinite(d.O[S["e"], S["j"]]) & d.liquid[S["e"], S["j"]]
S = {k: v[keep] for k, v in S.items()}
hold = (S["side"] == "buy") & (S["fd"] >= np.datetime64(A.CUT))
out["scored_concentration"] = {}
for code, m in (("F1", S["amount"] >= 50001), ("F3", S["delay"] <= 14), ("B", np.ones(len(S["e"]), bool))):
    idx = np.where(hold & m)[0]
    for hn, h in (("1m", 21), ("3m", 63), ("12m", 252)):
        ev = A.event_excess(d, S["j"][idx], S["e"][idx], h, A.COST, d.T - 1)
        v = np.sort(ev[np.isfinite(ev)])[::-1]
        months = np.unique(S["fd"][idx].astype("datetime64[M]"))
        out["scored_concentration"][f"{code} {hn}"] = {
            "n": int(len(v)), "mean": float(v.mean()), "mean_without_best_3": float(v[3:].mean()),
            "mean_without_best_10": float(v[10:].mean()) if len(v) > 20 else None,
            "best_3": [float(x) for x in v[:3]], "members": int(len(np.unique(S["member"][idx]))),
            "months_with_a_signal": int(len(months))}
json.dump(out, open(f"{work}/checks.json", "w"), indent=1, default=float)
print(json.dumps(out, indent=1, default=float))
