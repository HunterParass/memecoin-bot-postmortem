"""Round 4, stability, Q4: a protocol or data change? (PLAN.md, Q4 items 1, 2, 3 and 5; item 4 is st_src.py)

1. Drift in the inputs: each feature old vs fresh (median, shift in old IQRs, KS, missing), what moved A's score, by day.
2. The relation: A's procedure refit on the fresh days alone (leave-one-day-out AUC), its signs against the frozen.
3. Inputs or relation: every fresh feature mapped to its old-period quantile, then the frozen A score.
5. The splits: Oct 7 / Oct 8 / Oct 9 - 16; before / after Oct 8 16:33; the record's state; old days by the record's
   completeness.

  python st_q4.py     # out/q4.md, out/q4_drift.csv, out/q4_daily.csv
"""
from __future__ import annotations

import json
from datetime import date, timedelta

import numpy as np
import pandas as pd
from scipy.stats import ks_2samp

import st_common as S
import st_q2 as Q2


def scaled(df, model, prefix):
    names = [f["name"] for f in model["features"]]
    med = np.array([f["median"] for f in model["features"]], float)
    iqr = np.array([f["iqr"] for f in model["features"]], float)
    X = df[[prefix + n for n in names]].to_numpy(float)
    X = np.where(np.isnan(X), med, X)
    return np.clip((X - med) / iqr, -3, 3), names, np.array([f["coef"] for f in model["features"]], float)


