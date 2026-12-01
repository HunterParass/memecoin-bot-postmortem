"""Synthetic check of score.py: fake markets whose prices are fair by construction must not pass the bar.

    python -I selftest.py --out <empty scratch folder> --treasury <scratch>/treasury [--edge 0.0]

Each fake market gets taker BUY trades whose prices drift to the leader's band; the leader wins with probability
equal to its price (plus --edge). Writes the inputs score.py expects, then runs it for the fit period.
"""
import argparse
import json
import os
import random
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DAY = 86400.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--treasury", required=True)
    ap.add_argument("--n", type=int, default=3000)
    ap.add_argument("--edge", type=float, default=0.0)
    a = ap.parse_args()
    rnd = random.Random(1)
    os.makedirs(os.path.join(a.out, "poly_list"), exist_ok=True)
    os.makedirs(os.path.join(a.out, "trades_fit"), exist_ok=True)
    shutil.copytree(a.treasury, os.path.join(a.out, "treasury"), dirs_exist_ok=True)
    t0 = 1704067200.0  # 2024-01-01
    with open(os.path.join(a.out, "poly_list", "markets_2024-01.jsonl"), "w") as f, \
            open(os.path.join(a.out, "poly_list", "sealed_outcomes.jsonl"), "w") as g, \
            open(os.path.join(a.out, "sample_fit.jsonl"), "w") as h, \
            open(os.path.join(a.out, "trades_fit", "trades.jsonl"), "w") as tr:
        counts = {}
        for i in range(a.n):
            S = t0 + rnd.random() * 690 * DAY
            closed = S + rnd.random() * 2 * DAY
            cat = rnd.choice(["sports", "politics", "other"])
            k = rnd.randint(0, 1)
            trades, t = [], S - 8 * DAY
            p = 0.6 + 0.3 * rnd.random()
            band_p = None
            while t < closed - 600:
                t += rnd.expovariate(1 / 3000)
                p = min(0.999, max(0.5, p + rnd.gauss(0.004, 0.01)))
                trades.append([int(t), k, round(p, 3), 50.0])
                if band_p is None and t >= S - DAY and 0.95 <= round(p, 3) <= 0.99:
                    band_p = round(p, 3)
            q = (band_p if band_p is not None else p) + a.edge
            win = rnd.random() < q
            op = ["1", "0"] if (k == 0) == win else ["0", "1"]
            m = {"id": str(i), "question": f"fake {i}", "conditionId": f"0x{i:064x}", "endDate": None,
                 "closedTime": None, "outcomes": ["A", "B"], "clobTokenIds": ["1", "2"], "tags": [],
                 "feesEnabled": False, "feeSchedule": None, "feeType": None, "event_title": "fake"}
            f.write(json.dumps(m) + "\n")
            g.write(json.dumps({"id": str(i), "outcomePrices": json.dumps(op)}) + "\n")
            h.write(json.dumps({"id": str(i), "conditionId": m["conditionId"], "tokens": ["1", "2"],
                                "outcomes": ["A", "B"], "S": S, "closed": closed, "month": "2024-01", "cat": cat,
                                "event_id": str(i), "rank": 0}) + "\n")
            tr.write(json.dumps({"id": str(i), "complete": True, "failed": False, "pages": 1, "earliest": trades[0][0],
                                 "trades": trades}) + "\n")
            counts[f"2024-01|{cat}"] = {"frame": 10, "sampled": 10}
    json.dump({"strata": counts}, open(os.path.join(a.out, "sample_fit.jsonl.counts.json"), "w"))
    subprocess.run([sys.executable, "-I", os.path.join(HERE, "score.py"), "--period", "fit", "--data", a.out,
                    "--out", os.path.join(a.out, "results.json")], check=True)


if __name__ == "__main__":
    main()
