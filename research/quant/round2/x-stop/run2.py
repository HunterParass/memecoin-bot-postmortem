"""x-stop, batch 2: the follow-ups on batch 1 (all counted): cross-fitted Longstaff-Schwartz, the agent's end as the
forced sale, neighbours of the one variant that looked alive (ridge, targets clipped), and the model used on one
side of the hybrid's call only."""
import sys
import time

import numpy as np

import xstop as S
from run1 import log, lsm
from xpanel import GRID, K, build

RC = dict(model="ridge", basis="small", lam=0.05, win=6, clip=1.0)


def first_after(P, k0, margin=0.0, default=K - 1):
    n = P.shape[0]
    tau = np.full(n, default)
    done = np.zeros(n, bool)
    for k in range(k0, P.shape[1]):
        ex = (P[:, k] < -margin) & ~done & np.isfinite(P[:, k])
        tau[ex] = k
        done |= ex
    return tau


def held_only(**kw):
    """The hybrid's g+30 sale stays; the model only times the sale of the coins the hybrid holds."""
    def fa(d, tr, te):
        f = S.lsm_fit(d, tr, **kw)
        _, P = S.lsm_apply(d, te, f, want_pred=True)
        h = S.hybrid_tau(d, te)
        k30 = S.k_of(30)
        t = first_after(P, k30 + 1, default=f["KL"])
        return np.where(h == k30, k30, t)
    return fa


def weak_only(**kw):
    """The hybrid's held coins stay (sold at g+300); the model times the coins the hybrid sells at g+30."""
    def fa(d, tr, te):
        f = S.lsm_fit(d, tr, **kw)
        t = S.lsm_apply(d, te, f)
        h = S.hybrid_tau(d, te)
        return np.where(h == S.k_of(30), t, h)
    return fa


VARIANTS = {
    "lsm_ridge_clip1_cf5": lsm(**RC, cf=5),
    "lsm_ridge_raw_cf5": lsm(model="ridge", basis="small", lam=0.05, win=6, cf=5),
    "lsm_gbm_cf5": lsm(model="gbm", win=4, step=3, cf=5),
    "lsm_gbm_clip1_cf5": lsm(model="gbm", win=4, step=3, clip=1.0, cf=5),
    "lsm_ridge_clip1_end330": lsm(**RC, last_s=330.0),
    "lsm_ridge_clip1_cf5_end330": lsm(**RC, cf=5, last_s=330.0),
    "lsm_gbm_cf5_end330": lsm(model="gbm", win=4, step=3, cf=5, last_s=330.0),
    "lsm_ridge_clip0.5": lsm(**{**RC, "clip": 0.5}),
    "lsm_ridge_clip2": lsm(**{**RC, "clip": 2.0}),
    "lsm_ridge_clip1_lam0.2": lsm(**{**RC, "lam": 0.2}),
    "lsm_ridge_clip1_win12": lsm(**{**RC, "win": 12}),
    "lsm_ridge_clip1_step3": lsm(**RC, step=3),
    "lsm_ridge_clip1_held_only": held_only(**RC),
    "lsm_ridge_clip1_weak_only": weak_only(**RC),
}

if __name__ == "__main__":
    d = build()
    for name in (sys.argv[1:] or list(VARIANTS)):
        t0 = time.time()
        taus = S.walk(d, VARIANTS[name])
        sc = S.score(S.rets(d, taus))
        ss = np.array([GRID[t] for t in taus.values()])
        qs = np.quantile(ss, [0.1, 0.25, 0.5, 0.75, 0.9])
        log(name, sc, {"sale_s_quartiles": [float(x) for x in qs], "secs": time.time() - t0})
        print("     sale time g+ 10/25/50/75/90%:", qs, f"({time.time() - t0:.0f} s)", flush=True)
