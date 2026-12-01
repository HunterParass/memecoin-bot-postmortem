"""Descriptive extras for the report, after the one test run (not tests; nothing here changes a result).

    python -I describe.py --data <scratch r8weather folder> --out <this folder>

- Kalshi test, 10:00 and 18:00: the bid-ask spread of tradable brackets, the fee as a share of the price.
- Polymarket test sample: Brier score of the mid and of the forecast (the test run's table needed climatology too).
- Today's Kalshi books (fetch_extras.py --what books): contracts and dollars resting at the best YES ask.
"""
import argparse
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import score  # noqa: E402
from common import KALSHI, POLY, kalshi_bet  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    cli, nbs, asos = score.load_weather(a.data)
    stations = sorted({v[0] for v in KALSHI.values()})
    pst = sorted({v[0] for v in POLY.values()})
    models, climm, pmodels = score.build_models(cli, nbs, asos, stations, pst)
    ev = score.load_kalshi_events(a.data)
    krows = score.kalshi_rows(a.data, ev, "test", cli, nbs, models, climm)
    out = {}
    for k in ("day", "eve"):
        sp, fee = [], []
        for r in krows:
            ask, bid = r.get("ask_" + k), r.get("bid_" + k)
            if ask is None or not (0.05 <= ask <= 0.95):
                continue
            sp.append(ask - (bid or 0.0))
            n, f, _ = kalshi_bet(ask)
            fee.append(f / (n * ask))
        out["kalshi_" + k] = {"tradable_brackets": len(sp), "median_spread": float(np.median(sp)),
                              "mean_spread": float(np.mean(sp)), "median_fee_share_of_price": float(np.median(fee))}
    half = score.poly_half_spreads(a.data)
    prows = score.poly_rows(a.data, "test", nbs, asos, pmodels, half)
    bm = bf = 0.0
    n = 0
    for r in prows:
        if r.get("mid_day") is None or r.get("p_day") is None:
            continue
        y = 1.0 if r["won"] else 0.0
        bm += (r["mid_day"] - y) ** 2
        bf += (r["p_day"] - y) ** 2
        n += 1
    out["poly_test_brier"] = {"n": n, "market_mid": bm / n, "forecast": bf / n}
    bp = os.path.join(a.data, "kbooks", "books.json")
    if os.path.exists(bp):
        sizes, dollars, spreads = [], [], []
        for b in json.load(open(bp)):
            ob = b["book"]
            no = ob.get("no_dollars") or ob.get("no") or []
            yes = ob.get("yes_dollars") or ob.get("yes") or []
            if not no:
                continue
            # the best YES ask is 1 - the best NO bid; its size is that NO bid's size
            best = max(no, key=lambda x: float(x[0]))
            ask = 1 - float(best[0])
            if not (0.05 <= ask <= 0.95):
                continue
            sz = float(best[1])
            sizes.append(sz)
            dollars.append(sz * ask)
            if yes:
                spreads.append(ask - max(float(x[0]) for x in yes))
        out["kalshi_books_today"] = {"markets_with_ask_5_to_95c": len(sizes),
                                     "median_contracts_at_best_ask": float(np.median(sizes)) if sizes else None,
                                     "median_dollars_at_best_ask": float(np.median(dollars)) if dollars else None,
                                     "q25_dollars_at_best_ask": float(np.quantile(dollars, .25)) if dollars else None,
                                     "median_spread": float(np.median(spreads)) if spreads else None}
    json.dump(out, open(os.path.join(a.out, "describe.json"), "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
