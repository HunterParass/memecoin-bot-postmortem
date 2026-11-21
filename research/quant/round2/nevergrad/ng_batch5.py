"""r2-nevergrad, batch 5: few features. Target: the sudden deaths; population: every standard look; skip 30%.
- top-K logistic: in each fold fit on every wallet+xcoin feature, keep the K largest coefficients, refit on those
  (K = 6, 10) = 2 variants
- the in-fold rank rule on the 5 features with the steadiest train AUC for sudden death = 1 variant
Prints each fold's chosen features."""
import json

import numpy as np

import ng_models as M
import ng_null as N
import ng_wf as W

a = W.load()
cols = W.feature_cols(a, ("w_", "x_"))
res = []


def topk(K, q=0.30, which="looks"):
    def proc(tr, te):
        p = M.pop(tr, which)
        y = p["fast"].to_numpy(float)
        med, iqr = M._prep(p, cols)
        w = N.fit(M._tx(p, cols, med, iqr), y)
        keep = [cols[i] for i in np.argsort(-np.abs(w[:-1]))[:K]]
        med, iqr = M._prep(p, keep)
        w2 = N.fit(M._tx(p, keep, med, iqr), y, C=1.0)
        proc.chosen = [(c, round(float(v), 2)) for c, v in zip(keep, w2[:-1])]
        s_te = M._tx(te, keep, med, iqr) @ w2[:-1]
        s_tr = M._tx(tr[tr["eligible"]], keep, med, iqr) @ w2[:-1]
        proc.last = s_te
        return s_te > np.quantile(s_tr, 1 - q)
    return proc


for name, mk in (("top6-logit-fast|wallet+xcoin|looks|q30", lambda: topk(6)),
                 ("top10-logit-fast|wallet+xcoin|looks|q30", lambda: topk(10)),
                 ("autorank5-fast|wallet+xcoin|looks|q30",
                  lambda: M.auto_rank_proc(cols, 5, 0.30, "looks", target="fast"))):
    chosen = {}

    def proc(tr, te):
        p = mk()
        sk = p(tr, te)
        chosen[te["week"].iloc[0]] = p.chosen
        return sk
    r = W.run(a, proc)
    o = W.score(r)
    d = r.groupby(["week", "skip"])["dead"].mean().unstack()
    o["dead_sep_folds"] = int((d[True] > d[False]).sum())
    o["name"] = name
    o["chosen"] = {k: [list(x) for x in v] for k, v in chosen.items()}
    res.append(o)
    print(W.line(name, o), "| folds ret", o["folds_ret"], "look", o["folds_ret_look"], f"| sep {o['dead_sep_folds']}/8")
    for k, v in chosen.items():
        print("   ", k, v)
json.dump(res, open(W.HERE / "out_batch5.json", "w"), indent=1)
