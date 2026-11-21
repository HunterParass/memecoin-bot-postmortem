"""x-hazard: a saved walk-forward procedure combined with round 1's dead-coin sale (the first of the two alarms
sells), and read beside r2-nevergrad's filter A (does the sale still help on the buys the filter keeps?).

  python xh_combine.py <name> [<name> ...] [--look]
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

import xh_panel as xp
import xh_run as XR
from xh_eval import FOLDS, Panel, _null, fmt, summary

HERE = Path(__file__).resolve().parent
NG_A = Path("/home/user/ClaudeBot/.claude/worktrees/agent-ad820b8dbe7cc7ab9/research/quant/round2/nevergrad/cache/"
            "candidate_rows.parquet")

look = "--look" in sys.argv
names = [a for a in sys.argv[1:] if not a.startswith("--")]
P = Panel(xp.load_panel(), look=look)
m = np.isin(P.week, FOLDS)
dead_fa = np.where(m, P.first_alarm(XR.dead_alarm(P)), -1)
skipA = None
if NG_A.exists():
    a = pd.read_parquet(NG_A).drop_duplicates("mint").set_index("mint")["skip"]
    skipA = np.array([bool(a.get(x, False)) if x in a.index else None for x in P.mints], dtype=object)


def comb(fa1, fa2):
    both = (fa1 >= 0) & (fa2 >= 0)
    return np.where(both, np.minimum(fa1, fa2), np.maximum(fa1, fa2))


def gain_fa(fa):
    return np.where(fa >= 0, P.sell[np.maximum(fa, 0)] - P.base, 0.0)


for nm in names:
    z = np.load(HERE / "cache" / f"wf_{nm}.npz", allow_pickle=True)
    assert (z["mints"] == P.mints).all()
    fa = z["fa"]
    for lab, f in ((nm, fa), (nm + " + dead_coin", comb(fa, dead_fa))):
        g = gain_fa(f)
        s = summary(P, g, f >= 0, mask=m)
        obs, nmean, p, q95 = _null(P, f, P.df["age"].to_numpy(float), np.random.default_rng(5), 300)
        XR.log(fmt(lab + (" [look]" if look else ""), s) + f"; same-share random sale {nmean:+.2f} (95th {q95:+.2f}), p {p:.3f}")
        if skipA is not None:
            known = np.array([v is not None for v in skipA]) & m
            kept = known & np.array([v is False for v in skipA])
            sk = known & np.array([v is True for v in skipA])
            XR.log(f"    beside filter A: on its kept buys {g[kept].mean():+.2f} a buy ({kept.sum()}), on its skipped "
                   f"{g[sk].mean():+.2f} ({sk.sum()})")
    # the dead coin alone, for the increment
g = gain_fa(dead_fa)
XR.log(fmt("dead_coin" + (" [look]" if look else ""), summary(P, g, dead_fa >= 0, mask=m)))
