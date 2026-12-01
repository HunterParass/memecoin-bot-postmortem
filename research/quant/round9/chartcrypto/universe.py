"""Build the point-in-time universe (PLAN.md section 1): at each quarter start, the 50 eligible USDT pairs with the
largest quote volume over the previous calendar month, plus BTC, ETH and SOL once listed. Volumes only; the closes of
the ranking month are used only for the stablecoin safety net (all closes within 0.97-1.03).

Writes $R9CC_RAW/derived/universe.json and, in this folder, members.csv (tickers masked where needed).
Usage: python -I universe.py
"""
import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)                      # -I leaves the script's folder off the path; this folder is ours
import common as C  # noqa: E402


def main():
    raw = C.raw_dir()
    months = json.load(open(os.path.join(raw, "listing", "months_1d.json")))
    elig = C.eligible_bases(months)
    mask = C.Masker(elig)
    quarters, volumes, flags = {}, {}, []
    for q in C.quarter_starts():
        m = C.ranking_month(q)
        vols = {}
        for b in sorted(elig):
            p = os.path.join(raw, "binance1d", f"{b}USDT-1d-{m}.zip")
            if not os.path.exists(p):
                continue
            df = C.read_kline_zip(p)
            if df.empty:
                continue
            stable_like = bool(df["close"].between(0.97, 1.03).all())
            vols[b] = (float(df["qvol"].sum()), stable_like)
        ranked = sorted(vols, key=lambda b: -vols[b][0])
        members = []
        for b in ranked:
            if vols[b][1]:
                if len(members) < C.TOP_N:
                    flags.append({"quarter": q.strftime("%Y-%m-%d"), "ticker": mask(b), "reason": "stable-like"})
                continue
            if len(members) < C.TOP_N:
                members.append(b)
        for b in C.ALWAYS:
            if b in vols and b not in members:
                members.append(b)
        key = q.strftime("%Y-%m-%d")
        quarters[key] = members
        volumes[key] = {b: vols[b][0] for b in members}
    os.makedirs(os.path.join(raw, "derived"), exist_ok=True)
    json.dump({"quarters": quarters, "volumes": volumes, "flags": flags},
              open(os.path.join(raw, "derived", "universe.json"), "w"))
    with open(os.path.join(HERE, "members.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["quarter", "rank", "ticker", "ranking_month_quote_volume_musd"])
        for qk, mem in quarters.items():
            for i, b in enumerate(mem):
                w.writerow([qk, i + 1, mask(b), round(volumes[qk][b] / 1e6, 1)])
    allm = {b for mem in quarters.values() for b in mem}
    print(f"{len(quarters)} quarters, {len(allm)} distinct members, flags {flags}, "
          f"sizes {[len(v) for v in quarters.values()]}, masked {len(mask.map)}")


if __name__ == "__main__":
    main()
