"""r2-nevergrad, batch 3: the sudden deaths as the target (never graduated and under half the decision price 5 min
later; a label from the future, used for training only). Logistic, 3 feature sets x 2 populations x skip 20/30% =
12 variants. Also the out-of-sample AUC of each score for the sudden deaths, the slow deaths and all of them."""
import json

import numpy as np

import ng_models as M
import ng_wf as W

a = W.load()
sets = {"wallet": ("w_",), "wallet+xcoin": ("w_", "x_"), "all": ("t_", "w_", "x_")}
res = []
for sname, pre in sets.items():
    cols = W.feature_cols(a, pre)
    for which in ("elig", "looks"):
        for q in (0.20, 0.30):
            scores = []

            def proc(tr, te):
                p = M.logit_proc(cols, q, which, target="fast")
                sk = p(tr, te)
                scores.append(te[["dead", "fast", "slow", "week"]].assign(s=p.last))
                return sk
            r = W.run(a, proc)
            o = W.score(r)
            import pandas as pd
            sc = pd.concat(scores)
            g = sc[sc["slow"] == 0]
            o["auc_fast"] = [round(W.auc(x["fast"].to_numpy(), x["s"].to_numpy()), 2) for _, x in g.groupby("week")]
            g2 = sc[sc["fast"] == 0]
            o["auc_slow"] = [round(W.auc(x["slow"].to_numpy(), x["s"].to_numpy()), 2) for _, x in g2.groupby("week")]
            o["auc_dead"] = [round(W.auc(x["dead"].to_numpy(), x["s"].to_numpy()), 2) for _, x in sc.groupby("week")]
            d = r.groupby(["week", "skip"])["dead"].mean().unstack()
            o["dead_sep_folds"] = int((d[True] > d[False]).sum())
            o["name"] = f"logit-fast|{sname}|{which}|q{int(q * 100)}"
            res.append(o)
            print(W.line(o["name"], o), "| AUC fast", o["auc_fast"], "slow", o["auc_slow"], "all", o["auc_dead"],
                  "| folds ret", o["folds_ret"], "look", o["folds_ret_look"], flush=True)
json.dump(res, open(W.HERE / "out_batch3.json", "w"), indent=1)
