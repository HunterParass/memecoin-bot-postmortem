"""Metadata-only probe, run before PLAN.md: what the vault list and vaultDetails hold, without reading any return.

Prints counts, field names, timestamps and spacing of the history points, creation dates and current TVL (deposits,
not returns). It never prints pnl, apr or anything computed from pnl.

Usage: python -I probe.py --out <new empty scratch folder>
"""
import argparse
import collections
import datetime as dt
import json
import os
import time
import urllib.request

UA = {"User-Agent": "research-script/1.0", "Content-Type": "application/json"}
HLP = "0xdfc24b077bc1425ad1dea75bcb6f8158e10df303"


def get(url, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers=UA, method="POST" if data else "GET")
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def day(ms):
    return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).strftime("%Y-%m-%d %H:%M")


def describe_series(name, pts):
    ts = [p[0] for p in pts]
    if not ts:
        print(f"    {name}: empty")
        return
    gaps = [(b - a) / 3.6e6 for a, b in zip(ts, ts[1:])]
    gaps_s = sorted(gaps)
    med = gaps_s[len(gaps_s) // 2] if gaps_s else 0
    print(f"    {name}: {len(ts)} pts {day(ts[0])} .. {day(ts[-1])}; gap h median {med:.1f} max "
          f"{max(gaps) if gaps else 0:.1f}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    raw = get("https://stats-data.hyperliquid.xyz/Mainnet/vaults")
    with open(os.path.join(args.out, "vaults_list.json"), "wb") as f:
        f.write(raw)
    lst = json.loads(raw)
    print("list entries:", len(lst), "type", type(lst).__name__)
    print("entry keys:", sorted(lst[0].keys()))
    print("summary keys:", sorted(lst[0]["summary"].keys()))
    print("pnls windows:", [w[0] for w in lst[0].get("pnls", [])])
    closed = collections.Counter(bool(v["summary"].get("isClosed")) for v in lst)
    print("isClosed:", dict(closed))
    rel = collections.Counter(v["summary"].get("relationship", {}).get("type") for v in lst)
    print("relationship types:", dict(rel))
    years = collections.Counter(day(v["summary"]["createTimeMillis"])[:7] for v in lst)
    print("created by month:", dict(sorted(years.items())))
    tvl = sorted(float(v["summary"]["tvl"]) for v in lst)
    for thr in (1e3, 1e4, 1e5, 1e6, 1e7):
        print(f"  current tvl >= {thr:,.0f}: {sum(t >= thr for t in tvl)}")
    time.sleep(1.5)

    time.sleep(1.5)
    det = json.loads(get("https://api.hyperliquid.xyz/info", {"type": "vaultDetails", "vaultAddress": HLP}))
    with open(os.path.join(args.out, "hlp_details.json"), "w") as f:
        json.dump(det, f)
    print("vaultDetails keys:", sorted(det.keys()))
    print("relationship:", det.get("relationship", {}).get("type"),
          len(det.get("relationship", {}).get("data", {}).get("childAddresses", [])), "children")
    print("leaderCommission:", det.get("leaderCommission"), "allowDeposits:", det.get("allowDeposits"),
          "followers listed:", len(det.get("followers", [])))
    for w, d in det["portfolio"]:
        print("  window", w, sorted(d.keys()))
        describe_series("accountValueHistory", d["accountValueHistory"])
        describe_series("pnlHistory", d["pnlHistory"])


if __name__ == "__main__":
    main()
