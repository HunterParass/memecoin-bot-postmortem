"""x-entry: scaled entries. Today's stake split in legs: one at the look, the others at the first 5-s scan that finds
the curve at a level (92%, 97%) or at a time after the look (TWAP), each filled 2 s after its scan; a leg whose scan
never comes before the curve completes (or within 10 min) is never bought, so the position is smaller. Each extra
buy pays one more network fee (0.15% of the stake). Paired with today's whole stake at the look, in stakes; a smaller
average stake on a losing rule 'gains' by itself, so the excess over the same average stake spread at random is shown
too. Walk-forward picks a weight vector on the weeks before each fold. Writes out/scale.txt.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import xpol

HERE = Path(__file__).resolve().parent
FEE = xpol.EXTRA_BUY


def leg(ct, st, cond, k_h=120):
    sub = st.loc[cond & (st["k"] <= k_h), ["ci", "k", "ret", "missed"]]
    f = sub.groupby("ci").head(1).set_index("ci").reindex(ct.index)
    ok = f["ret"].notna() & ~f["missed"].fillna(True).astype(bool)
    return f["k"], f["ret"].where(ok), ok


def scaled(ct, st, legs, weights):
    """legs: [(k, ret, ok)]; the first is the look. Returns the per-coin P&L in % of today's stake, and the stake."""
    pnl = pd.Series(0.0, index=ct.index)
    stake = pd.Series(0.0, index=ct.index)
    n_buys = pd.Series(0, index=ct.index)
    ks = []
    for (k, r, ok), w in zip(legs, weights):
        if w == 0:
            continue
        pnl += np.where(ok, w * r.fillna(0.0), 0.0)
        stake += np.where(ok, w, 0.0)
        ks.append(k.where(ok))
    # legs bought at the same scan are one buy
    kdf = pd.concat(ks, axis=1)
    n_buys = kdf.apply(lambda row: row.dropna().nunique(), axis=1)
    pnl -= np.maximum(0, n_buys - 1) * FEE
    return pnl, stake


def main(uni="elig"):
    ct, st = xpol.load(uni)
    tag = "" if uni == "elig" else "_" + uni.replace(":", "_")
    oos = xpol.oos_mask(ct)
    k = st["k"]
    look = leg(ct, st, k == 0)
    L92 = leg(ct, st, st["x"] >= 0.92)
    L97 = leg(ct, st, st["x"] >= 0.97)
    T4, T8 = leg(ct, st, k == 4), leg(ct, st, k == 8)
    grids = {
        "levels 1/3 85-92-97": ([look, L92, L97], (1 / 3, 1 / 3, 1 / 3)),
        "levels 1/2-1/4-1/4": ([look, L92, L97], (0.5, 0.25, 0.25)),
        "levels 1/2 85, 1/2 92": ([look, L92, L97], (0.5, 0.5, 0)),
        "levels 1/2 85, 1/2 97": ([look, L92, L97], (0.5, 0, 0.5)),
        "levels 1/4-1/4-1/2": ([look, L92, L97], (0.25, 0.25, 0.5)),
        "levels 0.6-0.2-0.2": ([look, L92, L97], (0.6, 0.2, 0.2)),
        "time 1/3 at the look, +20 s, +40 s": ([look, T4, T8], (1 / 3, 1 / 3, 1 / 3)),
        "time 1/2 at the look, 1/2 at +20 s": ([look, T4, T8], (0.5, 0.5, 0)),
    }
    lines = []
    res = {}
    for name, (legs, w) in grids.items():
        pnl, stake = scaled(ct, st, legs, w)
        res[name] = (pnl, stake)
        p = xpol.paired(ct, pnl, mask=oos)
        per = pnl[oos].sum() / stake[oos].sum()
        ex = 0.0
        df = pd.DataFrame({"day": ct["day"], "ref": ct["ref"], "pnl": pnl, "s": stake})[oos]
        for d, g in df.groupby("day"):
            ex += (g["pnl"] - g["ref"]).sum() - len(g) * (1 - g["s"].mean()) * (-g["ref"].mean())
        ex /= len(df)
        lines.append(xpol.fmt(name, p, f", mean stake {stake[oos].mean():.2f}, per stake {per:+.2f}%, excess over "
                                       f"the same stake at random {ex:+.2f}") + "  folds " +
                     json.dumps(list(p["by_week"].values())))
    # walk-forward over the weight vectors (best mean paired gain on the weeks before)
    pol = pd.Series(np.nan, index=ct.index)
    st_wf = pd.Series(np.nan, index=ct.index)
    picks = {}
    for w in xpol.FOLDS:
        tr, te = ct["week"] < w, ct["week"] == w
        best = max(res, key=lambda n: (res[n][0] - ct["ref"])[tr].mean())
        picks[w] = best
        pol[te] = res[best][0][te]
        st_wf[te] = res[best][1][te]
    p = xpol.paired(ct, pol, mask=oos)
    lines.append("WALK-FORWARD " + xpol.fmt("scaled", p, f", mean stake {st_wf[oos].mean():.2f}") + "  folds " +
                 json.dumps(p["by_week"]) + "\n  picks " + json.dumps(picks))
    lines.append(f"variants: {len(grids)}")
    txt = "\n".join(lines)
    (HERE / "out" / f"scale{tag}.txt").write_text(txt + "\n")
    print(txt)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "elig"))
