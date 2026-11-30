"""Metadata-only probe 2 (before PLAN.md): the time grid of vaultDetails' allTime history for a few vaults of
different ages, open and closed. Prints timestamps, point counts and spacing only (no pnl, no account values).

Usage: python -I probe_grid.py --list <vaults_list.json from probe.py> --out <new empty scratch folder>
"""
import argparse
import datetime as dt
import json
import os
import random
import time
import urllib.request

UA = {"User-Agent": "research-script/1.0", "Content-Type": "application/json"}


def day(ms):
    return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).strftime("%Y-%m-%d %H:%M")


def details(addr):
    body = json.dumps({"type": "vaultDetails", "vaultAddress": addr}).encode()
    req = urllib.request.Request("https://api.hyperliquid.xyz/info", data=body, headers=UA, method="POST")
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    lst = json.load(open(args.list))
    rng = random.Random(7)
    picks = []
    for closed in (True, False):
        for ym in ("2023-12", "2024-06", "2025-01", "2025-09", "2026-03"):
            c = [v for v in lst if bool(v["summary"]["isClosed"]) == closed
                 and day(v["summary"]["createTimeMillis"]).startswith(ym)]
            if c:
                picks.append(rng.choice(c))
    for v in picks:
        s = v["summary"]
        d = details(s["vaultAddress"])
        with open(os.path.join(args.out, s["vaultAddress"] + ".json"), "w") as f:
            json.dump(d, f)
        print(f"created {day(s['createTimeMillis'])} closed={s['isClosed']} detailsClosed={d.get('isClosed')} "
              f"commission={d.get('leaderCommission')} allowDeposits={d.get('allowDeposits')}")
        for w, p in d["portfolio"]:
            if w not in ("allTime", "month"):
                continue
            ts = [x[0] for x in p["accountValueHistory"]]
            tp = [x[0] for x in p["pnlHistory"]]
            gaps = sorted((b - a) / 3.6e6 for a, b in zip(ts, ts[1:]))
            med = gaps[len(gaps) // 2] if gaps else 0
            print(f"   {w}: {len(ts)} pts, same ts as pnl: {ts == tp}; "
                  f"{day(ts[0]) if ts else '-'} .. {day(ts[-1]) if ts else '-'}; gap h median {med:.1f}"
                  f" min {gaps[0] if gaps else 0:.1f} max {gaps[-1] if gaps else 0:.1f}")
            if w == "allTime":
                print("      first 4 ts:", [day(t) for t in ts[:4]], " last 3:", [day(t) for t in ts[-3:]])
        time.sleep(1.2)


if __name__ == "__main__":
    main()
