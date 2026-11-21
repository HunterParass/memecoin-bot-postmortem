"""x-entry: where each entry rule's paired gain comes from, on both universes (8 OOS weeks):
  timing  the coins the rule buys: its own fill against the look's fill, summed over all coins' count;
  missed  the coins whose curve completes before the rule buys (they count 0: minus today's result on them);
  skipped the coins the rule chooses not to buy (minus today's result on them).
A pure timing change has only the first two. Writes out/decomp.txt."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

import xpol
import xrun_entry

HERE = Path(__file__).resolve().parent
SHOW = ["wait1", "wait2", "wait4", "wait8", "wait24", "level0.96_k12_skip", "level0.98_k24_buy", "level0.99_k4_skip",
        "pullback0.04_k24_skip", "pullback0.04_k12_buy", "confirm_mom30>=3%_k6_skip", "confirm_net30>=3_k6_skip",
        "confirm_mom30>=3%_k24_buy"]


def main():
    lines = []
    for uni in ("elig", "look", "look:other"):
        ct, st = xpol.load(uni)
        oos = xpol.oos_mask(ct)
        fam = xrun_entry.families(ct, st)
        allv = {n: v for f in fam.values() for n, v in f.items()}
        lines.append(f"\n## {uni}: {oos.sum()} OOS coins, today's buy at the look {ct['ref'][oos].mean():+.2f}% a buy")
        lines.append(f"  {'rule':<28} {'gain':>6} {'timing':>7} {'missed':>7} {'skipped':>8} | bought  missed  skipped"
                     "  today's mean on the missed / skipped")
        for n in SHOW:
            cond, kh, fb = allv[n]
            r = xpol.run_policy(ct, st, cond, kh, fb)[oos]
            ref = ct["ref"][oos]
            b = r["bought"]
            decided = r["k"].notna()
            miss = ~b & (~decided | r["missed"].fillna(False).astype(bool))
            # a coin with no decision: the curve completed first (missed) or the rule never fired ('skip' fallback)
            done = ct["ended_done"][oos] & (ct["k_last"][oos] < kh)
            miss = ~b & (r["missed"].fillna(False).astype(bool) | (~decided & done))
            skip = ~b & ~miss
            N = len(r)
            t = (r["pol"][b] - ref[b]).sum() / N
            m = (-ref[miss]).sum() / N
            s = (-ref[skip]).sum() / N
            lines.append(f"  {n:<28} {t + m + s:+6.2f} {t:+7.2f} {m:+7.2f} {s:+8.2f} | {b.mean():6.0%} {miss.mean():7.0%} "
                         f"{skip.mean():8.0%}   {ref[miss].mean():+6.2f} / {ref[skip].mean() if skip.any() else float('nan'):+6.2f}")
    txt = "\n".join(lines)
    (HERE / "out" / "decomp.txt").write_text(txt + "\n")
    print(txt)


if __name__ == "__main__":
    sys.exit(main())
