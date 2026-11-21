"""A reference selection procedure and its shuffle null (r2-audit): how much stitched lift a plain walk-forward
screen finds by chance on a feature table, so an agent's claim can be set against it.

The screen, per fold week W (training = the eligible buys of the weeks before W, expanding):
- every feature, both directions, skip shares 10%..50% (cut at the training quantile);
- pick the rule with the best training lift (kept mean - all mean, on ret), apply its cut to W.
Stitched lift over the 8 folds, on ret and ret_look. The null: ret and ret_look shuffled together within each day
(the features stay), the whole screen re-run.

python screen.py <features.parquet> [cols...] [--null N]
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import bar  # noqa: E402

SHARES = (0.1, 0.2, 0.3, 0.4, 0.5)


def table(fpath, cols=None):
    b = bar.base()
    f = pd.read_parquet(fpath)
    x = b[["mint", "day", "week", "ret", "ret_look"]].merge(f, on=["mint", "day"], how="left", suffixes=("", "_f"))
    num = [c for c in f.columns if c not in ("mint", "day") and pd.api.types.is_numeric_dtype(f[c])]
    num = [c for c in (cols or num) if c in x and c not in ("ret", "ret_look", "week")]
    return x.reset_index(drop=True), num


def fit_fold(X, r, tr):
    """The best (feature, direction, cut) on the training rows by training lift; NaN features never skip."""
    best = (-np.inf, None)
    rt = r[tr]
    base_m = rt.mean()
    for j in range(X.shape[1]):
        v = X[tr, j]
        ok = ~np.isnan(v)
        if ok.sum() < 50:
            continue
        for s in SHARES:
            for hi in (True, False):
                cut = np.nanquantile(v, 1 - s if hi else s)
                skip = ok & ((v > cut) if hi else (v < cut))
                if skip.mean() > 0.5 or skip.sum() == 0:
                    continue
                lv = rt[~skip].mean() - base_m
                if lv > best[0]:
                    best = (lv, (j, hi, cut))
    return best[1]


def walk(X, r, weeks):
    keep = np.ones(len(r), bool)
    picks = {}
    for w in bar.FOLDS:
        tr = weeks < w
        te = weeks == w
        rule = fit_fold(X, r, tr)
        picks[w] = rule
        if rule is None:
            continue
        j, hi, cut = rule
        v = X[te, j]
        keep[te] = ~(~np.isnan(v) & ((v > cut) if hi else (v < cut)))
    return keep, picks


def stitched(keep, r, weeks, mask):
    m = mask & ~np.isnan(r)
    return float(r[m & keep].mean() - r[m].mean())


def main():
    args = sys.argv[1:]
    nnull = 0
    if "--null" in args:
        i = args.index("--null")
        nnull = int(args[i + 1])
        args = args[:i] + args[i + 2:]
    if "--prefix" in args:                      # e.g. t_,w_,x_ (a table that also holds outcome columns)
        i = args.index("--prefix")
        pre = tuple(args[i + 1].split(","))
        args = args[:i] + args[i + 2:]
        cols0 = [c for c in pd.read_parquet(args[0]).columns if c.startswith(pre)]
        x, cols = table(args[0], cols0)
    else:
        x, cols = table(args[0], args[1:] or None)
    X = x[cols].to_numpy(float)
    weeks = x["week"].to_numpy()
    infold = np.isin(weeks, bar.FOLDS)
    r, rl = x["ret"].to_numpy(float), x["ret_look"].to_numpy(float)
    keep, picks = walk(X, r, weeks)
    obs = stitched(keep, r, weeks, infold)
    print(f"{len(cols)} features; stitched lift ret {obs:+.2f}, ret_look {stitched(keep, rl, weeks, infold):+.2f}, "
          f"kept {keep[infold].mean():.1%}")
    for w, p in picks.items():
        print(" ", w, None if p is None else (cols[p[0]], ">" if p[1] else "<", round(float(p[2]), 4)))
    if nnull:
        rng = np.random.default_rng(1)
        days = x["day"].to_numpy()
        groups = [np.nonzero(days == d)[0] for d in sorted(set(days))]
        null = []
        for k in range(nnull):
            rs, rls = r.copy(), rl.copy()
            for ix in groups:
                p = rng.permutation(ix)
                rs[ix], rls[ix] = r[p], rl[p]
            kk, _ = walk(X, rs, weeks)
            null.append(stitched(kk, rs, weeks, infold))
            if k % 10 == 9:
                print(f"  null {k + 1}: mean {np.mean(null):+.2f}, p95 {np.quantile(null, .95):+.2f}", flush=True)
        null = np.array(null)
        print(f"null ({nnull} within-day shuffles, the screen re-run): mean {null.mean():+.2f}, p95 "
              f"{np.quantile(null, .95):+.2f}, max {null.max():+.2f}; share >= observed {(null >= obs).mean():.3f}")


if __name__ == "__main__":
    main()
