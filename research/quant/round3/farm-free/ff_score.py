"""farm-free: the walk-forward under the amended bar (FILTER_ROUND2.md), for one feature table (a seed or `full`).

For each of the 8 folds (ISO weeks Aug 17 - Oct 5), everything is chosen on the earlier weeks only:
- (e): r2-audit's procedure (e_rerun.py): a ridge logistic (C 0.05) for "sudden death" on (e)'s 29 x_ features, median
  /IQR scaling clipped at +-3, trained on the standard-curve looks of earlier weeks whose outcome was known before the
  fold (purged), skip above the 70th percentile of those weeks' eligible buys' scores. The x_ features come from the
  table's own registry, so at live density the model is fitted and applied on live-density features.
- the farmer rule: skip above the 80th percentile of the earlier weeks' eligible buys' farmer share (B's farmer half,
  round 1's crowd-farmer): it uses no outcome.
- B' = (e) or the farmer rule.
Scored on the eligible buys (ret, ret_look) and on the bot's look universe (r2-audit's ret_lk). The null shuffles the
outcomes (returns and the training label together) within each day and kind (eligible / look universe / other), refits
(e) every time and keeps the label-free farmer flags; p = (hits + 1) / (shuffles + 1).

python ff_score.py TAG [--null N]"""

from __future__ import annotations

import json
import sys

import ff_common as C
import numpy as np
import pandas as pd

FARM = ("f0_all", "f0_19", "fap_19", "fa_19", "fb_19", "fc_19")
NAMES = {"f0_all": "full registry, all holders (B's farmer half)", "f0_19": "full registry, top 19 holders",
         "fap_19": "bot's own graduates, whole window (Fa')", "fa_19": "decision-path windows (Fa, free)",
         "fb_19": "crowd store, 3+ coins (Fb, free)", "fc_19": "SD300 lists (Fc, free)"}
Q_E, Q_FARM = 0.30, 0.20


def newton(Z, y, C_=0.05, iters=25):
    """L2 logistic, the intercept unpenalized (r2-audit's ng_logit.newton, checked there against sklearn)."""
    n, k = Z.shape
    Zb = np.hstack([Z, np.ones((n, 1))])
    w = np.zeros(k + 1)
    pen = np.r_[np.full(k, 1.0 / C_), 0.0]
    for _ in range(iters):
        p = 1 / (1 + np.exp(-(Zb @ w)))
        g = Zb.T @ (p - y) + pen * w
        H = (Zb * (p * (1 - p))[:, None]).T @ Zb + np.diag(pen + 1e-9)
        step = np.linalg.solve(H, g)
        w -= step
        if np.abs(step).max() < 1e-8:
            break
    return w


def iqr_scaler(X):
    med = np.nanmedian(X, 0)
    med = np.where(np.isnan(med), 0, med)
    Xf = np.where(np.isnan(X), med, X)
    lo, hi = np.quantile(Xf, .25, 0), np.quantile(Xf, .75, 0)
    iqr = np.where(hi - lo > 0, hi - lo, 1.0)
    return lambda Z: np.clip((np.where(np.isnan(Z), med, Z) - med) / iqr, -3, 3)


class Lab:
    def __init__(self, tag: str):
        x = C.base_rows().merge(pd.read_parquet(C.CACHE / f"feats_{tag}.parquet"), on=["mint", "day"], how="left")
        self.x = x
        self.cols = [c for c in x.columns if c.startswith("x_")]
        self.elig = x["eligible"].to_numpy(bool)
        std = x["standard"].astype(bool).to_numpy()
        self.uni = x["ret_lk"].notna().to_numpy()
        self.wk, self.days = x["week"].to_numpy(), x["day"].to_numpy()
        self.y = x["my_fast"].astype("boolean").fillna(False).astype(int).to_numpy()
        known = np.where(self.elig, x["exit_ts"].fillna(np.inf), x["D"] + 7500.0)
        X = x[self.cols].to_numpy(float)
        self.trm = {w: std & (self.wk < w) & (known < pd.Timestamp(w, tz="UTC").timestamp()) for w in C.FOLDS}
        self.te = {"elig": {w: (self.wk == w) & self.elig for w in C.FOLDS},
                   "uni": {w: (self.wk == w) & self.uni for w in C.FOLDS}}
        self.pre = {}
        for w in C.FOLDS:          # the scaling uses no label: the same in every shuffle
            sc = iqr_scaler(X[self.trm[w]])
            self.pre[w] = (sc(X[self.trm[w]]), sc(X[self.trm[w] & self.elig]),
                           {k: sc(X[t[w]]) for k, t in self.te.items()})
        self.farm = {}
        for f in FARM:
            v = x[f].to_numpy(float)
            fl = {}
            for k, t in self.te.items():
                a = np.zeros(len(x), bool)
                for w in C.FOLDS:
                    thr = np.nanquantile(v[self.trm[w] & self.elig], 1 - Q_FARM)
                    vt = v[t[w]]
                    a[t[w]] = np.where(np.isfinite(vt), vt > thr, False)
                fl[k] = a
            self.farm[f] = fl
        self.mask = {k: np.any([t[w] for w in C.FOLDS], axis=0) for k, t in self.te.items()}

    def e_flags(self, y) -> dict:
        out = {k: np.zeros(len(self.x), bool) for k in self.te}
        for w in C.FOLDS:
            Ztr, Ze, Zte = self.pre[w]
            wt = newton(Ztr, y[self.trm[w]].astype(float))
            thr = np.quantile(Ze @ wt[:-1], 1 - Q_E)
            for k, t in self.te.items():
                out[k][t[w]] = Zte[k] @ wt[:-1] > thr
        return out

    def rules(self, ef: dict) -> dict:
        """Every scored rule's skip flags: {name: {test set: flags}}."""
        r = {"e": ef}
        for f in FARM:
            r[f"farm:{f}"] = self.farm[f]
            r[f"e|{f}"] = {k: ef[k] | self.farm[f][k] for k in ef}
        return r