def main():
    pop = pd.read_parquet(S.CACHE / "pop.parquet")
    el = pop[pop["eligible"]].copy()
    old, fr = el[el["period"] == "old"], el[el["period"] == "fresh"]
    cand = json.loads((S.QUANT / "round2/nevergrad/candidate.json").read_text())
    mod = json.loads((S.QUANT / "round2/sd300_model.json").read_text())
    L = ["# Q4: a protocol or data change? (inputs, relation, splits)", ""]
    # ---- 1. drift
    rows = []
    for model, prefix in ((cand, "A:"), (mod, "e:")):
        Xo, names, coef = scaled(old, model, prefix)
        Xf, _, _ = scaled(fr, model, prefix)
        for j, n in enumerate(names):
            c = prefix + n
            vo, vf = old[c].to_numpy(float), fr[c].to_numpy(float)
            qo = np.nanquantile(vo, [0.25, 0.5, 0.75]) if (~np.isnan(vo)).any() else [np.nan] * 3
            mf = np.nanmedian(vf) if (~np.isnan(vf)).any() else np.nan
            iq = qo[2] - qo[0]
            ks = ks_2samp(vo[~np.isnan(vo)], vf[~np.isnan(vf)]).statistic if (~np.isnan(vf)).sum() > 5 else np.nan
            rows.append({"feature": c, "coef": coef[j], "median_old": qo[1], "median_fresh": mf,
                         "shift_iqr": (mf - qo[1]) / iq if iq > 0 else np.nan, "ks": ks,
                         "missing_old": float(np.isnan(vo).mean()), "missing_fresh": float(np.isnan(vf).mean()),
                         "score_move": coef[j] * (Xf[:, j].mean() - Xo[:, j].mean())})
    for c in ("f_farm_held",):
        vo, vf = old[c].to_numpy(float), fr[c].to_numpy(float)
        qo = np.nanquantile(vo, [0.25, 0.5, 0.75])
        rows.append({"feature": c, "coef": np.nan, "median_old": qo[1], "median_fresh": np.nanmedian(vf),
                     "shift_iqr": (np.nanmedian(vf) - qo[1]) / (qo[2] - qo[0]),
                     "ks": ks_2samp(vo[~np.isnan(vo)], vf[~np.isnan(vf)]).statistic,
                     "missing_old": float(np.isnan(vo).mean()), "missing_fresh": float(np.isnan(vf).mean()),
                     "score_move": np.nan})
    dr = pd.DataFrame(rows)
    dr.to_csv(S.OUT / "q4_drift.csv", index=False)
    A = dr[dr["feature"].str.startswith("A:")]
    E = dr[dr["feature"].str.startswith("e:")]
    thr = cand["threshold"]
    L += ["## 1. Drift in the inputs", "",
          f"- A's frozen score: old mean {old['A_score'].mean():+.3f} (in sample), fresh {fr['A_score'].mean():+.3f}; "
          f"over the frozen threshold {thr:.3f}: old {old['A_skip'].mean():.1%}, fresh {fr['A_skip'].mean():.1%}. "
          f"The move, feature by feature (coefficient x the change in the scaled feature's mean), sums to "
          f"{A['score_move'].sum():+.3f}.",
          f"- (e)'s score: old mean {old['e_score'].mean():+.3f}, fresh {fr['e_score'].mean():+.3f} (its cut is rolling, "
          f"so the level moves its cut with it: skipped old {old.loc[old.e_cut.notna(), 'e_skip'].mean():.1%}, fresh "
          f"{fr['e_skip'].mean():.1%}); the move sums to {E['score_move'].sum():+.3f}.",
          f"- f_farm_held: median old {dr.loc[dr.feature == 'f_farm_held', 'median_old'].iloc[0]:.3f}, fresh "
          f"{dr.loc[dr.feature == 'f_farm_held', 'median_fresh'].iloc[0]:.3f} (B's frozen line 0.866): over the line "
          f"old {(old['f_farm_held'] > 0.8664640216592614).mean():.1%}, fresh {(fr['f_farm_held'] > 0.8664640216592614).mean():.1%}.",
          f"- Features whose median moved by half an old IQR or more: A {int((A['shift_iqr'].abs() >= 0.5).sum())} of "
          f"{len(A)}, (e) {int((E['shift_iqr'].abs() >= 0.5).sum())} of {len(E)}; KS distance over 0.15: A "
          f"{int((A['ks'] > 0.15).sum())}, (e) {int((E['ks'] > 0.15).sum())}.", "",
          "What moved A's score most (|coefficient x change|), with the AUC change from Q1:", "",
          "| feature | coef | median old -> fresh | shift (old IQRs) | KS | missing old / fresh | moves the score by |",
          "|---|---|---|---|---|---|---|"]
    for _, r in A.reindex(A["score_move"].abs().sort_values(ascending=False).index).head(15).iterrows():
        L.append(f"| {r['feature'][2:]} | {r['coef']:+.3f} | {r['median_old']:.4g} -> {r['median_fresh']:.4g} | "
                 f"{r['shift_iqr']:+.2f} | {r['ks']:.2f} | {r['missing_old']:.0%} / {r['missing_fresh']:.0%} | "
                 f"{r['score_move']:+.3f} |")
    L.append("")
    # by day: the top 12 by |coef|, daily medians; A's skip share and score by day
    top = A.reindex(A["coef"].abs().sort_values(ascending=False).index).head(12)["feature"].tolist()
    daily = el.groupby("day").agg(buys=("ret", "size"), A_score=("A_score", "mean"), A_skip=("A_skip", "mean"),
                                  e_score=("e_score", "mean"), f_farm=("f_farm_held", "median"),
                                  **{c[2:]: (c, "median") for c in top})
    daily.to_csv(S.OUT / "q4_daily.csv")
    lab = lambda d: S.week_of(d) + (" (fresh)" if S.week_of(d) == "2026-10-05" and d >= S.FRESH_FROM else "")
    wk = el.assign(w=el["day"].map(lab)).groupby("w").agg(A_score=("A_score", "mean"), A_skip=("A_skip", "mean"),
                                                         e_score=("e_score", "mean"), farm=("f_farm_held", "median"),
                                                         **{c[2:]: (c, "median") for c in top[:6]})
    for nm, sub in (("Oct 7", el[el.day == "2026-10-07"]), ("Oct 8", el[el.day == "2026-10-08"]),
                    ("Oct 9 - 16", el[el.day >= "2026-10-09"])):
        wk.loc[nm] = [sub["A_score"].mean(), sub["A_skip"].mean(), sub["e_score"].mean(), sub["f_farm_held"].median()] + \
            [sub[c].median() for c in top[:6]]
    L += ["By week (and the fresh splits): A's mean score and skip share, (e)'s mean score, the farmers' median, and the "
          "medians of A's six heaviest features (daily values for the top 12: q4_daily.csv):", "",
          "| week | A score | A skips | (e) score | farm median | " + " | ".join(c[2:] for c in top[:6]) + " |",
          "|" + "---|" * (5 + 6)]
    for w, r in wk.iterrows():
        L.append(f"| {w} | {r['A_score']:+.2f} | {r['A_skip']:.0%} | {r['e_score']:+.2f} | {r['farm']:.2f} | "
                 + " | ".join(f"{r[c[2:]]:.3g}" for c in top[:6]) + " |")
    L.append("")
    # ---- 2. the relation: a refit on the fresh days alone
    import st_wf as W

    cols = [c for c in pop.columns if c.startswith("A:")]
    fp = pop[(pop["period"] == "fresh") & pop["standard"]]
    med, iqr = W._prep(fp, cols)
    w = W.fit(W._tx(fp, cols, med, iqr), fp["fast"].to_numpy(float))
    frozen = {f["name"]: f["coef"] for f in cand["features"]}
    fc = dict(zip([c[2:] for c in cols], w[:-1]))
    t20 = sorted(frozen, key=lambda k: -abs(frozen[k]))[:20]
    agree = sum(np.sign(frozen[k]) == np.sign(fc[k]) for k in t20)
    corr = np.corrcoef([frozen[k] for k in frozen], [fc[k] for k in frozen])[0, 1]
    # leave one fresh day out
    sc = pd.Series(np.nan, index=fr.index)
    for d in sorted(fr["day"].unique()):
        tr = fp[fp["day"] != d]
        m2, i2 = W._prep(tr, cols)
        w2 = W.fit(W._tx(tr, cols, m2, i2), tr["fast"].to_numpy(float))
        te = fr[fr["day"] == d]
        sc.loc[te.index] = W._tx(te, cols, m2, i2) @ w2[:-1]
    fr = fr.assign(lodo=sc)
    a1 = S.auc(fr["dead"].to_numpy(), fr["lodo"].to_numpy(float))
    h = fr[fr["slow"] == 0]
    a2 = S.auc(h["fast"].to_numpy(), h["lodo"].to_numpy(float))
    lo1, hi1 = S.boot_auc(fr["dead"].to_numpy(), fr["lodo"].to_numpy(float), fr["day"].to_numpy())
    # the same refit on the old days alone, as a reference for how well an in-period fit can rank
    L += ["## 2. The relation: A's procedure refit on the fresh days alone", "",
          f"- Fitted on the {len(fp)} fresh standard looks ({int(fp['fast'].sum())} sudden deaths). The signs of the 20 "
          f"heaviest frozen coefficients: {agree} of 20 agree. The correlation of all 87 coefficients with the frozen "
          f"ones: {corr:+.2f}.",
          f"- Leave-one-fresh-day-out scores: AUC for never-graduating {a1:.3f} ({lo1:.3f} to {hi1:.3f}), for sudden "
          f"death {a2:.3f}. That is how well the fresh days' own relation ranks their own buys.", "",
          "| feature | frozen coef | fresh-fit coef |", "|---|---|---|"]
    for k in t20:
        L.append(f"| {k} | {frozen[k]:+.3f} | {fc[k]:+.3f} |")
    L.append("")
    # ---- 3. inputs or relation: quantile-mapped fresh features
    fm = fr.copy()
    for n in frozen:
        c = "A:" + n
        vo = np.sort(old[c].dropna().to_numpy(float))
        vf = fr[c].to_numpy(float)
        ok = ~np.isnan(vf)
        if not ok.any() or not len(vo):
            continue
        from scipy.stats import rankdata

        q = (rankdata(vf[ok]) - 0.5) / ok.sum()
        out = np.full(len(vf), np.nan)
        out[ok] = np.quantile(vo, q)
        fm[c] = out
    sf = S.score_fresh()
    fm_feats = [{n: (None if np.isnan(r["A:" + n]) else float(r["A:" + n])) for n in frozen} for _, r in fm.iterrows()]
    fm["A_q"] = sf.linear_scores(cand, fm_feats)
    s_q = fm["A_q"] > thr
    x = fm["ret"].to_numpy(float)
    L += ["## 3. Inputs or relation: the fresh features mapped onto the old distributions", "",
          "Each fresh feature replaced by the old period's value at the same rank (its fresh level and spread made "
          "the old ones; the order of the fresh buys kept), then the frozen A score at its frozen threshold.", "",
          "| version | skipped | AUC never-grad | AUC sudden | lift ret (90%) | lift ret_look |", "|---|---|---|---|---|---|"]
    for nm, s, scol in (("as recorded", fr["A_skip"], "A_score"), ("quantile-mapped", s_q, "A_q")):
        s = s.astype(bool).to_numpy()
        g = fm.assign(sc=fm[scol] if scol in fm else fr[scol])
        lo, hi = S.boot_lift(x, s, fm["day"].to_numpy())
        hh = g[g["slow"] == 0]
        L.append(f"| {nm} | {s.mean():.0%} | {S.auc(g['dead'].to_numpy(), g['sc'].to_numpy(float)):.3f} | "
                 f"{S.auc(hh['fast'].to_numpy(), hh['sc'].to_numpy(float)):.3f} | {S.lift(x, s):+.2f} ({lo:+.2f} to "
                 f"{hi:+.2f}) | {S.lift(fm['ret_look'], s):+.2f} |")
    L.append("")
    # ---- 5. the splits
    import st_q1 as Q1  # noqa: F401

    def cell(g):
        o = {"n": len(g), "dead": g["dead"].mean(), "base": g["ret"].mean()}
        for nm, sk, sc_ in (("A", "A_skip", "A_score"), ("B", "B_skip", "A_score"), ("(e)", "e_skip", "e_score")):
            h = g[g["e_cut"].notna()] if nm == "(e)" else g
            o[nm] = S.lift(h["ret"], h[sk])
            o[nm + " auc"] = S.auc(h["dead"].to_numpy(), h[sc_].to_numpy(float)) if nm != "B" else np.nan
            d = Q2.decompose(h["ret"], h["dead"], h[sk])
            o[nm + " rank"], o[nm + " cost"] = d["rank"], d["cost"]
            o[nm + " skip"] = h[sk].mean()
        return o

    splits = [("fresh, all", fr), ("Oct 7 (new source, old protocol)", fr[fr.day == "2026-10-07"]),
              ("Oct 8", fr[fr.day == "2026-10-08"]), ("Oct 9 - 16", fr[fr.day >= "2026-10-09"]),
              ("D before Oct 8 16:33", fr[fr["D"] < S.CHANGE_TS]), ("D after Oct 8 16:33", fr[fr["D"] >= S.CHANGE_TS]),
              ("record with a hole: Oct 7 - 10", fr[fr.day <= "2026-10-10"]),
              ("record complete, both sources: Oct 11 - 13", fr[(fr.day >= "2026-10-11") & (fr.day <= "2026-10-13")]),
              ("record complete, fresh source only: Oct 14 - 16", fr[fr.day >= "2026-10-14"])]
    # old days by the record's completeness (calendar days missing from the pack within the 7 days before)
    have = set(el["day"]) | set(pop["day"])
    start = date(2026, 8, 9)
    missing = {(start + timedelta(i)).isoformat() for i in range(69)} - have
    missing = {d for d in missing if d <= S.LAST_DAY}

    def holes(day):
        d0 = date.fromisoformat(day)
        return sum((d0 - timedelta(k)).isoformat() in missing for k in range(1, 8))

    old = old.assign(holes=old["day"].map(holes))
    splits += [("old, record complete (no missing day in the 7 before)", old[old["holes"] == 0]),
               ("old, record with a hole", old[old["holes"] > 0])]
    L += ["## 5. The splits (descriptive: small cells)", "",
          f"Calendar days missing from the packs (the record's holes): {', '.join(sorted(missing))}.", "",
          "Lifts with the frozen flags (old rows in sample). rank / cost = Q2's terms.", "",
          "| split | buys | never-grad % | base mean | A: skip, AUC, lift (rank, cost) | B: skip, lift (rank, cost) | "
          "(e): skip, AUC, lift (rank, cost) |", "|---|---|---|---|---|---|---|"]
    for nm, g in splits:
        if not len(g):
            continue
        o = cell(g)
        L.append(f"| {nm} | {o['n']} | {100 * o['dead']:.1f} | {o['base']:+.2f} | {o['A skip']:.0%}, {o['A auc']:.2f}, "
                 f"{o['A']:+.2f} ({o['A rank']:+.1f}, {o['A cost']:+.1f}) | {o['B skip']:.0%}, {o['B']:+.2f} "
                 f"({o['B rank']:+.1f}, {o['B cost']:+.1f}) | {o['(e) skip']:.0%}, {o['(e) auc']:.2f}, {o['(e)']:+.2f} "
                 f"({o['(e) rank']:+.1f}, {o['(e) cost']:+.1f}) |")
    L.append("")
    # walk-forward flags on old days by completeness
    wi = pd.read_parquet(S.CACHE / "wf_i.parquet")
    wi = wi.assign(holes=wi["day"].map(holes))
    L += ["Old days, walk-forward (i) flags, by the record's completeness:", "",
          "| split | buys | A_wf lift | B_wf lift | (e)_wf lift | A_wf AUC never-grad |", "|---|---|---|---|---|---|"]
    for nm, g in (("complete", wi[wi.holes == 0]), ("with a hole", wi[wi.holes > 0])):
        L.append(f"| {nm} | {len(g)} | {S.lift(g['ret'], g['A_wf_skip']):+.2f} | {S.lift(g['ret'], g['B_wf_skip']):+.2f} | "
                 f"{S.lift(g['ret'], g['e_wf_skip']):+.2f} | {S.auc(g['dead'].to_numpy(), g['A_wf_score'].to_numpy(float)):.3f} |")
    L.append("")
    (S.OUT / "q4.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
