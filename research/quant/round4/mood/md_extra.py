"""Round 4, mood: ADDED AFTER the plan (RESULTS.md, "Changes after the plan"). Descriptive only, never a candidate.

Why: Q1's rule held at 1 day with the frozen (e) score, which is in sample on the old days, while the out-of-sample
walk-forward (e) on the old days showed no day-to-day persistence (-0.03). These lines ask whether that gap is the
days covered or the flags, whether R1's old-day gain survives out-of-sample flags, and which side of the mood (the
dead coins or the graduates) carries the day-level persistence.

  python md_extra.py       # writes out/extra.md, out/extra.json
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

import md_common as S
import md_q1 as Q
import md_q2 as Q2


def q1_line(fr, pers, L, label):
    o, _ = Q.q1_measures(fr, pers=pers, L=L)
    r = o["pooled"] if len(pers) > 1 else o[pers[0]]
    return (f"| {label} | {r['defined']} | {r['pairs']} | {r['rank_r']:+.3f} | {Q.fmtp(r['N1_p'])} | "
            f"{Q.fmtp(r['N2_p'])} | {r['agree']:.0%} ({r['agree_null']:.0%}) | {r['hot_share']:.0%} |"), o


def side_frame(b, L, col, flag="e_skip"):
    """A day-level 'mood' on another column: high-score mean minus low-score mean of `col`, among the outcomes known
    in the block (graduates only when col is ret_g)."""
    y = b.copy()
    y["ret"] = y[col]
    y = y[y["ret"].notna()]
    return Q.block_frame(y, L, flag)


def main():
    b = Q.load()
    L = Q.LENGTHS["1d"]
    out, lines = {}, ["# Added after the plan: what carries the day-level persistence (descriptive only)", ""]
    hdr = ("| line (1 day blocks) | defined | pairs | rank r (lag 1) | N1 P | N2 P | same sign (null) | hot share |")
    lines += ["## 1. The days covered, or the flags?", "", hdr, "|" + "---|" * 8]
    wfdays = sorted(set(b.loc[b["e_wf_skip"].notna(), "day"]))
    sub = b[b["day"].isin(wfdays)]
    for label, bb, flag in (("frozen (e), all 48 old days", b, "e_skip"),
                            ("frozen (e), the walk-forward's 42 old days", sub, "e_skip"),
                            ("walk-forward (e), the same 42 days", sub, "e_wf_skip"),
                            ("frozen A, the same 42 days", sub, "A_skip"),
                            ("walk-forward A, the same 42 days", sub, "A_wf_skip")):
        fr = Q.block_frame(bb, L, flag)
        fr = fr[fr["period"] == "old"].reset_index(drop=True)
        s, o = q1_line(fr, ("old",), L, label)
        lines.append(s)
        out[label] = o["old"]
    # flag agreement, and how the two (e) flags split the old days' never-graduates
    m = sub[sub["e_wf_skip"].notna()]
    agree = float((m["e_skip"].astype(bool) == m["e_wf_skip"].astype(bool)).mean())
    lines += ["", f"Frozen and walk-forward (e) flags agree on {agree:.1%} of those {len(m)} buys.", ""]
    for nm, f in (("frozen (e)", "e_skip"), ("walk-forward (e)", "e_wf_skip")):
        h = m[m[f].astype(bool)]
        lo = m[~m[f].astype(bool)]
        lines.append(f"- {nm}: flagged {len(h) / len(m):.0%}; sudden deaths among flagged / not flagged "
                     f"{h['fast'].mean():.1%} / {lo['fast'].mean():.1%}; never-graduates {h['dead'].mean():.1%} / "
                     f"{lo['dead'].mean():.1%}")
    # 2. R1 with the walk-forward flags on the old days
    lines += ["", "## 2. R1 (after a cold day skip the high-score buys) with out-of-sample flags, the 42 old days", "",
              "| flags (state and skip from the same flags) | buys | skipped | lift (90%) | w/o top 1% | ret_look | "
              "P random skip | P timing | (that flag always) lift |", "|---|---|---|---|---|---|---|---|---|"]
    so = sub[sub["period"] == "old"].reset_index(drop=True)
    for nm, f in (("frozen (e)", "e_skip"), ("walk-forward (e)", "e_wf_skip")):
        blk, st = Q2.states(so, L, f)
        hi = so[f].astype(float).to_numpy()
        sk = Q2.rule_skip(st, hi, "R1")
        o = Q2.score(so, sk, nm, np.random.default_rng(S.SEED), blk, st, "R1", hi)
        al = so[f].fillna(False).astype(bool).to_numpy()
        out[f"R1 old 42 days, {nm}"] = o
        lines.append(f"| {nm} | {o['n']} | {o['skip_share']:.1%} | {o['lift']:+.2f} ({o['lo90']:+.2f} to "
                     f"{o['hi90']:+.2f}) | {o['lift_wo_top1']:+.2f} | {o['lift_look']:+.2f} | {o['P_rand']:.4f} | "
                     f"{o['P_timing']:.4f} | {S.lift(so['ret'], al):+.2f} |")
    # 3. which side persists: the dead coins or the graduates
    b2 = b.copy()
    b2["ret_g"] = np.where(b2["grad"].astype(bool), b2["ret"], np.nan)
    b2["ng"] = (~b2["grad"].astype(bool)).astype(float) * 100
    b2["sd"] = b2["fast"].astype(float) * 100
    lines += ["", "## 3. Which side of the mood persists? (frozen (e), 1-day blocks, both periods, within-period ranks)",
              "", hdr, "|" + "---|" * 8]
    for label, col in (("the mood K (ret)", "ret"), ("graduates only: high minus low mean ret", "ret_g"),
                       ("never-graduate share: high minus low (points)", "ng"),
                       ("sudden-death share: high minus low (points)", "sd")):
        fr = side_frame(b2, L, col)
        s, o = q1_line(fr, ("old", "fresh"), L, label)
        lines.append(s)
        out[f"side {label}"] = o["pooled"]
        for p in ("old", "fresh"):
            out[f"side {label} {p}"] = o[p]
    lines += ["", "Old / fresh apart (rank r, N1 P):", ""]
    for label in ("the mood K (ret)", "graduates only: high minus low mean ret",
                  "never-graduate share: high minus low (points)", "sudden-death share: high minus low (points)"):
        o1, o2 = out[f"side {label} old"], out[f"side {label} fresh"]
        lines.append(f"- {label}: old {o1['rank_r']:+.3f} ({Q.fmtp(o1['N1_p'])}), fresh {o2['rank_r']:+.3f} "
                     f"({Q.fmtp(o2['N1_p'])})")
    (S.OUT / "extra.md").write_text("\n".join(lines) + "\n")
    (S.OUT / "extra.json").write_text(json.dumps(out, indent=1, default=float))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