COLS = (("elig", "ret"), ("elig", "ret_look"), ("uni", "ret_lk"))


def incr_stats(r, k1, k2, days, boot: int = 2000, perms: int = 5000, seed: int = 11) -> dict:
    """What a second rule adds to a first (k2 keeps a subset of k1's buys): the kept mean of k2 minus that of k1, its
    90% interval resampling whole days, and a within-day null that moves k2's extra skips among k1's kept buys."""
    keys = sorted(set(days))
    di = {d: i for i, d in enumerate(keys)}
    idx = np.array([di[d] for d in days])
    nd = len(keys)
    s1r, s1 = np.bincount(idx, k1 * r, nd), np.bincount(idx, k1, nd)
    s2r, s2 = np.bincount(idx, k2 * r, nd), np.bincount(idx, k2, nd)
    pick = np.random.default_rng(7).integers(0, nd, (boot, nd))
    bs = np.sort(s2r[pick].sum(1) / np.maximum(s2[pick].sum(1), 1) - s1r[pick].sum(1) / np.maximum(s1[pick].sum(1), 1))
    inc = float(r[k2].mean() - r[k1].mean())
    extra = k1 & ~k2
    groups = [np.nonzero(k1 & (idx == i))[0] for i in range(nd)]
    groups = [g for g in groups if len(g) > 1]
    rng = np.random.default_rng(seed)
    ex = extra.copy()
    base = r[k1].mean()
    null = np.empty(perms)
    for j in range(perms):
        for g in groups:
            ex[g] = extra[g][rng.permutation(len(g))]
        null[j] = r[k1 & ~ex].mean() - base
    return {"incr": inc, "lo90": float(bs[int(0.05 * boot)]), "hi90": float(bs[int(0.95 * boot)]),
            "extra": float(extra.mean()), "null_mean": float(null.mean()), "excess": float(inc - null.mean()),
            "p": float(((null >= inc - 1e-12).sum() + 1) / (perms + 1))}


