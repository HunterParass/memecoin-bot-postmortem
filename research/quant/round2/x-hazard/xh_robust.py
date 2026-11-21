"""x-hazard: BOCPD's sensitivity (not new variants): decisions every 10 s instead of 5 s, and a slow fill (the
sale filled 7 s after the decision: the next step's fill), against the 5 s grid with the 2 s fill."""

import numpy as np

import xh_panel as xp
import xh_run as XR
from xh_eval import FOLDS, Panel, boot_ci

P = Panel(xp.load_panel())
m = np.isin(P.week, FOLDS)
z = np.load(xp.xh_data.CACHE / "bocpd_30.npz")
alarm = (z["pr"] >= 0.5) & (z["mu"] <= -4.0)
k = P.df["k"].to_numpy(int)


def score(fa, sell):
    g = np.where(fa >= 0, sell[np.maximum(fa, 0)] - P.base, 0.0)
    g = np.where(np.isfinite(g), g, 0.0)
    lo, hi, _ = boot_ci(g[m], P.day[m])
    return f"{g[m].mean():+.2f} (90% {lo:+.2f} to {hi:+.2f}), folds " + " ".join(
        f"{g[P.week == w].mean():+.2f}" for w in FOLDS)


fa = P.first_alarm(alarm)
XR.log(f"bocpd fixed (lambda 30, P>=0.5, mean<=-4), 5 s grid, 2 s fill: {score(fa, P.sell)}")
XR.log(f"    decisions every 10 s: {score(P.first_alarm(alarm & (k % 2 == 0)), P.sell)}")
nxt = np.concatenate([P.sell[1:], [np.nan]])
nxt[P.end - 1] = np.nan   # a buy's last step has no next fill here: no sale
XR.log(f"    filled 7 s after the decision: {score(fa, nxt)}")
XR.log(f"    decisions every 10 s, the other half of the steps: {score(P.first_alarm(alarm & (k % 2 == 1)), P.sell)}")
# how long the alarm stays on from its first step (a transient alarm is missed by a coarser grid)
span = []
for j in fa[fa >= 0]:
    e = P.end[P.coin_of_row[j]]
    seg = alarm[j:e]
    off = np.where(~seg)[0]
    span.append(off[0] if len(off) else len(seg))
span = np.array(span)
XR.log(f"    the alarm stays on {np.mean(span == 1):.0%} of the time for one 5 s step only; median {np.median(span):.0f} "
       f"steps")
