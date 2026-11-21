"""r2-nevergrad: what separates the never-graduates at the decision. Each feature's AUC for "never graduates", by
week, on the rule's eligible buys and on every look that said "bought" (more labels)."""
import sys

import numpy as np
import pandas as pd

import ng_wf as W

a = W.load()
cols = W.feature_cols(a)
weeks = sorted(a["week"].unique())
rows = []
for c in cols:
    r = {"f": c}
    for name, sub in (("elig", a[a["eligible"]]), ("all", a)):
        y = sub["dead"].to_numpy()
        s = sub[c].to_numpy(float)
        r[f"auc_{name}"] = W.auc(y, s)
        ws = [W.auc(g["dead"].to_numpy(), g[c].to_numpy(float)) for _, g in sub.groupby("week")]
        r[f"wk_{name}"] = " ".join(f"{v:.2f}" for v in ws)
        side = np.sign(r[f"auc_{name}"] - 0.5)
        r[f"same_{name}"] = int(sum(np.sign(v - 0.5) == side for v in ws))
        r[f"min_{name}"] = min(abs(v - 0.5) if np.sign(v - 0.5) == side else -abs(v - 0.5) for v in ws)
    rows.append(r)
u = pd.DataFrame(rows)
u["edge"] = (u["auc_all"] - 0.5).abs()
u = u.sort_values("edge", ascending=False)
pd.set_option("display.width", 250)
pd.set_option("display.max_rows", 400)
pd.set_option("display.max_colwidth", 80)
print("weeks:", weeks, "n elig", int(a["eligible"].sum()), "n all", len(a), "dead elig", a[a.eligible].dead.mean(),
      "dead all", a.dead.mean())
print(u[["f", "auc_elig", "same_elig", "auc_all", "same_all", "min_all", "wk_elig", "wk_all"]].to_string(index=False))
u.to_csv(W.HERE / "out_univariate.csv", index=False)
