"""Round 4, stability, Q2: did the ranking hold but the skip cost more? (PLAN.md, Q2)

1. Each filter's lift split exactly into its ranking, depth and cost terms (the plan's formula), old against fresh.
2. The jackpots: graduates in the top 10% / 5% of their period by ret; skipped and kept graduates; the score's
   Spearman correlation with ret among graduates.
3. The base rate: the fresh lift with never-graduates and graduates reweighted to the old shares.
4. The skip share: A (and B) at a 30% skip by rank on the fresh days instead of the frozen threshold.
Also the filters' lift table (each period apart), the plan's "every table of a filter reports" line.

  python st_q2.py     # out/q2.md
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

import st_common as S


def decompose(ret, dead, skip):
    ret, dead, skip = np.asarray(ret, float), np.asarray(dead, bool), np.asarray(skip, bool)
    ok = ~np.isnan(ret)
    ret, dead, skip = ret[ok], dead[ok], skip[ok]
    n = len(ret)
    s, p = skip.mean(), dead.mean()
    sn, sg = (skip & dead).sum() / n, (skip & ~dead).sum() / n
    L, R = -ret[dead].mean(), ret[~dead].mean()
    Ls = -ret[skip & dead].mean() if (skip & dead).any() else L
    Rs = ret[skip & ~dead].mean() if (skip & ~dead).any() else R
    k = 1 / (1 - s)
    rank, depth, cost = k * (sn - s * p) * (L + R), k * sn * (Ls - L), -k * sg * (Rs - R)
    return {"n": n, "s": s, "p": p, "L": L, "R": R, "Ls": Ls, "Rs": Rs, "rank": rank, "depth": depth, "cost": cost,
            "lift": S.lift(ret, skip), "sum": rank + depth + cost,
            "excess_dead": sn - s * p}


def flt_rows():
    """(filter, period, frame with ret, ret_look, dead, day, week, skip, score)."""
    pop = pd.read_parquet(S.CACHE / "pop.parquet")
    el = pop[pop["eligible"]].copy()
    wi = pd.read_parquet(S.CACHE / "wf_i.parquet")
    wii = pd.read_parquet(S.CACHE / "wf_ii.parquet")
    out = []
    for per in ("old", "fresh"):
        g = el[el["period"] == per]
        out.append(("A frozen", per, g.assign(skip=g["A_skip"], score=g["A_score"])))
        out.append(("B frozen", per, g.assign(skip=g["B_skip"], score=g["A_score"])))
        ge = g[g["e_cut"].notna()]
        out.append(("(e) frozen", per, ge.assign(skip=ge["e_skip"], score=ge["e_score"])))
    for nm, d in (("(i)", wi), ("(ii)", wii)):
        d = d.copy()
        d["period"] = d["day"].map(S.period)
        for per in ("old", "fresh"):
            g = d[d["period"] == per]
            if not len(g):
                continue
            out.append((f"A_wf {nm}", per, g.assign(skip=g["A_wf_skip"], score=g["A_wf_score"])))
            out.append((f"B_wf {nm}", per, g.assign(skip=g["B_wf_skip"], score=g["A_wf_score"])))
            out.append((f"(e)_wf {nm}", per, g.assign(skip=g["e_wf_skip"], score=g["e_wf_score"])))
    return out, el


def main():
    rows, el = flt_rows()
    L = ["# Q2: did the ranking hold but the skip cost more?", ""]
    # ---- the lift table
    L += ["## The filters' lifts, each period apart", "",
          "Lift = kept buys' mean minus all buys' mean (points a buy). Weeks up = ISO weeks with a positive lift (the "
          "week of Oct 5 split by period). Frozen = fitted on all 48 old days (in sample there); wf = walk-forward.", "",
          "| filter | period | buys | skipped | lift ret (90%) | w/o top 1% | lift ret_look | weeks up | all: mean / median "
          "/ w/o top 1% (90%) | kept: mean / median / w/o top 1% (90%) |", "|---|---|---|---|---|---|---|---|---|---|"]
    for nm, per, g in rows:
        x, s, d = g["ret"].to_numpy(float), g["skip"].to_numpy(bool), g["day"].to_numpy()
        lo, hi = S.boot_lift(x, s, d)
        wk = g.assign(w=g["day"].map(S.week_of))
        wl = [S.lift(h["ret"], h["skip"]) for _, h in wk.groupby("w")]
        a, k = S.summary(x, d), S.summary(x[~s], d[~s])
        L.append(f"| {nm} | {per} | {len(g)} | {s.mean():.0%} | {S.lift(x, s):+.2f} ({lo:+.2f} to {hi:+.2f}) | "
                 f"{S.lift_wo_top1(x, s):+.2f} | {S.lift(g['ret_look'], s):+.2f} | {sum(v > 0 for v in wl)}/{len(wl)} | "
                 f"{a['mean']:+.2f} / {a['median']:+.2f} / {a['mean_wo_top1']:+.2f} ({a['lo90']:+.1f} to "
                 f"{a['hi90']:+.1f}) | {k['mean']:+.2f} / {k['median']:+.2f} / {k['mean_wo_top1']:+.2f} "
                 f"({k['lo90']:+.1f} to {k['hi90']:+.1f}) |")
    L.append("")
    # ---- the decomposition
    L += ["## 1. The lift split into its three terms", "",
          "ranking = (more dead coins skipped than a same-share random skip) x (a dead coin's loss + a graduate's "
          "gain); depth = the skipped dead coins lose more (+) or less (-) than the average dead coin; cost = the "
          "skipped graduates earn more (-) or less (+) than the average graduate. All three divided by the kept share; "
          "they add up to the lift.", "",
          "| filter | period | skip | dead share | dead skipped beyond random (points of buys) | L, R | L skipped, R "
          "skipped | ranking | depth | cost | = lift |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    dec = {}
    for nm, per, g in rows:
        o = decompose(g["ret"], g["dead"], g["skip"])
        dec[(nm, per)] = o
        L.append(f"| {nm} | {per} | {o['s']:.0%} | {o['p']:.1%} | {100 * o['excess_dead']:+.2f} | {o['L']:.1f}, "
                 f"{o['R']:+.1f} | {o['Ls']:.1f}, {o['Rs']:+.1f} | {o['rank']:+.2f} | {o['depth']:+.2f} | "
                 f"{o['cost']:+.2f} | {o['lift']:+.2f} |")
    L.append("")
    L += ["### The plan's decision rule: is the change in the cost term more than half the drop in lift?", "",
          "| filter | old (walk-forward (i)) lift | fresh (frozen) lift | drop | change in ranking | in depth | in cost | "
          "cost share of the drop | Q2 supported? |", "|---|---|---|---|---|---|---|---|---|"]
    q2 = {}
    for nm, old_key in (("A", "A_wf (i)"), ("B", "B_wf (i)"), ("(e)", "(e)_wf (i)")):
        o, f = dec[(old_key, "old")], dec[(f"{nm} frozen", "fresh")]
        drop = o["lift"] - f["lift"]
        ch = {t: o[t] - f[t] for t in ("rank", "depth", "cost")}
        share = ch["cost"] / drop if drop else float("nan")
        q2[nm] = {"drop": drop, **ch, "cost_share": share, "supported": bool(share > 0.5)}
        L.append(f"| {nm} | {o['lift']:+.2f} | {f['lift']:+.2f} | {drop:+.2f} | {ch['rank']:+.2f} | {ch['depth']:+.2f} | "
                 f"{ch['cost']:+.2f} | {share:.0%} | {'yes' if share > 0.5 else 'no'} |")
    L.append("")
    L += ["Beside it, the frozen flags on the old days (in sample) as the old line:", "",
          "| filter | old (frozen, in sample) lift | fresh lift | drop | change in ranking | in depth | in cost | cost share |",
          "|---|---|---|---|---|---|---|---|"]
    for nm in ("A", "B", "(e)"):
        o, f = dec[(f"{nm} frozen", "old")], dec[(f"{nm} frozen", "fresh")]
        drop = o["lift"] - f["lift"]
        ch = {t: o[t] - f[t] for t in ("rank", "depth", "cost")}
        L.append(f"| {nm} | {o['lift']:+.2f} | {f['lift']:+.2f} | {drop:+.2f} | {ch['rank']:+.2f} | {ch['depth']:+.2f} | "
                 f"{ch['cost']:+.2f} | {ch['cost'] / drop:.0%} |")
    L.append("")
    # ---- the jackpots
    L += ["## 2. The jackpots: which graduates did each filter skip?", "",
          "Jackpot = a graduate in the top 10% (top 5%) of its period's graduates by ret (the cut is shown).", "",
          "| filter | period | graduates skipped | top-10% jackpots skipped | top-5% skipped | skipped graduates: mean / "
          "median | kept graduates: mean / median | Spearman(score, ret) among graduates (90%) |",
          "|---|---|---|---|---|---|---|---|"]
    cuts = {}
    for per in ("old", "fresh"):
        gg = el[(el["period"] == per) & (el["dead"] == 0)]["ret"]
        cuts[per] = (gg.quantile(0.9), gg.quantile(0.95))
    for nm, per, g in rows:
        gr = g[g["dead"] == 0]
        c10, c5 = cuts[per]
        s = gr["skip"].astype(bool)
        j10, j5 = gr["ret"] >= c10, gr["ret"] >= c5
        rho = spearmanr(gr["score"], gr["ret"], nan_policy="omit")[0]
        rb = boot_spearman(gr)
        L.append(f"| {nm} | {per} | {s.mean():.0%} | {s[j10].mean():.0%} | {s[j5].mean():.0%} | "
                 f"{gr.loc[s, 'ret'].mean():+.1f} / {gr.loc[s, 'ret'].median():+.1f} | {gr.loc[~s, 'ret'].mean():+.1f} / "
                 f"{gr.loc[~s, 'ret'].median():+.1f} | {rho:+.3f} ({rb[0]:+.3f} to {rb[1]:+.3f}) |")
    L.append("")
    L.append(f"Jackpot cuts (ret of a graduate): old top 10% {cuts['old'][0]:+.1f}, top 5% {cuts['old'][1]:+.1f}; "
             f"fresh top 10% {cuts['fresh'][0]:+.1f}, top 5% {cuts['fresh'][1]:+.1f}.")
    L.append("")
    # by week: Spearman of the walk-forward / frozen score with ret among graduates
    wii = pd.read_parquet(S.CACHE / "wf_ii.parquet")
    wi = pd.read_parquet(S.CACHE / "wf_i.parquet")
    L += ["### By week: Spearman(score, ret) among graduates, and the skipped minus kept graduates' mean", "",
          "| week | A_wf (i) | A frozen | (e)_wf (i) | (e) frozen | A frozen: skipped - kept graduates' mean |",
          "|---|---|---|---|---|---|"]
    lab = lambda d: S.week_of(d) + (" (fresh)" if S.week_of(d) == "2026-10-05" and d >= S.FRESH_FROM else "")
    elg = el[el["dead"] == 0].assign(w=el["day"].map(lab))
    wig = wi[wi["dead"] == 0].assign(w=wi["day"].map(lab))
    for w, g in elg.groupby("w"):
        h = wig[wig["w"] == w]
        sp = lambda d, c: spearmanr(d[c], d["ret"], nan_policy="omit")[0] if len(d) > 5 else float("nan")
        s = g["A_skip"].astype(bool)
        L.append(f"| {w} | {S.fmt(sp(h, 'A_wf_score'), '+.3f')} | {sp(g, 'A_score'):+.3f} | "
                 f"{S.fmt(sp(h, 'e_wf_score'), '+.3f')} | {sp(g, 'e_score'):+.3f} | "
                 f"{g.loc[s, 'ret'].mean() - g.loc[~s, 'ret'].mean():+.1f} |")
    L.append("")
    # ---- the base rate
    p_old = el.loc[el["period"] == "old", "dead"].mean()
    p_new = el.loc[el["period"] == "fresh", "dead"].mean()
    L += ["## 3. The base rate", "",
          f"Never-graduate share of the eligible buys: old {p_old:.1%}, fresh {p_new:.1%}. The fresh lift with the "
          f"never-graduates weighted {p_old / p_new:.3f} and the graduates {(1 - p_old) / (1 - p_new):.3f} (the old mix):",
          "", "| filter | fresh lift | at the old mix | the base rate's part |", "|---|---|---|---|"]
    for nm, per, g in rows:
        if per != "fresh" or "frozen" not in nm:
            continue
        w = np.where(g["dead"] == 1, p_old / p_new, (1 - p_old) / (1 - p_new))
        x, s = g["ret"].to_numpy(float), g["skip"].to_numpy(bool)
        wl = np.average(x[~s], weights=w[~s]) - np.average(x, weights=w)
        L.append(f"| {nm} | {S.lift(x, s):+.2f} | {wl:+.2f} | {S.lift(x, s) - wl:+.2f} |")
    L.append("")
    # ---- the skip share
    f = el[el["period"] == "fresh"].copy()
    cand_thr = 0.9339041066253929
    f["A_r30_day"] = f.groupby("day")["A_score"].transform(lambda v: v > v.quantile(0.7))
    f["A_r30_all"] = f["A_score"] > f["A_score"].quantile(0.7)
    farm = f["f_farm_held"] > 0.8664640216592614
    L += ["## 4. The skip share (diagnostic, not a candidate)", "",
          f"A's frozen threshold ({cand_thr:.3f}) skipped {f['A_skip'].mean():.0%} of the fresh buys (30% by design).",
          "", "| version | skipped | lift ret (90%) | lift ret_look | never-grad % skipped / kept |", "|---|---|---|---|---|"]
    for nm, s in (("A, frozen threshold", f["A_skip"]), ("A, top 30% of each fresh day", f["A_r30_day"]),
                  ("A, top 30% of the fresh period", f["A_r30_all"]), ("B, frozen", f["B_skip"]),
                  ("B, A's top 30% a day or the farmer flag", f["A_r30_day"] | farm),
                  ("the farmer flag alone (B's other half)", farm)):
        s = s.astype(bool).to_numpy()
        x = f["ret"].to_numpy(float)
        lo, hi = S.boot_lift(x, s, f["day"].to_numpy())
        L.append(f"| {nm} | {s.mean():.0%} | {S.lift(x, s):+.2f} ({lo:+.2f} to {hi:+.2f}) | "
                 f"{S.lift(f['ret_look'], s):+.2f} | {100 * f['dead'][s].mean():.1f} / {100 * f['dead'][~s].mean():.1f} |")
    L.append("")
    (S.OUT / "q2.md").write_text("\n".join(L) + "\n")
    import json
    (S.CACHE / "q2_verdict.json").write_text(json.dumps(q2, indent=1))
    print("\n".join(L))


def boot_spearman(gr, boot=1000, seed=S.SEED):
    rng = np.random.default_rng(seed)
    days = gr["day"].to_numpy()
    u = np.unique(days)
    idx = {d: np.flatnonzero(days == d) for d in u}
    sc, rt = gr["score"].to_numpy(float), gr["ret"].to_numpy(float)
    out = []
    for _ in range(boot):
        ii = np.concatenate([idx[d] for d in rng.choice(u, len(u))])
        out.append(spearmanr(sc[ii], rt[ii], nan_policy="omit")[0])
    return float(np.nanquantile(out, 0.05)), float(np.nanquantile(out, 0.95))


if __name__ == "__main__":
    main()
