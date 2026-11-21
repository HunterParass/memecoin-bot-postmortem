"""quiet/frenzy with its two cuts re-chosen on each fold's training weeks (r2-audit's own grid), against round 1's
fixed cuts (n60 < 30, buy60 > 0.70; fitted on Aug 10 - Sep 6): how much of its 8-fold lift is the in-sample cut.
Also its lift on folds 1-4 (Aug 17 - Sep 13: round 1's discovery) and 5-8 (Sep 14 - Oct 5: round 1's holdout)."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import bar  # noqa: E402
import nulls  # noqa: E402

NS = (10, 20, 30, 40, 50, 60)
BS = (0.60, 0.65, 0.70, 0.75, 0.80)


def flags(x, n_cut, b_cut):
    n, b = x["n60"].to_numpy(float), x["buy60"].to_numpy(float)
    return (np.where(np.isfinite(n), n < n_cut, False) | np.where(np.isfinite(b), b > b_cut, False))


def main():
    b = bar.base()
    f = pd.read_parquet(HERE / "cache" / "feats.parquet")
    x = b.merge(f, on=["mint", "day"]).reset_index(drop=True)
    r = np.clip(x["ret"].to_numpy(float), None, 200)
    wk = x["week"].to_numpy()
    skip = np.zeros(len(x), bool)
    for w in bar.FOLDS:
        tr, te = wk < w, wk == w
        best = None
        for nc in NS:
            for bc in BS:
                s = flags(x, nc, bc)
                if s[tr].mean() > 0.5:
                    continue
                lv = r[tr & ~s].mean() - r[tr].mean()
                if best is None or lv > best[0]:
                    best = (lv, nc, bc)
        print(w, "cuts chosen on the weeks before:", best[1:], f"training lift {best[0]:+.2f}")
        skip[te] = flags(x, best[1], best[2])[te]
    keep_refit = {(m, d): not s for m, d, s in zip(x["mint"], x["day"], skip)}
    fixed = flags(x, 30, 0.70)
    keep_fixed = {(m, d): not s for m, d, s in zip(x["mint"], x["day"], fixed)}
    for name, k in (("fixed (round 1's cuts)", keep_fixed), ("re-fit each fold", keep_refit)):
        for col in ("ret", "ret_look"):
            print(name, nulls.lline(nulls.lift(k, b, col, perms=500)))
        for part, ws in (("folds 1-4", bar.FOLDS[:4]), ("folds 5-8", bar.FOLDS[4:])):
            print("   ", part, nulls.lline(nulls.lift(k, b, "ret", weeks=ws, perms=200)))


if __name__ == "__main__":
    main()
