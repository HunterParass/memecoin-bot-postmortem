"""Coin-per-share anchors from SEC XBRL and the fee check (PLAN.md section 4). Uses holdings data only, no prices.

Usage: python -I -B anchors.py <scratch-root>
Writes anchors.json here: per trust, the anchors on today's share basis, each interval's implied annual decay
against the stated expense ratio, and the flags (gap over 0.5 points a year).
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402


def main(root):
    out = {}
    for t, (ysym, cik, coin, a12, s1) in C.TRUSTS.items():
        _, _, splits = C.load_yahoo(os.path.join(root, "yahoo", ysym + ".json"))
        anc = C.holdings_anchors(os.path.join(root, "sec", f"facts_{cik}.json"), splits)
        ers = C.expense_ratios(os.path.join(root, "sec", f"facts_{cik}.json"))
        intervals = []
        for (e0, h0, f0, _), (e1, h1, f1, _) in zip(anc, anc[1:]):
            days = (e1 - e0).days
            decay = 1 - math.exp(math.log(h1 / h0) * 365 / days)  # annual share of coins lost (fee-like)
            stated = [v for e, v in ers if C.d(e) > e0 and C.d(e) <= e1]
            fee = stated[-1] if stated else None
            flag = fee is not None and abs(decay - fee) > 0.005
            intervals.append({"from": e0.isoformat(), "to": e1.isoformat(), "days": days,
                              "implied_annual_decay": round(decay, 5), "stated_expense_ratio": fee, "flag": flag})
        out[t] = {"coin": coin, "splits": [(s.isoformat(), r) for s, r in splits],
                  "first_stated_fee": ers[0][1] if ers else None,
                  "anchors": [(e.isoformat(), h, f) for e, h, f, _ in anc], "intervals": intervals}
        flags = [i for i in intervals if i["flag"]]
        print(t, coin, "anchors", len(anc), anc[0][0], "->", anc[-1][0], "| splits", splits, "| flags", len(flags))
        for i in flags:
            print("    ", i)
    C.save_json(out, "anchors.json", suffix=False)


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    main(sys.argv[1])
