"""Round 4, stability, Q1: did the ranking collapse? (PLAN.md, Q1)

AUC for never-graduating (all eligible buys) and for sudden death (sudden deaths against graduates, slow deaths left
out) of: A and (e) frozen; A_wf and (e)_wf (walk-forward (i) on the old weeks, (ii) on all 9 weeks); B, B_wf as
binary flags; f_farm_held; each of A's 87 features and (e)'s 29. Per period, per ISO week (the week of Oct 5 split by
period), and Oct 7 / Oct 8 / Oct 9 - 16. Then the plan's decision rule.

  python st_q1.py     # out/q1_scores.md, out/q1_features.md, out/q1_features.csv
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

import st_common as S


def wk_label(day: str) -> str:
    w = S.week_of(day)
    return w + (" (fresh)" if w == "2026-10-05" and day >= S.FRESH_FROM else "")


def groups(df):
    """(label, frame) for the periods, weeks and the fresh splits."""
    out = [("old 48 days", df[df["period"] == "old"]), ("fresh 10 days", df[df["period"] == "fresh"])]
    for w, g in df.groupby(df["day"].map(wk_label), sort=True):
        out.append((w, g))
    f = df[df["period"] == "fresh"]
    out += [("Oct 7", f[f["day"] == "2026-10-07"]), ("Oct 8", f[f["day"] == "2026-10-08"]),
            ("Oct 9 - 16", f[f["day"] >= "2026-10-09"])]
    return out


def auc_pair(g, col):
    """(AUC never-graduates, AUC sudden death vs graduates)."""
    s = g[col].astype(float).to_numpy()
    a1 = S.auc(g["dead"].to_numpy(), s)
    h = g[g["slow"] == 0]
    a2 = S.auc(h["fast"].to_numpy(), h[col].astype(float).to_numpy())
    return a1, a2


def ci(g, col, target="dead"):
    h = g if target == "dead" else g[g["slow"] == 0]
    return S.boot_auc(h[target].to_numpy(), h[col].astype(float).to_numpy(), h["day"].to_numpy())


def main():
    pop = pd.read_parquet(S.CACHE / "pop.parquet")
    el = pop[pop["eligible"]].copy()
    el["B_flag"] = el["B_skip"].astype(float)
    el["e_flag"] = el["e_skip"].astype(float)
    el["A_flag"] = el["A_skip"].astype(float)
    wi = pd.read_parquet(S.CACHE / "wf_i.parquet")
    wi["period"] = "old"
    wii = pd.read_parquet(S.CACHE / "wf_ii.parquet")
    for d in (wi, wii):
        d["B_wf_flag"] = d["B_wf_skip"].astype(float)
        d["A_wf_flag"] = d["A_wf_skip"].astype(float)
        d["e_wf_flag"] = d["e_wf_skip"].astype(float)
    L = ["# Q1: did the ranking collapse?", "",
         "AUC = the chance a random never-graduate (sudden death) scores above a random graduate. 0.50 = no "
         "information. A binary flag's AUC is the mean of its two hit rates. Eligible buys; 90% intervals resample "
         "whole days (2,000, seed 7).", ""]
    # ---- the decision table
    L += ["## The decision rule (PLAN.md): the frozen score's fresh AUC for never-graduating", "",
          "| score | old: walk-forward (i), weekly AUCs (min .. max) | old walk-forward (i), pooled (90%) | fresh, frozen "
          "(90%) | verdict | sudden death: old wf (i) / fresh frozen (90%) | verdict |", "|---|---|---|---|---|---|---|"]
    verdict = {}
    for nm, fz, wf in (("A", "A_score", "A_wf_score"), ("(e)", "e_score", "e_wf_score")):
        wk = [S.auc(g["dead"].to_numpy(), g[wf].to_numpy(float)) for _, g in wi.groupby("week")]
        wks = [S.auc(g.loc[g.slow == 0, "fast"].to_numpy(), g.loc[g.slow == 0, wf].to_numpy(float))
               for _, g in wi.groupby("week")]
        po = S.auc(wi["dead"].to_numpy(), wi[wf].to_numpy(float))
        pol, poh = ci(wi, wf)
        f = el[el["period"] == "fresh"]
        fa = S.auc(f["dead"].to_numpy(), f[fz].to_numpy(float))
        fl, fh = ci(f, fz)
        hs = wi[wi.slow == 0]
        pos = S.auc(hs["fast"].to_numpy(), hs[wf].to_numpy(float))
        fs = f[f.slow == 0]
        fsa = S.auc(fs["fast"].to_numpy(), fs[fz].to_numpy(float))
        fsl, fsh = ci(f, fz, "fast")
        def word(a, lo, mn):
            if lo > 0.5:
                return "held" + (", weakened" if a < mn else "")
            return "collapsed"
        v1, v2 = word(fa, fl, min(wk)), word(fsa, fsl, min(wks))
        verdict[nm] = {"dead": v1, "fast": v2, "fresh_auc": fa, "fresh_lo": fl, "fresh_hi": fh, "old_wf": po,
                       "old_wk_min": min(wk), "old_wk_max": max(wk), "fresh_fast": fsa, "fresh_fast_lo": fsl,
                       "fresh_fast_hi": fsh, "old_wf_fast": pos, "old_wk_fast_min": min(wks)}
        L.append(f"| {nm} | {min(wk):.3f} .. {max(wk):.3f} | {po:.3f} ({pol:.3f} to {poh:.3f}) | {fa:.3f} ({fl:.3f} to "
                 f"{fh:.3f}) | **{v1}** | {pos:.3f} / {fsa:.3f} ({fsl:.3f} to {fsh:.3f}) | {v2} |")
    L.append("")
    (S.CACHE / "q1_verdict.json").write_text(json.dumps(verdict, indent=1))
    # ---- scores by group
    L += ["## Every score, by period, week and fresh split", "",
          "Each cell: AUC for never-graduating / for sudden death. Frozen scores are in sample on the old days "
          "(fitted there); walk-forward scores are out of sample everywhere.", ""]
    cols = [("A frozen", el, "A_score"), ("(e) frozen", el, "e_score"), ("B frozen (flag)", el, "B_flag"),
            ("f_farm_held", el, "f_farm_held"), ("A_wf (i)", wi, "A_wf_score"), ("(e)_wf (i)", wi, "e_wf_score"),
            ("B_wf (i) (flag)", wi, "B_wf_flag"), ("A_wf (ii)", wii, "A_wf_score"), ("(e)_wf (ii)", wii, "e_wf_score"),
            ("B_wf (ii) (flag)", wii, "B_wf_flag")]
    labels = [lb for lb, _ in groups(el)]
    L.append("| group | buys | never-grad % | sudden % | " + " | ".join(c[0] for c in cols) + " |")
    L.append("|" + "---|" * (4 + len(cols)))
    for lb in labels:
        g0 = dict(groups(el))[lb]
        cells = []
        for nm, d, col in cols:
            g = dict(groups(d))[lb] if lb in dict(groups(d)) else d.iloc[0:0]
            if not len(g) or g[col].isna().all():
                cells.append("")
                continue
            a1, a2 = auc_pair(g, col)
            cells.append(f"{a1:.2f} / {a2:.2f}")
        L.append(f"| {lb} | {len(g0)} | {100 * g0['dead'].mean():.1f} | {100 * g0['fast'].mean():.1f} | "
                 + " | ".join(cells) + " |")
    L.append("")
    # ---- dead and sudden shares among skipped and kept
    L += ["## The dead coins among the skipped and the kept", "",
          "| filter | period | skip share | never-grad % skipped / kept | sudden % skipped / kept | slow % skipped / kept |",
          "|---|---|---|---|---|---|"]
    for nm, d, sk in (("A frozen", el, "A_skip"), ("B frozen", el, "B_skip"), ("(e) frozen", el, "e_skip"),
                      ("A_wf (i)", wi, "A_wf_skip"), ("B_wf (i)", wi, "B_wf_skip"), ("(e)_wf (i)", wi, "e_wf_skip"),
                      ("A_wf (ii)", wii, "A_wf_skip"), ("B_wf (ii)", wii, "B_wf_skip"), ("(e)_wf (ii)", wii, "e_wf_skip")):
        for per in ("old", "fresh"):
            g = d[d["period"] == per]
            if not len(g):
                continue
            if nm.startswith("(e) frozen"):
                g = g[g["e_cut"].notna()]
            s = g[sk].astype(bool)
            L.append(f"| {nm} | {per} | {s.mean():.1%} | {100 * g.loc[s, 'dead'].mean():.1f} / "
                     f"{100 * g.loc[~s, 'dead'].mean():.1f} | {100 * g.loc[s, 'fast'].mean():.1f} / "
                     f"{100 * g.loc[~s, 'fast'].mean():.1f} | {100 * g.loc[s, 'slow'].mean():.1f} / "
                     f"{100 * g.loc[~s, 'slow'].mean():.1f} |")
    L.append("")
    (S.OUT / "q1_scores.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))
    features(el)


def features(el):
    cand = json.loads((S.QUANT / "round2/nevergrad/candidate.json").read_text())
    coef = {f["name"]: f["coef"] for f in cand["features"]}
    mod = json.loads((S.QUANT / "round2/sd300_model.json").read_text())
    ecoef = {f["name"]: f["coef"] for f in mod["features"]}
    rows = []
    gl = groups(el)
    for prefix, cf in (("A:", coef), ("e:", ecoef)):
        for name in cf:
            col = prefix + name
            if col not in el.columns:
                continue
            o = {"feature": col, "coef": cf[name]}
            for lb, g in gl:
                a1, a2 = auc_pair(g, col)
                o[f"dead {lb}"], o[f"fast {lb}"] = a1, a2
            f = el[el["period"] == "fresh"]
            o["dead fresh lo"], o["dead fresh hi"] = ci(f, col)
            o["dead old lo"], o["dead old hi"] = ci(el[el["period"] == "old"], col)
            rows.append(o)
    t = pd.DataFrame(rows)
    t.to_csv(S.OUT / "q1_features.csv", index=False)
    L = ["# Q1: each single feature (AUC old vs fresh)", "",
         "AUC above 0.50 = a high value warns of never-graduating (sudden death). 'coef' is the frozen model's weight "
         "(+ = more sudden deaths). Full table: q1_features.csv (also by week and fresh split).", ""]
    for prefix, nm in (("A:", "A's 87 features"), ("e:", "(e)'s 29 features (the 300-trade record)")):
        s = t[t["feature"].str.startswith(prefix)].copy()
        s["edge_old"] = s["dead old 48 days"] - 0.5
        s["edge_fresh"] = s["dead fresh 10 days"] - 0.5
        strong = s[s["edge_old"].abs() >= 0.03]
        keep = (np.sign(strong["edge_old"]) == np.sign(strong["edge_fresh"])).sum()
        flip_sig = ((np.sign(strong["edge_old"]) != np.sign(strong["edge_fresh"]))
                    & ((strong["dead fresh lo"] > 0.5) | (strong["dead fresh hi"] < 0.5))).sum()

        s["edge_old_f"] = s["fast old 48 days"] - 0.5
        s["edge_fresh_f"] = s["fast fresh 10 days"] - 0.5
        strong_f = s[s["edge_old_f"].abs() >= 0.03]
        keep_f = (np.sign(strong_f["edge_old_f"]) == np.sign(strong_f["edge_fresh_f"])).sum()
        L += [f"## {nm}", "",
              f"- Never-graduating: of the {len(strong)} features with an old edge of 0.03 or more, {keep} keep their "
              f"side on the fresh days, {len(strong) - keep} flip ({flip_sig} of them with a fresh 90% interval on "
              f"the other side of 0.50).",
              f"- Sudden death: of the {len(strong_f)} with an old edge of 0.03+, {keep_f} keep their side.",
              f"- The correlation of the old and fresh AUCs across features: never-grad "
              f"{np.corrcoef(s['dead old 48 days'], s['dead fresh 10 days'])[0, 1]:+.2f}, sudden "
              f"{np.corrcoef(s['fast old 48 days'], s['fast fresh 10 days'])[0, 1]:+.2f}.", "",
              "| feature | coef | never-grad old (90%) | fresh (90%) | Oct 7 | Oct 9 - 16 | sudden old | sudden fresh |",
              "|---|---|---|---|---|---|---|---|"]
        s = s.reindex(s["coef"].abs().sort_values(ascending=False).index)
        for _, r in s.head(25 if prefix == "A:" else 29).iterrows():
            L.append(f"| {r['feature'][2:]} | {r['coef']:+.3f} | {r['dead old 48 days']:.3f} "
                     f"({r['dead old lo']:.2f}-{r['dead old hi']:.2f}) | {r['dead fresh 10 days']:.3f} "
                     f"({r['dead fresh lo']:.2f}-{r['dead fresh hi']:.2f}) | {r['dead Oct 7']:.2f} | "
                     f"{r['dead Oct 9 - 16']:.2f} | {r['fast old 48 days']:.3f} | {r['fast fresh 10 days']:.3f} |")
        L.append("")
    (S.OUT / "q1_features.md").write_text("\n".join(L) + "\n")
    print("\n".join(L[:12]))


if __name__ == "__main__":
    main()
