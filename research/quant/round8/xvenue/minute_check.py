"""The minute check (PLAN.md section 9): were hourly gaps there at the same minute, and how long did they last?

    python -I minute_check.py jobs --results results_fit.json --out <scratch>/minute_jobs.jsonl
        up to 100 random episodes (seed 20261130): a 1-minute window from 1 hour before to 1 hour after the
        episode's first hour, for both venues (then run fetch_prices.py --minute on the jobs).
    python -I minute_check.py read --data <scratch> --results results_fit.json --out minute_check.json
"""
import argparse
import csv
import json
import os
import random
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import HOUR, SEED  # noqa: E402
from score import best_dir, gaps, half_spread_table, load_fee_changes, load_tbill, observations  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def jobs(a):
    res = json.load(open(a.results))
    pairs = {r["pair"]: r for r in csv.DictReader(open(os.path.join(HERE, "pairs.csv")))}
    starts = res.get("episode_starts") or []
    rng = random.Random(SEED)
    idx = list(range(len(starts)))
    rng.shuffle(idx)
    out = []
    for i in idx[:100]:
        pair, h0 = starts[i][0], starts[i][1]
        r = pairs[pair]
        out.append({"key": f"{pair}@{int(h0)}", "pair": pair, "k_ticker": r["k_ticker"], "k_series": r["k_series"],
                    "k_source": r["k_source"], "p_token": r["p_token"], "w0": int(h0 - HOUR), "w1": int(h0 + HOUR),
                    "h0": int(h0)})
    with open(a.out, "w") as f:
        for j in out:
            f.write(json.dumps(j) + "\n")
    print("minute jobs", len(out))


def fill(candles, points):
    """Kalshi's 1-minute candles come only for minutes with activity: carry the last bid and ask forward to every
    Polymarket minute (a quote stands until it changes), for at most an hour."""
    if not candles or not points:
        return candles
    cs = sorted(candles, key=lambda c: c[0])
    out, j = [], -1
    for t, _ in points:
        t = int(t) - int(t) % 60
        while j + 1 < len(cs) and cs[j + 1][0] <= t:
            j += 1
        if j >= 0 and t - cs[j][0] <= HOUR:
            out.append([t, cs[j][1], cs[j][2], cs[j][3], cs[j][4]])
    return out


def read(a):
    pairs = {r["pair"]: r for r in csv.DictReader(open(os.path.join(HERE, "pairs.csv")))}
    ctx = {"tb": load_tbill(a.data), "fee_changes": load_fee_changes(a.data)}
    ctx["hs"], _ = half_spread_table(a.data)
    kc = {json.loads(x)["key"]: json.loads(x)["candles"] for x in open(os.path.join(a.data, "minute", "kalshi.jsonl"))}
    pp = {json.loads(x)["key"]: json.loads(x)["points"] for x in open(os.path.join(a.data, "minute", "poly.jsonl"))}
    rows = []
    for key in kc:
        pair, h0 = key.split("@")
        h0 = int(h0)
        obs = observations(fill(kc[key], pp.get(key)), pp.get(key), h0 - HOUR, h0 + HOUR, tol=30, quality=False)
        if obs is None:
            rows.append({"key": key, "minutes": 0})
            continue
        gA, gB, cA, cB, D, y, pA, pB = gaps(pairs[pair], obs, ctx)
        g, c, dr = best_dir(gA, gB, cA, cB)
        H = obs[0]
        on = np.nan_to_num(g, nan=-9) >= 0.01
        at = [i for i in range(len(H)) if abs(H[i] - h0) <= 60]
        lasted = 0
        if at and on[at[0]]:
            i = at[0]
            while i < len(H) and on[i] and (i == at[0] or H[i] - H[i - 1] <= 120):
                lasted += 1
                i += 1
        rows.append({"key": key, "minutes": int(len(H)), "gap_at_hour": bool(at and on[at[0]]),
                     "minutes_lasted_after": lasted, "share_minutes_with_gap": float(on.mean())})
    seen = [r for r in rows if r["minutes"] > 0 and "gap_at_hour" in r]
    res = {"episodes_checked": len(rows), "with_minute_data": len(seen),
           "gap_also_at_minute": int(sum(r["gap_at_hour"] for r in seen)),
           "lasted_minutes_median": float(np.median([r["minutes_lasted_after"] for r in seen if r["gap_at_hour"]]))
           if any(r["gap_at_hour"] for r in seen) else None, "rows": rows}
    json.dump(res, open(a.out, "w"), indent=1)
    print({k: v for k, v in res.items() if k != "rows"})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["jobs", "read"])
    ap.add_argument("--results")
    ap.add_argument("--data")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    {"jobs": jobs, "read": read}[a.mode](a)


if __name__ == "__main__":
    main()
