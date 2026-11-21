"""r2-live: r2-nevergrad's candidate A (the sudden-death score) as the home PC could compute it.

1. A's own walk-forward (ng_candidate.py's procedure, unchanged: a ridge logistic on every standard-curve look that
   said "bought", target "never graduates and under half its price 5 min later", skip the top 30% by the training
   eligible buys' scores) re-run with only the features a cheaper live build could have. Read-only from r2-nevergrad's
   worktree: its code and its feature table; nothing is written there (no bytecode either).
2. What the live inputs weigh. The 7-day registry's rows, and the trades a day it is built from: every coin that
   crossed 60%, from its first trade to 1 h after the trigger. The trades before the CurveFeed could first see the coin
   (25%): those a stream started at first sight would miss.

    python a_live.py           writes out/a_live.txt
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.dont_write_bytecode = True   # importing r2-nevergrad's modules must not write into its worktree

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import live_parity as L  # noqa: E402

NG = Path(os.environ.get("R2LIVE_NG") or L.ROOT.parent / "agent-ad820b8dbe7cc7ab9" / "research" / "quant" / "round2"
          / "nevergrad")
sys.path.insert(0, str(NG))
import ng_models as M  # noqa: E402
import ng_null as N  # noqa: E402
import ng_wf as W  # noqa: E402

qlab = L.qlab
Q = 0.30
# the w_ features a last-120-s read (1-3 pages at the look) can compute: they need no earlier trade
W_RECENT = ["w_sellers_120", "w_buyers_120", "w_topbuyer_share_120"]
# the w_ features getTokenLargestAccounts' top 20 could approximate (shares of what the top holders hold)
W_TOP = ["w_top1", "w_top5", "w_top10"]


def wf(a: pd.DataFrame, cols: list[str]) -> dict:
    rows = []
    for wk in W.FOLDS:
        tr = a[a["week"] < wk]
        p = M.pop(tr, "looks")
        med, iqr = M._prep(p, cols)
        w = N.fit(M._tx(p, cols, med, iqr), p["fast"].to_numpy(float))
        thr = np.quantile(M._tx(tr[tr["eligible"]], cols, med, iqr) @ w[:-1], 1 - Q)
        te = a[(a["week"] == wk) & a["bought"] & a["eligible"]].copy()
        te["skip"] = (M._tx(te, cols, med, iqr) @ w[:-1]) > thr
        rows.append(te)
    r = pd.concat(rows)
    return W.score(r) | {"r": r}


def main() -> list[str]:
    a = W.load()
    allc = W.feature_cols(a, ("w_", "x_"))
    wc = W.feature_cols(a, ("w_",))
    xc = W.feature_cols(a, ("x_",))
    tc = W.feature_cols(a, ("t_",))
    sets = {
        "A as built (w_ + x_)": allc,
        "A without w_stale (the data artifact)": [c for c in allc if c != "w_stale"],
        "w_ only (the coin's whole tape at the look; no registry)": [c for c in wc if c != "w_stale"],
        "x_ only (the registry; no whole tape)": xc,
        "w_ last 120 s + top holders (1-3 pages and one holders read)": W_RECENT + W_TOP,
        "t_ only (r2-nevergrad's tape features: one page + the CurveFeed)": tc,
        "t_ + w_ last 120 s + top holders (all cheap)": tc + W_RECENT + W_TOP,
    }
    out = [f"r2-nevergrad's feature table: {len(a)} looks; A's walk-forward re-run (8 folds, skip the top 30%)"]
    res = {}
    for name, cols in sets.items():
        o = wf(a, cols)
        res[name] = o
        out.append(f"  {name} [{len(cols)} features]: " + W.line("", o).lstrip(": "))
        out.append(f"      folds (ret): {o['folds_ret']}")
    # F's overlap buys under each set's out-of-sample skips (the folds of Sep 28 and Oct 5 only)
    f = L.load_f()
    for name in ("A as built (w_ + x_)", "w_ only (the coin's whole tape at the look; no registry)",
                 "t_ + w_ last 120 s + top holders (all cheap)"):
        r = res[name]["r"].reset_index(drop=True)
        for which in ("rule", "look"):
            b = L.f_buys(f, which)
            b = b[b["buy_day"].isin(L.OVERLAP) & b["f_entry"].notna()]
            by = {m: g for m, g in r.groupby("mint")}
            pairs = []
            for i, x in b.iterrows():
                g = by.get(x["mint"])
                if g is None:
                    continue
                j = (g["entry_ts"] - x["f_entry"]).abs().idxmin()
                if abs(g.loc[j, "entry_ts"] - x["f_entry"]) <= 3600:
                    pairs.append((i, j))
            if not pairs:
                continue
            mt = b.loc[[i for i, _ in pairs]].reset_index(drop=True)
            mt["skip"] = r.loc[[j for _, j in pairs], "skip"].to_numpy(bool)
            mt["day"] = mt["buy_day"]
            mt["ret_c"] = mt["ret"].clip(upper=200.0)
            mt["gr"] = mt["grad"].astype(float) * 100
            keep = ~mt["skip"].to_numpy(bool)
            e, c, g = L.lift(mt, keep, "ret"), L.lift(mt, keep, "ret_c"), L.lift(mt, keep, "gr")
            out.append(f"  F's {which} buys, out of sample (folds Sep 28, Oct 5), {name}: {L.lift_line('', e)}; "
                       f"clipped {c['lift']:+.2f} ({c['lo90']:+.2f} to {c['hi90']:+.2f}); graduation "
                       f"{g['lift']:+.1f} ({g['lo90']:+.1f} to {g['hi90']:+.1f})")
    # the live inputs' weight
    import pyarrow.parquet as pq

    reg = NG / "cache" / "registry.parquet"
    rows = pq.ParquetFile(reg).metadata.num_rows if reg.exists() else 0
    nd = len(qlab.all_days())
    out.append(f"The registry (wallet, coin) rows: {rows:,} on {nd} days, {rows / nd:,.0f} a day, "
               f"{7 * rows / nd:,.0f} for 7 days; its file {reg.stat().st_size / 1e6:.0f} MB for {nd} days")
    c = qlab.con()
    tot, pre25, coins, look_n = [], [], 0, []
    for d in qlab.all_days()[::6]:
        co = qlab.day_coins(d).drop_duplicates("mint")
        wl = qlab.wallets(d, c=c)
        if not len(wl):
            continue
        g = wl.groupby("mint")
        n = g.size()
        first25 = wl[wl["px"] >= 0.25 * qlab.G].groupby("mint")["ts"].min()
        x = wl.merge(first25.rename("t25"), left_on="mint", right_index=True, how="left")
        before = x[x["ts"] < x["t25"]].groupby("mint").size().reindex(n.index).fillna(0)
        tot.append(int(n.sum()))
        pre25.append(int(before.sum()))
        coins += len(co)
        look_n += list(n.reindex(co.loc[pd.to_numeric(co["look_ts"], errors="coerce").notna(), "mint"]).dropna())
    days_s = len(tot)
    out.append(f"  the trades it is built from (every coin that crossed 60%, first trade to 1 h after the trigger; "
               f"{days_s} sample days): {np.mean(tot):,.0f} a day on {coins / days_s:,.0f} coins; before the curve "
               f"first reached 25% of the graduation price (before a stream started at the CurveFeed's first sight): "
               f"{np.sum(pre25) / np.sum(tot):.0%}")
    out.append(f"  per coin: median {np.median(look_n):,.0f} trades (coins with a look); one full read at 10 credits "
               f"per 100: ~{np.median(np.ceil(np.asarray(look_n) / 100) * 10):.0f} credits")
    return out


if __name__ == "__main__":
    L.CACHE.mkdir(parents=True, exist_ok=True)
    text = "\n".join(main()) + "\n"
    (HERE / "out" / "a_live.txt").write_text(text)
    print(text)
