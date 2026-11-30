"""Checks added after the results were read (labelled so in RESULTS.md); no bar.

Usage: python -I checks_after.py <this folder> panel.npz meta.csv filings_ok.csv.gz screener.json start out.json

The gap between the insider's trade and the follower's buy, per signal of "all purchases" (the stock against SPY
from the open after the trade date to the follower's open): mean, median, and split by how many trading days apart
the two buys are.
"""
import json
import sys

import numpy as np

sys.path.insert(0, sys.argv[1])
import analyze as A  # noqa: E402

panel, meta, filings, screener, start, out = sys.argv[2:8]
A.START = start
d = A.Data(panel, screener, meta)
F = A.load_filings(filings, d)
E, _ = A.build_events(d, F)
ii = A.variant_signals(d, E, "A")
jj, ef, ei = E["j"][ii], E["e"][ii], np.minimum(E["ei"][ii], d.T - 1)
with np.errstate(invalid="ignore", divide="ignore"):
    gap = d.p(ef, jj) / d.p(ei, jj) - d.p(ef, d.spy) / d.p(ei, d.spy)
ok = np.isfinite(gap)
res = {"gap_all": {"n": int(ok.sum()), "mean": float(gap[ok].mean()), "median": float(np.median(gap[ok])),
                   "share_pos": float((gap[ok] > 0).mean())}}
same = ok & (ei == ef)
res["gap_zero_days_share"] = float(same.sum() / ok.sum())
lag = ef - ei
for lo, hi, name in ((1, 1, "1 trading day"), (2, 3, "2-3 trading days"), (4, 10, "4-10 trading days"),
                     (11, 10 ** 6, "11+ trading days")):
    m = ok & (lag >= lo) & (lag <= hi)
    if m.any():
        res[f"gap_{name}"] = {"n": int(m.sum()), "mean": float(gap[m].mean()), "median": float(np.median(gap[m]))}
json.dump(res, open(out, "w"), indent=1)
print(json.dumps(res, indent=1))
