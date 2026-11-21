"""r2-nevergrad's A and B scored on the bot's own look universe (the lead's request, from x-audit's finding): every
daytime coin the bot's 5-s look bought that passes the scanner's checks, eligible or not (x-audit's
xa_lookuni.universe, ~3,968 coins), each priced at the look's own fill with x-audit's hybrid exit (xa_entry.ret_after
at look_ts; read only: their cached universe and pickles, their pricing functions; nothing written in their folder).

A is my re-run (ng_logit.py's procedure: standard-curve looks of earlier weeks, purged; my labels; median/IQR
scaling; my Newton logistic; skip above the 70th percentile of the training ELIGIBLE buys' scores, A's own rule).
The test rows are the fold week's look-universe coins. B adds f_farm_held above the training eligible buys' 80th
percentile. Lift = kept mean minus all look-universe buys' mean, stitched over the 8 folds.

python lookuni_A.py [NULL_N]
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import bar  # noqa: E402
import ng_logit as NL  # noqa: E402

XA = Path("/home/user/ClaudeBot/.claude/worktrees/agent-a004ad11ff75670ae/research/quant/round2/x-audit")
NG = NL.NG


def look_returns():
    p = HERE / "cache" / "lookuni_ret.parquet"
    if p.exists():
        return pd.read_parquet(p)
    import pickle

    sys.path.insert(0, str(XA))
    import xa_entry as E  # noqa: E402  (their pricing, read only)

    u = pd.read_parquet(XA / "cache" / "lookuni_v1.parquet")
    rows = []
    for d in sorted(u["day"].unique()):
        for c in pickle.loads((XA / "cache" / f"lookuni_{d}_v1.pkl").read_bytes()):
            r = E.ret_after(c, c["look_ts"])
            rows.append({"mint": c["mint"], "day": c["day"], "elig": c["elig"],
                         "ret_lk": r if isinstance(r, float) else np.nan, "missed": r == "missed"})
    df = pd.DataFrame(rows)
    df.to_parquet(p, index=False)
    return df


def lift_line(name, r, k, days, wk):
    m = ~np.isnan(r)
    r, k, days, wk = r[m], k[m], days[m], wk[m]
    lv = r[k].mean() - r.mean()
    keys = sorted(set(days))
    di = {d: i for i, d in enumerate(keys)}
    idx = np.array([di[d] for d in days])
    s_kr, s_k = np.bincount(idx, k * r, len(keys)), np.bincount(idx, k, len(keys))
    s_r, s_n = np.bincount(idx, r, len(keys)), np.bincount(idx, None, len(keys))
    pick = np.random.default_rng(7).integers(0, len(keys), (2000, len(keys)))
    bs = np.sort(s_kr[pick].sum(1) / s_k[pick].sum(1) - s_r[pick].sum(1) / s_n[pick].sum(1))
    fl = [r[(wk == w) & k].mean() - r[wk == w].mean() for w in bar.FOLDS]
    print(f"{name}: n {len(r)}, kept {k.mean():.1%} (mean {r[k].mean():+.2f} vs all {r.mean():+.2f}), LIFT {lv:+.2f} "
          f"(90% {bs[100]:+.2f} to {bs[1900]:+.2f}), folds + {sum(v > 0 for v in fl)}/8 "
          f"[{' '.join(f'{v:+.1f}' for v in fl)}]", flush=True)
    return lv


def main():
    nnull = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    lr = look_returns()
    print(f"look universe: {len(lr)} coins, priced {lr['ret_lk'].notna().sum()}, missed {lr['missed'].sum()}, "
          f"eligible {lr['elig'].sum()}")
    fa = pd.read_parquet(NG / "feats_all.parquet")
    cols = [c for c in fa.columns if c.startswith(("w_", "x_"))]
    b = bar.base()
    lab = b[["mint", "day", "grad", "exit_ts"]].assign(eligible=True)
    x = fa[["mint", "day", "eligible", "dead", "D", "standard"] + cols].merge(lab, on=["mint", "day", "eligible"],
                                                                             how="left")
    x = x.merge(pd.read_parquet(HERE / "cache" / "my_labels.parquet"), on=["mint", "day"], how="left")
    x = x.merge(lr, on=["mint", "day"], how="left")
    x = x.merge(pd.read_parquet(NG / "farm_feats.parquet")[["mint", "day", "f_farm_held"]], on=["mint", "day"],
                how="left")
    inuni = x["ret_lk"].notna().to_numpy()
    print(f"look-universe coins with a feature row: {inuni.sum()} of {lr['ret_lk'].notna().sum()} priced")
    # training: the standard-curve looks (A's population); test: the week's look-universe coins
    tr_pop = x["standard"].astype(bool).to_numpy()
    x["week"] = [bar.qlab.week_of(d) for d in x["day"]]
    wk = x["week"].to_numpy()
    ELIG = x["eligible"].to_numpy(bool)
    y = x["my_fast"].fillna(False).astype(int).to_numpy()
    X = x[cols].to_numpy(float)
    known = np.where(ELIG, x["exit_ts"].fillna(np.inf), x["D"] + 7500.0)
    trm = {w: tr_pop & (wk < w) & (known < pd.Timestamp(w, tz="UTC").timestamp()) for w in bar.FOLDS}
    te_of = {w: (wk == w) & inuni for w in bar.FOLDS}
    NL.ELIG = ELIG
    v = x["f_farm_held"].to_numpy(float)
    farm = {}
    for w in bar.FOLDS:
        thr = np.nanquantile(v[trm[w] & ELIG], 0.8)
        vt = v[te_of[w]]
        farm[w] = np.where(np.isfinite(vt), vt > thr, False)
    r = x["ret_lk"].to_numpy(float)
    days = x["day"].to_numpy()
    infold = np.isin(wk, bar.FOLDS) & inuni

    def flags(yy, with_farm):
        NL.FARM.clear()
        if with_farm:
            NL.FARM.update(farm)
        sk = NL.walk(X, yy, trm, te_of, 0.3, "iqr")
        f = np.zeros(len(x), bool)
        for w in bar.FOLDS:
            f[te_of[w]] = sk[w]
        return f

    real = {}
    for name, wf in (("A", False), ("B", True)):
        f = flags(y, wf)
        real[name] = lift_line(f"{name} on the look universe", r[infold], ~f[infold], days[infold], wk[infold])
        e = infold & ELIG
        lift_line(f"{name}, its eligible part (same pricing)", r[e], ~f[e], days[e], wk[e])
        ne = infold & ~ELIG
        lift_line(f"{name}, the non-eligible part", r[ne], ~f[ne], days[ne], wk[ne])
    if nnull:
        rng = np.random.default_rng(29)
        groups = {}
        kind = np.where(ELIG, 0, np.where(inuni, 1, 2))
        for i, (d, k) in enumerate(zip(days, kind)):
            groups.setdefault((d, k), []).append(i)
        groups = [np.array(g) for g in groups.values() if len(g) > 1]
        z = []
        for it in range(nnull):
            perm = np.arange(len(x))
            for g in groups:
                perm[g] = g[rng.permutation(len(g))]
            f = flags(y[perm], False)
            rs = r[perm]
            m = infold & ~np.isnan(rs)
            z.append(rs[m & ~f].mean() - rs[m].mean())
            if it % 50 == 49:
                print(f"  null {it + 1}: mean {np.mean(z):+.2f} p95 {np.quantile(z, .95):+.2f}", flush=True)
        z = np.array(z)
        print(f"A's null on the look universe ({nnull} shuffles within day x kind, refit): mean {z.mean():+.2f} sd "
              f"{z.std():.2f} p95 {np.quantile(z, .95):+.2f} max {z.max():+.2f}; p "
              f"{((z >= real['A']).sum() + 1) / (nnull + 1):.4f}; z {(real['A'] - z.mean()) / z.std():.2f}")


if __name__ == "__main__":
    main()
