"""Round 4, mood: Q2, can a bot use the last block's mood? (PLAN.md, "Q2"). Runs only at the block lengths where
Q1's rule held (out/q1_gate.json).

  python md_q2.py          # writes out/q2.md, out/q2.json

R1 (cold -> skip the risky coins): a buy whose state (the mood of the last completed block, K(b-1)) is cold is
skipped if (e) flags it. R2 (hot -> only the risky coins): a buy whose state is hot is skipped if (e) does not flag it.
Everything else is kept. Each scored once: lift (kept mean - all mean), the random-skip null (flags permuted within
each UTC day of D), the timing null (block states shuffled among the period's blocks that hold buys), day-resampled
90% intervals, the lift without the top 1%, weeks up, ret_look, old and fresh apart, a walk-forward over the variants.
"""
from __future__ import annotations

import json
import math

import numpy as np
import pandas as pd

import md_common as S
import md_q1 as Q

DRAWS = 10_000
CTX = 93                       # the regime study's scored variants ("when to trade"), context only


def lift_wo_top1(x, skip):
    x, skip = np.asarray(x, float), np.asarray(skip, bool)
    keep = np.argsort(x, kind="stable")[:len(x) - len(x) // 100]
    return S.lift(x[keep], skip[keep])


def states(b, L, flag="e_skip"):
    """Each buy's decision block and state K(b - 1) (NaN when the block before is missing, on a missing day, across
    the Oct 6 -> 7 switch, or its mood is undefined)."""
    fr = Q.block_frame(b, L, flag)
    K = dict(zip(fr["block"], fr["K"]))
    per = dict(zip(fr["block"], fr["period"]))
    blk = Q.dec_block(b["D"].to_numpy(float), L)
    st = np.array([K.get(x - 1, np.nan) if per.get(x - 1) == per.get(x) else np.nan for x in blk])
    return blk, st


def rule_skip(state, hi, rule):
    hi = np.asarray(hi, float)
    flagged = ~np.isnan(hi)
    hib = np.where(flagged, hi, 0).astype(bool)
    if rule == "R1":
        return (state < 0) & flagged & hib
    if rule == "R2":
        return (state > 0) & flagged & ~hib
    raise ValueError(rule)


def lift_of(x, skip):
    return float(x[~skip].mean() - x.mean())


def rand_null(x, skip, day_code, rng, draws=DRAWS):
    """The skip flags permuted within each UTC day of D: the lifts of `draws` shuffles."""
    order0 = np.argsort(day_code, kind="stable")
    xs, ss, dc = x[order0], skip[order0], day_code[order0]
    nk = (~ss).sum()
    out = np.empty(draws)
    for i0 in range(0, draws, 500):
        n = min(500, draws - i0)
        keys = rng.random((n, len(xs)))
        perm = np.lexsort((keys, np.broadcast_to(dc, keys.shape)), axis=-1)
        S_ = ss[perm]
        out[i0:i0 + n] = ((~S_) * xs).sum(1) / nk - xs.mean()
    return out


def timing_null(x, hi, blk, state, period, rule, rng, draws=DRAWS):
    """The block states (missing ones included) shuffled among the period's blocks that hold buys."""
    out = np.empty(draws)
    ub, inv = np.unique(blk, return_inverse=True)
    st_b = np.full(len(ub), np.nan)
    st_b[inv] = state
    per_b = np.empty(len(ub), object)
    per_b[inv] = period
    groups = [np.where(per_b == p)[0] for p in ("old", "fresh")]
    for d in range(draws):
        s2 = st_b.copy()
        for g in groups:
            s2[g] = st_b[g][rng.permutation(len(g))]
        sk = rule_skip(s2[inv], hi, rule)
        out[d] = x[~sk].mean() - x.mean()
    return out


def weeks_of(b):
    return [f"{w}{'f' if p == 'fresh' else ''}" for w, p in zip(b["week"], b["period"])]


def score(b, skip, name, rng, blk=None, state=None, rule=None, hi=None, timing=True):
    x = b["ret"].to_numpy(float)
    xl = b["ret_look"].to_numpy(float)
    days = b["day"].to_numpy()
    dcode = pd.factorize(pd.to_datetime(b["D"], unit="s", utc=True).dt.strftime("%Y-%m-%d"))[0]
    o = {"name": name, "n": int(len(x)), "skip_share": float(skip.mean()), "lift": lift_of(x, skip),
         "lift_look": S.lift(xl, skip), "lift_wo_top1": lift_wo_top1(x, skip), "no_look": int(np.isnan(xl).sum()),
         "all_mean": float(x.mean()), "kept_mean": float(x[~skip].mean()), "skipped_mean":
         float(x[skip].mean()) if skip.any() else float("nan")}
    o["lo90"], o["hi90"] = S.boot_lift(x, skip, days)
    rn = rand_null(x, skip, dcode, np.random.default_rng(S.SEED))
    o["P_rand"] = float((rn >= o["lift"] - 1e-12).mean())
    o["rand_null_mean"] = float(rn.mean())
    okl = ~np.isnan(xl)
    rl = rand_null(xl[okl], skip[okl], dcode[okl], np.random.default_rng(S.SEED + 2), 2000)
    o["P_rand_look"] = float((rl >= o["lift_look"] - 1e-12).mean())
    if timing and rule is not None:
        tn = timing_null(x, hi, blk, state, b["period"].to_numpy(), rule, np.random.default_rng(S.SEED + 1))
        o["P_timing"] = float((tn >= o["lift"] - 1e-12).mean())
        o["timing_null_mean"] = float(tn.mean())
    wk = pd.Series(weeks_of(b))
    ups = [lift_of(x[(wk == w).to_numpy()], skip[(wk == w).to_numpy()]) for w in sorted(set(wk))
           if (~skip[(wk == w).to_numpy()]).any() and skip[(wk == w).to_numpy()].any()]
    o["weeks_up"] = f"{sum(v > 0 for v in ups)}/{len(ups)} (of {wk.nunique()}; weeks with no skip left out)"
    for p in ("old", "fresh"):
        m = (b["period"] == p).to_numpy()
        if not m.any():                 # an old-days-only line (md_extra.py)
            continue
        o[p] = {"n": int(m.sum()), "skip_share": float(skip[m].mean()), "lift": lift_of(x[m], skip[m]),
                "lift_look": S.lift(xl[m], skip[m]), "kept_mean": float(x[m][~skip[m]].mean()),
                "all_mean": float(x[m].mean())}
        o[p]["lo90"], o[p]["hi90"] = S.boot_lift(x[m], skip[m], days[m])
        rp = rand_null(x[m], skip[m], dcode[m], np.random.default_rng(S.SEED + 3), 2000)
        o[p]["P_rand"] = float((rp >= o[p]["lift"] - 1e-12).mean())
    return o


def walk_forward(b, skips, rng):
    """Each week (ISO, split by period) from the second on uses the variant with the best lift on the weeks before
    it (ties: the first listed). The stitched lift on those weeks, with the random-skip null."""
    x = b["ret"].to_numpy(float)
    wk = np.array(weeks_of(b))
    order = sorted(set(wk), key=lambda w: (w[:10], w.endswith("f")))
    st = np.zeros(len(x), bool)
    use = np.zeros(len(x), bool)
    picks = []
    for i, w in enumerate(order[1:], 1):
        past = np.isin(wk, order[:i])
        best = max(skips, key=lambda k: lift_of(x[past], skips[k][past]))
        m = wk == w
        st[m] = skips[best][m]
        use |= m
        picks.append((w, best))
    sub = b[use].reset_index(drop=True)
    o = score(sub, st[use], "walk-forward", rng, timing=False)
    o["picks"] = picks
    return o


def line(o, k):
    def p(v):
        return "n/a" if v is None or (isinstance(v, float) and math.isnan(v)) else f"{v:.4f}"
    return (f"| {o['name']} | {o['n']} | {o['skip_share']:.1%} | {o['lift']:+.2f} ({o['lo90']:+.2f} to {o['hi90']:+.2f})"
            f" | {o['lift_wo_top1']:+.2f} | {o['lift_look']:+.2f} (P {o['P_rand_look']:.3f}) | {p(o['P_rand'])} | {p(o.get('P_timing'))} | "
            f"{o['kept_mean']:+.2f} | {o['weeks_up']} | {o['old']['lift']:+.2f} | {o['fresh']['lift']:+.2f} |")


def clears(o, k):
    return bool(o["P_rand"] < 0.05 / k and o.get("P_timing", 1.0) < 0.05 / k and o["lift_wo_top1"] > 0
                and o["lift_look"] > 0 and o["old"]["lift"] > 0 and o["fresh"]["lift"] > 0)


def main():
    gate = json.loads((S.OUT / "q1_gate.json").read_text())["gate"]
    lengths = [n for n, ok in gate.items() if ok]
    b = Q.load()
    rng = np.random.default_rng(S.SEED)
    L_ = ["# Q2: can a bot use the last block's mood?", "",
          f"Q1's rule held at: {', '.join(lengths) or 'none'}. Buys: all {len(b)} eligible (old {int((b['period'] == 'old').sum())}, "
          f"fresh {int((b['period'] == 'fresh').sum())}); all buys' mean {b['ret'].mean():+.2f}%.", ""]
    if not lengths:
        L_.append("Q1 failed at every length: no rule is scored.")
        (S.OUT / "q2.md").write_text("\n".join(L_) + "\n")
        return
    k = 2 * len(lengths) + 1
    hdr = ("| rule | buys | skipped | lift (90%) | w/o top 1% | ret_look lift (P) | P random skip | P timing | kept mean | "
           "weeks up | old lift | fresh lift |")
    L_ += [f"k = {k} (2 rules x {len(lengths)} length(s) + 1 walk-forward): the bar is P < {0.05 / k:.4f} on both "
           f"nulls (context: with the regime study's {CTX} tries, P < {0.05 / (CTX + k):.5f}).", "", hdr,
           "|" + "---|" * 12]
    res, skips = {}, {}
    hi = b["e_skip"].astype(float).to_numpy()
    for name in lengths:
        L = Q.LENGTHS[name]
        blk, st = states(b, L)
        b[f"state_{name}"] = st
        for rule in ("R1", "R2"):
            sk = rule_skip(st, hi, rule)
            o = score(b, sk, f"{rule} {name}", rng, blk, st, rule, hi)
            o["state_defined"] = float((~np.isnan(st)).mean())
            o["state_cold"] = float((st < 0).mean())
            o["clears"] = clears(o, k)
            res[f"{rule} {name}"] = o
            skips[f"{rule} {name}"] = sk
            L_.append(line(o, k))
    # reference: (e) itself (always skip the high-score buys), the same buys
    ref = score(b, b["e_skip"].fillna(False).astype(bool).to_numpy(), "(e) always (reference)", rng, timing=False)
    L_.append(line(ref, k))
    wf = walk_forward(b, skips, rng)
    wf["clears_rand"] = bool(wf["P_rand"] < 0.05 / k)
    L_ += ["", f"**Walk-forward** (weeks Aug 17 on, the variant with the best lift on the weeks before): "
           f"{wf['n']} buys, skipped {wf['skip_share']:.1%}, lift {wf['lift']:+.2f} ({wf['lo90']:+.2f} to "
           f"{wf['hi90']:+.2f}), w/o top 1% {wf['lift_wo_top1']:+.2f}, ret_look {wf['lift_look']:+.2f}, P random skip "
           f"{wf['P_rand']:.4f}, old {wf['old']['lift']:+.2f}, fresh {wf['fresh']['lift']:+.2f}; picks: "
           + ", ".join(f"{w[:10]}{' (fresh)' if w.endswith('f') else ''} {p.split()[0]}" for w, p in wf["picks"]), ""]
    L_ += ["## Each period apart", "",
           "| rule | period | buys | skipped | lift (90%) | ret_look lift | P random skip (2,000) | all mean | kept mean |",
           "|---|---|---|---|---|---|---|---|---|"]
    for nm, o in list(res.items()) + [("(e) always (reference)", ref)]:
        for p in ("old", "fresh"):
            r = o[p]
            L_.append(f"| {nm} | {p} | {r['n']} | {r['skip_share']:.1%} | {r['lift']:+.2f} ({r['lo90']:+.2f} to "
                      f"{r['hi90']:+.2f}) | {r['lift_look']:+.2f} | {r['P_rand']:.4f} | {r['all_mean']:+.2f} | "
                      f"{r['kept_mean']:+.2f} |")
    L_ += ["", "## The bar", ""]
    for nm, o in res.items():
        why = []
        if not o["P_rand"] < 0.05 / k:
            why.append(f"random-skip P {o['P_rand']:.4f}")
        if not o["P_timing"] < 0.05 / k:
            why.append(f"timing P {o['P_timing']:.4f}")
        for key, lab in (("lift_wo_top1", "w/o top 1%"), ("lift_look", "ret_look")):
            if not o[key] > 0:
                why.append(f"{lab} {o[key]:+.2f}")
        for p in ("old", "fresh"):
            if not o[p]["lift"] > 0:
                why.append(f"{p} lift {o[p]['lift']:+.2f}")
        L_.append(f"- **{nm}: {'CLEARS' if o['clears'] else 'does not clear'}**"
                  + (f" ({'; '.join(why)})" if why else "") + f". State known for {o['state_defined']:.0%} of buys, "
                  f"cold for {o['state_cold']:.0%}.")
    (S.OUT / "q2.md").write_text("\n".join(L_) + "\n")
    (S.OUT / "q2.json").write_text(json.dumps({"k": k, "rules": res, "reference": ref, "walk_forward": wf},
                                              indent=1, default=float))
    print("\n".join(L_))


if __name__ == "__main__":
    main()
