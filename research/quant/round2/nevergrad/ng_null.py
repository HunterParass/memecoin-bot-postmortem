"""r2-nevergrad: the amended bar's random-skip test for the logistic procedure, fast.

The whole selection is re-run on outcomes shuffled within each day: the eligible buys' (ret, ret_look, dead) move
together among the day's eligible buys; the other looks' `dead` among the day's other looks of the same kind (night
buy / look only). Features stay with their coins. Each shuffle refits the 8 folds' logistics (a ridge logistic by
Newton steps: the same loss as sklearn's C), re-derives the threshold from the train scores, and scores the lift.

usage: python ng_null.py <set> <pop> <q> <n>   e.g.  python ng_null.py all looks 0.3 2000
"""
import json
import sys

import numpy as np

import ng_models as M
import ng_wf as W

SETS = {"tape": ("t_",), "wallet": ("w_",), "xcoin": ("x_",), "wallet+xcoin": ("w_", "x_"),
        "tape+wallet": ("t_", "w_"), "all": ("t_", "w_", "x_")}


def fit(X, y, C=0.05, iters=12):
    n, k = X.shape
    Xb = np.hstack([X, np.ones((n, 1))])
    w = np.zeros(k + 1)
    pen = np.r_[np.full(k, 1.0 / C), 0.0]
    for _ in range(iters):
        z = Xb @ w
        p = 1 / (1 + np.exp(-z))
        g = Xb.T @ (p - y) + pen * w
        H = (Xb * (p * (1 - p))[:, None]).T @ Xb + np.diag(pen + 1e-9)
        step = np.linalg.solve(H, g)
        w -= step
        if np.abs(step).max() < 1e-7:
            break
    return w


def prepare(a, cols, which, farm_q=None):
    folds = []
    for wk in W.FOLDS:
        tr = a[a["week"] < wk]
        te = a[(a["week"] == wk) & a["eligible"]]
        p = M.pop(tr, which)
        med, iqr = M._prep(p, cols)
        folds.append({"Xp": M._tx(p, cols, med, iqr), "ip": p.index.to_numpy(),
                      "Xe": M._tx(tr[tr["eligible"]], cols, med, iqr), "Xt": M._tx(te, cols, med, iqr),
                      "it": te.index.to_numpy(),
                      # the farmer rule needs no outcome: the top fifth by the farmers' share held, the threshold
                      # from the earlier weeks' eligible buys
                      "farm": (te["f_farm_held"] > tr.loc[tr["eligible"], "f_farm_held"].quantile(1 - farm_q)
                               ).to_numpy() if farm_q else np.zeros(len(te), bool)})
    return folds


def one(folds, dead, ret, look, q):
    """The stitched lift on ret and ret_look for one labelling."""
    skip, idx = [], []
    for f in folds:
        w = fit(f["Xp"], dead[f["ip"]])
        st = f["Xt"] @ w[:-1]
        se = f["Xe"] @ w[:-1]
        skip.append((st > np.quantile(se, 1 - q)) | f["farm"])
        idx.append(f["it"])
    skip, idx = np.concatenate(skip), np.concatenate(idx)
    return W._lift(ret[idx], skip), W._lift(look[idx], skip), skip, idx


def main(sname, which, q, n, target="dead", farm_q=0.0, seed=11):
    import pandas as pd

    a = W.load()
    farm_q = float(farm_q)
    if farm_q:
        a = a.merge(pd.read_parquet(W.CACHE / "farm_feats.parquet")[["mint", "day", "f_farm_held"]],
                    on=["mint", "day"], how="left").reset_index(drop=True)
    cols = W.feature_cols(a, SETS[sname])
    folds = prepare(a, cols, which, farm_q)
    dead = a[target].to_numpy(float)
    ret = a["ret"].to_numpy(float)
    look = a["ret_look"].to_numpy(float)
    r1, r2, skip, idx = one(folds, dead, ret, look, q)
    print(f"real: lift ret {r1:+.2f}, ret_look {r2:+.2f}, kept {1 - skip.mean():.0%}", flush=True)
    # the shuffle groups: day x kind
    kind = np.where(a["eligible"], 0, np.where(a["bought"], 1, np.where(a["standard"], 2, 3)))
    grp = {}
    for i, (d, k) in enumerate(zip(a["day"], kind)):
        grp.setdefault((d, k), []).append(i)
    grp = [np.array(v) for v in grp.values() if len(v) > 1]
    rng = np.random.default_rng(seed)
    ls = []
    for it in range(n):
        perm = np.arange(len(a))
        for g in grp:
            perm[g] = rng.permutation(g)
        l1, l2, _, _ = one(folds, dead[perm], ret[perm], look[perm], q)
        ls.append((l1, l2))
        if (it + 1) % 250 == 0:
            x = np.array(ls)
            print(it + 1, "null mean", x.mean(0).round(2), "sd", x.std(0).round(2), "max", x.max(0).round(2),
                  "hits", int((x[:, 0] >= r1).sum()), int((x[:, 1] >= r2).sum()), flush=True)
    x = np.array(ls)
    out = {"set": sname, "pop": which, "q": q, "n": n, "target": target, "farm_q": farm_q, "real_ret": r1, "real_look": r2,
           "null_mean": x.mean(0).tolist(), "null_sd": x.std(0).tolist(), "null_p95": np.quantile(x, 0.95, axis=0).tolist(),
           "null_max": x.max(0).tolist(),
           "p_ret": float(((x[:, 0] >= r1).sum() + 1) / (n + 1)), "p_look": float(((x[:, 1] >= r2).sum() + 1) / (n + 1)),
           "p_both": float((((x[:, 0] >= r1) & (x[:, 1] >= r2)).sum() + 1) / (n + 1))}
    print(json.dumps(out, indent=1))
    sfx = "_farm" if farm_q else ""
    json.dump(out, open(W.HERE / f"out_null_{sname}_{which}_q{int(q * 100)}_{target}{sfx}.json", "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], float(sys.argv[3]), int(sys.argv[4]), *(sys.argv[5:7]))
