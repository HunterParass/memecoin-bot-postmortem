"""Context (PLAN.md, part 3): other vault products with public, keyless histories. DefiLlama's yield claims (C), not
realized returns: each pool's span, days, mean and latest claimed APY, and TVL. Writes context.json.

Usage: python -I context.py --raw <scratch>/r7vaults/raw
"""
import argparse
import gzip
import json
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    a = ap.parse_args()
    pools = {p["pool"]: p for p in json.loads(gzip.open(os.path.join(a.raw, "llama", "pools.json.gz")).read())["data"]}
    out = {}
    d = os.path.join(a.raw, "llama_charts")
    for f in sorted(os.listdir(d)):
        pid = f[:-5]
        rows = json.load(open(os.path.join(d, f))).get("data", [])
        apy = np.array([r["apy"] for r in rows if r.get("apy") is not None], float)
        if not len(apy):
            continue
        p = pools.get(pid, {})
        out[pid] = {"project": p.get("project"), "symbol": p.get("symbol"), "name": p.get("poolMeta"),
                    "from": rows[0]["timestamp"][:10], "to": rows[-1]["timestamp"][:10], "days": len(rows),
                    "mean_claimed_apy_pct": round(float(apy.mean()), 2),
                    "latest_claimed_apy_pct": round(float(apy[-1]), 2),
                    "min_claimed_apy_pct": round(float(apy.min()), 2),
                    "tvl_musd_now": round(p.get("tvlUsd", 0) / 1e6, 2)}
    json.dump(out, open(os.path.join(HERE, "context.json"), "w"), indent=1)
    for k, v in out.items():
        print(v)


if __name__ == "__main__":
    main()
