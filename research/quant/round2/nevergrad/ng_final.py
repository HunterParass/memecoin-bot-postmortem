"""r2-nevergrad: the two candidates side by side, by fold; the frozen combined rule (adds the farmer threshold to
candidate.json); and the direction check against F (research/shadow_oct16.csv, the bot's own live-recorded
features, Sep 25 - Oct 16, already read)."""
import json

import numpy as np
import pandas as pd

import ng_models as M
import ng_null as N
import ng_wf as W

a = W.load()
a = a.merge(pd.read_parquet(W.CACHE / "farm_feats.parquet"), on=["mint", "day"], how="left").reset_index(drop=True)
cols = W.feature_cols(a, ("w_", "x_"))
rows = []
for wk in W.FOLDS:
    tr = a[a["week"] < wk]
    p = M.pop(tr, "looks")
    med, iqr = M._prep(p, cols)
    w = N.fit(M._tx(p, cols, med, iqr), p["fast"].to_numpy(float))
    e = tr[tr["eligible"]]
    thr = np.quantile(M._tx(e, cols, med, iqr) @ w[:-1], 0.70)
    fthr = e["f_farm_held"].quantile(0.80)
    te = a[(a["week"] == wk) & a["bought"]].copy()
    te["s_death"] = M._tx(te, cols, med, iqr) @ w[:-1] > thr
    te["s_farm"] = (te["f_farm_held"] > fthr).to_numpy()
    te["fthr"] = fthr
    rows.append(te)
r = pd.concat(rows)
el = r[r["eligible"]]
pd.set_option("display.width", 250)
for name, sk in (("A  sudden-death score, skip top 30%", el["s_death"]), ("B  A or farmer-held (top fifth)", el["s_death"] | el["s_farm"])):
    x = el.assign(skip=sk.to_numpy())
    o = W.score(x)
    print(W.line(name, o))
    t = []
    for wk, g in x.groupby("week"):
        k = g[~g["skip"]]
        t.append({"week": wk, "buys": len(g), "kept %": 100 * len(k) / len(g), "never-grad % all": 100 * g["dead"].mean(),
                  "skipped": 100 * g.loc[g["skip"], "dead"].mean(), "kept": 100 * k["dead"].mean(),
                  "all mean": g["ret"].mean(), "kept mean": k["ret"].mean(), "lift ret": k["ret"].mean() - g["ret"].mean(),
                  "lift ret_look": k["ret_look"].mean() - g["ret_look"].mean(),
                  "kept mean look": k["ret_look"].mean()})
    print(pd.DataFrame(t).round(1).to_string(index=False))
    cut = x["ret"].quantile(0.99)
    xx = x[x["ret"] <= cut]
    late = x[x["day"] >= "2026-09-25"]
    gg = x[x["dead"] == 0]
    print("  without the top 1%: lift", round(xx.loc[~xx["skip"], "ret"].mean() - xx["ret"].mean(), 2),
          "| Sep 25 - Oct 6: lift", round(W._lift(late["ret"].to_numpy(float), late["skip"].to_numpy(bool)), 2),
          "kept mean", round(late.loc[~late["skip"], "ret"].mean(), 2),
          "| graduates' ret skipped / kept", round(gg.loc[gg["skip"], "ret"].mean(), 1), round(gg.loc[~gg["skip"], "ret"].mean(), 1),
          "| sudden caught", round(100 * x.loc[x["fast"] == 1, "skip"].mean()), "slow caught",
          round(100 * x.loc[x["slow"] == 1, "skip"].mean()), "graduates kept", round(100 * (1 - gg["skip"].mean())))
    ni = r[~r["eligible"]]
    ns = (ni["s_death"] | ni["s_farm"]) if name.startswith("B") else ni["s_death"]
    print("  night buys (not in the bar):", len(ni), "kept", round(1 - ns.mean(), 2), "lift ret",
          round(W._lift(ni["ret"].to_numpy(float), ns.to_numpy(bool)), 2))
print("overlap of the two skips on eligible buys: both", int((el.s_death & el.s_farm).sum()), "death only",
      int((el.s_death & ~el.s_farm).sum()), "farm only", int((~el.s_death & el.s_farm).sum()))
print("farm thresholds by fold:", [round(float(v), 3) for v in r.groupby("week")["fthr"].first()])

# freeze B's farmer threshold beside A's model
c = json.load(open(W.HERE / "candidate.json"))
c["combined_rule_B"] = {
    "rule": "SKIP if the sudden-death score > threshold OR f_farm_held > farm_threshold",
    "farm_threshold": float(a.loc[a["eligible"], "f_farm_held"].quantile(0.80)),
    "f_farm_held": "the share of the tokens held at the decision (curve buys less sells, by wallet) that sits with "
                   "farmers: wallets that sold into another graduated coin's buyback (a pool sale between g and "
                   "g + 330 s, the coin's biggest pool buyer in that window left out) made public in the 7 days "
                   "before the decision (ng_farm.py)",
    "note": "the farmer rule is round 1's survivor (filter-crowd): not feature-level out of sample; its threshold "
            "drifts with the farmers' numbers (0.93 to 0.85 by fold), so live it should be a rolling quantile"}
json.dump(c, open(W.HERE / "candidate.json", "w"), indent=1)

# F: direction on the bot's own recorded buys
f = pd.read_csv(W.HERE.parents[2] / "shadow_oct16.csv", low_memory=False)
b = f[f["bought_by_rule"] == True].copy()  # noqa: E712
b["dead"] = (b["graduated"] != True).astype(int)  # noqa: E712
e = a[a["eligible"]]
pairs = [("tape_buyers", "w_buyers"), ("tape_top10_share", "w_top10"), ("tape_top1_share", "w_top1"),
         ("tape_sell_share", "w_churn"), ("tape_flipper_share", "w_out_share"),
         ("tape_churn_per_wallet", "w_trades_per_wallet"), ("crowd_known", "x_known_b"),
         ("farm_share", "f_farm_held"), ("holders_top10_pct", "w_top10")]
print("\nF (the bot's live record) against the old data: AUC for never-graduating, rule's buys")
for fc, mc in pairs:
    s = pd.to_numeric(b[fc], errors="coerce").to_numpy(float)
    af = W.auc(b["dead"].to_numpy(), s)
    am = W.auc(e["dead"].to_numpy(), e[mc].to_numpy(float))
    print(f"  {fc:24s} F {af:.3f} (n {int((~np.isnan(s)).sum())})   {mc:22s} old data {am:.3f}   "
          f"{'same side' if (af - 0.5) * (am - 0.5) > 0 else 'OPPOSITE'}")
fs = pd.to_numeric(b["farm_share"], errors="coerce")
bb = b[fs.notna()].assign(fs=fs[fs.notna()])
top = bb["fs"] > bb["fs"].quantile(0.8)
ret = pd.to_numeric(bb["policy_ret_pct"], errors="coerce")
print(f"  F, farmer top fifth: mean ret skipped {ret[top].mean():+.2f} vs kept {ret[~top].mean():+.2f} "
      f"(n {len(bb)}); graduates only: {ret[top & (bb.dead == 0)].mean():+.2f} vs {ret[~top & (bb.dead == 0)].mean():+.2f}")
