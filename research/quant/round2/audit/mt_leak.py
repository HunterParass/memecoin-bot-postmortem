"""A look-ahead in r2-nevergrad's registries (ng_registry.py:46-49, ng_reg2.py:55-60, ng_tape.py:63-76): a coin that
triggered on several days has a wallets file a day; the registry keeps the first day's (wallet, coin) row but ALSO
adds rows for wallets seen only in a LATER day's file, and every row takes R (when the coin's outcome is public) from
the FIRST trigger (g, or t60 + 4 h). So a wallet that first traded the coin days later is on record from the first
trigger's R on: before it traded.

This counts those rows from raw qlab.wallets, and how many eligible buys' buyers (to D - 1) hit one that is not yet
real at D - 1 (R in the 7-day window before D - 1, the wallet's first trade on that coin after D - 1)."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import bar  # noqa: E402

qlab = bar.qlab


def main():
    co = qlab.coins("discovery").sort_values("t60")
    nday = co.groupby("mint")["day"].nunique()
    multi = set(nday[nday > 1].index)
    first = co.drop_duplicates("mint", keep="first").set_index("mint")
    print(f"trigger coins {co['mint'].nunique()}, on more than one day {len(multi)}")
    c = qlab.con()
    seen: dict = {}
    for d in qlab.days("discovery"):
        ms = [m for m in co.loc[co["day"] == d, "mint"] if m in multi]
        if not ms:
            continue
        w = qlab.wallets(d, ms, c=c)
        for (m, wl), t in w.groupby(["mint", "wallet"])["ts"].min().items():
            seen.setdefault((m, wl), []).append((d, float(t)))
    rows = []
    for (m, wl), v in seen.items():
        d1 = first.loc[m, "day"]
        v.sort()
        if v[0][0] == d1:
            continue                                   # the first day's row is the one kept: not a leak
        g1, t1 = first.loc[m, "g"], first.loc[m, "t60"]
        R = g1 if g1 == g1 else t1 + 4 * 3600
        rows.append({"mint": m, "wallet": wl, "R": R, "first_ts": v[0][1]})
    lk = pd.DataFrame(rows)
    lk = lk[lk["first_ts"] > lk["R"]]
    print(f"(wallet, coin) rows on record before the wallet traded the coin: {len(lk)} on {lk['mint'].nunique()} coins;"
          f" median {((lk['first_ts'] - lk['R']) / 86400).median():.1f} days early")
    # exposure at the eligible decisions
    b = bar.base()
    byw = {wl: g[["R", "first_ts", "mint"]].to_numpy() for wl, g in lk.groupby("wallet")}
    hit_buys = 0
    hit_pairs = n_pairs = 0
    for d, g in b.groupby("day"):
        w = qlab.wallets(d, list(g["mint"]), c=c)
        by = {m: x for m, x in w.groupby("mint")}
        for r in g.itertuples():
            x = by.get(r.mint)
            if x is None:
                continue
            cut = float(r.decision_ts) - 1
            buyers = set(x.loc[(x["ts"] <= cut) & x["is_buy"], "wallet"])
            n_pairs += len(buyers)
            k = 0
            for wl in buyers & set(byw):
                a = byw[wl]
                k += int(((a[:, 0] < cut) & (a[:, 0] >= cut - 7 * 86400) & (a[:, 1] > cut)
                          & (a[:, 2] != r.mint)).any())
            hit_pairs += k
            hit_buys += k > 0
    print(f"eligible buys with a buyer on such a not-yet-real row: {hit_buys} of {len(b)} ({hit_buys / len(b):.1%}); "
          f"buyers affected {hit_pairs} of {n_pairs} buyer-coin pairs ({hit_pairs / max(n_pairs, 1):.3%})")


if __name__ == "__main__":
    main()
