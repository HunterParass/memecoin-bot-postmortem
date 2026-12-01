"""Part F2/F3/F5/F6 checks: are past reward settings, books or payouts public?

Usage: python -I feasibility.py --out <empty scratch folder> --res <repo>/feasibility.json
Reads no price: only reward fields and the answers' shapes are kept.
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import CLOB, DATA, GAMMA, http, save  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--res", required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    res = {}
    # F2a: closed Gamma markets ending in November keep min size and max spread but not the pool?
    closed = []
    for lo, hi in (("2026-11-05", "2026-11-08"), ("2026-11-15", "2026-11-18"), ("2026-11-25", "2026-11-28")):
        r = http(GAMMA + "/markets", {"closed": "true", "end_date_min": lo + "T00:00:00Z",
                                      "end_date_max": hi + "T00:00:00Z", "volume_num_min": 50000, "limit": 10}) or []
        closed += r
    res["F2a_closed_markets_checked"] = len(closed)
    res["F2a_with_clobRewards"] = sum(1 for m in closed if m.get("clobRewards"))
    res["F2a_with_min_size"] = sum(1 for m in closed if m.get("rewardsMinSize"))
    # F2b: the CLOB per-market rewards endpoint on closed markets
    b = []
    for m in closed[:10]:
        r = http(CLOB + "/rewards/markets/" + m["conditionId"])
        rows = (r or {}).get("data") if isinstance(r, dict) else r
        b.append({"type": type(r).__name__, "n": len(rows) if isinstance(rows, list) else None,
                  "configs": [{k: c.get(k) for k in ("start_date", "end_date", "rate_per_day")}
                              for x in (rows or []) if isinstance(x, dict)
                              for c in (x.get("rewards_config") or [])][:3]})
    res["F2b_clob_rewards_on_closed"] = b
    # F2c: an archived copy of the current-rewards listing?
    r = http("https://archive.org/wayback/available", {"url": "clob.polymarket.com/rewards/markets/current"})
    res["F2c_wayback"] = r
    # F5: the activity feed's REWARD type answers without a key (one well-known shape check, no wallet saved)
    r = http(DATA + "/v2/trades", {"limit": 5})
    w = None
    if r and r.get("data"):
        w = r["data"][0].get("proxy_wallet")
    if w:
        act = http(DATA + "/v2/activity", {"user": w, "type": "REWARD", "limit": 5})
        res["F5_activity_reward_public"] = act is not None
        res["F5_activity_fields"] = sorted((act.get("data") or [{}])[0].keys()) if act and act.get("data") else []
        try:
            rb = http(CLOB + "/rebates/current", {"date": "2026-11-30", "maker_address": w}, tries=2)
            res["F6_rebates_current_public"] = "answered without a key (" + type(rb).__name__ + ")"
        except Exception as ex:
            res["F6_rebates_current_public"] = "refused: " + str(ex)[:80]
    # F5b: the per-user earnings endpoint without keys
    try:
        e = http(CLOB + "/rewards/user/total", {"date": "2026-11-30"}, tries=1)
        res["F5b_user_total_without_key"] = "answered" if e is not None else "refused (400/404)"
    except Exception as ex:  # 401/403
        res["F5b_user_total_without_key"] = "refused: " + str(ex)[:80]
    save(a.res, res)
    print(res)


if __name__ == "__main__":
    main()
