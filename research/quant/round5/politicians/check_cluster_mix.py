"""What the cluster (F2) signals are: sector and size mix vs all purchases, top stocks; QQQ vs SPY (a check)."""
import collections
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
for name, idx in (("B", buy), ("F2", buy[f2])):
    sec = collections.Counter(d.sector_names[d.sec[j]] for j in S["j"][idx])
    q = collections.Counter(int(d.q[e, j]) for e, j in zip(S["e"][idx], S["j"][idx]))
    top = collections.Counter(d.syms[j] for j in S["j"][idx]).most_common(12)
    n = len(idx)
    print(name, n, "top size fifth share %.0f%%" % (100 * q[4] / n),
          "sectors:", {k: "%.0f%%" % (100 * v / n) for k, v in sec.most_common(5)})
    print("   most bought:", top)
for s in ("QQQ",):
    j = d.j_of[s]
    a, b = int(np.searchsorted(d.days, np.datetime64("2014-02-03", "D").astype(np.int64))), d.T - 1
    yrs = (b - a) / 252
    print(s, "a year %.1f%%" % (100 * ((d.O[b, j] / d.O[a, j]) ** (1 / yrs) - 1)),
          "SPY %.1f%%" % (100 * ((d.O[b, d.spy] / d.O[a, d.spy]) ** (1 / yrs) - 1)))
