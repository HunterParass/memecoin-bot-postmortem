"""The regime study's post-hoc variants (written after rg_score.py's read; counted, labelled post-hoc, no verdict):
which parts carry H10, the pre-stated composite?

- P1 mechanism-only composite: trig, crowd, alast, farm, pbuy (the parts that need no outcome: the only kind that can
  be computed after Oct 17 without the blind);
- P2 outcome-side composite: gs, hold, own;
- P3 the three parts the bot already records for free: trig, gs, own;
- P4 H10 with the trailing 14 days' cut (relative) instead of all earlier days (absolute).

Each with the same three nulls as rg_score.py (N1 day shuffle and N3 block bootstrap, 2,000 draws each; N2 the
circular shift).

  QLAB_FINAL_EXAM=1 .venv/bin/python research/quant/round3/regime/rg_posthoc.py
"""

from __future__ import annotations

import json
import os
import sys
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402
import rg_score as R  # noqa: E402

VARIANTS = {
    "P0_H10_check": (list(R.PRIMARY), "abs"),        # must reproduce H10 (not a variant)
    "P1_mechanism": (["trig", "crowd", "alast", "farm", "pbuy"], "abs"),
    "P2_outcome_side": (["gs", "hold", "own"], "abs"),
    "P3_free_three": (["trig", "gs", "own"], "abs"),
    "P4_H10_relative": (list(R.PRIMARY), "rel"),
}


def composite(lab, gm, comps, style, detail=False):
    """H10's rule on the components `comps`: each day state z-scored on the training days (abs: every loaded day
    before the fold; rel: the REL_DAYS before the buy's day) in its good direction, averaged; skip a day under the
    training days' 1/3 quantile of the composite."""
    days = {v: gm[(v, "24h")][:, 0] for v in comps}
    skip = np.zeros(len(lab.ret), bool)
    rows = {}

    def comp_cut(tr):
        z = []
        for v in comps:
            a = days[v]
            mu, sd = np.nanmean(a[tr]), np.nanstd(a[tr])
            if np.isfinite(sd) and sd > 0:
                z.append(R.VARS[v][1] * (a - mu) / sd)
        if not z:
            return None, None
        with np.errstate(all="ignore"):
            comp = np.nanmean(np.vstack(z), 0)
        x = comp[tr]
        x = x[np.isfinite(x)]
        return (comp, float(np.quantile(x, 1 / 3))) if len(x) >= 3 else (None, None)

    idx = np.arange(R.L)
    for f, s in enumerate(lab.fold_start):
        te = lab.fold == f
        groups = [(None, te)] if style == "abs" else [(d, te & (lab.dix == d)) for d in sorted(set(lab.dix[te]))]
        for d, q in groups:
            tr = ((idx < s) if d is None else ((idx < d) & (idx >= d - R.REL_DAYS))) & lab.loaded
            with np.errstate(all="ignore"):
                comp, cut = comp_cut(tr)
            if comp is None:
                continue
            cv = comp[lab.dix[q]]
            skip[q] = np.isfinite(cv) & (cv < cut)
            for dd in sorted(set(lab.dix[q])):
                rows[R.CAL[dd]] = (float(comp[dd]) if np.isfinite(comp[dd]) else None, cut)
    return (skip, rows) if detail else skip


def run(lab, m):
    gm, _ = lab.mapped(m)
    return {k: lab.lift(composite(lab, gm, c, s)) for k, (c, s) in VARIANTS.items()}


def _chunk(args):
    lab, seeds, kind = args
    loaded_ix = np.flatnonzero(lab.loaded)
    out = []
    for s in seeds:
        rng = np.random.default_rng(s)
        m = R.mapping_shuffle(rng, loaded_ix) if kind == "N1" else R.mapping_blocks(rng)
        out.append(run(lab, m))
    return out


def main() -> int:
    if os.environ.get("QLAB_FINAL_EXAM") != "1":
        print("set QLAB_FINAL_EXAM=1")
        return 2
    buys, ds, _ = R.load_buys()
    loaded = set(ds)
    lab = R.Lab(buys, R.grids(R.events(buys), loaded), loaded)
    ident = np.arange(R.L)
    gm, _ = lab.mapped(ident)
    res = {}
    for k, (c, s) in VARIANTS.items():
        sk, rows = composite(lab, gm, c, s, detail=True)
        res[k] = {**lab.read(sk), "components": c, "cut": s}
    real = run(lab, ident)
    n2 = [run(lab, R.mapping_shift(k)) for k in range(7, R.L - 6)]
    seeds = list(range(5000, 7000))
    with Pool(3) as p:
        n1 = [x for part in p.map(_chunk, [(lab, seeds[i::3], "N1") for i in range(3)]) for x in part]
        n3 = [x for part in p.map(_chunk, [(lab, seeds[i::3], "N3") for i in range(3)]) for x in part]
    for name, null in (("N1", n1), ("N2", n2), ("N3", n3)):
        for k in VARIANTS:
            arr = np.array([d[k] for d in null], float)
            res[k][f"p_{name}"] = float((1 + (np.nan_to_num(arr, nan=-np.inf) >= real[k] - 1e-12).sum())
                                        / (1 + len(null)))
    (R.OUT / "posthoc.json").write_text(json.dumps(res, indent=1))
    for k, r in res.items():
        print(f"{k}: lift {r['lift']:+.2f} (90% {r['lo90']:+.2f} to {r['hi90']:+.2f}), look {r['lift_look']:+.2f}, "
              f"w/o top1% {r['lift_wo_top1pct']:+.2f}, kept {r['kept_share']:.0%} at {r['kept_mean']:+.2f}%, folds "
              f"up {r['folds_up']}/9 (contrib {r['folds_contrib_up']}/9), p N1 {r['p_N1']:.4f} N2 {r['p_N2']:.3f} "
              f"N3 {r['p_N3']:.4f}\n   kept by fold {r['fold_kept']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
