"""F2 cluster, 12-month hold, fitting years: the monthly excess and how many stocks were held (a check)."""
import sys

import numpy as np

sys.path.insert(0, sys.argv[1])
import analyze as A  # noqa: E402

work, screener = sys.argv[2], sys.argv[3]
d = A.Data(f"{work}/panel.npz", screener, f"{work}/meta.csv")
S = A.load_signals(f"{work}/signals.csv", d)
keep = np.isfinite(d.O[S["e"], S["j"]]) & d.liquid[S["e"], S["j"]]
S = {k: v[keep] for k, v in S.items()}
buy = np.where(S["side"] == "buy")[0]
f2 = A.cluster_flags(S, buy)
idx = buy[f2 & (S["fd"][buy] < np.datetime64(A.CUT))]
nulls, _ = A.draw_null(d, S["j"][idx], S["e"][idx], 252, np.random.default_rng(1))
r = A.stats_block(d, S["j"][idx], S["e"][idx], 252, "fit", nulls, "buy")
mo = r["_monthly"]
ex = np.array(mo["follower"]) - np.array(mo["spy"])
R, has, start = A.portfolio(d, S["j"][idx], S["e"][idx], 252, np.ones(len(idx)), A.COST, 0, d.cut_idx)
first = [i for i, m in enumerate(mo["months"]) if m >= "2014"][:14]
for i in first:
    t = np.where(d.month[: d.cut_idx] == np.datetime64(mo["months"][i]))[0]
    print(mo["months"][i], "excess %+.2f%%" % (ex[i] * 100), "avg value held %.1f" % start[t].mean())
print("mean all %.3f; without 2014 months %.3f" % (ex.mean() * 100,
                                                    ex[[m >= "2015" for m in mo["months"]]].mean() * 100))
print("P", r["port"]["P"], "vs null P", r["vs_null"]["P"])
