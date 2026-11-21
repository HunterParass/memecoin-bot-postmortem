"""r2-nevergrad follow-up: candidate A on the x_ features only (no w_ features, no w_stale), with the 7-day wallet
registry built from cheaper coin sets. The same walk-forward as A: a ridge logistic for "sudden death", refitted
in every fold on the earlier weeks' standard-curve looks, skip the top 30% (threshold from the earlier weeks'
eligible buys). 8 variants, numbered 92-99 after the first report's 91.

usage: python ng_cuts.py            the table
       python ng_cuts.py null <cut> <n>   the random-skip test for one cut"""
import json
import sys

import numpy as np
import pandas as pd

import ng_models as M
import ng_null as N
import ng_wf as W
from ng_x2 import CUTS

DAYS = 48
Q = 0.30


def frame(cut):
    a = W.load()
    a = a[[c for c in a.columns if not c.startswith(("x_", "w_", "t_"))]]
    x = pd.concat([pd.read_parquet(W.CACHE / f"x2_{cut}_{t}.parquet") for t in ("0", "1")])
    a = a.merge(x, on=["mint", "day"], how="left").reset_index(drop=True)
    return a, [c for c in a.columns if c.startswith("x_")]


def proc_for(cols):
    def proc(tr, te):
        p = M.pop(tr, "looks")
        med, iqr = M._prep(p, cols)
        w = N.fit(M._tx(p, cols, med, iqr), p["fast"].to_numpy(float))
        thr = np.quantile(M._tx(tr[tr["eligible"]], cols, med, iqr) @ w[:-1], 1 - Q)
        return M._tx(te, cols, med, iqr) @ w[:-1] > thr
    return proc


def table():
    cost = pd.read_csv(W.HERE / "out_cuts_cost.csv").set_index("cut")
    res = []
    for cut in list(CUTS) + [c for c in ("e_tape300", "e_tape600") if (W.CACHE / f"x2_{c}_0.parquet").exists()]:
        a, cols = frame(cut)
        r = W.run(a, proc_for(cols))
        o = W.score(r)
        late = r[r["day"] >= "2026-09-25"]
        d = r.groupby(["week", "skip"])["dead"].mean().unstack()
        o.update(cut=cut, coins_day=cost.loc[cut, "coins"] / DAYS, fetched_day=cost.loc[cut, "trades_fetched"] / DAYS,
                 stored_day=cost.loc[cut, "trades_stored"] / DAYS,
                 credits_month=cost.loc[cut, "trades_fetched"] / DAYS / 100 * 10 * 30,
                 late_lift=W._lift(late["ret"].to_numpy(float), late["skip"].to_numpy(bool)),
                 dead_sep=int((d[True] > d[False]).sum()),
                 known=float(a.loc[a["eligible"], "x_known_b"].median()))
        res.append(o)
        print(f"{cut:16s} kept {o['kept']:.0%} | lift ret {o['lift_ret']:+.2f} ({o['lo_ret']:+.2f} to {o['hi_ret']:+.2f}) "
              f"{o['folds_pos_ret']}/8 | look {o['lift_ret_look']:+.2f} ({o['lo_ret_look']:+.2f} to {o['hi_ret_look']:+.2f}) "
              f"{o['folds_pos_ret_look']}/8 | kept mean {o['kept_mean_ret']:+.2f} / {o['kept_mean_ret_look']:+.2f} | "
              f"never-grads skipped {o['dead_skipped']:.0%}, grads kept {o['grad_kept']:.0%}, sep {o['dead_sep']}/8 | "
              f"Sep 25+ {o['late_lift']:+.2f} | coins/day {o['coins_day']:.0f}, trades fetched/day {o['fetched_day']:,.0f}, "
              f"stored/day {o['stored_day']:,.0f}, credits/month {o['credits_month']:,.0f} | buyers with a record "
              f"{o['known']:.2f} | folds {o['folds_ret']}", flush=True)
    json.dump(res, open(W.HERE / "out_cuts.json", "w"), indent=1, default=float)


def null(cut, n, seed=11):
    a, cols = frame(cut)
    folds = N.prepare(a, cols, "looks")
    y, ret, look = a["fast"].to_numpy(float), a["ret"].to_numpy(float), a["ret_look"].to_numpy(float)
    r1, r2, skip, _ = N.one(folds, y, ret, look, Q)
    print(f"real {r1:+.2f} {r2:+.2f} kept {1 - skip.mean():.0%}", flush=True)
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
        l1, l2, _, _ = N.one(folds, y[perm], ret[perm], look[perm], Q)
        ls.append((l1, l2))
        if (it + 1) % 500 == 0:
            x = np.array(ls)
            print(it + 1, x.mean(0).round(2), x.max(0).round(2), int((x[:, 0] >= r1).sum()), int((x[:, 1] >= r2).sum()),
                  flush=True)
    x = np.array(ls)
    out = {"cut": cut, "n": n, "real": [r1, r2], "null_mean": x.mean(0).tolist(), "null_max": x.max(0).tolist(),
           "p_ret": float(((x[:, 0] >= r1).sum() + 1) / (n + 1)), "p_look": float(((x[:, 1] >= r2).sum() + 1) / (n + 1))}
    print(json.dumps(out))
    json.dump(out, open(W.HERE / f"out_cuts_null_{cut}.json", "w"), indent=1)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "null":
        null(sys.argv[2], int(sys.argv[3]))
    else:
        table()
