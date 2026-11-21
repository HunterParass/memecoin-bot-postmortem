"""r2-nevergrad: the protocol's rolling walk-forward and its score (FILTER_ROUND2.md, the amended bar).

Folds: the 8 ISO weeks Aug 17 - Oct 5. For each, a procedure sees only rows of earlier weeks (their outcomes are all
public before the test week starts: a buy closes within ~2 h 5 min) and returns which of the week's eligible buys to
skip. Score: the LIFT = kept buys' mean minus all eligible buys' mean, stitched over the 8 weeks, on ret and
ret_look, with a 90% interval by resampling whole days, the folds with a positive lift, the share kept and the kept
buys' own mean. The random-skip test shuffles outcomes within each day and re-runs the whole procedure.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QLAB_HOLDOUT_FROM", "2099-12-31")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import qlab  # noqa: E402

CACHE = HERE / "cache"
FOLDS = ["2026-08-17", "2026-08-24", "2026-08-31", "2026-09-07", "2026-09-14", "2026-09-21", "2026-09-28",
         "2026-10-05"]


def load():
    a = pd.read_parquet(CACHE / "feats_all.parquet")
    a["week"] = a["day"].map(qlab.week_of)
    lf = CACHE / "labels.parquet"
    if lf.exists():
        a = a.merge(pd.read_parquet(lf), on=["mint", "day"], how="left")
        # labels from the future, for training only: the sudden deaths and the slow ones
        a["fast"] = ((a["dead"] == 1) & (a["px_300"] < 0.5)).astype(int)
        a["slow"] = ((a["dead"] == 1) & ~(a["px_300"] < 0.5)).astype(int)
    a = a.sort_values(["day", "D"]).reset_index(drop=True)
    return a


def feature_cols(a, prefixes=("t_", "w_", "x_")):
    return [c for c in a.columns if c.startswith(tuple(prefixes))]


def run(a, proc, folds=FOLDS):
    """proc(train, test) -> boolean skip array for test's rows (test = the week's eligible buys). Returns a frame of
    the test buys with `skip`."""
    out = []
    for w in folds:
        tr = a[a["week"] < w]
        te = a[(a["week"] == w) & a["eligible"]]
        if not len(te):
            continue
        sk = np.asarray(proc(tr, te), bool)
        out.append(te[["mint", "day", "week", "ret", "ret_look", "dead"]].assign(skip=sk))
    return pd.concat(out, ignore_index=True)


def _lift(ret, skip):
    ok = ~np.isnan(ret)
    ret, skip = ret[ok], skip[ok]
    if (~skip).sum() == 0:
        return np.nan
    return ret[~skip].mean() - ret.mean()


def score(r, boot=2000, seed=7):
    o = {"n": len(r), "kept": float(1 - r["skip"].mean())}
    rng = np.random.default_rng(seed)
    days = sorted(r["day"].unique())
    by = {d: g for d, g in r.groupby("day")}
    for col in ("ret", "ret_look"):
        x = r[col].to_numpy(float)
        s = r["skip"].to_numpy(bool)
        o[f"lift_{col}"] = _lift(x, s)
        ok = ~np.isnan(x)
        o[f"kept_mean_{col}"] = float(x[ok & ~s].mean()) if (ok & ~s).any() else np.nan
        o[f"all_mean_{col}"] = float(x[ok].mean())
        o[f"gain_{col}"] = float(-x[ok & s].sum() / ok.sum())
        fl = [_lift(g[col].to_numpy(float), g["skip"].to_numpy(bool)) for _, g in r.groupby("week")]
        o[f"folds_{col}"] = [round(float(v), 2) for v in fl]
        o[f"folds_pos_{col}"] = int(sum(v > 0 for v in fl))
        # per-day sums for the bootstrap
        dd = np.array([[np.nansum(np.where(by[d]["skip"], 0, by[d][col])), (~by[d]["skip"] & by[d][col].notna()).sum(),
                        np.nansum(by[d][col]), by[d][col].notna().sum()] for d in days], float)
        pick = rng.integers(0, len(days), (boot, len(days)))
        t = dd[pick].sum(axis=1)
        lf = t[:, 0] / np.maximum(t[:, 1], 1) - t[:, 2] / np.maximum(t[:, 3], 1)
        o[f"lo_{col}"], o[f"hi_{col}"] = float(np.quantile(lf, 0.05)), float(np.quantile(lf, 0.95))
    o["dead_skipped"] = float(r.loc[r["dead"] == 1, "skip"].mean())
    o["grad_kept"] = float(1 - r.loc[r["dead"] == 0, "skip"].mean())
    return o


def line(name, o):
    return (f"{name}: kept {o['kept']:.0%}; lift ret {o['lift_ret']:+.2f} (90% {o['lo_ret']:+.2f} to {o['hi_ret']:+.2f}), "
            f"folds+ {o['folds_pos_ret']}/8; lift ret_look {o['lift_ret_look']:+.2f} ({o['lo_ret_look']:+.2f} to "
            f"{o['hi_ret_look']:+.2f}), folds+ {o['folds_pos_ret_look']}/8; kept mean {o['kept_mean_ret']:+.2f} / "
            f"{o['kept_mean_ret_look']:+.2f}; never-grads skipped {o['dead_skipped']:.0%}, graduates kept "
            f"{o['grad_kept']:.0%}")


def shuffled(a, rng):
    """Outcomes shuffled within each day: among the eligible buys (ret, ret_look, dead together) and among the other
    looks (dead). Features stay with their coins."""
    b = a.copy()
    cols = ["ret", "ret_look", "dead"]
    for el, cs in ((True, cols), (False, ["dead"])):
        sub = b[b["eligible"] == el]
        for _, idx in sub.groupby("day").groups.items():
            idx = np.asarray(idx)
            perm = rng.permutation(idx)
            b.loc[idx, cs] = a.loc[perm, cs].to_numpy()
    b["dead"] = b["dead"].astype(int)
    return b


def null_test(a, proc, real, n=200, seed=11):
    """How often the same procedure on shuffled outcomes reaches the real lift (on ret, on ret_look, on both)."""
    rng = np.random.default_rng(seed)
    hits = np.zeros(3)
    ls = []
    for _ in range(n):
        r = run(shuffled(a, rng), proc)
        l1 = _lift(r["ret"].to_numpy(float), r["skip"].to_numpy(bool))
        l2 = _lift(r["ret_look"].to_numpy(float), r["skip"].to_numpy(bool))
        ls.append(l1)
        hits += [l1 >= real["lift_ret"], l2 >= real["lift_ret_look"],
                 (l1 >= real["lift_ret"]) and (l2 >= real["lift_ret_look"])]
    return {"n": n, "p_ret": (hits[0] + 1) / (n + 1), "p_look": (hits[1] + 1) / (n + 1),
            "p_both": (hits[2] + 1) / (n + 1), "null_mean": float(np.nanmean(ls)), "null_p95": float(np.nanquantile(ls, 0.95))}


def auc(y, s):
    from scipy.stats import rankdata

    ok = ~np.isnan(s)
    y, s = y[ok], s[ok]
    n1, n0 = y.sum(), (1 - y).sum()
    if n1 == 0 or n0 == 0:
        return np.nan
    r = rankdata(s)
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))
