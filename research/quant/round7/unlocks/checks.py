"""Data checks before any return (PLAN.md section 2). Writes checks.json and usable.csv next to this script.

1. Ticker check: Binance's daily close vs DefiLlama's CoinGecko-based price for the token's id at three dates
   (25/50/75% through its usable Binance history); same coin if 2 of 3 agree within 10%. Price levels only.
   Fetches coins.llama.fi into <scratch>/llama_coins/ (a new folder; reused if the run is repeated).
2. Usable spot history: from the later of Binance's first close and DefiLlama's first unlocked day; after the last
   gap of more than 30 days.
3. Perpetual vs spot: closes within 5% on at least 95% of common days, else the perpetual is not used.
4. Funding: counts of missing months and of extreme rates (|rate| > 3% a funding time).

Usage: python -I checks.py
"""
import csv
import json
import os
import sys
import time
import urllib.parse
import urllib.request

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import BLIND_FIRST_TRADE, HERE, SCRATCH  # noqa: E402

UA = {"User-Agent": "research-script/1.0"}


def fetch_llama(gid, stamps, folder):
    out = os.path.join(folder, f"{gid}_{stamps[0]}_{stamps[-1]}.json")
    if os.path.exists(out):
        return json.load(open(out))
    q = urllib.parse.quote(json.dumps({f"coingecko:{gid}": stamps}, separators=(",", ":")))
    url = f"https://coins.llama.fi/batchHistorical?coins={q}&searchWidth=6h"
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                data = json.loads(r.read().decode())
            json.dump(data, open(out, "w"))
            time.sleep(1.0)
            return data
        except Exception as e:  # noqa: BLE001 - network errors of any kind: retry slowly
            print("retry", gid, i, e, file=sys.stderr)
            time.sleep(10 * (i + 1))
    return None


def main():
    uni = [r for r in csv.DictReader(open(os.path.join(HERE, "universe.csv"))) if not r["exclude"]]
    spot = pd.read_parquet(os.path.join(SCRATCH, "spot.parquet"))
    have_perp = os.path.exists(os.path.join(SCRATCH, "perp.parquet"))  # a first run may check tickers only
    perp = pd.read_parquet(os.path.join(SCRATCH, "perp.parquet")) if have_perp else None
    fund = pd.read_parquet(os.path.join(SCRATCH, "funding.parquet")) if have_perp else None
    folder = os.path.join(SCRATCH, "llama_coins")
    if not os.path.isdir(folder):
        os.makedirs(folder)
    report = {"tokens": {}, "summary": {}}
    usable = []
    for r in uni:
        sym, gid = r["spot"], r["gecko_id"]
        s = spot[spot["sym"] == sym].set_index("date")["close"].sort_index()
        info = {"sym": sym, "gecko_id": gid}
        if s.empty:
            info["result"] = "no Binance spot rows"
            report["tokens"][r["slug"]] = info
            continue
        first_ll = pd.Timestamp(r["first_unlocked_day"]) if r["first_unlocked_day"] else s.index[0]
        start = max(s.index[0], first_ll)
        s = s[s.index >= start]
        # last gap of more than 30 days
        gaps = s.index.to_series().diff().dt.days
        big = gaps[gaps > 30]
        if len(big):
            start = big.index[-1]
            s = s[s.index >= start]
        # redenominations (e.g. QUICK's 1000:1): a close-to-close factor above 20 cuts the history before it
        jump = (s / s.shift(1)).dropna()
        jumps = jump[(jump > 20) | (jump < 1 / 20)]
        if len(jumps):
            start = jumps.index[-1]
            s = s[s.index >= start]
        info["redenomination_cuts"] = [str(d.date()) for d in jumps.index]
        info.update({"binance_first": str(spot[spot["sym"] == sym]["date"].min().date()),
                     "usable_from": str(start.date()) if len(s) else "", "usable_to": str(s.index[-1].date()) if len(s)
                     else "", "missing_days": int(((s.index[-1] - s.index[0]).days + 1 - len(s)) if len(s) else 0),
                     "gaps_over_30d": int(len(big))})
        if len(s) < 60:
            info["result"] = "under 60 usable days"
            report["tokens"][r["slug"]] = info
            continue
        if pd.Timestamp(info["binance_first"]) >= pd.Timestamp(BLIND_FIRST_TRADE):
            info["result"] = "blinding: first Binance trade on or after 2026-10-17"
            report["tokens"][r["slug"]] = info
            continue
        idx = [s.index[int(len(s) * q)] for q in (0.25, 0.5, 0.75)]
        stamps = [int((d + pd.Timedelta(hours=23, minutes=59)).timestamp()) for d in idx]
        data = fetch_llama(gid, stamps, folder)
        agree, ratios = 0, []
        try:
            prices = data["coins"][f"coingecko:{gid}"]["prices"]
        except (TypeError, KeyError):
            prices = []
        for d, ts in zip(idx, stamps):
            near = [p for p in prices if abs(int(p["timestamp"]) - ts) <= 6 * 3600]
            if not near:
                ratios.append(None)
                continue
            p = min(near, key=lambda p: abs(int(p["timestamp"]) - ts))["price"]
            ratio = float(s.loc[d]) / float(p) if p else None
            ratios.append(round(ratio, 4) if ratio else None)
            if ratio and 1 / 1.1 <= ratio <= 1.1:
                agree += 1
        info["ticker_check_ratios"] = ratios
        ok = agree >= 2
        info["ticker_ok"] = ok
        perp_ok = False
        if ok and r["perp"] and have_perp:
            p = perp[perp["sym"] == r["perp"]].set_index("date")["close"]
            common = s.index.intersection(p.index)
            if len(common) >= 30:
                dev = (p.loc[common] / s.loc[common] - 1).abs()
                share = float((dev <= 0.05).mean())
                info["perp_days"] = int(len(common))
                info["perp_within_5pct_share"] = round(share, 4)
                perp_ok = share >= 0.95
                fu = fund[fund["sym"] == r["perp"]]
                info["funding_rows"] = int(len(fu))
                info["funding_extreme_rows"] = int((fu["rate"].abs() > 0.03).sum())
                months_k = set(p.index.to_period("M"))
                months_f = set(fu["time"].dt.to_period("M"))
                info["perp_months_without_funding"] = len(months_k - months_f)
        info["perp_ok"] = perp_ok
        info["result"] = "ok" if ok else "ticker check failed"
        report["tokens"][r["slug"]] = info
        if ok:
            usable.append({"slug": r["slug"], "gecko_id": gid, "spot": sym, "perp": r["perp"] if perp_ok else "",
                           "usable_from": info["usable_from"], "binance_first": info["binance_first"],
                           "has_teaminv": r["has_teaminv"]})
    res = pd.Series([v["result"] for v in report["tokens"].values()]).value_counts().to_dict()
    report["summary"] = {"tokens_checked": len(uni), "results": res, "usable_spot": len(usable),
                         "usable_perp": sum(1 for u in usable if u["perp"]),
                         "perp_dropped_by_spot_check": [k for k, v in report["tokens"].items()
                                                        if v.get("ticker_ok") and v.get("perp_days")
                                                        and not v.get("perp_ok")],
                         "ticker_failed": {k: v.get("ticker_check_ratios") for k, v in report["tokens"].items()
                                           if v["result"] == "ticker check failed"}}
    json.dump(report, open(os.path.join(HERE, "checks.json"), "w"), indent=1)
    with open(os.path.join(HERE, "usable.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(usable[0].keys()))
        w.writeheader()
        w.writerows(usable)
    print(json.dumps(report["summary"], indent=1))


if __name__ == "__main__":
    main()
