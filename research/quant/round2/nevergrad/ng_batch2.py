"""r2-nevergrad, batch 2 (features v2): cheap procedures only, so the random-skip test can re-run them.
- logistic for "never graduates": 5 feature sets x 2 training populations x skip 30/40% = 20
- the in-fold rank rule (the k features with the steadiest train AUC, percentile-averaged): k 5/10 x 2 pools x
  skip 30/40% = 8
Each line also shows the never-graduate share among the skipped and the kept buys by fold."""
import json
import sys

import numpy as np

import ng_models as M
import ng_wf as W

a = W.load()
sets = {"tape": ("t_",), "wallet": ("w_",), "xcoin": ("x_",), "wallet+xcoin": ("w_", "x_"), "all": ("t_", "w_", "x_")}
res = []


def go(name, mk):
    scores = {}

    def proc(tr, te):
        p = mk()
        sk = p(tr, te)
        scores[te["week"].iloc[0]] = (te["dead"].to_numpy(), p.last)
        return sk
    r = W.run(a, proc)
    o = W.score(r)
    aucs = [W.auc(y, s) for y, s in scores.values()]
    o["aucs"] = [round(v, 3) for v in aucs]
    d = r.groupby(["week", "skip"])["dead"].mean().unstack()
    o["dead_sep_folds"] = int((d[True] > d[False]).sum())
    o["name"] = name
    res.append(o)
    print(W.line(name, o), "| AUC", " ".join(f"{v:.2f}" for v in aucs), f"mean {np.mean(aucs):.3f}",
          f"| never-grad share higher among skipped in {o['dead_sep_folds']}/8 folds", flush=True)


for sname, pre in sets.items():
    cols = W.feature_cols(a, pre)
    for which in ("elig", "looks"):
        for q in (0.30, 0.40):
            go(f"logit|{sname}|{which}|q{int(q * 100)}", lambda: M.logit_proc(cols, q, which))
for pname, pre in (("all", ("t_", "w_", "x_")), ("wallet+xcoin", ("w_", "x_"))):
    cols = W.feature_cols(a, pre)
    for k in (5, 10):
        for q in (0.30, 0.40):
            go(f"autorank{k}|{pname}|looks|q{int(q * 100)}", lambda: M.auto_rank_proc(cols, k, q, "looks"))
json.dump(res, open(W.HERE / "out_batch2.json", "w"), indent=1)
