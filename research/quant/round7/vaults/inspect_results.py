"""Print the parts of results.json that TABLES.md does not show. Usage: python -I inspect_results.py"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
r = json.load(open(os.path.join(HERE, "results.json")))
print("end", r["end_utc"], "guards", r["guards"], "missing", r["missing_details"])
print("sensitivity, the plan's original formula (test year, a year / worst month / $2,000):")
for k, s in r["sens_registered_formula"].items():
    extra = f" | null {s['null']['yearly_pct']:+.1f}%" if "null" in s else ""
    print(f"  {k}: {s['yearly_pct']:+.1f}% / {s['worst_month_pct']:+.1f}% / ${s['dollars_on_2000']:,.0f}{extra}")
for k, s in r["strategies"].items():
    print(k, "eligible by month", s.get("eligible_by_month"), "best month", round(s["best_month_pct"], 1))
h = r["HLP_history"]
print("HLP history", json.dumps(h["monthly"]), "\nkamino same months", json.dumps(h["kamino_same_months"]))
print("benchmarks", json.dumps(r["benchmarks"]))
