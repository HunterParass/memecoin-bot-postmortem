"""List DefiLlama's Solana SOL-USDC and LST-SOL pools (names, TVL, ids only; no yield field is read or printed).

Used once, before the plan, to see which pools exist. Usage: python -I probe_pools.py <pools.json>
"""

import json
import sys

LSTS = {"JITOSOL", "MSOL", "JUPSOL", "INF", "BSOL", "HSOL", "BNSOL", "DSOL", "SSOL", "VSOL", "JSOL"}


def main() -> None:
    data = json.load(open(sys.argv[1]))["data"]
    projs = set()
    rows = []
    for p in data:
        if p["chain"] != "Solana":
            continue
        projs.add(p["project"])
        sym = p["symbol"].upper()
        toks = set(sym.replace("/", "-").split("-"))
        pair = toks == {"SOL", "USDC"} or (("SOL" in toks or "WSOL" in toks) and bool(toks & LSTS) and len(toks) == 2)
        vault = p["project"].startswith(("kamino", "meteora")) and sym in ("SOL", "USDC", "SOL-USDC")
        if pair or vault:
            rows.append((p["project"], p["symbol"], round(p["tvlUsd"] / 1e6, 2), p.get("poolMeta"), p["pool"],
                         p.get("count")))
    rows.sort(key=lambda r: -r[2])
    for r in rows:
        print(r)
    keys = ("orca", "raydium", "meteora", "kamino", "lifinity", "invariant", "saber", "sanctum", "hawk", "byreal")
    print(sorted(x for x in projs if any(k in x for k in keys)))


if __name__ == "__main__":
    main()
