"""Part T (descriptive): the markets that carry the $2,000 central upper bound (d = v/2), their trades since Nov 17
(or creation), and the part H simulation with rewards modelled from the snapshot.

Usage:
  python -I partT.py select --live <scratch>/live_1_markets.json --frame <listing>/frame.json --out partT_set.csv
  python -I fetch_trades.py --set partT_set.csv --out <empty folder> --start 2026-11-17
  python -I partT.py score --set partT_set.csv --trades <folder> --live x --res partT.json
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
import snapshot as sn  # noqa: E402
from common import load, save  # noqa: E402

N = 40
START = int(dt.datetime(2026, 11, 17, tzinfo=dt.timezone.utc).timestamp())
SNAP = int(dt.datetime(2026, 12, 1, 4, 9, tzinfo=dt.timezone.utc).timestamp())


def cmd_select(a):
    rows = [r for r in load(a.live) if not r.get("thin") and "q_central" in r]
    fr = {m["condition_id"]: m for m in load(a.frame)}
    al = sn.allocate(rows, 2000, 0.5, "q_central")
    pick = al["all"][:N]
    lv = {r["condition_id"]: r for r in rows}
    with open(a.out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["condition_id", "question", "rate", "min_size", "max_spread", "tick", "token_yes", "token_no",
                    "created_at", "end_date", "alloc_shares", "alloc_per_day", "q_central"])
        for x in pick:
            m = fr[x["condition_id"]]
            t = m["tokens"]
            w.writerow([m["condition_id"], m["question"], m["rate"], m["min_size"], m["max_spread"], m.get("tick"),
                        t[0]["token_id"], t[1]["token_id"], m.get("created_at"), m.get("end_date"),
                        round(x["shares"], 1), round(x["per_day"], 3), round(lv[x["condition_id"]]["q_central"], 3)])
    print("allocation markets", len(al["all"]), "picked", len(pick), "their share of the bound",
          round(sum(x["per_day"] for x in pick) / al["per_day_before_1usd_rule"], 3))


def cmd_score(a):
    with open(a.set) as f:
        mk = list(csv.DictReader(f))
    out = []
    for m in mk:
        p = os.path.join(a.trades, m["condition_id"] + ".json")
        if not os.path.exists(p):
            continue
        prints, _, _ = bt.load_prints(p, m["token_yes"])
        created = int(dt.datetime.fromisoformat(m["created_at"].replace("Z", "+00:00")).timestamp())
        start = max(START, (created // bt.DAY + 1) * bt.DAY)
        if start >= SNAP - bt.DAY:  # a market younger than a day: from its first full minute
            start = (created // 60 + 1) * 60
        S = float(m["min_size"])
        mm = {"v": float(m["max_spread"]), "tick": float(m["tick"] or 0.01), "S": S}
        sim = bt.simulate(mm, prints, start, 0.5, float(m["q_central"]), float(m["rate"]), end=SNAP)
        days = (SNAP - start) / bt.DAY
        out.append({"days": days, "prints": len(prints), "fills": int(sim["nfill"].sum()),
                    "trading": float(sim["pnl"].sum()), "spread": float(sim["spread"].sum()),
                    "reward": float(sim["reward"].sum()), "capital": 4 * S,
                    "quoted_share": float(sim["quoted_min"].sum() / max(1, (SNAP - start) / 60)),
                    "alloc_per_day": float(m["alloc_per_day"]), "end_date": m["end_date"]})
    cap_days = sum(x["capital"] * x["days"] for x in out)
    tr = sum(x["trading"] for x in out)
    rw = sum(x["reward"] for x in out)
    sp = sum(x["spread"] for x in out)
    res = {"markets": len(out), "market_days": sum(x["days"] for x in out), "fills": sum(x["fills"] for x in out),
           "trading_total": tr, "spread_captured": sp, "adverse_and_inventory": tr - sp, "reward_total": rw,
           "net_total": tr + rw, "capital_days": cap_days,
           "net_per_dollar_day": (tr + rw) / cap_days if cap_days else None,
           "reward_per_dollar_day": rw / cap_days if cap_days else None,
           "trading_per_dollar_day": tr / cap_days if cap_days else None,
           "quoted_share_mean": float(np.mean([x["quoted_share"] for x in out])) if out else None,
           "markets_net_positive": sum(1 for x in out if x["trading"] + x["reward"] > 0),
           "per_market": [{k: round(v, 3) if isinstance(v, float) else v for k, v in x.items()} for x in out]}
    save(a.res, res)
    print(json.dumps({k: v for k, v in res.items() if k != "per_market"}, indent=1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["select", "score"])
    ap.add_argument("--live", required=True)
    ap.add_argument("--frame")
    ap.add_argument("--out")
    ap.add_argument("--set")
    ap.add_argument("--trades")
    ap.add_argument("--res")
    a = ap.parse_args()
    cmd_select(a) if a.cmd == "select" else cmd_score(a)


if __name__ == "__main__":
    main()
