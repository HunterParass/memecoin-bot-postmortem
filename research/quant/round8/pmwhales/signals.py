"""Turn the monthly selections into copy signals (PLAN.md section 4).

    python -I signals.py --work <build folder> --fills <wallet-fills build folder>

Sets: "A" = rule A wallets' new positions (the wallet's first $5,000+ buy of a token in its whole history); "B" =
the same for rule B wallets; "AL" = rule A wallets' large bets (the moment their $5,000+ buys of a token, summed over
their whole history, first reach $25,000). Each: signals inside D's copy window, the first 10 a wallet a month.
Fills come from the wallet-anchored download (fetch_fills.py --wallets). Writes signals.csv. Reads no price after
the signal and no outcome.
"""
import argparse
import csv
import json
import os
import sys
from collections import defaultdict

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder; ours is trusted
import common  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", required=True)
    ap.add_argument("--fills", required=True)
    a = ap.parse_args()
    f = dict(np.load(os.path.join(a.fills, "feed.npz")))
    ids = json.load(open(os.path.join(a.fills, "ids.json")))
    sel = json.load(open(os.path.join(a.work, "selections.json")))
    inv_t = {v: k for k, v in ids["token"].items()}
    inv_c = {v: k for k, v in ids["cond"].items()}
    wid = ids["wallet"]
    chosen = {w for v in sel.values() for k in ("A", "B") for w, *_ in v[k]}
    m = (f["buy"] == 1) & np.isin(f["w"], [wid[w] for w in chosen if w in wid])
    idx = np.nonzero(m)[0]  # already in time order
    first, cross, cum = {}, {}, defaultdict(float)
    for i in idx:
        key = (int(f["w"][i]), int(f["tok"][i]))
        if key not in first:
            first[key] = i
        if key not in cross:
            cum[key] += f["usd"][i]
            if cum[key] >= common.LARGE:
                cross[key] = (i, cum[key])
    by_wallet_first, by_wallet_cross = defaultdict(list), defaultdict(list)
    for (w, t), i in first.items():
        by_wallet_first[w].append((int(f["ts"][i]), i, float(f["usd"][i])))
    for (w, t), (i, c) in cross.items():
        by_wallet_cross[w].append((int(f["ts"][i]), i, float(c)))
    out = []
    for d in common.SELECTION_DATES:
        end = common.window_end(d)
        for st, rule, src in (("A", "A", by_wallet_first), ("B", "B", by_wallet_first), ("AL", "A", by_wallet_cross)):
            for w, *_ in sel[str(d)][rule]:
                ev = sorted(x for x in src.get(wid.get(w, -1), []) if d <= x[0] < end)[:common.CAP]
                for ts, i, dollars in ev:
                    c = int(f["cond"][i])
                    title = ids["title"][str(c)]
                    out.append({"set": st, "D": d, "period": common.period(d), "wallet": w,
                                "token_id": inv_t[int(f["tok"][i])], "condition_id": inv_c[c], "t": ts,
                                "whale_price": float(f["price"][i]), "whale_usd": round(dollars, 2),
                                "outcome_index": int(f["oi"][i]), "title": title[0], "slug": title[1]})
    with open(os.path.join(a.work, "signals.csv"), "w", newline="") as fh:
        wr = csv.DictWriter(fh, fieldnames=list(out[0].keys()))
        wr.writeheader()
        wr.writerows(out)
    cnt = defaultdict(int)
    for r in out:
        cnt[(r["set"], r["period"])] += 1
    print("signals:", dict(cnt), "| unique (token, time):", len({(r["token_id"], r["t"]) for r in out}),
          "| markets:", len({r["condition_id"] for r in out}))


if __name__ == "__main__":
    main()
