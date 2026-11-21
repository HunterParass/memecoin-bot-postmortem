"""x-stop, batch 1: the pre-specified methods, each walked forward over the 8 weeks (fit on earlier weeks only),
paired with today's hybrid (exitsim's, on the same buys). Every variant is logged in variants.jsonl."""
import json
import sys
import time

import numpy as np

import xstop as S
from xpanel import GRID, K, build
from xload import HERE

LOG = HERE / "variants.jsonl"


def log(name, sc, extra=None):
    with LOG.open("a") as f:
        f.write(json.dumps({"name": name, **{k: v for k, v in sc.items()}, **(extra or {})}) + "\n")
    print(S.line(name, sc), flush=True)


def lsm(**kw):
    def fa(d, tr, te):
        return S.lsm_apply(d, te, S.lsm_fit(d, tr, **kw))
    return fa


def dp(**kw):
    def fa(d, tr, te):
        return S.dp_apply(d, te, S.dp_fit(d, tr, **kw))
    return fa


def best_fixed(d, tr, te):
    ent = np.array([m["entry_px"] for m in d["meta"] if m["pool"]])   # meta order == row order for pool rows
    cur = [S.net(ent[tr], d["fill"][tr, k]).mean() for k in range(K)]
    return np.full(len(te), int(np.argmax(cur)))


HYB_GRID = [(j, b, s) for j in (15.0, 30.0, 60.0) for b in (0.9, 1.0, 1.1, 1.2, 1.3, 1.4) for s in (180.0, 240.0,
                                                                                                    300.0, 330.0)]


def best_hybrid(d, tr, te):
    ent = np.array([m["entry_px"] for m in d["meta"] if m["pool"]])
    best = None
    for j, b, s in HYB_GRID:
        v = S.net(ent[tr], d["fill"][tr, S.hybrid_tau(d, tr, j, b, s)]).mean()
        if best is None or v > best[0]:
            best = (v, j, b, s)
    return S.hybrid_tau(d, te, *best[1:])


VARIANTS = {
    "lsm_ridge_small": lsm(model="ridge", basis="small", lam=0.05, win=6),
    "lsm_ridge_small_clip1": lsm(model="ridge", basis="small", lam=0.05, win=6, clip=1.0),
    "lsm_ridge_tiny": lsm(model="ridge", basis="tiny", lam=0.05, win=6),
    "lsm_gbm": lsm(model="gbm", win=4, step=3),
    "lsm_gbm_clip1": lsm(model="gbm", win=4, step=3, clip=1.0),
    "dp_price": dp(),
    "dp_price_agent": dp(use_agent=True),
    "dp_price_agent_mom": dp(use_agent=True, use_mom=True),
    "wf_best_fixed_time": best_fixed,
    "wf_best_hybrid(72)": best_hybrid,
}

if __name__ == "__main__":
    d = build()
    pick = sys.argv[1:] or list(VARIANTS)
    for name in pick:
        t0 = time.time()
        taus = S.walk(d, VARIANTS[name])
        sc = S.score(S.rets(d, taus))
        ss = np.array([GRID[t] for t in taus.values()])
        log(name, sc, {"sale_s_quartiles": [float(x) for x in np.quantile(ss, [0.1, 0.25, 0.5, 0.75, 0.9])],
                       "secs": time.time() - t0})
        print("     sale time g+ 10/25/50/75/90%:", np.quantile(ss, [0.1, 0.25, 0.5, 0.75, 0.9]),
              f"({time.time() - t0:.0f} s)", flush=True)
