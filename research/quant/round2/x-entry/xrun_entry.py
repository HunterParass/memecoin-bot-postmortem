"""x-entry: every entry-timing variant on today's look-bought coins, its walk-forward (each family's pick for a week
made on the weeks before it), paired with today's buy at the look. Writes out/entry.txt and cache/entry_pol.parquet.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import xpol

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"


def families(ct, st):
    fam = {}
    k = st["k"].to_numpy()
    x = st["x"].to_numpy()
    x0 = st["x0"].to_numpy()
    true = np.ones(len(st), bool)
    fam["F1 fixed wait"] = {f"wait{j}": (k == j, j, "buy") for j in (1, 2, 3, 4, 5, 6, 8, 12, 24)}
    f2 = {}
    for L in (0.90, 0.93, 0.96, 0.98, 0.99):
        for kh in (4, 12, 24, 60):
            for fb in ("buy", "skip"):
                f2[f"level{L:.2f}_k{kh}_{fb}"] = (x >= L, kh, fb)
    fam["F2 level target"] = f2
    f3 = {}
    for d in (0.02, 0.04, 0.07, 0.10):
        for kh in (4, 6, 12, 24):
            for fb in ("buy", "skip"):
                f3[f"pullback{d:.2f}_k{kh}_{fb}"] = ((x <= x0 * (1 - d)) & (k >= 1), kh, fb)
    fam["F3 pullback"] = f3
    f4 = {}
    for nm, c in (("net30>=1", st["net30"].to_numpy() >= 1), ("net30>=3", st["net30"].to_numpy() >= 3),
                  ("mom30>=1%", st["mom30"].to_numpy() >= 0.01), ("mom30>=3%", st["mom30"].to_numpy() >= 0.03)):
        for kh in (6, 24):
            for fb in ("buy", "skip"):
                f4[f"confirm_{nm}_k{kh}_{fb}"] = (c & (k >= 1), kh, fb)
    fam["F4 confirmation"] = f4
    # F5 (added after x-audit's finding, on both universes): state-dependent. Buy at the look if the coin looks fast
    # (the SOL left to complete over its last minute's net buying: an ETA under E seconds), else wait j scans and buy
    # at market if it is still on its curve
    f5 = {}
    eta0 = st["ci"].map(st[st["k"] == 0].set_index("ci")["eta"]).to_numpy()
    for E in (30, 60, 120, 300):
        for j in (4, 8):
            f5[f"fast_eta{E}_else_wait{j}"] = (((k == 0) & (eta0 <= E)) | ((k == j) & (eta0 > E)), j, "buy")
    fam["F5 state-dependent wait"] = f5
    return fam


def main(uni="elig"):
    OUT.mkdir(exist_ok=True)
    ct, st = xpol.load(uni)
    tag = "" if uni == "elig" else "_" + uni.replace(":", "_")
    oos = xpol.oos_mask(ct)
    fam = families(ct, st)
    lines = [f"universe {uni}: {len(ct)} look-bought buys priced at the look (today's buy, this engine: "
             f"{ct['ref'].mean():+.2f}% a buy; 8 OOS weeks {oos.sum()} buys {ct['ref'][oos].mean():+.2f}%)"]
    allres = {}
    pols = {}
    bts = {}
    n_var = 0
    for fname, vs in fam.items():
        res = {}
        for name, (cond, kh, fb) in vs.items():
            res[name] = xpol.run_policy(ct, st, cond, kh, fb)
            pols[name] = res[name]["pol"]
            bts[name] = res[name]["bought"]
        n_var += len(res)
        allres.update(res)
        # in-sample (all 48 days) best, for information
        ins = {n: (r["pol"] - ct["ref"]).mean() for n, r in res.items()}
        best = max(ins, key=ins.get)
        lines.append(f"\n## {fname}: {len(res)} variants; in-sample best {best} {ins[best]:+.2f} (all days, reported "
                     "only)")
        for n in sorted(ins, key=ins.get, reverse=True)[:6]:
            r = res[n]
            p = xpol.paired(ct, r["pol"], mask=oos)
            lines.append("  " + xpol.fmt(n, p, f", bought {r['bought'][oos].mean():.0%}, unpriced "
                                                   f"{int(r['unpriced'].sum())}"))
        pol, bought, picks = xpol.walk_forward(ct, res)
        p = xpol.paired(ct, pol, mask=oos)
        res_wf = pd.DataFrame({"pol": pol, "bought": bought})
        ex = xpol.excess(ct[oos], res_wf[oos])
        lines.append("  WALK-FORWARD " + xpol.fmt(fname, p, f", bought {bought[oos].mean():.0%}, excess over a "
                                                          f"same-share random skip {ex:+.2f}"))
        lines.append("    by fold " + json.dumps(p["by_week"]))
        lines.append("    picks " + json.dumps(picks))
        pols[f"WF {fname}"] = pol
        # the same walk-forward choosing by the excess over a same-share random skip (the timing's own quality)
        pol, bought, picks = xpol.walk_forward(ct, res, score="excess")
        p = xpol.paired(ct, pol, mask=oos)
        res_wf = pd.DataFrame({"pol": pol, "bought": bought})
        ex = xpol.excess(ct[oos], res_wf[oos])
        lines.append("  WALK-FORWARD (chosen by excess) " + xpol.fmt(fname, p, f", bought {bought[oos].mean():.0%}, "
                                                                     f"excess {ex:+.2f}"))
        lines.append("    by fold " + json.dumps(p["by_week"]))
        lines.append("    picks " + json.dumps(picks))
        pols[f"WFx {fname}"] = pol
        bts[f"WFx {fname}"] = bought
    # one walk-forward across F1-F4 together
    pol, bought, picks = xpol.walk_forward(ct, allres)
    p = xpol.paired(ct, pol, mask=oos)
    res_wf = pd.DataFrame({"pol": pol, "bought": bought})
    lines.append("\n## all of F1-F4 in one walk-forward\n  " + xpol.fmt("WF all", p, f", bought {bought[oos].mean():.0%}"
                                                                      f", excess {xpol.excess(ct[oos], res_wf[oos]):+.2f}"))
    lines.append("    by fold " + json.dumps(p["by_week"]))
    lines.append("    picks " + json.dumps(picks))
    pols["WF all"] = pol
    pol, bought, picks = xpol.walk_forward(ct, allres, score="excess")
    p = xpol.paired(ct, pol, mask=oos)
    res_wf = pd.DataFrame({"pol": pol, "bought": bought})
    lines.append("  " + xpol.fmt("WF all, chosen by excess", p, f", bought {bought[oos].mean():.0%}, excess "
                                                               f"{xpol.excess(ct[oos], res_wf[oos]):+.2f}"))
    lines.append("    by fold " + json.dumps(p["by_week"]))
    lines.append("    picks " + json.dumps(picks))
    pols["WFx all"] = pol
    bts["WFx all"] = bought
    lines.append(f"\nvariants in this file: {n_var}")
    pd.DataFrame(pols).to_parquet(HERE / "cache" / f"entry_pol{tag}.parquet")
    pd.DataFrame(bts).to_parquet(HERE / "cache" / f"entry_bought{tag}.parquet")
    txt = "\n".join(lines)
    (OUT / f"entry{tag}.txt").write_text(txt + "\n")
    print(txt)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "elig"))
