"""List Kamino liquidity strategies for SOL-USDC and LST-SOL pairs (address, tokens, TVL, status; no yields).

Used once, before the plan. Usage: python -I probe_kamino.py <metrics.json> <strategies.json>
"""

import json
import sys

LSTS = {"JITOSOL", "MSOL", "JUPSOL", "INF", "BSOL", "HSOL", "BNSOL", "DSOL", "SSOL", "VSOL", "JSOL"}


def main() -> None:
    met = json.load(open(sys.argv[1]))
    allst = {s["address"]: s for s in json.load(open(sys.argv[2]))}
    rows = []
    for m in met:
        a, b = m["tokenA"].upper(), m["tokenB"].upper()
        toks = {a, b}
        if toks == {"SOL", "USDC"} or ("SOL" in toks and toks & LSTS):
            st = allst.get(m["strategy"], {})
            rows.append((a + "-" + b, round(float(m["totalValueLocked"]) / 1e6, 3), m["strategy"], st.get("type"),
                         st.get("status")))
    rows.sort(key=lambda r: -r[1])
    for r in rows:
        print(r)
    types = {}
    for s in allst.values():
        types[(s["type"], s["status"])] = types.get((s["type"], s["status"]), 0) + 1
    print(types)


if __name__ == "__main__":
    main()
