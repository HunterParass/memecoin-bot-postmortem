"""r2-nevergrad, batch 1: the graduation models, walk-forward. 5 feature sets x (boosted trees, logistic) x 3
training populations, each at skip 30% = 30 variants; out-of-sample AUC for never-graduating by fold."""
import json

import numpy as np

import ng_models as M
import ng_wf as W

a = W.load()
sets = {"tape": ("t_",), "wallet": ("w_",), "xcoin": ("x_",), "tape+wallet": ("t_", "w_"), "all": ("t_", "w_", "x_")}
res = []
for sname, pre in sets.items():
    cols = W.feature_cols(a, pre)
    for which in ("elig", "bought", "looks"):
        for mname, mk in (("lgb", M.lgb_proc), ("logit", M.logit_proc)):
            scores = {}

            def proc(tr, te, _mk=mk):
                p = _mk(cols, 0.30, which)
                sk = p(tr, te)
                scores[te["week"].iloc[0]] = (te["dead"].to_numpy(), p.last)
                return sk
            r = W.run(a, proc)
            o = W.score(r)
            aucs = [W.auc(y, s) for y, s in scores.values()]
            o["aucs"] = [round(v, 3) for v in aucs]
            name = f"{mname}|{sname}|{which}|q30"
            o["name"] = name
            res.append(o)
            print(W.line(name, o), "| AUC", " ".join(f"{v:.2f}" for v in aucs), f"mean {np.mean(aucs):.3f}",
                  flush=True)
json.dump(res, open(W.HERE / "out_batch1.json", "w"), indent=1)
