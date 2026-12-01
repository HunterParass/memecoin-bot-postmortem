"""Live sample of what a loop's swaps cost now (PLAN.md, costs): Jupiter quotes SOL -> LST (opening: the borrowed
SOL is swapped into the LST) and LST -> SOL (closing: LST is sold to repay the SOL debt), at the sizes a 10-20 SOL
loop swaps (10, 20, 40, 100 SOL), against each pool's on-chain value. Cost of a swap = 1 - (value received) /
(value paid), everything at pool value: the fee, the slippage and the DEX price's gap to the value, in one number.

  python -I research/quant/round8/multiply/live.py --raw <scratch>/r8multiply/live --sweeps 3 --every 240
  python -I research/quant/round8/multiply/live.py --summarise <scratch>/r8multiply/live --out live_costs.json
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))      # -I drops the script's folder; add it back
from common import JUP_QUOTE, LSTS, SOL, Client, values_now  # noqa: E402

SIZES = (10, 20, 40, 100)


def quote(c: Client, a: str, b: str, amount: int) -> dict:
    r = c.get(JUP_QUOTE, params={"inputMint": a, "outputMint": b, "amount": str(amount), "slippageBps": 50})
    if r.status_code != 200:
        return {"err": r.status_code}
    q = r.json()
    return {"in": int(q["inAmount"]), "out": int(q["outAmount"]),
            "route": [p["swapInfo"].get("label") for p in q.get("routePlan", [])]}


def sweep(jup: Client, rpc: Client) -> dict:
    v = values_now(rpc)
    rec = {"t": time.time(), "slot": v["slot"], "value": v["value"], "q": []}
    for size in SIZES:
        for n in ("JitoSOL", "jupSOL", "mSOL"):
            rec["q"].append({"size": size, "a": "SOL", "b": n, **quote(jup, SOL, LSTS[n][0], int(size * 1e9))})
            amt = int(size / v["value"][n] * 1e9)
            rec["q"].append({"size": size, "a": n, "b": "SOL", **quote(jup, LSTS[n][0], SOL, amt)})
    return rec


def cost(q: dict, val: dict) -> float | None:
    if "out" not in q:
        return None
    va = 1.0 if q["a"] == "SOL" else val[q["a"]]
    vb = 1.0 if q["b"] == "SOL" else val[q["b"]]
    return 1 - (q["out"] * vb) / (q["in"] * va)


def summarise(raw: Path, out: Path) -> None:
    recs = [json.loads(line) for f in sorted(raw.glob("live_*.jsonl")) for line in f.open()]
    by: dict[str, list[float]] = {}
    routes: dict[str, set] = {}
    for rec in recs:
        for q in rec["q"]:
            c = cost(q, rec["value"])
            if c is not None:
                k = f"{q['a']}->{q['b']}@{q['size']}"
                by.setdefault(k, []).append(c * 1e4)
                routes.setdefault(k, set()).update(x for x in q["route"] if x)
    res = {"sweeps": len(recs), "first_utc": time.strftime("%Y-%m-%d %H:%M", time.gmtime(recs[0]["t"])),
           "last_utc": time.strftime("%Y-%m-%d %H:%M", time.gmtime(recs[-1]["t"])),
           "note": "cost in bps of the value paid, at pool value; negative = received more value than paid",
           "cost_bps_median": {k: round(statistics.median(x), 2) for k, x in sorted(by.items())},
           "cost_bps_max": {k: round(max(x), 2) for k, x in sorted(by.items())},
           "routes": {k: sorted(v) for k, v in sorted(routes.items())}}
    out.write_text(json.dumps(res, indent=1))
    for k in res["cost_bps_median"]:
        print(f"{k:22s} median {res['cost_bps_median'][k]:7.2f} bps  max {res['cost_bps_max'][k]:7.2f}  "
              f"{','.join(res['routes'][k])[:70]}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw")
    ap.add_argument("--sweeps", type=int, default=3)
    ap.add_argument("--every", type=int, default=240)
    ap.add_argument("--summarise")
    ap.add_argument("--out")
    a = ap.parse_args()
    if a.summarise:
        summarise(Path(a.summarise), Path(a.out))
        return
    raw = Path(a.raw)
    raw.mkdir(parents=True, exist_ok=True)
    jup, rpc = Client(gap=1.2), Client(gap=1.2)
    f = raw / f"live_{int(time.time())}.jsonl"
    for i in range(a.sweeps):
        t0 = time.time()
        rec = sweep(jup, rpc)
        with f.open("a") as fh:
            fh.write(json.dumps(rec) + "\n")
        print(f"sweep {i + 1}: {len(rec['q'])} quotes, {sum('out' in q for q in rec['q'])} ok", flush=True)
        if i + 1 < a.sweeps:
            time.sleep(max(0, a.every - (time.time() - t0)))


if __name__ == "__main__":
    main()
