"""Round 4, stability: the walk-forward scores (PLAN.md, "Definitions": A_wf, (e)_wf, B_wf).

(i)  the research's own tables (round2/sd300_inputs: feats_all, labels, x_e_fixed; B's farmers from this study's
     chain-clock f_farm_held), the 8 old ISO weeks Aug 17 - Oct 5: must reproduce the published old walk-forward.
(ii) this study's 58-day table (cache/pop.parquet: the fixed registry, as the fresh run), the 9 ISO weeks Aug 17 -
     Oct 12; the week of Oct 12 trains on everything before it (fresh Oct 7 - 11 included).

Each week: a ridge logistic (C 0.05, ng_null.fit's Newton steps) for sudden death on the earlier weeks' standard-curve
looks that said "bought" (ng_models.pop 'looks'), features scaled as ng_models._prep/_tx; skip above the 70th
percentile of the earlier weeks' eligible buys' scores (ng_candidate.py). B_wf: A_wf's skip or f_farm_held above the
earlier eligible buys' 80th percentile (the audit's A12).

  python st_wf.py      # writes cache/wf_i.parquet, cache/wf_ii.parquet and out/wf_check.md
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import st_common as S

FOLDS_I = ["2026-08-17", "2026-08-24", "2026-08-31", "2026-09-07", "2026-09-14", "2026-09-21", "2026-09-28",
           "2026-10-05"]
FOLDS_II = FOLDS_I + ["2026-10-12"]
Q = 0.30


def _prep(p, cols):
    import ng_models as M
    return M._prep(p, cols)


def _tx(p, cols, med, iqr):
    import ng_models as M
    return M._tx(p, cols, med, iqr)


def fit(X, y, C=0.05):
    import ng_null as N
    return N.fit(X, y, C=C)


def walk(a, cols, folds, q=Q, target="fast", farm=False, test_pop="bought"):
    """The week-by-week fit. a: rows with week, eligible, standard, bought, the target, cols. Returns the test
    weeks' eligible rows with score, skip (and B's skip if farm)."""
    out = []
    for wk in folds:
        tr = a[a["week"] < wk]
        p = tr[tr["standard"]]
        med, iqr = _prep(p, cols)
        w = fit(_tx(p, cols, med, iqr), p[target].to_numpy(float))
        e = tr[tr["eligible"]]
        se = _tx(e, cols, med, iqr) @ w[:-1]
        thr = float(np.quantile(se, 1 - q))
        te = a[(a["week"] == wk) & a["eligible"]].copy()
        if not len(te):
            continue
        te["score"] = _tx(te, cols, med, iqr) @ w[:-1]
        te["thr"] = thr
        te["skip"] = te["score"] > thr
        te["thr90"] = float(np.quantile(se, 0.90))
        if farm:
            ft = float(np.nanquantile(e["f_farm_held"].to_numpy(float), 0.8))
            te["farm_thr"] = ft
            te["B_skip"] = te["skip"] | (te["f_farm_held"] > ft)
        out.append(te)
    return pd.concat(out, ignore_index=True)


def research_tables():
    """(i): ng_wf.load()'s table (feats_all + labels) and sd300_fit.frame()'s (e) table, from the repository's copies."""
    inp = S.QUANT / "round2" / "sd300_inputs"
    a = pd.read_parquet(inp / "feats_all.parquet")
    a["week"] = a["day"].map(S.week_of)
    a = a.merge(pd.read_parquet(inp / "labels.parquet"), on=["mint", "day"], how="left")
    a["fast"] = ((a["dead"] == 1) & (a["px_300"] < 0.5)).astype(int)
    a["slow"] = ((a["dead"] == 1) & ~(a["px_300"] < 0.5)).astype(int)
    a = a.sort_values(["day", "D"]).reset_index(drop=True)
    x = pd.read_parquet(inp / "x_e_fixed.parquet")
    e = a[[c for c in a.columns if not c.startswith(("x_", "w_", "t_"))]].merge(x, on=["mint", "day"], how="left")
    pop = pd.read_parquet(S.CACHE / "pop.parquet", columns=["mint", "day", "f_farm_held"])
    a = a.merge(pop, on=["mint", "day"], how="left")
    return a, e


