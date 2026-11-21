"""x-entry: the fixed wait (buy k scans after today's look, at market) under fill stresses, paired with today's buy at
the look under the SAME stress: a slower buy (3 s, 5 s, 8 s), the dearest curve price of the fill's window, the book's
own entry as the reference (`ret`'s entry, which comes before the look on ~44% of buys), and the price path after
the look (the mechanism). Writes out/stress.txt.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import xpol
import xsim
from xdata import qlab, xs

HERE = Path(__file__).resolve().parent
KS = [0, 1, 2, 3, 4, 5, 6, 8, 12]


def ret_dear(c, d, lat=2.0):
    """The buy pays the highest curve price between the decision and its fill (the window's dearest trade)."""
    g = c["g"]
    t = d + lat
    if g is not None and t >= g:
        return "missed"
    cts, cpx = c["cts"], c["cpx"]
    i0 = int(np.searchsorted(cts, d - 1.0, side="right")) - 1
    i1 = int(np.searchsorted(cts, t, side="right"))
    if i1 <= 0:
        return None
    px = float(cpx[max(0, i0):i1].max())
    x = xsim.exit_of(c, t)
    if x is None:
        return None
    return qlab.net(px, x[0], x[1], 0, xsim.COST), px


def outcomes(coins, ct, fn):
    rows = {}
    for ci in ct.index:
        c = coins[ci]
        for k in KS:
            p = c["look_ts"] + 5.0 * k
            if xsim.completed_by(c, p) or p > c["t60"] + 7200:
                rows[(ci, k)] = 0.0
                continue
            r = fn(c, p)
            rows[(ci, k)] = 0.0 if r == "missed" else (np.nan if r is None else r[0])
    s = pd.Series(rows)
    return {k: s.xs(k, level=1).reindex(ct.index) for k in KS}


def main():
    ct, st = xpol.load()
    oos = xpol.oos_mask(ct)
    coins = xsim.load()
    lines = []

    def block(title, out, ref=None):
        ref = out[0] if ref is None else ref
        lines.append(f"\n## {title}")
        ok = ref.notna()
        for k in KS[1:]:
            pol = out[k]
            m = oos & ok & pol.notna()
            p = xpol.paired(ct, pol, ref=ref, mask=m)
            lines.append("  " + xpol.fmt(f"wait{k}", p) + "  folds " + json.dumps(list(p["by_week"].values())))

    variants = {
        "as scored (fill 2 s after the decision, the last curve trade)": lambda c, p: xsim.ret_at(c, p),
        "buy 3 s after the decision": lambda c, p: xsim.ret_at(c, p + 1.0),
        "buy 5 s after the decision": lambda c, p: xsim.ret_at(c, p + 3.0),
        "buy 8 s after the decision": lambda c, p: xsim.ret_at(c, p + 6.0),
        "the dearest curve trade of the fill window": ret_dear,
    }
    for title, fn in variants.items():
        out = outcomes(coins, ct, fn)
        block(title + " (paired with today's look under the same stress)", out)
        if title.startswith("as scored"):
            base = out
            # the book's own entry (ret's entry) through the same exit
            rb = {}
            for ci in ct.index:
                c = dict(coins[ci])
                s = xs.simulate(qlab, c, xsim.HYB, xsim.COST)
                rb[ci] = np.nan if s is None else s["ret"]
            ref_book = pd.Series(rb).reindex(ct.index)
            lines.append(f"\n  the book's entry through this exit: {ref_book.mean():+.2f}% a buy (ret {ct['ret'].mean():+.2f}, "
                         f"today's look {ct['ref'].mean():+.2f})")
            block("as scored, paired with the BOOK's entry (ret's entry) instead of the look's", out, ref_book)
            # without the coins where a 0.07 SOL buy would complete the curve itself (SOL left < 0.07)
            near = {}
            for k in KS:
                s = st[st["k"] == k].set_index("ci")["remain"].reindex(ct.index)
                near[k] = s
            lines.append("\n## as scored, the buys whose own 0.07 SOL would leave the curve under 1 SOL from completion"
                         " counted at 0 (an own-impact worry near 100%)")
            for k in KS[1:]:
                pol = base[k].where(~(near[k] < 1.0), 0.0)
                p = xpol.paired(ct, pol, ref=base[0], mask=oos & base[0].notna() & pol.notna())
                lines.append("  " + xpol.fmt(f"wait{k}", p))
    # the mechanism: the price after the look, relative to the look's fill, for the coins still on the curve
    lines.append("\n## the curve price k scans after the look over the look's own fill (coins still on the curve; "
                 "all 48 days)")
    f0 = st[st["k"] == 0].set_index("ci")["fill"]
    for k in (1, 2, 3, 4, 6, 12, 24):
        s = st[(st["k"] == k) & st["fill"].notna()].set_index("ci")
        r = s["fill"] / f0.reindex(s.index)
        gr = ct["grad"].reindex(s.index)
        lines.append(f"  k={k:>2} ({5 * k:>3} s): on the curve {len(s)}, mean {r.mean():.4f}, median {r.median():.4f}; "
                     f"graduates {r[gr].mean():.4f} ({gr.sum()}), never {r[~gr].mean():.4f} ({(~gr).sum()})")
    txt = "\n".join(lines)
    (HERE / "out" / "stress.txt").write_text(txt + "\n")
    print(txt)


if __name__ == "__main__":
    sys.exit(main())
