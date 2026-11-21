"""r2-nevergrad's free-plan version (e) re-run with r2-audit's own code: A's procedure (ng_logit.py: standard-curve
looks of earlier weeks, purged; my own sudden-death labels; median/IQR scaling; my Newton logistic; skip above the
70th percentile of the training eligible buys' scores) on the x_ features of THEIR (e) table (cache/
x2_e_tape300_0.parquet: the registry from the last 300 trades before each look of the coins the bot looked at).
Scored on the eligible buys (ret, ret_look) and on the look universe (lookuni_A.py's returns), with a shuffle null
re-running the whole fit.

python e_rerun.py [NULL_N] [TABLE]      TABLE default e_tape300
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import bar  # noqa: E402
import lookuni_A as LU  # noqa: E402
import ng_logit as NL  # noqa: E402

NG = NL.NG


def main():
    nnull = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    table = sys.argv[2] if len(sys.argv) > 2 else "e_tape300"
    fa = pd.read_parquet(NG / "feats_all.parquet", columns=["mint", "day", "eligible", "D", "standard"])
    xt = (pd.read_parquet(HERE / "cache" / table) if table.endswith(".parquet") else
          pd.concat([pd.read_parquet(NG / f"x2_{table}_{t}.parquet") for t in ("0", "1")]))
    cols = [c for c in xt.columns if c.startswith("x_")]
    x = fa.merge(xt, on=["mint", "day"], how="left")
    b = bar.base()
    x = x.merge(b[["mint", "day", "ret", "ret_look", "exit_ts"]].assign(eligible=True), on=["mint", "day", "eligible"],
                how="left")
    x = x.merge(pd.read_parquet(HERE / "cache" / "my_labels.parquet"), on=["mint", "day"], how="left")
    x = x.merge(LU.look_returns()[["mint", "day", "ret_lk"]], on=["mint", "day"], how="left").reset_index(drop=True)
    x["week"] = [bar.qlab.week_of(d) for d in x["day"]]
    wk, days = x["week"].to_numpy(), x["day"].to_numpy()
    ELIG = x["eligible"].to_numpy(bool)
    NL.ELIG = ELIG
    std = x["standard"].astype(bool).to_numpy()
    uni = x["ret_lk"].notna().to_numpy()
    y = x["my_fast"].fillna(False).astype(int).to_numpy()
    X = x[cols].to_numpy(float)
    known = np.where(ELIG, x["exit_ts"].fillna(np.inf), x["D"] + 7500.0)
    trm = {w: std & (wk < w) & (known < pd.Timestamp(w, tz="UTC").timestamp()) for w in bar.FOLDS}
    tests = {"eligible": {w: (wk == w) & ELIG for w in bar.FOLDS}, "look universe": {w: (wk == w) & uni
                                                                                       for w in bar.FOLDS}}
    cols_r = {"eligible": ("ret", "ret_look"), "look universe": ("ret_lk",)}
    print(f"(e) table {table}: {len(cols)} x_ features; rows {len(x)}")

    def flags(yy, te_of):
        NL._PRE.clear()
        sk = NL.walk(X, yy, trm, te_of, 0.3, "iqr")
        f = np.zeros(len(x), bool)
        for w in bar.FOLDS:
            f[te_of[w]] = sk[w]
        return f

    real = {}
    for name, te_of in tests.items():
        f = flags(y, te_of)
        m = np.zeros(len(x), bool)
        for w in bar.FOLDS:
            m |= te_of[w]
        for col in cols_r[name]:
            r = x[col].to_numpy(float)
            real[(name, col)] = LU.lift_line(f"(e) {name}, {col}", r[m], ~f[m], days[m], wk[m])
    if not nnull:
        return
    rng = np.random.default_rng(31)
    kind = np.where(ELIG, 0, np.where(uni, 1, 2))
    groups = {}
    for i, (d, k) in enumerate(zip(days, kind)):
        groups.setdefault((d, k), []).append(i)
    groups = [np.array(g) for g in groups.values() if len(g) > 1]
    rets = {c: x[c].to_numpy(float) for c in ("ret", "ret_look", "ret_lk")}
    z = {k: [] for k in real}
    for it in range(nnull):
        perm = np.arange(len(x))
        for g in groups:
            perm[g] = g[rng.permutation(len(g))]
        for name, te_of in tests.items():
            f = flags(y[perm], te_of)
            m = np.zeros(len(x), bool)
            for w in bar.FOLDS:
                m |= te_of[w]
            for col in cols_r[name]:
                rs = rets[col][perm]
                mm = m & ~np.isnan(rs)
                z[(name, col)].append(rs[mm & ~f].mean() - rs[mm].mean())
        if it % 50 == 49:
            print(f"  null {it + 1}: " + "; ".join(f"{k[0]} {k[1]} mean {np.mean(v):+.2f} p95 {np.quantile(v, .95):+.2f}"
                                                 f" hits {int((np.array(v) >= real[k]).sum())}" for k, v in z.items()),
                  flush=True)
    for k, v in z.items():
        v = np.array(v)
        print(f"null {k[0]} {k[1]} ({nnull} shuffles, refit): mean {v.mean():+.2f} sd {v.std():.2f} p95 "
              f"{np.quantile(v, .95):+.2f} max {v.max():+.2f}; p {((v >= real[k]).sum() + 1) / (nnull + 1):.4f}; "
              f"z {(real[k] - v.mean()) / v.std():.2f}", flush=True)


if __name__ == "__main__":
    main()
