"""r2-stack's candidate QF|TQ (tuned: each survivor's cut re-chosen per fold, then OR-ed) re-run with r2-audit's own
code and features (feats.py: n60, buy60, nsell5 at decision_ts, equal to theirs on every buy), and its shuffle null
with enough draws to read a p near 0.05/81.

Per fold w (training = eligible buys of earlier weeks closed before w starts):
- QF: skip n60 < its training q_a quantile or buy60 > its training 1 - q_b quantile, (q_a, q_b) in {.1,.2,.3}^2;
- TQ: skip nsell5 < k, k in {1, 2, 3};
- each picked alone by the best training lift on ret clipped at +200%, with at least 60% of training buys kept;
- the fold's buys skipped when either fires (a missing value never skips).

python stack_rerun.py [NULL_N] [--fixed]     (--fixed: round 1's cuts, no choice: the fixed-flag variant)
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import bar  # noqa: E402
import nulls  # noqa: E402

QS = (0.1, 0.2, 0.3)


def prep():
    b = bar.base()
    f = pd.read_parquet(HERE / "cache" / "feats.parquet")
    x = b.merge(f, on=["mint", "day"]).sort_values(["day", "decision_ts"]).reset_index(drop=True)
    wk = x["week"].to_numpy()
    ex = x["exit_ts"].fillna(np.inf).to_numpy(float)
    trm = {w: (wk < w) & (ex < pd.Timestamp(w, tz="UTC").timestamp()) for w in bar.FOLDS}
    n, bs, ns = (x[c].to_numpy(float) for c in ("n60", "buy60", "nsell5"))
    cand = {}
    for w in bar.FOLDS:
        tm = trm[w]
        qf = []
        for qa in QS:
            ca = np.quantile(n[tm & np.isfinite(n)], qa)
            for qb in QS:
                cb = np.quantile(bs[tm & np.isfinite(bs)], 1 - qb)
                qf.append(((qa, qb, ca, cb), np.where(np.isfinite(n), n < ca, False)
                           | np.where(np.isfinite(bs), bs > cb, False)))
        tq = [((k,), np.where(np.isfinite(ns), ns < k - 0.5, False)) for k in (1, 2, 3)]
        cand[w] = (qf, tq)
    fixed = (np.where(np.isfinite(n), n < 30, False) | np.where(np.isfinite(bs), bs > 0.70, False)
             | np.where(np.isfinite(ns), ns < 0.5, False))
    return x, wk, trm, cand, fixed


def pick(cands, rc, tm):
    best, bl = None, -np.inf
    for lab, f in cands:
        k = ~f[tm]
        if k.mean() < 0.6:
            continue
        lv = rc[tm][k].mean() - rc[tm].mean()
        if lv > bl:
            best, bl = (lab, f), lv
    return best


def run(r, wk, trm, cand):
    rc = np.clip(r, None, 200.0)
    skip = np.zeros(len(r), bool)
    labs = {}
    for w in bar.FOLDS:
        te = wk == w
        qf = pick(cand[w][0], rc, trm[w])
        tq = pick(cand[w][1], rc, trm[w])
        labs[w] = (qf[0] if qf else None, tq[0] if tq else None)
        f = (qf[1] if qf else 0) | (tq[1] if tq else 0)
        skip[te] = np.asarray(f, bool)[te]
    return skip, labs


def stitched(r, skip, wk):
    m = np.isin(wk, bar.FOLDS) & ~np.isnan(r)
    return r[m & ~skip].mean() - r[m].mean()


def main():
    a = sys.argv[1:]
    nnull = int(a[0]) if a and a[0].isdigit() else 0
    x, wk, trm, cand, fixed = prep()
    r, rl = x["ret"].to_numpy(float), x["ret_look"].to_numpy(float)
    b = bar.base()
    if "--fixed" in a:
        skip = fixed & np.isin(wk, bar.FOLDS)
    else:
        skip, labs = run(r, wk, trm, cand)
        for w, lb in labs.items():
            print(" ", w, "QF (q_a, q_b, n cut, buy cut):", tuple(round(float(v), 3) for v in lb[0]), "TQ k:", lb[1])
    keep = {(m, d): not s for m, d, s in zip(x["mint"], x["day"], skip)}
    real = {}
    for col in ("ret", "ret_look"):
        real[col] = nulls.lift(keep, b, col, perms=300)
        print("QF|TQ" + (" fixed" if "--fixed" in a else " tuned"), nulls.lline(real[col]), flush=True)
    if not nnull:
        return
    rng = np.random.default_rng(23)
    groups = [np.nonzero(x["day"].to_numpy() == d)[0] for d in sorted(set(x["day"]))]
    z = np.empty((nnull, 2))
    shares = np.empty(nnull)
    for k in range(nnull):
        perm = np.arange(len(x))
        for g in groups:
            perm[g] = g[rng.permutation(len(g))]
        rs, rls = r[perm], rl[perm]
        sk = (fixed & np.isin(wk, bar.FOLDS)) if "--fixed" in a else run(rs, wk, trm, cand)[0]
        z[k] = stitched(rs, sk, wk), stitched(rls, sk, wk)
        shares[k] = 1 - sk[np.isin(wk, bar.FOLDS)].mean()
    lr, ll = real["ret"]["lift"], real["ret_look"]["lift"]
    from scipy.stats import norm

    for j, (name, lv) in enumerate((("ret", lr), ("ret_look", ll))):
        p = ((z[:, j] >= lv).sum() + 1) / (nnull + 1)
        print(f"null {name} ({nnull} within-day shuffles, my re-run of the whole tuned procedure): mean "
              f"{z[:, j].mean():+.2f} sd {z[:, j].std():.2f} p95 {np.quantile(z[:, j], .95):+.2f} p99.9 "
              f"{np.quantile(z[:, j], .999):+.2f} max {z[:, j].max():+.2f}; empirical p {p:.5f}; normal p "
              f"{norm.sf((lv - z[:, j].mean()) / z[:, j].std()):.6f}; null kept {shares.mean():.1%}")
    both = (((z[:, 0] >= lr) & (z[:, 1] >= ll)).sum() + 1) / (nnull + 1)
    print(f"both columns at once: p {both:.5f}; the bar at 81 variants: 0.05/81 = {0.05 / 81:.5f}")


if __name__ == "__main__":
    main()
