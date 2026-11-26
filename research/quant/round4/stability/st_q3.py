"""Round 4, stability, Q3: noise? (PLAN.md, Q3)

1. Every run of 10 consecutive data days of the old period: the lift of A, B, (e) with the walk-forward flags (i)
   (Aug 17 - Oct 6) and, beside, the frozen in-sample flags (48 days).
2. 10,000 pseudo-periods of 10 old days: (a) days drawn at random, (b) two blocks of 5 consecutive data days.
3. What 681 buys should have shown: the fresh buys' own outcomes, a synthetic score with an AUC drawn from the
   score's old walk-forward weekly AUCs (binormal; unrelated to ret within each class), skip the top s.

  python st_q3.py     # out/q3.md
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
from scipy.stats import norm

import st_common as S

N_SIM = 10_000


def day_sums(d, skip_col):
    g = d.assign(k=~d[skip_col].astype(bool))
    g = g[g["ret"].notna()]
    t = g.groupby("day").apply(lambda h: pd.Series({"S": h["ret"].sum(), "N": len(h),
                                                    "Sk": h.loc[h["k"], "ret"].sum(), "Nk": int(h["k"].sum())}))
    return t.sort_index()


def lift_of(t):
    return t["Sk"].sum() / max(t["Nk"].sum(), 1) - t["S"].sum() / max(t["N"].sum(), 1)


def windows(t, n=10):
    a = t.to_numpy(float)
    out = []
    for i in range(len(a) - n + 1):
        s = a[i:i + n].sum(0)
        out.append(s[2] / max(s[3], 1) - s[0] / max(s[1], 1))
    return np.array(out)


def boot(t, rng, block=None, n=10):
    a = t.to_numpy(float)
    m = len(a)
    if block is None:
        pick = rng.integers(0, m, (N_SIM, n))
    else:
        k = n // block
        st = rng.integers(0, m - block + 1, (N_SIM, k))
        pick = (st[:, :, None] + np.arange(block)[None, None, :]).reshape(N_SIM, -1)
    s = a[pick].sum(1)
    return s[:, 2] / np.maximum(s[:, 3], 1) - s[:, 0] / np.maximum(s[:, 1], 1)


def sim_cont(ret, dead, auc_draws, share, rng):
    """Binormal scores: dead ~ N(d, 1), graduates ~ N(0, 1), d = sqrt(2) Phi^-1(AUC); skip the top `share`."""
    n = len(ret)
    out = np.empty(len(auc_draws))
    kk = int(round(share * n))
    for i, a in enumerate(auc_draws):
        d = np.sqrt(2) * norm.ppf(a)
        sc = rng.standard_normal(n) + d * dead
        skip = np.zeros(n, bool)
        skip[np.argpartition(-sc, kk)[:kk]] = True
        out[i] = ret[~skip].mean() - ret.mean()
    return out


def sim_flag(ret, dead, ba_draws, share, rng):
    """A flag with balanced accuracy BA at skip share s: TPR = s + (1 - p) J, FPR = s - p J, J = 2 BA - 1."""
    p = dead.mean()
    out = np.empty(len(ba_draws))
    for i, ba in enumerate(ba_draws):
        J = 2 * ba - 1
        tpr, fpr = np.clip(share + (1 - p) * J, 0, 1), np.clip(share - p * J, 0, 1)
        u = rng.random(len(ret))
        skip = np.where(dead == 1, u < tpr, u < fpr)
        out[i] = ret[~skip].mean() - ret.mean()
    return out


def main():
    pop = pd.read_parquet(S.CACHE / "pop.parquet")
    el = pop[pop["eligible"]].copy()
    old, fr = el[el["period"] == "old"], el[el["period"] == "fresh"]
    wi = pd.read_parquet(S.CACHE / "wf_i.parquet")
    fresh = {"A": S.lift(fr["ret"], fr["A_skip"]), "B": S.lift(fr["ret"], fr["B_skip"]),
             "(e)": S.lift(fr.loc[fr["e_cut"].notna(), "ret"], fr.loc[fr["e_cut"].notna(), "e_skip"])}
    rng = np.random.default_rng(S.SEED)
    L = ["# Q3: noise?", "",
         f"The fresh lifts to reach (frozen filters, 681 buys): A {fresh['A']:+.2f}, B {fresh['B']:+.2f}, "
         f"(e) {fresh['(e)']:+.2f}.", "",
         "## 1-2. How often 10 old days give a lift that bad", "",
         "| filter | flags | days | 10-day windows | windows at or below the fresh lift | windows: 5th pct / min / median | "
         "bootstrap (a) random days: P(lift <= fresh), 5th pct | (b) two 5-day blocks: P, 5th pct |",
         "|---|---|---|---|---|---|---|---|"]
    res = {}
    for nm, d_wf, sk_wf, sk_fz in (("A", wi, "A_wf_skip", "A_skip"), ("B", wi, "B_wf_skip", "B_skip"),
                                   ("(e)", wi, "e_wf_skip", "e_skip")):
        for lab, d, sk in (("walk-forward (i)", d_wf, sk_wf),
                           ("frozen, in sample", old[old["e_cut"].notna()] if nm == "(e)" else old, sk_fz)):
            t = day_sums(d, sk)
            w = windows(t)
            ba, bb = boot(t, rng), boot(t, rng, block=5)
            f = fresh[nm]
            r = {"days": len(t), "n_win": len(w), "win_le": float((w <= f).mean()), "p_a": float((ba <= f).mean()),
                 "p_b": float((bb <= f).mean())}
            res[(nm, lab)] = r
            L.append(f"| {nm} | {lab} | {len(t)} | {len(w)} | {int((w <= f).sum())} ({r['win_le']:.0%}) | "
                     f"{np.quantile(w, 0.05):+.2f} / {w.min():+.2f} / {np.median(w):+.2f} | {r['p_a']:.4f}, "
                     f"{np.quantile(ba, 0.05):+.2f} | {r['p_b']:.4f}, {np.quantile(bb, 0.05):+.2f} |")
    L.append("")
    # the windows themselves (walk-forward flags), for the record
    L += ["### The 10-day windows, walk-forward (i) flags", "", "| first day | last day | A | B | (e) |", "|---|---|---|---|---|"]
    ts = {nm: day_sums(wi, sk) for nm, sk in (("A", "A_wf_skip"), ("B", "B_wf_skip"), ("(e)", "e_wf_skip"))}
    days = list(ts["A"].index)
    wv = {nm: windows(t) for nm, t in ts.items()}
    for i in range(len(days) - 9):
        L.append(f"| {days[i]} | {days[i + 9]} | {wv['A'][i]:+.2f} | {wv['B'][i]:+.2f} | {wv['(e)'][i]:+.2f} |")
    L.append("")
    # ---- 3. the simulation
    ret = fr["ret"].to_numpy(float)
    dead = fr["dead"].to_numpy(int)
    L += ["## 3. What 681 buys should have shown", "",
          "The fresh buys' own ret and never-graduate labels; a synthetic score whose AUC for never-graduating is drawn "
          "(uniformly) from the score's 8 old walk-forward weekly AUCs (i), unrelated to ret within each class; skip "
          "the top s. B is a flag: its weekly balanced accuracy (the flag's AUC) is drawn instead, at B's skip share. "
          f"{N_SIM:,} draws each.", "",
          "| filter | old weekly AUCs (i) | skip share | lift: 5% / median / 95% | P(lift <= the fresh lift) |",
          "|---|---|---|---|---|"]
    sims = {}
    for nm, col, flag in (("A", "A_wf_score", False), ("(e)", "e_wf_score", False), ("B", "B_wf_skip", True)):
        wk = []
        for _, g in wi.groupby("week"):
            v = g[col].astype(float).to_numpy()
            wk.append(S.auc(g["dead"].to_numpy(), v))
        wk = np.array(wk)
        draws = rng.choice(wk, N_SIM)
        f_share = {"A": fr["A_skip"].mean(), "(e)": fr.loc[fr["e_cut"].notna(), "e_skip"].mean(),
                   "B": fr["B_skip"].mean()}[nm]
        for share in ([f_share, 0.30] if not flag else [f_share]):
            out = sim_flag(ret, dead, draws, share, rng) if flag else sim_cont(ret, dead, draws, share, rng)
            p = float((out <= fresh[nm]).mean())
            sims[(nm, round(share, 3))] = p
            L.append(f"| {nm} | {', '.join(f'{x:.2f}' for x in wk)} | {share:.0%} | {np.quantile(out, 0.05):+.2f} / "
                     f"{np.median(out):+.2f} / {np.quantile(out, 0.95):+.2f} | {p:.4f} |")
    L.append("")
    # added after (reason in RESULTS.md): the same simulation at the score's own fresh AUC
    L += ["Added after the plan (to read Q3.3 against Q1): the same simulation with the AUC fixed at the frozen "
          "score's own fresh AUC (what its fresh ranking alone would give if the skipped graduates were ordinary):", "",
          "| filter | fresh AUC | skip share | lift: 5% / median / 95% | the actual fresh lift |", "|---|---|---|---|---|"]
    for nm, col in (("A", "A_score"), ("(e)", "e_score")):
        g = fr if nm == "A" else fr[fr["e_cut"].notna()]
        a = S.auc(g["dead"].to_numpy(), g[col].to_numpy(float))
        share = (g["A_skip"] if nm == "A" else g["e_skip"]).mean()
        out = sim_cont(g["ret"].to_numpy(float), g["dead"].to_numpy(int), np.full(N_SIM, a), share, rng)
        L.append(f"| {nm} | {a:.3f} | {share:.0%} | {np.quantile(out, 0.05):+.2f} / {np.median(out):+.2f} / "
                 f"{np.quantile(out, 0.95):+.2f} | {fresh[nm]:+.2f} |")
    L.append("")
    # the decision rule
    L += ["## The plan's decision rule", "", "| filter | P, 10-day windows (wf) | P, two 5-day blocks (wf) | verdict |",
          "|---|---|---|---|"]
    verdict = {}
    for nm in ("A", "B", "(e)"):
        r = res[(nm, "walk-forward (i)")]
        v = ("noise is enough" if max(r["win_le"], r["p_b"]) >= 0.05 else
             "not noise" if max(r["win_le"], r["p_b"], r["p_a"]) < 0.01 else "unlikely noise (0.01-0.05)")
        verdict[nm] = {"win": r["win_le"], "p_b": r["p_b"], "p_a": r["p_a"], "verdict": v,
                       "sim": {str(k): v_ for k, v_ in sims.items() if k[0] == nm}}
        L.append(f"| {nm} | {r['win_le']:.3f} | {r['p_b']:.4f} | {v} |")
    L.append("")
    (S.CACHE / "q3_verdict.json").write_text(json.dumps(verdict, indent=1))
    (S.OUT / "q3.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
