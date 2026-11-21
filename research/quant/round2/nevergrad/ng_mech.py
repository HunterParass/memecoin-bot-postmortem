"""r2-nevergrad: the mechanism, read with hindsight (research only, never a feature): on the rule's eligible buys,
who sells in the 5 minutes AFTER the decision, in the coins that die against the coins that graduate? Each seller
is classed by what was known of it AT the decision (top holder, creator, first-minute buyer, bag in profit...)."""
import os
import sys
from pathlib import Path

os.environ.setdefault("QLAB_HOLDOUT_FROM", "2099-12-31")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import qlab  # noqa: E402
import ng_wf as W  # noqa: E402

AFTER = 300.0
a = W.load()
e = a[a["eligible"] & (a["w_stale"] == 0) & (a["D"] + AFTER <= a["t60"] + 3600)]
c = qlab.con()
rows = []
for d, grp in e.groupby("day"):
    wal = qlab.wallets(d, list(grp["mint"]), c=c)
    by = {m: g for m, g in wal.groupby("mint", sort=False)}
    for r in grp.itertuples():
        w = by.get(r.mint)
        if w is None:
            continue
        cut = r.D - 1
        pre, post = w[w["ts"] <= cut], w[(w["ts"] > cut) & (w["ts"] <= cut + AFTER)]
        if not len(pre):
            continue
        code, uniq = pd.factorize(pre["wallet"])
        nw = len(uniq)
        isb = pre["is_buy"].to_numpy(bool)
        tok, sol, ts = pre["tok"].to_numpy(float), pre["sol"].to_numpy(float), pre["ts"].to_numpy(float)
        tb = np.bincount(code, tok * isb, nw)
        net = np.clip(tb - np.bincount(code, tok * ~isb, nw), 0, None)
        sb = np.bincount(code, sol * isb, nw)
        px = float(pre["px"].iloc[-1])
        gain = px / np.maximum(sb / np.maximum(tb, 1e-9), 1e-18)
        order = np.argsort(net)[::-1]
        cls = {"top1": set(uniq[order[:1]]), "top2_10": set(uniq[order[1:10]]),
               "creator": {uniq[code[0]]}, "min1": set(uniq[np.unique(code[(ts <= ts[0] + 60) & isb])]),
               "gain2": set(uniq[(net > 0) & (gain >= 2)]), "holder": set(uniq[net > 0]),
               "late30": set(uniq[np.unique(code[(ts > cut - 30) & isb])])}
        ps = post[~post["is_buy"]]
        o = {"mint": r.mint, "dead": r.dead, "sell_after": ps["sol"].sum(), "buy_after": post[post["is_buy"]]["sol"].sum(),
             "held_sol": net.sum() * px, "n_sell_after": len(ps)}
        for k, s in cls.items():
            m = ps["wallet"].isin(s)
            o[f"sell_{k}"] = ps.loc[m, "sol"].sum()
        o["sell_newcomer"] = ps.loc[~ps["wallet"].isin(set(uniq)), "sol"].sum()
        # the first big sale (3 SOL+) after the decision: who and when
        big = ps[ps["sol"] >= 3]
        if len(big):
            b0 = big.iloc[0]
            o["big_at"] = b0["ts"] - cut
            o["big_by_top10"] = b0["wallet"] in cls["top1"] or b0["wallet"] in cls["top2_10"]
            o["big_by_holder"] = b0["wallet"] in cls["holder"]
        o["px_after"] = float(post["px"].iloc[-1] / px) if len(post) else 1.0
        o["px_min_after"] = float(post["px"].min() / px) if len(post) else 1.0
        rows.append(o)
m = pd.DataFrame(rows)
m.to_parquet(W.CACHE / "mech.parquet", index=False)
pd.set_option("display.width", 220)
print(len(m))
cols = [c for c in m.columns if c.startswith("sell_") or c in ("buy_after", "held_sol", "px_after", "px_min_after",
                                                                 "big_at", "n_sell_after")]
print(m.groupby("dead")[cols].median().T)
print(m.groupby("dead")[cols].mean().T)
sh = m.copy()
for k in ("top1", "top2_10", "creator", "min1", "gain2", "holder", "late30", "newcomer"):
    sh[k] = sh[f"sell_{k}"] / sh["sell_after"].clip(lower=1e-9)
print(sh.groupby("dead")[["top1", "top2_10", "creator", "min1", "gain2", "holder", "late30", "newcomer"]].mean().T)
print(m.groupby("dead")[["big_by_top10", "big_by_holder"]].mean())
print("never-graduates: px 5 min after / at decision quantiles", m[m.dead == 1].px_after.quantile([.1, .25, .5, .75, .9]).round(2).to_dict())
print("graduates: ", m[m.dead == 0].px_after.quantile([.1, .25, .5, .75, .9]).round(2).to_dict())
