"""Round 4, stability, Q5: the pre-stated regime-robust uses (PLAN.md, Q5). Run ONLY if Q1's decision rule says the
ranking held (cache/q1_verdict.json): on A's features if A's held, else on (e)'s if (e)'s held, else nothing.

U1 extreme only: the weekly refit (as A_wf / (e)_wf); skip above the training eligible buys' 90th percentile.
U2 expected value: P(never graduates) (ridge logistic C 0.05, earlier standard looks), the graduates' ret (ridge
   alpha 100 on the same scaled features, earlier eligible graduates, ret clipped at their 1st / 99th percentiles),
   L = earlier eligible never-graduates' mean ret; EV = (1 - P) R + P L; skip under the training eligible EVs' 30th pct.
U3 relative cut: the weekly refit; cut = the 70th percentile of the previous 7 days' eligible scores (this week's model).

Each once, the 9 ISO weeks Aug 17 - Oct 12 on cache/pop.parquet, every choice on earlier weeks only. k = the uses
scored. Pass: P < 0.05 / k (10,000 within-day shuffles of the skip flags, seed 7), the lift without the top 1% > 0,
ret_look's lift the same sign, lift >= 0 on the old weeks and on the fresh days, 6 of 9 weeks up.

  python st_q5.py     # out/q5.md
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

import st_common as S
import st_wf as W

N_SHUF = 10_000


def shuffle_p(x, s, days, real, n=N_SHUF, seed=S.SEED):
    rng = np.random.default_rng(seed)
    x, s, days = np.asarray(x, float), np.asarray(s, bool), np.asarray(days)
    ok = ~np.isnan(x)
    x, s, days = x[ok], s[ok], days[ok]
    idx = [np.flatnonzero(days == d) for d in np.unique(days)]
    hits = 0
    mu = x.mean()
    for _ in range(n):
        t = s.copy()
        for ii in idx:
            t[ii] = s[rng.permutation(ii)]
        hits += (x[~t].mean() - mu) >= real - 1e-12
    return (hits + 1) / (n + 1)


def uses(pop, cols):
    from sklearn.linear_model import Ridge

    out = []
    el_all = pop[pop["eligible"]]
    for wk in W.FOLDS_II:
        tr = pop[pop["week"] < wk]
        p = tr[tr["standard"]]
        med, iqr = W._prep(p, cols)
        e = tr[tr["eligible"]]
        te = pop[(pop["week"] == wk) & pop["eligible"]].copy()
        # U1 and U3: the sudden-death score
        w = W.fit(W._tx(p, cols, med, iqr), p["fast"].to_numpy(float))
        se = W._tx(e, cols, med, iqr) @ w[:-1]
        te["score"] = W._tx(te, cols, med, iqr) @ w[:-1]
        te["U1"] = te["score"] > np.quantile(se, 0.90)
        start = pd.Timestamp(wk, tz="UTC").timestamp()
        ctx = el_all[(el_all["D"] >= start - 7 * 86400) & (el_all["week"] <= wk)]
        cs = W._tx(ctx, cols, med, iqr) @ w[:-1]
        cD = ctx["D"].to_numpy(float)
        u3 = []
        for D, s in zip(te["D"].to_numpy(float), te["score"].to_numpy(float)):
            m = (cD >= D - 7 * 86400) & (cD < D)
            u3.append(bool(m.sum() and s > np.quantile(cs[m], 0.70)))
        te["U3"] = u3
        # U2: the expected value
        wd = W.fit(W._tx(p, cols, med, iqr), p["dead"].to_numpy(float))
        pt = 1 / (1 + np.exp(-(W._tx(te, cols, med, iqr) @ wd[:-1] + wd[-1])))
        pe = 1 / (1 + np.exp(-(W._tx(e, cols, med, iqr) @ wd[:-1] + wd[-1])))
        g = e[e["dead"] == 0]
        y = g["ret"].to_numpy(float)
        lo, hi = np.nanquantile(y, [0.01, 0.99])
        ok = ~np.isnan(y)
        rg = Ridge(alpha=100.0).fit(W._tx(g, cols, med, iqr)[ok], np.clip(y[ok], lo, hi))
        Ld = float(e.loc[e["dead"] == 1, "ret"].mean())
        ev_e = (1 - pe) * rg.predict(W._tx(e, cols, med, iqr)) + pe * Ld
        ev_t = (1 - pt) * rg.predict(W._tx(te, cols, med, iqr)) + pt * Ld
        te["U2"] = ev_t < np.quantile(ev_e, 0.30)
        out.append(te)
    return pd.concat(out, ignore_index=True)


def main():
    v = json.loads((S.CACHE / "q1_verdict.json").read_text())
    base = "A" if v["A"]["dead"].startswith("held") else "(e)" if v["(e)"]["dead"].startswith("held") else None
    if base is None:
        msg = "Q1: neither A's nor (e)'s ranking held on the fresh days, so no use is scored (PLAN.md, Q5)."
        (S.OUT / "q5.md").write_text("# Q5\n\n" + msg + "\n")
        print(msg)
        return 0
    pop = pd.read_parquet(S.CACHE / "pop.parquet").sort_values(["day", "D"]).reset_index(drop=True)
    cols = [c for c in pop.columns if c.startswith("A:" if base == "A" else "e:")]
    r = uses(pop, cols)
    r["period"] = r["day"].map(S.period)
    k = 3
    L = [f"# Q5: the three pre-stated uses, on {base}'s features, scored once (k = {k}, bar P < {0.05 / k:.4f})", "",
         "| use | period | buys | skipped | lift ret (90%) | w/o top 1% | lift ret_look | weeks up | kept: mean / median / "
         "w/o top 1% (90%) | P (10,000 within-day shuffles) | passes? |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for u in ("U1", "U2", "U3"):
        res = {}
        for per, g in (("all 9 weeks", r), ("old weeks", r[r.period == "old"]), ("fresh days", r[r.period == "fresh"])):
            x, s, d = g["ret"].to_numpy(float), g[u].to_numpy(bool), g["day"].to_numpy()
            lf = S.lift(x, s)
            lo, hi = S.boot_lift(x, s, d)
            wl = [S.lift(h["ret"], h[u]) for _, h in g.groupby("week")]
            kk = S.summary(x[~s], d[~s])
            p = shuffle_p(x, s, d, lf) if per == "all 9 weeks" else float("nan")
            res[per] = {"lift": lf, "wo": S.lift_wo_top1(x, s), "look": S.lift(g["ret_look"], s),
                        "up": sum(v_ > 0 for v_ in wl), "n_w": len(wl), "p": p}
            ok = ""
            if per == "all 9 weeks":
                a = res[per]
                ok = "pending"
            L.append(f"| {u} | {per} | {len(g)} | {s.mean():.0%} | {lf:+.2f} ({lo:+.2f} to {hi:+.2f}) | "
                     f"{res[per]['wo']:+.2f} | {res[per]['look']:+.2f} | {res[per]['up']}/{len(wl)} | {kk['mean']:+.2f} / "
                     f"{kk['median']:+.2f} / {kk['mean_wo_top1']:+.2f} ({kk['lo90']:+.1f} to {kk['hi90']:+.1f}) | "
                     f"{S.fmt(p, '.4f')} | {ok} |")
        a = res["all 9 weeks"]
        passes = (a["p"] < 0.05 / k and a["wo"] > 0 and a["lift"] * a["look"] > 0 and res["old weeks"]["lift"] >= 0
                  and res["fresh days"]["lift"] >= 0 and a["up"] >= 6)
        L[-3] = L[-3].replace("| pending |", f"| **{'yes' if passes else 'no'}** |")
    L.append("")
    (S.OUT / "q5.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))
    return 0


if __name__ == "__main__":
    sys.exit(main())
