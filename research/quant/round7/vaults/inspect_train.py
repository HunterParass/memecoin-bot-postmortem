"""Print the training results (training months only) for a read before freezing. Usage: python -I inspect_train.py"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
t = json.load(open(os.path.join(HERE, "train_results.json")))
print("guards", t["guards"], "user vaults", t["user_vaults"])
print("eligible (loosest) by month", t["eligible_loosest_by_month"])
for k in ("HLP", "B", "P", "kamino_usdc", "jitosol_usd"):
    s = t[k]
    print(k, *(f"{x}={s[x]:.1f}" for x in ("yearly_pct", "worst_month_pct", "max_drawdown_pct", "dollars_on_2000")),
          "losing", s["losing_months"], "picks>20%", s.get("picks_lost_over_20pct"), "of", s.get("pick_months"))
for k in ("B", "P"):
    s = t[k]["null"]
    print(k, "null", f"{s['yearly_pct']:.1f} worst {s['worst_month_pct']:.1f} dd {s['max_drawdown_pct']:.1f}")
for g in t["grid"]:
    print(g["rank"], g["n"], g["min_age_used"], g["min_tvl"], f"{g['yearly_pct']:.1f}", f"{g['worst_month_pct']:.1f}",
          f"{g['max_drawdown_pct']:.1f}", g["picks_lost_over_20pct"], g["pick_months"], "null",
          f"{g['null_yearly_pct']:.1f}", round(g["mean_eligible"]))
