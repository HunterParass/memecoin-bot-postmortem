"""r2-nevergrad: the farmers (wallets that sold into an earlier coin's buyback in the last 7 days), at the decision.
What they tell about never-graduating and about a graduate's return; a walk-forward farmer rule (skip the top fifth
by share held, threshold from the earlier weeks: round 1's crowd-farmer, = 1 variant); the candidate OR the farmer
rule (1 variant); the candidate's logistic with the farmer features added (1 variant)."""
import numpy as np
import pandas as pd

import ng_models as M
import ng_null as N
import ng_wf as W

a = W.load()
f = pd.read_parquet(W.CACHE / "farm_feats.parquet")
a = a.merge(f, on=["mint", "day"], how="left")
fc = [c for c in a.columns if c.startswith("f_")]
e = a[a["eligible"]]
pd.set_option("display.width", 250)
print("eligible buys: medians", e[fc].median().round(3).to_dict())
print("f_farm_held median by week:", e.groupby("week")["f_farm_held"].median().round(2).to_dict())
g = e[e["dead"] == 0]
print("\nAUC by week for: never-graduate | sudden death | slow death; and Spearman with a graduate's ret")
from scipy.stats import spearmanr
for c in fc:
    ws = [W.auc(x["dead"].to_numpy(), x[c].to_numpy(float)) for _, x in e.groupby("week")]
    fa = W.auc(pd.concat([g, e[e.fast == 1]])["fast"].to_numpy(), pd.concat([g, e[e.fast == 1]])[c].to_numpy(float))
    sl = W.auc(pd.concat([g, e[e.slow == 1]])["slow"].to_numpy(), pd.concat([g, e[e.slow == 1]])[c].to_numpy(float))
    sp = [spearmanr(x[c], x["ret"], nan_policy="omit")[0] for _, x in g.groupby("week")]
    print(f"{c:16s} dead {W.auc(e['dead'].to_numpy(), e[c].to_numpy(float)):.3f} [{' '.join(f'{v:.2f}' for v in ws)}]"
          f" sudden {fa:.3f} slow {sl:.3f} | grads' ret rho {spearmanr(g[c], g['ret'], nan_policy='omit')[0]:+.3f}"
          f" [{' '.join(f'{v:+.2f}' for v in sp)}]")
print("\nby fifth of the farmers' share held (all 48 days, in-sample description):")
e2 = e.assign(q=pd.qcut(e["f_farm_held"], 5, labels=False, duplicates="drop"))
print(e2.groupby("q").agg(n=("ret", "size"), farm_held=("f_farm_held", "median"), never_grad=("dead", "mean"),
                          sudden=("fast", "mean"), slow=("slow", "mean"), ret=("ret", "mean"),
                          ret_look=("ret_look", "mean"),
                          grad_ret=("ret", lambda s: s[e2.loc[s.index, "dead"] == 0].mean()),
                          grad_med=("ret", lambda s: s[e2.loc[s.index, "dead"] == 0].median())).round(3))


def farmer_rule(q=0.20):
    def proc(tr, te):
        thr = tr.loc[tr["eligible"], "f_farm_held"].quantile(1 - q)
        return (te["f_farm_held"] > thr).to_numpy()
    return proc


cols = W.feature_cols(a, ("w_", "x_"))


def cand(cols_, q=0.30):
    def proc(tr, te):
        p = M.pop(tr, "looks")
        med, iqr = M._prep(p, cols_)
        w = N.fit(M._tx(p, cols_, med, iqr), p["fast"].to_numpy(float))
        thr = np.quantile(M._tx(tr[tr["eligible"]], cols_, med, iqr) @ w[:-1], 1 - q)
        return M._tx(te, cols_, med, iqr) @ w[:-1] > thr
    return proc


def both(tr, te):
    return cand(cols)(tr, te) | farmer_rule()(tr, te)


print()
for name, proc in (("farmer rule (top fifth by share held)", farmer_rule()),
                   ("candidate", cand(cols)),
                   ("candidate OR farmer rule", both),
                   ("candidate + farmer features in the model", cand(cols + fc))):
    r = W.run(a, proc)
    o = W.score(r)
    late = r[r["day"] >= "2026-09-25"]
    gg = r[r["dead"] == 0]
    print(W.line(name, o), "| folds ret", o["folds_ret"], "look", o["folds_ret_look"], "| Sep 25 - Oct 6 lift",
          round(W._lift(late["ret"].to_numpy(float), late["skip"].to_numpy(bool)), 2),
          "| graduates' ret skipped/kept", round(gg.loc[gg["skip"], "ret"].mean(), 1),
          round(gg.loc[~gg["skip"], "ret"].mean(), 1))
