"""r2-stack: the same-share random skip for variants whose procedure reads no outcome (round 1's fixed cuts, CF's
feature quantile): re-running such a procedure on shuffled outcomes gives the same skips, so the null is the
within-day permutation of (ret, ret_look) against the fixed keep vector. Exact and fast: 100,000 permutations.

    python perm.py NAME [NAME ...]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import stack as S  # noqa: E402

NO_OUTCOME = {"QF", "TQ", "KS", "SS", "CF", "QF|TQ@fixed", "TQ|CF@fixed", "QF|CF@fixed", "QF|TQ|CF@fixed",
              "vote>=2_F@fixed", "TQ|KS@fixed", "KS|CF@fixed", "QF|KS@fixed"}


def perm_null(e, keep, col, n=100_000, seed=5, chunk=2000):
    fw = S.folds(e)
    oos = e["week"].isin(fw).to_numpy() & np.isfinite(e[col].to_numpy(float))
    r = e.loc[oos, col].to_numpy(float)
    k = keep[oos]
    days = e.loc[oos, "day"].to_numpy()
    real = r[k].mean() - r.mean()
    rng = np.random.default_rng(seed)
    groups = [np.nonzero(days == d)[0] for d in sorted(set(days))]
    hits, lifts = 0, []
    nk = k.sum()
    for start in range(0, n, chunk):
        m = min(chunk, n - start)
        R = np.empty((m, len(r)))
        for g in groups:
            # each row: the day's outcomes in a random order
            R[:, g] = r[g][np.argsort(rng.random((m, len(g))), axis=1)]
        lk = R[:, k].sum(axis=1) / nk - R.mean(axis=1)
        hits += int((lk >= real).sum())
        lifts.append(lk)
    la = np.concatenate(lifts)
    return {"real": float(real), "null_mean": float(la.mean()), "null_sd": float(la.std()),
            "null_max": float(la.max()), "p": (hits + 1) / (n + 1), "n": n}


def main(names):
    e = S.table()
    K = pd.read_parquet(S.CACHE / "wf_keeps.parquet")
    out = {}
    for name in names:
        assert name in NO_OUTCOME, f"{name}: its procedure reads outcomes; use stack.py null"
        keep = K[name].to_numpy(bool)
        out[name] = {"kept": float(keep[e["week"].isin(S.folds(e)).to_numpy()].mean()),
                     "ret": perm_null(e, keep, "ret"), "ret_look": perm_null(e, keep, "ret_look", seed=6)}
        print(name, json.dumps(out[name]), flush=True)
    p = S.CACHE / "perm.json"
    old = json.loads(p.read_text()) if p.exists() else {}
    old.update(out)
    p.write_text(json.dumps(old, indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
