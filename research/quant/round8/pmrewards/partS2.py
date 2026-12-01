"""Part S2 (descriptive): daily-temperature markets that closed Nov 27-29, the biggest slice of the paper ceiling.
Trading leg (V2) from creation to the result, against a modelled reward taken from today's pools and competition
for the same city and kind (highest / lowest).

Usage:
  python -I partS2.py select --frame <listing>/frame.json --live <scratch>/live_1_markets.json --out <empty folder>
         --set partS2_set.csv
  python -I fetch_trades.py --set partS2_set.csv --out <empty folder> --start 2026-11-20
  python -I partS2.py score --set partS2_set.csv --trades <folder> --res partS2.json
"""

import argparse
import csv
import datetime as dt
import json
import os
import re
import statistics as st
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import backtest as bt  # noqa: E402
from common import GAMMA, blinded_out, http, load, redact, save  # noqa: E402

SEED = 20261201
N_CITIES = 10
DATES = ("november-27", "november-28", "november-29")
PAT = re.compile(r"^(highest|lowest)-temperature-in-(.+)-on-([a-z]+-\d+)-2026$")


def ts(s):
    s = s.replace(" ", "T")
    if s.endswith("+00"):
        s += ":00"
    return int(dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp())


def cmd_select(a):
    os.makedirs(a.out, exist_ok=True)
    fr = load(a.frame)
    live = {r["condition_id"]: r for r in load(a.live)}
    groups = {}
    for m in fr:
        g = PAT.match(m.get("event_slug") or "")
        if not g:
            continue
        r = live.get(m["condition_id"])
        if not r or "q_central" not in r:
            continue
        q = r["min_size"] * r["q_ps_0.5"]
        share = q / (q + r["q_central"]) if q + r["q_central"] > 0 else 0.0
        groups.setdefault((g.group(1), g.group(2)), []).append((m["rate"], share, m["rate"] * share))
    keys = sorted(groups)
    rng = np.random.default_rng(SEED)
    pick = [keys[i] for i in sorted(rng.choice(len(keys), size=min(N_CITIES, len(keys)), replace=False))]
    rows = []
    for kind, city in pick:
        rew_day = st.median(x[2] for x in groups[(kind, city)])
        for d in DATES:
            slug = f"{kind}-temperature-in-{city}-on-{d}-2026"
            ev = http(GAMMA + "/events", {"slug": slug}) or []
            for e in ev:
                for m in e.get("markets") or []:
                    try:
                        toks = json.loads(m.get("clobTokenIds") or "[]")
                        out = [float(x) for x in json.loads(m.get("outcomePrices") or "[]")]
                    except (ValueError, TypeError):
                        continue
                    text = " | ".join(str(x or "") for x in (m.get("question"), m.get("slug")))
                    if blinded_out(text) or len(toks) != 2 or len(out) != 2 or max(out) < 0.99:
                        continue
                    if not m.get("closedTime") or not m.get("rewardsMinSize") or not m.get("createdAt"):
                        continue
                    if float(m.get("volumeNum") or 0) < 1000:
                        continue
                    rows.append({"condition_id": m["conditionId"], "question": redact(m.get("question")),
                                 "kind": kind, "city": city, "date": d, "min_size": m["rewardsMinSize"],
                                 "max_spread": m["rewardsMaxSpread"], "tick": m.get("orderPriceMinTickSize") or 0.01,
                                 "token_yes": toks[0], "token_no": toks[1], "created": ts(m["createdAt"]),
                                 "closed": ts(m["closedTime"]), "yes_pays": out[0],
                                 "model_reward_per_day": round(rew_day, 4)})
    with open(a.set, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print("cities", pick, "markets", len(rows))


def cmd_score(a):
    with open(a.set) as f:
        mk = list(csv.DictReader(f))
    out = []
    for m in mk:
        p = os.path.join(a.trades, m["condition_id"] + ".json")
        if not os.path.exists(p):
            continue
        prints, _, capped = bt.load_prints(p, m["token_yes"])
        if not prints:
            continue
        start = (int(m["created"]) // 60 + 1) * 60
        end = int(m["closed"])
        S = float(m["min_size"])
        mm = {"v": float(m["max_spread"]), "tick": float(m["tick"] or 0.01), "S": S}
        sim = bt.simulate(mm, prints, start, 0.5, None, 0.0, end=end)
        x_end = float(sim["x"][-1])
        settle = x_end * (float(m["yes_pays"]) - float(sim["marks"][-1]))
        days = (end - start) / bt.DAY
        out.append({"days": days, "fills": int(sim["nfill"].sum()), "trading": float(sim["pnl"].sum()) + settle,
                    "spread": float(sim["spread"].sum()), "reward_model": days * float(m["model_reward_per_day"]),
                    "capital": 4 * S, "capped": capped, "x_end_in_S": x_end / S})
    tr = sum(x["trading"] for x in out)
    rw = sum(x["reward_model"] for x in out)
    cap_days = sum(x["capital"] * x["days"] for x in out)
    res = {"markets": len(out), "market_days": sum(x["days"] for x in out), "fills": sum(x["fills"] for x in out),
           "trading_incl_result": tr, "spread_captured": sum(x["spread"] for x in out),
           "reward_modelled_all_day": rw, "net": tr + rw, "capital_days": cap_days,
           "trading_per_dollar_day": tr / cap_days, "reward_per_dollar_day": rw / cap_days,
           "net_per_dollar_day": (tr + rw) / cap_days,
           "markets_net_positive": sum(1 for x in out if x["trading"] + x["reward_model"] > 0),
           "trading_per_market_median": float(np.median([x["trading"] for x in out])),
           "reward_per_market_median": float(np.median([x["reward_model"] for x in out])),
           "capped_markets": sum(1 for x in out if x["capped"])}
    save(a.res, res)
    print(json.dumps(res, indent=1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["select", "score"])
    ap.add_argument("--frame")
    ap.add_argument("--live")
    ap.add_argument("--out")
    ap.add_argument("--set", required=True)
    ap.add_argument("--trades")
    ap.add_argument("--res")
    a = ap.parse_args()
    cmd_select(a) if a.cmd == "select" else cmd_score(a)


if __name__ == "__main__":
    main()
