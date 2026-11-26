"""Round 4, mood: Q1, does a block's mood predict the next block's mood? (PLAN.md, "Definitions" and "Q1").

  python md_q1.py          # reads cache/buys.parquet; writes out/q1.md, out/q1_blocks_<L>.csv, out/q1_gate.json

Mood K(b) = mean ret of the high-score buys whose outcome became known in block b's window minus that of the
low-score ones (>= 2 of each, else missing). Windows: (end of the block before, end of b], the day's first block opening
at 00:00 UTC. Lag-1 statistics over consecutive blocks on the clock (no pair across a missing day or the Oct 6 -> 7
switch), on within-period ranks; nulls N1 (block-order permutation within period) and N2 (circular shift).
"""
from __future__ import annotations

import json
import math

import numpy as np
import pandas as pd

import md_common as S

LENGTHS = {"3h": 3, "6h": 6, "1d": 18}          # block length in hours (1d = the 18 daytime hours 06-24 UTC)
MIN_N = 2
DRAWS = 10_000
HET_DRAWS = 2_000
GATE_P = 0.05 / 3
POWER = {"sims": 200, "draws": 500, "phi": 0.8, "sds": (5.0, 10.0, 20.0)}
DAY0 = 6 * 3600


# ---------------------------------------------------------------------------------------------- blocks


def nblocks(L):
    return 18 // L


def dec_block(ts, L):
    """Global block id of a decision at ts (UTC): day number * nb + j, j = floor((s - 6 h) / L) (a D before 06:00,
    if any, goes to the day's first block)."""
    ts = np.asarray(ts, float)
    dn = np.floor(ts / 86400).astype(int)
    s = ts - dn * 86400.0
    j = np.clip(np.floor((s - DAY0) / (L * 3600)).astype(int), 0, nblocks(L) - 1)
    return dn * nblocks(L) + j


def known_block(ts, L):
    """Global block id whose window holds an outcome known at ts: (E_{j-1}, E_j], E_j = 06:00 + (j + 1) L, the first
    window opening at 00:00 (exclusive); exactly 00:00 belongs to the previous day's last block."""
    ts = np.asarray(ts, float)
    dn = np.floor(ts / 86400).astype(int)
    s = ts - dn * 86400.0
    nb = nblocks(L)
    j = np.ceil((s - DAY0) / (L * 3600)).astype(int) - 1
    j = np.clip(j, 0, nb - 1)
    mid = s == 0
    dn = np.where(mid, dn - 1, dn)
    j = np.where(mid, nb - 1, j)
    return dn * nb + j


def day_name(dn):
    return pd.Timestamp(int(dn) * 86400, unit="s", tz="UTC").strftime("%Y-%m-%d")


def load():
    b = pd.read_parquet(S.CACHE / "buys.parquet")
    S.check_days(b["day"])
    return b


