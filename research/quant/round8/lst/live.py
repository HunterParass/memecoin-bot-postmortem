"""The live sample (sample.py) summarised: today's discounts at 10 and 20 SOL, what buying and redeeming would earn
(delayed and instant), the JitoSOL-holder's version, and how far DefiLlama's price is from a real quote.

  python -I research/quant/round8/lst/live.py --jsonl <scratch>/r8lst/live/live_*.jsonl \
      [--table <scratch>/r8lst/table/hourly.npz]
Writes live_results.json.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))      # -I drops the script's folder; add it back
from common import LSTS  # noqa: E402
from sim import FEE, LOCK_H, NET_RT  # noqa: E402

FEE = {**FEE, "INF": None}
LOCK_COST = 0.055 * LOCK_H / 8760          # the JitoSOL yield given up while the stake unstakes (PLAN section 4)


def value(rec: dict, n: str) -> float | None:
    if n == "mSOL":
        return rec.get("msol_price")
    if n == "INF":
        return rec.get("inf_value")
    p = rec.get("pools", {}).get(n)
    return p["lamports"] / p["supply"] if p else None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--jsonl", nargs="+", required=True)
    ap.add_argument("--table")
    a = ap.parse_args()
    recs = [json.loads(x) for f in a.jsonl for x in open(f)]
    recs = [r for r in recs if "pools" in r]
    m = defaultdict(lambda: defaultdict(list))
    routes = defaultdict(lambda: defaultdict(int))
    for r in recs:
        vj = value(r, "JitoSOL")
        sol_usd = r["llama"].get("coingecko:solana", {}).get("price")
        for n, q in r["q"].items():
            v = value(r, n)
            b10, b20 = q.get("buy10", {}), q.get("buy20", {})
            if not v or "out" not in b10:
                continue
            ask10 = b10["in"] / b10["out"]
            m[n]["disc10"].append(1 - ask10 / v)
            if "out" in b20:
                m[n]["disc20"].append(1 - (b20["in"] / b20["out"]) / v)
            routes[n]["+".join(b10.get("route", []))] += 1
            s10, i10 = q.get("sell10", {}), q.get("inst10", {})
            if "out" in s10:
                bid10 = s10["out"] / s10["in"]
                m[n]["bid_disc10"].append(1 - bid10 / v)
                m[n]["rt_best"].append(s10["out"] / b10["in"] - 1 - NET_RT)
                m[n]["llama_err"].append(np.nan if not sol_usd else
                                         (r["llama"].get(f"solana:{LSTS[n][0]}", {}).get("price", np.nan) / sol_usd)
                                         / ((ask10 + bid10) / 2) - 1)
            if "out" in i10:
                m[n]["inst_cost"].append(1 - (i10["out"] / i10["in"]) / v)
                m[n]["rt_instant"].append(i10["out"] / b10["in"] - 1 - NET_RT)
            if FEE.get(n) is not None:
                m[n]["delayed_gain_sol"].append(b10["out"] * v * (1 - FEE[n]) / b10["in"] - 1 - NET_RT - LOCK_COST)
            j = q.get("j2x10", {})
            if "out" in j and vj and FEE.get(n) is not None:
                m[n]["delayed_gain_jito"].append(j["out"] * v * (1 - FEE[n]) / (j["in"] * vj) - 1 - NET_RT - LOCK_COST)
                m[n]["rel_disc_vs_jito"].append(1 - (j["in"] * vj) / (j["out"] * v))
    t0 = dt.datetime.fromtimestamp(recs[0]["t"], dt.timezone.utc).strftime("%Y-%m-%d %H:%M")
    t1 = dt.datetime.fromtimestamp(recs[-1]["t"], dt.timezone.utc).strftime("%Y-%m-%d %H:%M")
    out = {"sweeps": len(recs), "from_utc": t0, "to_utc": t1, "per_lst": {}}
    print(f"{len(recs)} sweeps, {t0} to {t1} UTC; bps; median [min, max] over sweeps")
    for n in LSTS:
        if n not in m:
            continue
        row = {}
        for k, v in m[n].items():
            x = np.array(v, float)
            x = x[np.isfinite(x)]
            if len(x):
                row[k] = {"median": float(np.median(x) * 1e4), "min": float(x.min() * 1e4),
                          "max": float(x.max() * 1e4), "share_positive": float((x > 0).mean()), "n": len(x)}
        row["fee_bps"] = FEE[n] * 1e4 if FEE.get(n) is not None else None
        row["buy_routes"] = dict(routes[n])
        out["per_lst"][n] = row

        def f(k):
            z = row.get(k)
            return f"{z['median']:+6.1f} [{z['min']:+6.1f},{z['max']:+6.1f}]" if z else " " * 24
        print(f"{n:8s} disc10 {f('disc10')} disc20 {f('disc20')} delayed(SOL) {f('delayed_gain_sol')} "
              f"delayed(JitoSOL) {f('delayed_gain_jito')} instant rt {f('rt_instant')} best rt {f('rt_best')} "
              f"llama err {f('llama_err')}")
    if a.table:
        npz = np.load(a.table)
        last = {}
        for n in LSTS:
            if f"V_{n}" in npz.files:
                v = npz[f"V_{n}"]
                ok = np.isfinite(v)
                if ok.any():
                    last[n] = (int(npz["hours"][ok][-1]), float(v[ok][-1]))
        cmp_ = {}
        r = recs[0]
        for n, (h, v) in last.items():
            lv = value(r, n)
            if lv:
                cmp_[n] = {"history_last_hour_utc": dt.datetime.fromtimestamp(h * 3600, dt.timezone.utc)
                           .strftime("%Y-%m-%d %H:00"), "gap_bps": (v / lv - 1) * 1e4}
        out["history_value_vs_live_value"] = cmp_
        print("history V (last hour) vs live V (first sweep), bps:",
              {k: round(x["gap_bps"], 1) for k, x in cmp_.items()})
    (HERE / "live_results.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