def main():
    a = sys.argv[1:]
    tag = a[0]
    nnull = int(a[a.index("--null") + 1]) if "--null" in a else 0
    L = Lab(tag)
    x = L.x
    rules = L.rules(L.e_flags(L.y))
    out, stats = [], {}
    grad = x["grad"].astype("boolean")
    for name, fl in rules.items():
        for k, col in COLS:
            m = L.mask[k]
            s = C.lift_stats(x[col].to_numpy(float)[m], ~fl[k][m], L.days[m], L.wk[m])
            if k == "elig":
                g = grad[m].to_numpy(dtype=float, na_value=np.nan)
                sk = fl[k][m]
                s["never_grad_skipped"] = float(np.nanmean(1 - g[sk])) if sk.any() else np.nan
                s["never_grad_kept"] = float(np.nanmean(1 - g[~sk]))
            stats[(name, col)] = s
            out.append(C.line(f"{name:12s} {col:8s}", s))
    out.append("")
    out.append("the farmer half's added lift over (e) alone (B' minus (e), same buys): 90% interval resampling days; "
               "p: the farmer's extra skips moved at random among (e)'s kept buys of the same day (5,000 times)")
    for f in FARM:
        for k, col in COLS:
            m = L.mask[k] & ~np.isnan(x[col].to_numpy(float))
            s = incr_stats(x[col].to_numpy(float)[m], ~rules["e"][k][m], ~rules[f"e|{f}"][k][m], L.days[m])
            stats[(f"incr:{f}", col)] = s
            out.append(f"  {f:7s} {col:8s} added lift {s['incr']:+.2f} (90% {s['lo90']:+.2f} to {s['hi90']:+.2f}), "
                       f"extra skips {s['extra']:.1%} of buys; random within-day extra skip {s['null_mean']:+.2f}, "
                       f"excess {s['excess']:+.2f}; p {s['p']:.4f}")
    # agreement with the full registry at the decisions (eligible buys of the folds)
    e = x[L.mask["elig"]]
    out.append("")
    out.append("agreement on the fold weeks' eligible buys (Spearman with f0_all / with f0_19; the farmer rule's skips"
               " that f0_all's rule also skips; token-weighted recall and precision of the top-19 farmer set)")
    for f in FARM:
        sp = e[list(dict.fromkeys([f, "f0_all", "f0_19"]))].corr("spearman")
        ff, f0 = L.farm[f]["elig"][L.mask["elig"]], L.farm["f0_all"]["elig"][L.mask["elig"]]
        line = (f"  {f:7s} rho {sp.loc[f, 'f0_all']:.3f} / {sp.loc[f, 'f0_19']:.3f}; skips {ff.mean():.1%}, "
                f"of f0_all's skips caught {(ff & f0).sum() / max(f0.sum(), 1):.1%}, of its own skips in f0_all's "
                f"{(ff & f0).sum() / max(ff.sum(), 1):.1%}")
        if f"agree_{f[:-3]}_both" in e:
            both = e[f"agree_{f[:-3]}_both"].to_numpy(float)
            rec = np.nansum(both) / np.nansum(e["f0_19"].to_numpy(float))
            pre = np.nansum(both) / np.nansum(e[f].to_numpy(float))
            line += f"; farmer tokens recall {rec:.1%}, precision {pre:.1%}"
        out.append(line)
    text = "\n".join(out)
    print(text, flush=True)
    (C.CACHE / f"score_{tag}.txt").write_text(text + "\n")
    js = {f"{n}|{c}": v for (n, c), v in stats.items()}
    if nnull:
        rng = np.random.default_rng(101 + (0 if tag == "full" else int(tag)))
        kind = np.where(L.elig, 0, np.where(L.uni, 1, 2))
        groups = {}
        for i, (d, kk) in enumerate(zip(L.days, kind)):
            groups.setdefault((d, kk), []).append(i)
        groups = [np.array(g) for g in groups.values() if len(g) > 1]
        rets = {c: x[c].to_numpy(float) for _, c in COLS}
        z = {key: [] for key in stats if not key[0].startswith("incr:")}
        for it in range(nnull):
            perm = np.arange(len(x))
            for g in groups:
                perm[g] = g[rng.permutation(len(g))]
            rr = L.rules(L.e_flags(L.y[perm]))
            for name, fl in rr.items():
                for k, col in COLS:
                    rs = rets[col][perm]
                    mm = L.mask[k] & ~np.isnan(rs)
                    z[(name, col)].append(rs[mm & ~fl[k]].mean() - rs[mm].mean())
            if it % 500 == 499:
                h = {f"{n}|{c}": int((np.array(v) >= stats[(n, c)]["lift"]).sum()) for (n, c), v in z.items()
                     if n.startswith("e")}
                print(f"  null {it + 1}: hits {h}", flush=True)
        out = [f"null: {nnull} within-day shuffles, (e) refit each time"]
        for key, v in z.items():
            v = np.array(v)
            p = float(((v >= stats[key]["lift"]).sum() + 1) / (nnull + 1))
            js[f"{key[0]}|{key[1]}"].update(null_mean=float(v.mean()), null_sd=float(v.std()),
                                            null_p95=float(np.quantile(v, .95)), null_max=float(v.max()), p=p,
                                            hits=int((v >= stats[key]["lift"]).sum()), shuffles=nnull)
            out.append(f"  {key[0]:12s} {key[1]:8s} lift {stats[key]['lift']:+.2f}; null mean {v.mean():+.2f} sd "
                       f"{v.std():.2f} p95 {np.quantile(v, .95):+.2f} max {v.max():+.2f}; hits "
                       f"{int((v >= stats[key]['lift']).sum())}; p {p:.5f}")
        text = "\n".join(out)
        print(text, flush=True)
        (C.CACHE / f"null_{tag}.txt").write_text(text + "\n")
    (C.CACHE / f"score_{tag}{'_null' if nnull else ''}.json").write_text(json.dumps(js, indent=1))


if __name__ == "__main__":
    main()