def block_frame(b, L, flag="e_skip", ret="ret", by="known"):
    """One row per block of every data day: period, the high / low counts, means, variances and K (NaN if fewer than
    MIN_N of either). by='known' places each buy by its outcome's known time (K); 'dec' by its decision time (U)."""
    nb = nblocks(L)
    days = sorted(set(b["day"]))
    dns = [int(pd.Timestamp(d, tz="UTC").timestamp() // 86400) for d in days]
    ids = np.array([dn * nb + j for dn in dns for j in range(nb)])
    fr = pd.DataFrame({"block": ids})
    fr["dn"] = fr["block"] // nb
    fr["j"] = fr["block"] % nb
    fr["day"] = [day_name(x) for x in fr["dn"]]
    fr["period"] = fr["day"].map(S.period)
    x = b[b[flag].notna()].copy()
    x["hi"] = x[flag].astype(bool)
    x["blk"] = known_block(x["known_ts"], L) if by == "known" else dec_block(x["D"], L)
    g = x.groupby(["blk", "hi"])[ret].agg(["count", "mean", "var"]).unstack("hi")
    for nm, h in (("h", True), ("l", False)):
        for st in ("count", "mean", "var"):
            col = (st, h)
            fr[f"{st[0]}_{nm}"] = fr["block"].map(g[col]) if col in g.columns else np.nan
    fr["c_h"] = fr["c_h"].fillna(0).astype(int)
    fr["c_l"] = fr["c_l"].fillna(0).astype(int)
    ok = (fr["c_h"] >= MIN_N) & (fr["c_l"] >= MIN_N)
    fr["K"] = np.where(ok, fr["m_h"] - fr["m_l"], np.nan)
    fr["se2"] = np.where(ok, fr["v_h"] / fr["c_h"] + fr["v_l"] / fr["c_l"], np.nan)
    # dropped outcomes: known on a day not in the data
    fr.attrs["dropped"] = int((~x["blk"].isin(set(ids))).sum())
    return fr.reset_index(drop=True)


def pairs_of(fr, col_a="K", col_b="K"):
    """Consecutive blocks on the clock (block id + 1, both in the frame, same period), col_a defined at b and col_b at
    b + 1: (index of b, index of b + 1) into fr."""
    pos = {blk: i for i, blk in enumerate(fr["block"])}
    a, c = [], []
    for i, blk in enumerate(fr["block"]):
        k = pos.get(blk + 1)
        if k is None or fr.at[i, "period"] != fr.at[k, "period"]:
            continue
        if math.isnan(fr.at[i, col_a]) or math.isnan(fr.at[k, col_b]):
            continue
        a.append(i)
        c.append(k)
    return np.array(a, int), np.array(c, int)


def wrank(fr, col):
    """Each block's value as its rank within its own period (defined blocks; average ranks for ties), scaled 0..1."""
    from scipy.stats import rankdata

    out = np.full(len(fr), np.nan)
    for per, g in fr.groupby("period"):
        ok = g[col].notna()
        if ok.sum() < 2:
            continue
        r = rankdata(g.loc[ok, col].to_numpy(float))
        out[g.index[ok]] = (r - 1) / (ok.sum() - 1)
    return out


def rowcorr(X, Y):
    X = X - X.mean(axis=-1, keepdims=True)
    Y = Y - Y.mean(axis=-1, keepdims=True)
    den = np.sqrt((X * X).sum(-1) * (Y * Y).sum(-1))
    with np.errstate(invalid="ignore", divide="ignore"):
        return (X * Y).sum(-1) / den


def pval(null, obs):
    null = np.asarray(null, float)
    null = null[~np.isnan(null)]
    return (1 + int((null >= obs - 1e-12).sum())) / (1 + len(null))


# ---------------------------------------------------------------------------------------------- Q1 measures


def perm_draws(fr, col, idx_sets, rng, draws):
    """N1: matrices (draws x len(fr)) of col's values permuted among each period's defined blocks."""
    v = fr[col].to_numpy(float)
    V = np.tile(v, (draws, 1))
    for idx in idx_sets:
        if len(idx) < 2:
            continue
        P = np.argsort(rng.random((draws, len(idx))), axis=1)
        V[:, idx] = v[idx][P]
    return V


def q1_measures(fr, pers=("old", "fresh"), L=3, rng=None, draws=DRAWS):
    """The lag-1 measures for one block frame: rank correlation (within-period ranks), Pearson (within-period
    demeaned), sign agreement, the usable link (K -> U if fr has U), switches, N1 and N2 P values. Per period and
    pooled over `pers`."""
    rng = rng or np.random.default_rng(S.SEED)
    fr = fr[fr["period"].isin(pers)].reset_index(drop=True)
    fr["R"] = wrank(fr, "K")
    fr["Kc"] = fr["K"] - fr.groupby("period")["K"].transform("mean")
    a, c = pairs_of(fr)
    per_of = fr["period"].to_numpy()
    idx_sets = {p: np.where((per_of == p) & fr["K"].notna().to_numpy())[0] for p in pers}
    out = {}
    m = nblocks(L)                      # N2's smallest shift: one day's blocks
    VR = perm_draws(fr, "R", idx_sets.values(), rng, draws)
    VS = np.sign(perm_draws(fr, "K", idx_sets.values(), np.random.default_rng(S.SEED + 1), draws))
    has_u = "U" in fr
    if has_u:
        fr["RU"] = wrank(fr, "U")
        au, cu = pairs_of(fr, "K", "U")
    for scope in list(pers) + ["pooled"]:
        sel = np.ones(len(a), bool) if scope == "pooled" else per_of[a] == scope
        aa, cc = a[sel], c[sel]
        o = {"blocks": int(fr["period"].isin(pers if scope == "pooled" else [scope]).sum()),
             "defined": int(sum(len(idx_sets[p]) for p in (pers if scope == "pooled" else [scope]))),
             "pairs": int(len(aa))}
        if len(aa) < 3:
            out[scope] = o
            continue
        R, K, Kc = fr["R"].to_numpy(), fr["K"].to_numpy(), fr["Kc"].to_numpy()
        o["rank_r"] = float(np.corrcoef(R[aa], R[cc])[0, 1])
        o["pearson"] = float(np.corrcoef(Kc[aa], Kc[cc])[0, 1])
        sg = np.sign(K)
        o["agree"] = float((sg[aa] == sg[cc]).mean())
        o["switches"] = int((sg[aa] != sg[cc]).sum())
        o["hot_share"] = float((K[np.concatenate([idx_sets[p] for p in (pers if scope == "pooled" else [scope])])]
                                > 0).mean())
        # N1
        nr = rowcorr(VR[:, aa], VR[:, cc])
        o["N1_null_mean"] = float(np.nanmean(nr))
        o["N1_p"] = pval(nr, o["rank_r"])
        na = (VS[:, aa] == VS[:, cc]).mean(axis=1)
        o["agree_null"] = float(na.mean())
        o["agree_p"] = pval(na, o["agree"])
        # N2: circular shifts of each period's defined series
        o["N2_p"], o["N2_n"] = n2(fr, aa, cc, idx_sets, scope, pers, m, rng, draws)
        # the usable link K(b) -> U(b + 1)
        if has_u:
            selu = np.ones(len(au), bool) if scope == "pooled" else per_of[au] == scope
            a2, c2 = au[selu], cu[selu]
            if len(a2) >= 3:
                RU = fr["RU"].to_numpy()
                o["link_pairs"] = int(len(a2))
                o["link_r"] = float(np.corrcoef(R[a2], RU[c2])[0, 1])
                o["link_N1_p"] = pval(rowcorr(VR[:, a2], np.tile(RU[c2], (draws, 1))), o["link_r"])
        out[scope] = o
    # runs of the same sign along chains of consecutive defined blocks
    for scope in list(pers) + ["pooled"]:
        sel = np.ones(len(a), bool) if scope == "pooled" else per_of[a] == scope
        out[scope]["mean_run_blocks"] = mean_run(fr, a[sel], c[sel], idx_sets, scope, pers)
    return out, fr


def n2(fr, aa, cc, idx_sets, scope, pers, m, rng, draws=DRAWS):
    """Circular shift: each pair (a, c) -> (a, c shifted by s along its period's defined series), s in [m, n-1-m].
    A period alone: every shift; pooled: DRAWS random draws of one shift a period."""
    R = fr["R"].to_numpy()
    obs = float(np.corrcoef(R[aa], R[cc])[0, 1])
    loc = {}
    for p, idx in idx_sets.items():
        for k, i in enumerate(idx):
            loc[i] = (p, k)
    pa = np.array([loc[i][0] for i in aa])
    kc = np.array([loc[i][1] for i in cc])
    shifts = {p: np.arange(m, len(idx_sets[p]) - m) for p in pers}
    if scope != "pooled":
        sh = shifts[scope]
        if not len(sh):
            return float("nan"), 0
        idx = idx_sets[scope]
        C = idx[(kc[None, :] + sh[:, None]) % len(idx)]
        vals = rowcorr(np.tile(R[aa], (len(sh), 1)), R[C])
        return pval(vals, obs), int(len(sh))
    cols = np.empty((draws, len(cc)), int)
    for p in pers:
        sel = pa == p
        if not sel.any():
            continue
        idx = idx_sets[p]
        s = rng.choice(shifts[p], draws) if len(shifts[p]) else np.zeros(draws, int)
        cols[:, sel] = idx[(kc[sel][None, :] + s[:, None]) % len(idx)]
    vals = rowcorr(np.tile(R[aa], (draws, 1)), R[cols])
    return pval(vals, obs), draws


def mean_run(fr, aa, cc, idx_sets, scope, pers):
    """Mean length (blocks) of same-sign runs along chains of consecutive defined blocks."""
    K = fr["K"].to_numpy()
    nxt = dict(zip(aa, cc))
    starts = set(aa) - set(cc)
    singles = set(np.concatenate([idx_sets[p] for p in (pers if scope == "pooled" else [scope])])) - set(aa) - set(cc)
    runs = [1] * len(singles)
    for s0 in sorted(starts):
        i, n = s0, 1
        while i in nxt:
            j = nxt[i]
            if np.sign(K[j]) == np.sign(K[i]):
                n += 1
            else:
                runs.append(n)
                n = 1
            i = j
        runs.append(n)
    return float(np.mean(runs)) if runs else float("nan")


# ---------------------------------------------------------------------------------------------- diagnostics


def heterogeneity(b, L, pers=("old", "fresh"), flag="e_skip", draws=HET_DRAWS, seed=S.SEED):
    """var(K) across a period's defined blocks against outcomes moved at random among the period's blocks (each keeps
    its flag and return; each block's high and low counts kept); and 1 - mean(SE^2) / var(K)."""
    rng = np.random.default_rng(seed)
    x = b[b[flag].notna()].copy()
    x["hi"] = x[flag].astype(bool)
    x["blk"] = known_block(x["known_ts"], L)
    fr = block_frame(b, L, flag)
    out = {}
    for p in pers:
        f = fr[fr["period"] == p]
        ok = f["K"].notna()
        good = set(f.loc[ok, "block"])
        xs = x[x["blk"].isin(good)]
        v_obs = float(np.var(f.loc[ok, "K"], ddof=1))
        share = 1 - float(f.loc[ok, "se2"].mean()) / v_obs
        blk_codes = {k: i for i, k in enumerate(sorted(good))}
        nv = []
        hi = xs[xs["hi"]]
        lo = xs[~xs["hi"]]
        bh = hi["blk"].map(blk_codes).to_numpy()
        bl = lo["blk"].map(blk_codes).to_numpy()
        rh, rl = hi["ret"].to_numpy(float), lo["ret"].to_numpy(float)
        nh = np.bincount(bh, minlength=len(good))
        nl = np.bincount(bl, minlength=len(good))
        for _ in range(draws):
            mh = np.bincount(bh, rng.permutation(rh), len(good)) / nh
            ml = np.bincount(bl, rng.permutation(rl), len(good)) / nl
            nv.append(np.var(mh - ml, ddof=1))
        nv = np.array(nv)
        out[p] = {"blocks": int(ok.sum()), "var_K": v_obs, "sd_K": math.sqrt(v_obs), "signal_share": share,
                  "null_var_median": float(np.median(nv)), "P": pval(nv, v_obs), "mean_K": float(f.loc[ok, "K"].mean()),
                  "mean_se": float(np.sqrt(f.loc[ok, "se2"]).mean())}
    return out


def power(b, pers=("old", "fresh"), seed=S.SEED):
    """PLAN.md's power check: real mood removed by shuffling high-score returns among the period's high-score buys
    and low among low; a made-up AR(1) mood (on the 3-hour grid of data-day blocks, phi 0.8) added to the high-score
    buys by their decision block; the gate's pooled N1 P at each length."""
    rng = np.random.default_rng(seed)
    x = b[b["e_skip"].notna() & b["period"].isin(pers)].copy().reset_index(drop=True)
    x["hi"] = x["e_skip"].astype(bool)
    days = sorted(set(b["day"]))
    grid = np.array([int(pd.Timestamp(d, tz="UTC").timestamp() // 86400) * 6 + j for d in days for j in range(6)])
    gpos = {g: i for i, g in enumerate(grid)}
    x["g3"] = [gpos.get(v, -1) for v in dec_block(x["D"], 3)]
    assert (x["g3"] >= 0).all()
    res = {}
    base = x["ret"].to_numpy(float)
    groups = [np.where((x["period"] == p).to_numpy() & (x["hi"] == h).to_numpy())[0] for p in pers for h in (True, False)]
    phi = POWER["phi"]
    for sd in POWER["sds"]:
        hits = {L: 0 for L in LENGTHS}
        for _ in range(POWER["sims"]):
            r = base.copy()
            for gi in groups:
                r[gi] = base[gi][rng.permutation(len(gi))]
            z = np.empty(len(grid))
            z[0] = rng.normal(0, sd)
            e = rng.normal(0, sd * math.sqrt(1 - phi * phi), len(grid))
            for t in range(1, len(grid)):
                z[t] = phi * z[t - 1] + e[t]
            r = r + np.where(x["hi"].to_numpy(), z[x["g3"].to_numpy()], 0.0)
            y = x.copy()
            y["ret"] = r
            for name, L in LENGTHS.items():
                fr = block_frame(y, L)
                o, _ = q1_measures(fr, pers, L, rng=np.random.default_rng(int(rng.integers(1 << 30))),
                                   draws=POWER["draws"])
                po = o["pooled"]
                if po.get("rank_r") is not None and po["N1_p"] < GATE_P:
                    hits[name] += 1
        res[f"sd{sd:g}"] = {k: v / POWER["sims"] for k, v in hits.items()}
        print("power", sd, res[f"sd{sd:g}"], flush=True)
    return res


# ---------------------------------------------------------------------------------------------- main


def gate_of(o):
    po = o["pooled"]
    ok = (po.get("rank_r", -1) > 0 and po.get("N1_p", 1) < GATE_P and po.get("N2_p", 1) < GATE_P
          and o["old"].get("rank_r", -1) > 0 and o["fresh"].get("rank_r", -1) > 0)
    return bool(ok)


def fmtp(p):
    return "n/a" if p is None or (isinstance(p, float) and math.isnan(p)) else (f"{p:.4f}" if p < 0.01 else f"{p:.3f}")


def main(do_power=True):
    b = load()
    nights = int(((b["D"] % 86400) < DAY0).sum())
    lines = ["# Q1: does a block's mood predict the next block's mood?", "",
             f"Buys: {len(b)} eligible ({(b['period'] == 'old').sum()} old, {(b['period'] == 'fresh').sum()} fresh); "
             f"(e) flag defined on {int(b['e_skip'].notna().sum())}; decisions before 06:00 UTC: {nights}. "
             f"Mood = high-score mean ret minus low-score mean ret over the outcomes known in the block "
             f"(>= {MIN_N} of each). Ranks within period; N1 = block-order permutation within period "
             f"({DRAWS:,} draws), N2 = circular shift (shifts of at least a day's blocks). The rule: pooled rank "
             f"r > 0 with N1 and N2 P < {GATE_P:.4f}, and r > 0 in each period.", ""]
    gate, allres = {}, {}
    hdr = ("| length | scope | blocks / defined | pairs | rank r (lag 1) | N1 P | N2 P (shifts) | Pearson | "
           "same sign (null) | P | switches | mean run (blocks) | hot share | K(b) -> U(b+1): pairs, r, N1 P |")
    sep = "|" + "---|" * 14
    lines += ["## The score the bot computes: (e)", "", hdr, sep]
    for name, L in LENGTHS.items():
        fr = block_frame(b, L)
        fu = block_frame(b, L, by="dec")
        fr["U"] = fu["K"].to_numpy()
        fr[["block", "day", "j", "period", "c_h", "c_l", "m_h", "m_l", "K", "se2", "U"]].to_csv(
            S.OUT / f"q1_blocks_{name}.csv", index=False, float_format="%.4f")
        o, _ = q1_measures(fr, L=L)
        o["dropped_outcomes"] = fr.attrs["dropped"]
        allres[name] = o
        gate[name] = gate_of(o)
        for scope in ("old", "fresh", "pooled"):
            r = o[scope]
            if "rank_r" not in r:
                lines.append(f"| {name} | {scope} | {r['blocks']} / {r['defined']} | {r['pairs']} | too few | | | | | | "
                             f"| | | |")
                continue
            lk = (f"{r['link_pairs']}, {r['link_r']:+.3f}, {fmtp(r['link_N1_p'])}" if "link_r" in r else "n/a")
            lines.append(
                f"| {name} | {scope} | {r['blocks']} / {r['defined']} | {r['pairs']} | {r['rank_r']:+.3f} | "
                f"{fmtp(r['N1_p'])} | {fmtp(r['N2_p'])} ({r['N2_n']}) | {r['pearson']:+.3f} | "
                f"{r['agree']:.1%} ({r['agree_null']:.1%}) | {fmtp(r['agree_p'])} | {r['switches']} | "
                f"{r['mean_run_blocks']:.2f} | {r['hot_share']:.0%} | {lk} |")
    lines += ["", "**The rule:** " + ", ".join(f"{k}: {'HOLDS' if v else 'fails'}" for k, v in gate.items()), ""]
    # reference lines
    lines += ["## Reference lines (not in the rule)", "", hdr, sep]
    refs = {}
    for nm, flag, pers in (("A frozen", "A_skip", ("old", "fresh")), ("(e) walk-forward, old", "e_wf_skip", ("old",))):
        bb = b.copy()
        if flag == "e_wf_skip":
            bb = bb[bb["e_wf_skip"].notna()]
        for name, L in LENGTHS.items():
            fr = block_frame(bb, L, flag)
            fr = fr[fr["period"].isin(pers)].reset_index(drop=True)
            fr["U"] = block_frame(bb, L, flag, by="dec").set_index("block").loc[fr["block"], "K"].to_numpy()
            o, _ = q1_measures(fr, pers=pers, L=L)
            refs[f"{nm} {name}"] = o
            for scope in list(pers) + ["pooled"]:
                if scope == "pooled" and len(pers) == 1:
                    continue
                r = o[scope]
                if "rank_r" not in r:
                    continue
                lk = (f"{r['link_pairs']}, {r['link_r']:+.3f}, {fmtp(r['link_N1_p'])}" if "link_r" in r else "n/a")
                lines.append(
                    f"| {nm} {name} | {scope} | {r['blocks']} / {r['defined']} | {r['pairs']} | {r['rank_r']:+.3f} | "
                    f"{fmtp(r['N1_p'])} | {fmtp(r['N2_p'])} ({r['N2_n']}) | {r['pearson']:+.3f} | "
                    f"{r['agree']:.1%} ({r['agree_null']:.1%}) | {fmtp(r['agree_p'])} | {r['switches']} | "
                    f"{r['mean_run_blocks']:.2f} | {r['hot_share']:.0%} | {lk} |")
    # heterogeneity
    lines += ["", "## Is there a mood at all? (the spread of K against outcomes moved at random among the blocks)", "",
              "| length | period | blocks | mean K | SD of K | typical noise (mean SE) | share beyond noise | "
              "null variance (median) / real | P |", "|---|---|---|---|---|---|---|---|---|"]
    het = {}
    for name, L in LENGTHS.items():
        h = heterogeneity(b, L)
        het[name] = h
        for p, r in h.items():
            lines.append(f"| {name} | {p} | {r['blocks']} | {r['mean_K']:+.2f} | {r['sd_K']:.2f} | {r['mean_se']:.2f} | "
                         f"{r['signal_share']:+.2f} | {r['null_var_median']:.0f} / {r['var_K']:.0f} | {fmtp(r['P'])} |")
    pw = None
    if do_power:
        pw = power(b)
        lines += ["", "## Power: how often the rule's pooled N1 line would catch a made-up mood", "",
                  f"Real mood removed; an AR(1) mood (persistence {POWER['phi']} a 3-hour block) added to the "
                  f"high-score buys. {POWER['sims']} histories, {POWER['draws']} N1 draws each; caught = pooled N1 "
                  f"P < {GATE_P:.4f}.", "", "| mood SD (points) | 3h | 6h | 1d |", "|---|---|---|---|"]
        for k, v in pw.items():
            lines.append(f"| {k[2:]} | {v['3h']:.0%} | {v['6h']:.0%} | {v['1d']:.0%} |")
    (S.OUT / "q1.md").write_text("\n".join(lines) + "\n")
    (S.OUT / "q1_gate.json").write_text(json.dumps({"gate": gate, "e": allres, "refs": refs, "het": het,
                                                    "power": pw}, indent=1, default=float))
    print("\n".join(lines))


if __name__ == "__main__":
    import sys

    main(do_power="--no-power" not in sys.argv)
