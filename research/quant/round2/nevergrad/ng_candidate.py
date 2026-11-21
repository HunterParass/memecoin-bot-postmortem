"""r2-nevergrad: the candidate in detail, and its frozen fit on all 48 days (candidate.json).

The candidate ("sudden-death score"): a ridge logistic for "never graduates AND is under half its decision price
5 minutes later", on the coin's own wallet features (w_*) and its wallets' record on earlier coins (x_*), trained on
every standard-curve look that said "bought"; skip a buy whose score is above the 70th percentile of the training
eligible buys' scores."""
import json

import numpy as np
import pandas as pd

import ng_models as M
import ng_null as N
import ng_wf as W

Q = 0.30
a = W.load()
cols = W.feature_cols(a, ("w_", "x_"))
rows = []
night = []
for wk in W.FOLDS:
    tr = a[a["week"] < wk]
    p = M.pop(tr, "looks")
    med, iqr = M._prep(p, cols)
    w = N.fit(M._tx(p, cols, med, iqr), p["fast"].to_numpy(float))
    thr = np.quantile(M._tx(tr[tr["eligible"]], cols, med, iqr) @ w[:-1], 1 - Q)
    te = a[(a["week"] == wk) & a["bought"]].copy()
    te["score"] = M._tx(te, cols, med, iqr) @ w[:-1]
    te["skip"] = te["score"] > thr
    rows.append(te[te["eligible"]])
    night.append(te[~te["eligible"]])
r = pd.concat(rows)
o = W.score(r)
print(W.line("candidate", o))
t = []
for wk, g in r.groupby("week"):
    s, k = g[g["skip"]], g[~g["skip"]]
    t.append({"week": wk, "buys": len(g), "never-grad %": 100 * g["dead"].mean(), "kept %": 100 * len(k) / len(g),
              "never-grad % skipped": 100 * s["dead"].mean(), "never-grad % kept": 100 * k["dead"].mean(),
              "sudden caught %": 100 * g.loc[g["fast"] == 1, "skip"].mean(),
              "slow caught %": 100 * g.loc[g["slow"] == 1, "skip"].mean(),
              "grads kept %": 100 * (1 - g.loc[g["dead"] == 0, "skip"].mean()),
              "all mean": g["ret"].mean(), "kept mean": k["ret"].mean(), "lift ret": k["ret"].mean() - g["ret"].mean(),
              "lift look": k["ret_look"].mean() - g["ret_look"].mean(),
              "AUC sudden": W.auc(g.loc[g["slow"] == 0, "fast"].to_numpy(), g.loc[g["slow"] == 0, "score"].to_numpy()),
              "AUC any": W.auc(g["dead"].to_numpy(), g["score"].to_numpy())})
t = pd.DataFrame(t)
pd.set_option("display.width", 250)
print(t.round(1).to_string(index=False))
print("pooled: sudden caught", round(100 * r.loc[r.fast == 1, "skip"].mean(), 1), "slow caught",
      round(100 * r.loc[r.slow == 1, "skip"].mean(), 1), "grads kept", round(100 * (1 - r.loc[r.dead == 0, "skip"].mean()), 1))
g = r[r["dead"] == 0]
print("graduates' mean ret: skipped", round(g.loc[g["skip"], "ret"].mean(), 2), "kept", round(g.loc[~g["skip"], "ret"].mean(), 2))
print("without the top 1% of buys: lift", end=" ")
cut = r["ret"].quantile(0.99)
rr = r[r["ret"] <= cut]
print(round(rr.loc[~rr["skip"], "ret"].mean() - rr["ret"].mean(), 2))
# timing: where the decision is the look itself vs the book's earlier priced entry
early = r["entry_ts"] - 2 < r["look_ts"] - 1
for nm, sub in (("book priced before the look", r[early]), ("decision is the look", r[~early])):
    print(nm, len(sub), "skip share", round(sub["skip"].mean(), 3), "lift ret",
          round(W._lift(sub["ret"].to_numpy(float), sub["skip"].to_numpy(bool)), 2), "lift look",
          round(W._lift(sub["ret_look"].to_numpy(float), sub["skip"].to_numpy(bool)), 2))
n = pd.concat(night)
print("night buys (never scored by the bar):", len(n), "kept", round(1 - n["skip"].mean(), 2), "lift ret",
      round(W._lift(n["ret"].to_numpy(float), n["skip"].to_numpy(bool)), 2), "never-grad skipped/kept",
      round(n.loc[n["skip"], "dead"].mean(), 3), round(n.loc[~n["skip"], "dead"].mean(), 3))
t.round(2).to_csv(W.HERE / "out_candidate_folds.csv", index=False)

# the frozen rule: fitted on all 48 days
p = M.pop(a, "looks")
med, iqr = M._prep(p, cols)
w = N.fit(M._tx(p, cols, med, iqr), p["fast"].to_numpy(float))
sc = M._tx(a[a["eligible"]], cols, med, iqr) @ w[:-1]
thr = float(np.quantile(sc, 1 - Q))
order = np.argsort(-np.abs(w[:-1]))
print("largest coefficients (per IQR of the feature; + = more sudden deaths):")
for i in order[:16]:
    print(f"  {cols[i]:28s} {w[i]:+.3f}")
json.dump({
    "name": "r2-nevergrad sudden-death score, skip the top 30%",
    "rule": "x = clip((feature - median) / iqr, -3, 3), a missing feature = its median; score = sum(coef * x); "
            "SKIP the buy if score > threshold",
    "trained_on": "all 48 days (Aug 10 - Oct 6 2026): 5,794 standard-curve looks that said 'bought'; target: never "
                  "graduated and the curve price 5 min after the decision under half the price at it",
    "threshold": thr, "skip_share_in_sample": float((sc > thr).mean()), "ridge_C": 0.05,
    "intercept_not_needed": float(w[-1]),
    "features": [{"name": c, "median": float(m), "iqr": float(s), "coef": float(v)}
                 for c, m, s, v in zip(cols, med, iqr, w[:-1])],
    "data_needed_at_decision": {
        "w_*": "every curve trade of THIS coin from its first trade to 1 s before the decision, with the wallet, "
               "side, SOL, tokens, slot (ng_feats.wallet_feats)",
        "x_*": "a 7-day registry of (wallet, trigger coin) rows for every coin that crossed 60%: the wallet's buys "
               "and sells on that coin's curve to 1 h after its trigger, whether it was the first trader, and the "
               "coin's outcome once public (graduation time, or none 4 h after the trigger) (ng_registry.py, "
               "ng_feats.Registry.lookup)"},
    "not_feature_level_out_of_sample": "the smart-wallet share (x_smart_*) is a round-1 survivor (copy-trade); here "
                                       "it is one of 75 features and no feature was hand-picked, but see RESULTS.md"},
    open(W.HERE / "candidate.json", "w"), indent=1)
print("threshold", thr)
