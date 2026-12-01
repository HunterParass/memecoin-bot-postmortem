"""Part W (descriptive): what real makers on the fixed set were paid in November (REWARD and MAKER_REBATE rows).

Usage: python -I wallets.py --makers <makers folder> --out <empty scratch folder> --res <repo>/wallets.json
Addresses stay in the scratch folder; only totals and percentiles are written to --res.
"""

import argparse
import datetime as dt
import glob
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import DATA, http, load, save  # noqa: E402

N = 100
SEED = 20261201
NOV0 = int(dt.datetime(2026, 11, 1, tzinfo=dt.timezone.utc).timestamp())
DEC0 = int(dt.datetime(2026, 12, 1, tzinfo=dt.timezone.utc).timestamp())


def rows_for(w, types):
    out, cur = [], None
    for _ in range(10):
        p = {"user": w, "type": types, "limit": 1000}
        if cur:
            p["cursor"] = cur
        r = http(DATA + "/v2/activity", p)
        if not r:
            break
        d = r.get("data") or []
        out += [{"t": x.get("timestamp"), "type": x.get("type"), "usdc": x.get("usdc_size"),
                 "cid": x.get("condition_id")} for x in d]
        cur = (r.get("pagination") or {}).get("next_cursor")
        if not d or not cur or d[-1].get("timestamp", 0) < NOV0:
            break
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--makers", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--res", required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    allm = set()
    for p in glob.glob(os.path.join(a.makers, "*.json")):
        allm |= set(load(p)["makers"])
    allm = sorted(allm)
    rng = np.random.default_rng(SEED)
    pick = [allm[i] for i in rng.choice(len(allm), size=min(N, len(allm)), replace=False)]
    cache = os.path.join(a.out, "activity.json")
    got = load(cache) if os.path.exists(cache) else {}
    for i, w in enumerate(pick):
        if w in got:
            continue
        got[w] = rows_for(w, "REWARD,MAKER_REBATE")
        if i % 10 == 0:
            save(cache, got)
            print("wallets", i, flush=True)
    save(cache, got)
    per = []
    for w in pick:
        rows = [x for x in got[w] if x["t"] and NOV0 <= x["t"] < DEC0]
        rew = sum(float(x["usdc"] or 0) for x in rows if x["type"] == "REWARD")
        reb = sum(float(x["usdc"] or 0) for x in rows if x["type"] == "MAKER_REBATE")
        days = len({x["t"] // 86400 for x in rows if x["type"] == "REWARD"})
        mk = len({x["cid"] for x in rows if x["type"] == "REWARD" and x["cid"]})
        per.append((rew, reb, days, mk))
    rew = np.array([x[0] for x in per])
    reb = np.array([x[1] for x in per])
    res = {"makers_found": len(allm), "sampled": len(pick),
           "share_with_any_reward_in_nov": float(np.mean(rew > 0)),
           "share_with_any_rebate_in_nov": float(np.mean(reb > 0)),
           "nov_reward_per_day_percentiles": {q: float(np.percentile(rew / 30, q)) for q in (25, 50, 75, 90, 99)},
           "nov_reward_per_day_mean": float(np.mean(rew / 30)),
           "nov_reward_total_sample": float(rew.sum()),
           "top10pct_share_of_sample_rewards": float(np.sort(rew)[::-1][:max(1, len(rew) // 10)].sum() / rew.sum())
           if rew.sum() > 0 else None,
           "nov_rebate_total_sample": float(reb.sum()),
           "median_reward_days_among_earners": float(np.median([x[2] for x in per if x[0] > 0])) if (rew > 0).any()
           else None,
           "reward_rows_with_market_id_share": float(np.mean([1 if x["cid"] else 0 for w in pick for x in got[w]
                                                              if x["type"] == "REWARD"])) if any(
               x["type"] == "REWARD" for w in pick for x in got[w]) else None}
    save(a.res, res)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
