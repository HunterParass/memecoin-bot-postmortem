"""Live sample of what switching between the big LSTs costs now (PLAN.md section 4): Jupiter quotes against each
token's on-chain value. Cost of a swap A -> B = 1 - (B received x value of B) / (A paid x value of A): the fee, the
slippage and the gap between the two tokens' DEX prices and their values, all in one number.

  python -I research/quant/round8/stakeroute/live.py --raw <scratch>/r8stakeroute/live --sweeps 3 --every 300
  python -I research/quant/round8/stakeroute/live.py --summarise <scratch>/r8stakeroute/live --out live_costs.json
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))      # -I drops the script's folder; add it back
from common import BIG4, JUP_QUOTE, LSTS, SOL, Client, values_now  # noqa: E402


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
    val = v["value"]
    for size in (10, 20):
        for a in BIG4:
            amt_a = int(size / val[a] * 1e9)              # tokens of A worth `size` SOL at value
            for b in BIG4:
                if a == b:
                    continue
                q = quote(jup, LSTS[a][0], LSTS[b][0], amt_a)
                rec["q"].append({"size": size, "a": a, "b": b, **q})
            if size == 10:
                q = quote(jup, LSTS[a][0], SOL, amt_a)
                rec["q"].append({"size": size, "a": a, "b": "SOL", **q})
                q = quote(jup, SOL, LSTS[a][0], int(size * 1e9))
                rec["q"].append({"size": size, "a": "SOL", "b": a, **q})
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
                routes.setdefault(k, set()).update(q["route"])
    def is_lst_pair(k: str) -> bool:
        a, rest = k.split("->")
        b, size = rest.split("@")
        return "SOL" not in (a, b) and size == "10"

    lst_pairs = [statistics.median(x) for k, x in by.items() if is_lst_pair(k)]
    res = {"sweeps": len(recs), "first_utc": time.strftime("%Y-%m-%d %H:%M", time.gmtime(recs[0]["t"])),
           "last_utc": time.strftime("%Y-%m-%d %H:%M", time.gmtime(recs[-1]["t"])),
           "cost_bps_median": {k: round(statistics.median(x), 2) for k, x in sorted(by.items())},
           "cost_bps_max": {k: round(max(x), 2) for k, x in sorted(by.items())},
           "routes": {k: sorted(v) for k, v in sorted(routes.items())},
           "lst_to_lst_10sol_median_of_pair_medians_bps": round(statistics.median(lst_pairs), 2),
           "lst_to_lst_10sol_worst_pair_median_bps": round(max(lst_pairs), 2)}
    out.write_text(json.dumps(res, indent=1))
    print(json.dumps({k: res[k] for k in ("sweeps", "lst_to_lst_10sol_median_of_pair_medians_bps",
                                          "lst_to_lst_10sol_worst_pair_median_bps")}))
    for k, x in res["cost_bps_median"].items():
        print(f"{k:24s} median {x:7.2f} bps  max {res['cost_bps_max'][k]:7.2f}  {','.join(res['routes'][k])[:60]}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw")
    ap.add_argument("--sweeps", type=int, default=3)
    ap.add_argument("--every", type=float, default=300)
    ap.add_argument("--summarise")
    ap.add_argument("--out", default="live_costs.json")
    a = ap.parse_args()
    if a.summarise:
        summarise(Path(a.summarise), Path(a.out))
        return
    raw = Path(a.raw)
    raw.mkdir(parents=True, exist_ok=True)
    path = raw / f"live_{time.strftime('%Y%m%d_%H%M', time.gmtime())}.jsonl"
    jup, rpc = Client(gap=1.15, timeout=20), Client(gap=1.1)
    for i in range(a.sweeps):
        t = time.time()
        rec = sweep(jup, rpc)
        with path.open("a") as f:
            f.write(json.dumps(rec, separators=(",", ":")) + "\n")
        errs = sum("err" in q for q in rec["q"])
        print(f"{time.strftime('%H:%M:%S', time.gmtime())} sweep {i + 1}: {time.time() - t:.0f} s, {errs} errors",
              flush=True)
        if i + 1 < a.sweeps:
            time.sleep(max(0, a.every - (time.time() - t)))


if __name__ == "__main__":
    main()