def line(name, r, col="ret", skip="skip"):
    x, s = r[col].to_numpy(float), r[skip].to_numpy(bool)
    lo, hi = S.boot_lift(x, s, r["day"].to_numpy())
    wk = [S.lift(g[col], g[skip]) for _, g in r.groupby("week")]
    return (f"| {name} | {col} | {len(r)} | {1 - s.mean():.1%} | {S.lift(x, s):+.2f} ({lo:+.2f} to {hi:+.2f}) | "
            f"{sum(v > 0 for v in wk)}/{len(wk)} | {np.nanmean(x[~s]):+.2f} |")


def main():
    a, e = research_tables()
    colsA = [c for c in a.columns if c.startswith(("w_", "x_"))]
    colsE = [c for c in e.columns if c.startswith("x_")]
    rA = walk(a, colsA, FOLDS_I, farm=True)
    rE = walk(e, colsE, FOLDS_I)
    wi = rA[["mint", "day", "week", "D", "ret", "ret_look", "dead", "fast", "slow", "f_farm_held"]].copy()
    wi["A_wf_score"], wi["A_wf_skip"], wi["B_wf_skip"] = rA["score"], rA["skip"], rA["B_skip"]
    wi["A_wf_thr90"] = rA["thr90"]
    wi = wi.merge(rE[["mint", "day", "score", "skip"]].rename(columns={"score": "e_wf_score", "skip": "e_wf_skip"}),
                  on=["mint", "day"], how="left")
    wi.to_parquet(S.CACHE / "wf_i.parquet", index=False)

    pop = pd.read_parquet(S.CACHE / "pop.parquet")
    pop = pop.sort_values(["day", "D"]).reset_index(drop=True)
    pA = [c for c in pop.columns if c.startswith("A:")]
    pE = [c for c in pop.columns if c.startswith("e:")]
    qA = walk(pop, pA, FOLDS_II, farm=True)
    qE = walk(pop, pE, FOLDS_II)
    wii = qA[["mint", "day", "week", "period", "D", "ret", "ret_look", "dead", "fast", "slow", "f_farm_held"]].copy()
    wii["A_wf_score"], wii["A_wf_skip"], wii["B_wf_skip"] = qA["score"], qA["skip"], qA["B_skip"]
    wii["A_wf_thr90"] = qA["thr90"]
    wii = wii.merge(qE[["mint", "day", "score", "skip"]].rename(columns={"score": "e_wf_score", "skip": "e_wf_skip"}),
                    on=["mint", "day"], how="left")
    wii.to_parquet(S.CACHE / "wf_ii.parquet", index=False)

    L = ["# The walk-forwards, checked against the published old walk-forward", "",
         "Published (r2-nevergrad, the audit, sd300_fit): A +4.83 / +4.70, 7/8, 70% kept, kept +0.78; B +6.49 / "
         "+6.20, 8/8, 57%, kept +2.44; (e) +4.14 (their table) / +4.27 (audit, purged) / +4.41 (sd300_fit's "
         "unpurged check), 6/8, 65-66%.", "",
         "| version, filter | col | buys | kept | lift (90%) | weeks up | kept mean |", "|---|---|---|---|---|---|---|"]
    for nm, r, sk in (("(i) A_wf", wi, "A_wf_skip"), ("(i) B_wf", wi, "B_wf_skip"), ("(i) (e)_wf", wi, "e_wf_skip")):
        for col in ("ret", "ret_look"):
            L.append(line(nm, r, col, sk))
    for per in ("old", "fresh"):
        sub = wii[wii["period"] == per]
        for nm, sk in (("A_wf", "A_wf_skip"), ("B_wf", "B_wf_skip"), ("(e)_wf", "e_wf_skip")):
            for col in ("ret", "ret_look"):
                L.append(line(f"(ii) {nm}, {per} days", sub, col, sk))
    for nm, sk in (("A_wf", "A_wf_skip"), ("B_wf", "B_wf_skip"), ("(e)_wf", "e_wf_skip")):
        L.append(line(f"(ii) {nm}, all 9 weeks", wii, "ret", sk))
    (S.OUT / "wf_check.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
