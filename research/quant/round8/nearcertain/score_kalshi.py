"""Kalshi cross-check (PLAN.md section 9): the same rules and calibration on Kalshi trades; descriptive, no bar.

    python -I score_kalshi.py --data <scratch> --out results_kalshi.json --choice fit_choice.json

<scratch> holds kalshi/ (sample.jsonl, markets_sealed.jsonl, trades.jsonl) and treasury/bills_*.csv.
"""
import argparse
import json
import os
import sys
from collections import defaultdict

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import SEED, SPLIT, TEST_END, kalshi_fee, ts  # noqa: E402
from score import BUCKETS, CATS, RULES, load_tbill, market_entries, summary, tbill_at, wilson  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--choice", default=None)
    a = ap.parse_args()
    rng = np.random.default_rng(SEED)
    K = os.path.join(a.data, "kalshi")
    sample = {json.loads(x)["ticker"]: json.loads(x) for x in open(os.path.join(K, "sample.jsonl"))}
    sealed = {json.loads(x)["ticker"]: json.loads(x) for x in open(os.path.join(K, "markets_sealed.jsonl"))}
    tb = load_tbill(a.data)
    stats = defaultdict(int)
    per = {"fit": defaultdict(list), "test": defaultdict(list)}
    cal = {"fit": {1: [], 7: []}, "test": {1: [], 7: []}}
    for line in open(os.path.join(K, "trades.jsonl")):
        x = json.loads(line)
        m = sample[x["ticker"]]
        res = (sealed.get(x["ticker"]) or {}).get("result")
        if res not in ("yes", "no"):
            stats["no yes/no result"] += 1
            continue
        pay = [1.0, 0.0] if res == "yes" else [0.0, 1.0]
        end = ts(m.get("settlement_ts")) or ts(m.get("close_time"))
        period = "fit" if end < SPLIT else ("test" if end < TEST_END else None)
        if period is None:
            continue
        mult = float(m.get("fee_multiplier") or 1.0)
        tr = []
        for t, side, yp, cnt in x["trades"]:
            if t is None or side not in ("yes", "no"):
                continue
            k = 0 if side == "yes" else 1
            p = yp if k == 0 else round(1 - yp, 4)
            if cnt * p >= 10:
                tr.append([t, k, p, cnt])
        tr.sort()

        def fee(p, t, mult=mult):
            return kalshi_fee(p, mult)

        mm = {"S": x["S"], "closed": end, "payout": pay, "fee": fee, "complete": {1: True, 7: True}}
        got, cl = market_entries(mm, tr, RULES)
        for name, e in got.items():
            e.update({"id": x["ticker"], "cat": m["cat"], "y": tbill_at(tb, e["t"]), "w": 1.0, "disputed": False,
                      "question": (m.get("title") or "") + " " + (m.get("yes_sub_title") or ""), "event": "",
                      "outcome": "Yes" if e["k"] == 0 else "No"})
            per[period][name].append(e)
        for N in (1, 7):
            for b, p, py in cl[N]:
                cal[period][N].append((b, m["cat"], p, py))
        stats[period] += 1
    out = {"markets": dict(stats)}
    choice = json.load(open(a.choice)) if a.choice else None
    for period in ("fit", "test"):
        E = per[period]
        if choice:
            E["V5"] = [e for e in E[choice["headline"]] if e["cat"] == choice["v5_category"]]
        r = {"variants": {}, "calibration": {}}
        for name in sorted(E):
            v = {"all": summary(E[name], tb, rng)}
            for c in CATS:
                v[c] = summary([e for e in E[name] if e["cat"] == c], tb, rng, extra=False)
            v["slip_0.5c"] = summary([dict(e, r=e["slip_r"]) for e in E[name]], tb, rng, extra=False)
            v["days_plus_1"] = summary([dict(e, d=e["d"] + 1) for e in E[name]], tb, rng, extra=False)
            slow = [dict(e, r=e["slow"][0], d=e["slow"][1], t=e["slow"][2]) for e in E[name] if e["slow"]]
            v["slow_15min"] = summary(slow, tb, rng, extra=False)
            v["slow_15min"]["missed"] = len(E[name]) - len(slow)
            oth = [e["other"] for e in E[name] if e["other"] is not None]
            v["other_side"] = {"n": len(oth), "mean_r": float(np.mean(oth)) if oth else None,
                               "won": int(sum(1 for o in oth if o > 0))}
            v["no_fee_mean_r"] = float(np.mean([e["pay"] / e["p"] - 1 for e in E[name]])) if E[name] else None
            v["upsets"] = []
            r["variants"][name] = v
        for N in (1, 7):
            tab = {}
            for b, (lo, hi) in enumerate(BUCKETS):
                for c in ["all"] + CATS:
                    rows = [z for z in cal[period][N] if z[0] == b and (c == "all" or z[1] == c)]
                    if rows:
                        n, won = len(rows), sum(1 for z in rows if z[3] >= 0.999)
                        wl, wh = wilson(won, n)
                        tab[f"{lo:.2f}-{hi:.2f}|{c}"] = {"n": n, "mean_price": float(np.mean([z[2] for z in rows])),
                                                         "mean_payout": won / n, "won": won, "lost": n - won,
                                                         "win_lo95": wl, "win_hi95": wh}
            r["calibration"][f"{N}d"] = tab
        out[period] = r
    json.dump(out, open(a.out, "w"), indent=1)
    print(out["markets"])
    for period in ("fit", "test"):
        for name, v in out[period]["variants"].items():
            s = v["all"]
            if s.get("n"):
                print(period, name, s["n"], "win", round(s["win_rate"], 4), "mean_r", round(s["mean_r"], 4),
                      "E", round(s["E"], 3), "P", s.get("P_trade"))


if __name__ == "__main__":
    main()
