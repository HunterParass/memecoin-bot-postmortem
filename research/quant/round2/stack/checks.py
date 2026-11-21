"""r2-stack: robustness reads of the leading variants (no new selection; these are reads of variants already scored).

    python checks.py     lift by half (round 1's discovery folds vs its holdout folds), on clipped and trimmed
                         returns, skipped buys' graduation, and the increment over QF alone
"""
from __future__ import annotations

import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
warnings.filterwarnings("ignore")
import stack as S  # noqa: E402

NAMES = ["QF_tuned", "TQ_tuned", "CF", "QF|TQ", "vote_k_F", "OR_greedy_F", "QF|TQ@fixed", "QF", "OR3_joint"]


def main():
    e = S.table()
    K = pd.read_parquet(S.CACHE / "wf_keeps.parquet")
    j = pd.read_parquet(S.CACHE / "wf_keeps_extra.parquet") if (S.CACHE / "wf_keeps_extra.parquet").exists() else None
    oos = e["week"].isin(S.folds(e)).to_numpy()
    r = e["ret"].to_numpy(float)
    g = e["grad"].to_numpy(float)
    first = e["week"].isin(S.folds(e)[:4]).to_numpy()
    rows = []
    for n in NAMES:
        if n in K:
            k = K[n].to_numpy(bool)
        elif j is not None and n in j:
            k = j[n].to_numpy(bool)
        else:
            continue
        out = {"variant": n, "kept": k[oos].mean()}
        for lab, m in (("all8", oos), ("folds1-4", oos & first), ("folds5-8", oos & ~first)):
            out[f"lift {lab}"] = S.lift_of(r[m], k[m])
        rc = np.clip(r, None, 100.0)
        out["lift clip+100"] = S.lift_of(rc[oos], k[oos])
        # trimmed: drop the top 1% of all OOS buys from both sides
        cut = np.quantile(r[oos], 0.99)
        t = oos & (r < cut)
        out["lift w/o top1%"] = S.lift_of(r[t], k[t])
        out["skipped grad"] = np.nanmean(g[oos & ~k])
        out["kept grad"] = np.nanmean(g[oos & k])
        out["skipped mean"] = r[oos & ~k].mean()
        rows.append(out)
    print(pd.DataFrame(rows).round(2).to_string(index=False))
    # the increment over QF alone: the buys QF|TQ skips that QF_tuned keeps
    q, qt = K["QF_tuned"].to_numpy(bool), K["QF|TQ"].to_numpy(bool)
    extra = oos & q & ~qt
    print(f"\nQF|TQ skips {extra.sum()} OOS buys that QF_tuned keeps: mean {r[extra].mean():+.2f}%, graduated "
          f"{np.nanmean(g[extra]):.1%}; QF_tuned skips {(oos & ~q).sum()} at {r[oos & ~q].mean():+.2f}%")
    wk = e["week"].to_numpy()
    print("by fold, the extra skips' mean:", {w: round(float(r[extra & (wk == w)].mean()), 1) if (extra & (wk == w)).any()
                                               else None for w in S.folds(e)})


if __name__ == "__main__":
    main()
