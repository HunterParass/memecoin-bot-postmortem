"""r2-nevergrad, batch 4: two kinds of death, two models (P(sudden) + P(slow)), walk-forward.
logistic: 2 feature choices (all features for both; wallet+xcoin for sudden and tape for slow) x 2 populations x
skip 30/40% = 8; boosted trees on all features x 2 populations x skip 30% = 2. 10 variants."""
import json

import numpy as np
import pandas as pd

import ng_models as M
import ng_wf as W

a = W.load()
allc = W.feature_cols(a)
wx = W.feature_cols(a, ("w_", "x_")) + ["t_age", "t_pre"]
tp = W.feature_cols(a, ("t_",)) + ["w_new_buyers_120", "w_sellers_120", "w_buyers_120"]
res = []
jobs = []
for which in ("elig", "looks"):
    for q in (0.30, 0.40):
        jobs.append((f"two-logit|all/all|{which}|q{int(q * 100)}", allc, allc, q, which, "logit"))
        jobs.append((f"two-logit|wx/tape|{which}|q{int(q * 100)}", wx, tp, q, which, "logit"))
    jobs.append((f"two-lgb|all/all|{which}|q30", allc, allc, 0.30, which, "lgb"))
for name, cf, cs, q, which, kind in jobs:
    scores = []

    def proc(tr, te):
        p = M.two_proc(cf, cs, q, which, kind=kind)
        sk = p(tr, te)
        scores.append(te[["dead", "fast", "slow", "week"]].assign(s=p.last, sf=p.parts["fast"], ss=p.parts["slow"]))
        return sk
    r = W.run(a, proc)
    o = W.score(r)
    sc = pd.concat(scores)
    g = sc[sc["slow"] == 0]
    o["auc_fast"] = [round(W.auc(x["fast"].to_numpy(), x["sf"].to_numpy()), 2) for _, x in g.groupby("week")]
    g2 = sc[sc["fast"] == 0]
    o["auc_slow"] = [round(W.auc(x["slow"].to_numpy(), x["ss"].to_numpy()), 2) for _, x in g2.groupby("week")]
    o["auc_dead"] = [round(W.auc(x["dead"].to_numpy(), x["s"].to_numpy()), 2) for _, x in sc.groupby("week")]
    d = r.groupby(["week", "skip"])["dead"].mean().unstack()
    o["dead_sep_folds"] = int((d[True] > d[False]).sum())
    o["name"] = name
    res.append(o)
    print(W.line(name, o), "| AUC sudden", o["auc_fast"], "slow", o["auc_slow"], "all", o["auc_dead"],
          f"mean {np.mean(o['auc_dead']):.3f}", "| folds ret", o["folds_ret"], "look", o["folds_ret_look"],
          f"| sep {o['dead_sep_folds']}/8", flush=True)
json.dump(res, open(W.HERE / "out_batch4.json", "w"), indent=1)
