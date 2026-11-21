"""x-entry: what the fitted LSM entry does (lsm_gbm_k12_buy): when it buys, and the state then."""
import json
import numpy as np
import pandas as pd
import xlsm, xpol

ct, st = xpol.load()
oos = xpol.oos_mask(ct)
pol, bought, waits = xlsm.walk(ct, st, k_h=12, fallback="buy", kind="gbm", lam=30.0)
k = xlsm.walk.k
print("chosen k (OOS):", k[oos].value_counts(dropna=False).sort_index().to_dict())
k.to_frame("k").assign(pol=pol, bought=bought).to_parquet(xpol.CACHE / "lsm_gbm_k12_buy_choice.parquet")
# the state at the chosen scan against the state at the forced scan
s = st.set_index(["ci", "k"])
rows = [(ci, int(kk)) for ci, kk in k[oos].dropna().items()]
ch = s.loc[rows]
early = ch.index.get_level_values(1) < 12
for f in ["x", "dd", "mom10", "mom30", "net30", "n30", "eta", "x0"]:
    print(f, "bought before the deadline: median %.3f" % ch[f][early].median(), "| at the deadline: %.3f" % ch[f][~early].median())
d = (pol - ct["ref"])[oos]
print("gain by chosen k:", d.groupby(k[oos].fillna(-1)).agg(["count", "mean"]).round(2).to_dict())
