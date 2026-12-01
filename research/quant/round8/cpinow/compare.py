"""The comparison table (PLAN.md section 9): $2,000 in T-bills, SPY, BTC, SOL over the test span.

    python -I compare.py --data <scratch>/compare --out compare.json

Test span: Jan 14, 2025 (the first test decision) to Nov 30, 2026. T-bills: the 13-week coupon-equivalent rate,
compounded daily. SPY: Yahoo daily adjusted close (dividends in). BTC, SOL: Binance daily closes (USDT).
"""
import argparse
import csv
import json
import os
from datetime import date, datetime, timezone

START, END = date(2025, 1, 14), date(2026, 11, 30)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    rates = {}
    for y in (2025, 2026):
        for r in csv.DictReader(open(os.path.join(a.data, f"bills_{y}.csv"))):
            d = datetime.strptime(r["Date"], "%m/%d/%Y").date()
            rates[d] = float(r["13 WEEKS COUPON EQUIVALENT"]) / 100
    v, last, d = 1.0, None, START
    days = sorted(rates)
    while d < END:
        r = rates.get(d)
        if r is None:
            prior = [x for x in days if x <= d]
            r = rates[prior[-1]] if prior else rates[days[0]]
        v *= 1 + r / 365
        d = date.fromordinal(d.toordinal() + 1)
    out = {"span": [START.isoformat(), END.isoformat()], "tbill_growth": v,
           "tbill_avg_rate": sum(rates[x] for x in days if START <= x <= END) /
           len([x for x in days if START <= x <= END])}
    j = json.load(open(os.path.join(a.data, "spy.json")))["chart"]["result"][0]
    adj = j["indicators"]["adjclose"][0]["adjclose"]
    px = {datetime.fromtimestamp(t, timezone.utc).date(): p for t, p in zip(j["timestamp"], adj) if p}
    ds = sorted(px)
    s0 = px[[x for x in ds if x <= START][-1]]
    s1 = px[[x for x in ds if x <= END][-1]]
    out["spy_growth"] = s1 / s0
    for sym in ("BTCUSDT", "SOLUSDT"):
        k = json.load(open(os.path.join(a.data, f"{sym}.json")))
        c = {datetime.fromtimestamp(r[0] / 1000, timezone.utc).date(): float(r[4]) for r in k}
        cs = sorted(c)
        out[sym[:3].lower() + "_growth"] = c[[x for x in cs if x <= END][-1]] / c[[x for x in cs if x <= START][-1]]
        out[sym[:3].lower() + "_last_day"] = [x for x in cs if x <= END][-1].isoformat()
    yrs = (END - START).days / 365.25
    out["years"] = yrs
    out["sol_staked_growth"] = out["sol_growth"] * 1.05 ** yrs
    json.dump(out, open(a.out, "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
