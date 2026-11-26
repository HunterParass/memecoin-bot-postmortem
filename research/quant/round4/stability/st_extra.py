"""Round 4, stability: diagnostics ADDED AFTER the plan (RESULTS.md, "Changes after the plan"), to describe the
mechanism behind Q2's answer. Not candidates; nothing here is scored as a filter.

1. Each of A's features: Spearman with ret among graduates, old vs fresh (which inputs now point at the jackpots).
2. The score-return link among graduates by day, Sep 21 - Oct 16 (a step at a source or protocol date, or a drift).
3. What the skipped graduates were: how soon they graduated after the buy, the hybrid exit's branch, by period.

  python st_extra.py     # out/extra.md
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

import st_common as S


def main():
    pop = pd.read_parquet(S.CACHE / "pop.parquet")
    el = pop[pop["eligible"]].copy()
    gr = el[el["dead"] == 0].copy()
    cand = json.loads((S.QUANT / "round2/nevergrad/candidate.json").read_text())
    coef = {f["name"]: f["coef"] for f in cand["features"]}
    L = ["# Added after the plan: the mechanism behind the cost", ""]
    # 1. features vs graduates' ret
    rows = []
    for n, cf in coef.items():
        c = "A:" + n
        o = {"feature": n, "coef": cf}
        for per in ("old", "fresh"):
            g = gr[gr["period"] == per]
            o[per] = spearmanr(g[c], g["ret"], nan_policy="omit")[0]
        rows.append(o)
    rows.append({"feature": "f_farm_held (B)", "coef": np.nan,
                 **{per: spearmanr(gr.loc[gr.period == per, "f_farm_held"], gr.loc[gr.period == per, "ret"],
                                   nan_policy="omit")[0] for per in ("old", "fresh")}})
    t = pd.DataFrame(rows)
    t["coef_x_fresh"] = t["coef"] * t["fresh"]
    t.to_csv(S.OUT / "extra_features_ret.csv", index=False)
    L += ["## 1. Which inputs point at the jackpots now", "",
          "Spearman correlation of each feature with ret among the eligible graduates (old 2,345, fresh 591). A "
          "feature whose coefficient and correlation have the same sign pushes the score UP on the graduates that "
          "make more: those are the ones that make the skip cost.", "",
          f"- Correlation of the old and fresh columns across A's 87 features: "
          f"{np.corrcoef(t['old'][:-1].fillna(0), t['fresh'][:-1].fillna(0))[0, 1]:+.2f}. Features with |rho| >= 0.10: "
          f"old {int((t['old'].abs() >= 0.10).sum())}, fresh {int((t['fresh'].abs() >= 0.10).sum())}.",
          f"- The A score's own correlation with graduates' ret: old {spearmanr(gr.loc[gr.period == 'old', 'A_score'], gr.loc[gr.period == 'old', 'ret'])[0]:+.3f} (in sample), "
          f"fresh {spearmanr(gr.loc[gr.period == 'fresh', 'A_score'], gr.loc[gr.period == 'fresh', 'ret'])[0]:+.3f}.", "",
          "| feature | coef | rho old | rho fresh | coef x rho fresh |", "|---|---|---|---|---|"]
    for _, r in t.reindex(t["fresh"].abs().sort_values(ascending=False).index).head(16).iterrows():
        L.append(f"| {r['feature']} | {S.fmt(r['coef'], '+.3f')} | {r['old']:+.3f} | {r['fresh']:+.3f} | "
                 f"{S.fmt(r['coef_x_fresh'], '+.3f')} |")
    L.append("")
    # 2. by day
    L += ["## 2. The score-return link among graduates, day by day", "",
          "| day | source | buys | graduates | Spearman(A score, ret) | (e) score | A lift (frozen) | base mean |",
          "|---|---|---|---|---|---|---|---|"]
    for d, g in el[el["day"] >= "2026-09-21"].groupby("day"):
        h = g[g["dead"] == 0]
        L.append(f"| {d} | {'fresh pack' if d >= S.FRESH_FROM else 'old pack'} | {len(g)} | {len(h)} | "
                 f"{spearmanr(h['A_score'], h['ret'])[0]:+.2f} | {spearmanr(h['e_score'], h['ret'])[0]:+.2f} | "
                 f"{S.lift(g['ret'], g['A_skip']):+.1f} | {g['ret'].mean():+.1f} |")
    L.append("")
    old_w = el[el.period == "old"].assign(w=el["day"].map(S.week_of))
    L += ["Old weeks pooled for comparison: Spearman(A score, ret) among graduates by week, min / median / max: "
          + " / ".join(f"{v:+.2f}" for v in np.quantile(
              [spearmanr(h.loc[h.dead == 0, 'A_score'], h.loc[h.dead == 0, 'ret'])[0] for _, h in old_w.groupby('w')],
              [0, 0.5, 1])) + " (in sample).", ""]
    # 3. what the skipped graduates were
    gr["to_grad_s"] = gr["g"] - gr["D"]
    L += ["## 3. What the skipped graduates were (A frozen)", "",
          "| period | graduates | skipped / kept: median seconds from the decision to graduation | mean ret | share "
          "ret > +50% | ret's Spearman with time to graduation |", "|---|---|---|---|---|---|"]
    for per in ("old", "fresh"):
        g = gr[gr["period"] == per]
        s = g["A_skip"].astype(bool)
        L.append(f"| {per} | {len(g)} | {g.loc[s, 'to_grad_s'].median():.0f} / {g.loc[~s, 'to_grad_s'].median():.0f} | "
                 f"{g.loc[s, 'ret'].mean():+.1f} / {g.loc[~s, 'ret'].mean():+.1f} | "
                 f"{(g.loc[s, 'ret'] > 50).mean():.0%} / {(g.loc[~s, 'ret'] > 50).mean():.0%} | "
                 f"{spearmanr(g['to_grad_s'], g['ret'], nan_policy='omit')[0]:+.2f} |")
    L.append("")
    if "reason" in gr:
        br = gr["reason"].fillna("?").str.replace(r"[0-9.]+", "#", regex=True).map(
            {"hybrid exit: #x at #s, under #x": "sold at g+30 (under 1.1x)", "held past #s (#x)": "held to ~g+300"}
        ).fillna("other")
        gr["branch"] = br
        L += ["The hybrid exit's branch (the shadow book's reason) among graduates:", "",
              "| period | branch | share of skipped / kept graduates | mean ret skipped / kept |", "|---|---|---|---|"]
        for per in ("old", "fresh"):
            g = gr[gr["period"] == per]
            s = g["A_skip"].astype(bool)
            for rs, h in g.groupby("branch"):
                hs = h["A_skip"].astype(bool)
                L.append(f"| {per} | {rs} | {hs.sum() / s.sum():.0%} / {(~hs).sum() / (~s).sum():.0%} | "
                         f"{h.loc[hs, 'ret'].mean():+.1f} / {h.loc[~hs, 'ret'].mean():+.1f} |")
        L.append("")
    # 4. the pool side by day (mechanism counts only): a step at the source switch would show here
    q = S.lab()
    c = q.con(threads=2, memory_gb=2.0)
    g4 = gr[gr["day"] >= "2026-09-21"].drop_duplicates("mint")
    rows = []
    ms = sorted(g4["mint"])
    gm = dict(zip(g4["mint"], g4["g"].astype(float)))
    for k in range(0, len(ms), 400):
        pl = q.pools(ms[k:k + 400], c, clock="chain")
        if not len(pl):
            continue
        pl["g"] = pl["mint"].map(gm)
        pl = pl[(pl["ts"] >= pl["g"]) & (pl["ts"] <= pl["g"] + 330)]
        for m, h in pl.groupby("mint"):
            b = h["is_buy"].astype(bool)
            top = h[b].groupby("wallet")["sol"].sum()
            agent = top.idxmax() if len(top) else None
            rows.append({"mint": m, "swaps": len(h), "buy_share": b.mean(), "agent_buys": int((h["wallet"] == agent).sum()),
                         "agent_sol": float(top.max()) if len(top) else 0.0,
                         "sellers": h.loc[~b & (h["wallet"] != agent), "wallet"].nunique(),
                         "sell_sol": float(h.loc[~b, "sol"].sum()),
                         "first_s": float(h["ts"].min() - h["g"].iloc[0])})
    pm = pd.DataFrame(rows).merge(g4[["mint", "day"]], on="mint")
    pm.to_parquet(S.CACHE / "extra_pool_mech.parquet", index=False)
    L += ["## 4. The pool side by day: mechanism counts of the eligible graduates' pools, g .. g + 330 s (chain clock)",
          "", "No price or return. If the fresh pack's pool data were built differently, a step at Oct 7 would show.", "",
          "| day | pack | graduates | swaps (median) | buy share | the agent's buys / SOL (median) | other sellers (median) | "
          "SOL sold (median) | first swap after g (s, median) |", "|---|---|---|---|---|---|---|---|---|"]
    for d, h in pm.groupby("day"):
        L.append(f"| {d} | {'fresh' if d >= S.FRESH_FROM else 'old'} | {len(h)} | {h['swaps'].median():.0f} | "
                 f"{h['buy_share'].median():.2f} | {h['agent_buys'].median():.0f} / {h['agent_sol'].median():.1f} | "
                 f"{h['sellers'].median():.0f} | {h['sell_sol'].median():.1f} | {h['first_s'].median():.1f} |")
    L.append("")
    (S.OUT / "extra.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
