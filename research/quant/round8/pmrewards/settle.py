"""Part S (descriptive): the trading leg on 20 markets that closed in November, inventory paid at the result.

Usage:
  python -I settle.py list  --out <empty scratch folder> --set <repo>/settle_set.csv
  python -I settle.py score --set <repo>/settle_set.csv --trades <trades folder> --variant V2 --res <repo>/settle.json
"""

import argparse
import csv
import datetime as dt
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import backtest as bt  # noqa: E402
from common import GAMMA, blinded_out, http, redact, save  # noqa: E402

SEED = 20261201
N = 20


def parse_ts(s):
    s = s.replace(" ", "T").replace("+00", "+00:00") if s and "+00:" not in s else s
    return int(dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp())


def cmd_list(a):
    os.makedirs(a.out, exist_ok=True)
    rows, seen = [], set()
    cache = os.path.join(a.out, "closed_rows.json")
    if os.path.exists(cache):
        rows = json.load(open(cache))
    else:
        # one end-day at a time: Gamma refuses offsets beyond ~2,000
        for k in range(30):
            d0 = dt.datetime(2026, 11, 1, tzinfo=dt.timezone.utc) + dt.timedelta(days=k)
            off = 0
            while True:
                try:
                    r = http(GAMMA + "/markets", {"closed": "true", "end_date_min": d0.strftime("%Y-%m-%dT%H:%M:%SZ"),
                                                  "end_date_max": (d0 + dt.timedelta(days=1)).strftime(
                                                      "%Y-%m-%dT%H:%M:%SZ"),
                                                  "volume_num_min": 100000, "limit": 100, "offset": off}) or []
                except Exception:
                    break
                for m in r:
                    if m["conditionId"] not in seen:
                        seen.add(m["conditionId"])
                        rows.append(m)
                if len(r) < 100:
                    break
                off += 100
            print("closed", d0.date(), len(rows), flush=True)
        with open(cache, "w") as f:
            json.dump(rows, f)
    keep = []
    for m in rows:
        ev = (m.get("events") or [{}])[0]
        tags = [t.get("label") for t in (ev.get("tags") or []) if isinstance(t, dict)]
        text = " | ".join(str(x or "") for x in (m.get("question"), m.get("slug"), ev.get("title"), ev.get("slug")))
        if blinded_out(text, tags):
            continue
        try:
            toks = json.loads(m.get("clobTokenIds") or "[]")
            out = [float(x) for x in json.loads(m.get("outcomePrices") or "[]")]
        except (ValueError, TypeError):
            continue
        if len(toks) != 2 or len(out) != 2 or not m.get("rewardsMinSize") or not m.get("rewardsMaxSpread"):
            continue
        if not m.get("closedTime") or not m.get("enableOrderBook"):
            continue
        if max(out) < 0.99:  # not a clean result (50-50 or not yet final)
            continue
        keep.append({"condition_id": m["conditionId"], "question": redact(m.get("question")),
                     "min_size": m["rewardsMinSize"], "max_spread": m["rewardsMaxSpread"],
                     "tick": m.get("orderPriceMinTickSize") or 0.01, "token_yes": toks[0], "token_no": toks[1],
                     "closed": parse_ts(m["closedTime"]), "yes_pays": out[0],
                     "sports": bool(m.get("sportsMarketType") or m.get("gameStartTime"))})
    rng = np.random.default_rng(SEED)
    keep.sort(key=lambda x: x["condition_id"])
    pick = [keep[i] for i in sorted(rng.choice(len(keep), size=min(N, len(keep)), replace=False))]
    with open(a.set, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(pick[0].keys()))
        w.writeheader()
        w.writerows(pick)
    print("closed listed", len(rows), "eligible after blinding", len(keep), "picked", len(pick),
          "sports", sum(x["sports"] for x in pick))


def cmd_score(a):
    frac = bt.VARIANTS[a.variant]
    with open(a.set) as f:
        mk = list(csv.DictReader(f))
    out = []
    for m in mk:
        p = os.path.join(a.trades, m["condition_id"] + ".json")
        if not os.path.exists(p):
            continue
        prints, _, _ = bt.load_prints(p, m["token_yes"])
        if not prints:
            continue
        end = int(m["closed"])
        last_print = max(z[0] for z in prints if z[0] < end) if any(z[0] < end for z in prints) else None
        if last_print is None:
            continue
        start = max((end - 30 * bt.DAY), (prints[0][0] // 60) * 60)
        S = float(m["min_size"])
        mm = {"v": float(m["max_spread"]), "tick": float(m["tick"] or 0.01), "S": S}
        sim = bt.simulate(mm, prints, start, frac, None, 0.0, end=end)
        x_end = float(sim["x"][-1])
        last_mark = float(sim["marks"][-1])
        trading = float(sim["pnl"].sum())
        settle_adj = x_end * (float(m["yes_pays"]) - last_mark)
        out.append({"days": len(sim["days"]), "fills": int(sim["nfill"].sum()), "trading_to_last_mark": trading,
                    "settlement_effect": settle_adj, "total": trading + settle_adj, "capital": 4 * S,
                    "x_end_in_S": x_end / S, "sports": m["sports"] in ("True", True),
                    "spread_captured": float(sim["spread"].sum())})
    tot = sum(x["total"] for x in out)
    cap_days = sum(x["capital"] * x["days"] for x in out)
    res = {"variant": a.variant, "markets": len(out), "fills": sum(x["fills"] for x in out),
           "trading_to_last_mark": sum(x["trading_to_last_mark"] for x in out),
           "settlement_effect": sum(x["settlement_effect"] for x in out),
           "spread_captured": sum(x["spread_captured"] for x in out),
           "total": tot, "per_dollar_day": tot / cap_days if cap_days else None,
           "held_inventory_at_close": sum(1 for x in out if abs(x["x_end_in_S"]) > 0),
           "per_market": [{k: (round(v, 3) if isinstance(v, float) else v) for k, v in x.items()} for x in out]}
    save(a.res, res)
    print(json.dumps({k: v for k, v in res.items() if k != "per_market"}, indent=1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["list", "score"])
    ap.add_argument("--out")
    ap.add_argument("--set", required=True)
    ap.add_argument("--trades")
    ap.add_argument("--variant", default="V2")
    ap.add_argument("--res")
    a = ap.parse_args()
    cmd_list(a) if a.cmd == "list" else cmd_score(a)


if __name__ == "__main__":
    main()
