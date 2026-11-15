"""The pool model's checks, over every discovery day's rebuilt pools: how well the rebuild reproduces each swap's
reported SOL, how often it had to re-anchor, the agent's budget, its lift by pool depth, and the LP's fee income.

  python check.py
"""

from __future__ import annotations

import numpy as np
import pandas as pd

import mm
import poolmodel as pm
import qlab


def main():
    tot = within01 = within04 = 0
    coins = anchors0 = 0
    errs, infos, lifts, lpy = [], [], [], []
    for d in qlab.days("discovery"):
        df, info = pm.load_day(d)
        e = df["err"].to_numpy()
        tot += len(e)
        within01 += int((e <= 0.001).sum())
        within04 += int((e <= pm.TH).sum())
        errs.append(np.median(e))
        infos.append(info)
        first = df.groupby("mint", observed=True)["anchor"].first()
        anchors0 += int(first.sum())
        coins += len(first)
        for c in mm.coins_of(df, info):
            ai = np.flatnonzero(c.agent)
            for i in ai:
                b = c.state(c.t[i] - 0.001)
                a = c.state(c.t[i] + 2.0)
                if b is None or a is None or i == 0:
                    continue
                lifts.append((float(c.x[i - 1]), (a[1] / a[2]) / (b[1] / b[2]) - 1, float(c.p[i] / c.p[i - 1] - 1)))
            # the LP's fee income g+2..g+300 as a share of the pool's value at g+2 (2 x its effective SOL)
            s0 = c.state(2.0)
            if s0 is None:
                continue
            m = (c.t > 2.0) & (c.t <= 300.0)
            lpy.append(float((c.lp[m] * c.net[m]).sum() / (2 * s0[1])))
    info = pd.concat(infos)
    print(f"swaps {tot}, reproduced within 0.1%: {within01 / tot:.4f}, within 0.4%: {within04 / tot:.4f}; "
          f"median error by day {np.median(errs):.6f}")
    print(f"coins {coins}: re-anchors a coin median {info['anchors'].median():.0f} (p90 {info['anchors'].quantile(.9):.0f}); "
          f"data starting late (first swap re-anchors) {anchors0 / coins:.3f}; coins with 98%+ explained "
          f"{(info['ok_share'] >= 0.98).mean():.3f}; with an agent {(info['agent_n'] > 0).mean():.3f}")
    L = pd.DataFrame(lifts, columns=["x", "lift2", "own"])
    L["xb"] = pd.cut(L.x, [17, 21, 23, 25, 30, 40, 60, 85, 120, 1e9])
    print("the agent's buy: its own price step, and the price 2 s after it vs just before, by the pool's effective SOL")
    print(L.groupby("xb", observed=True).agg(n=("lift2", "size"), own_step=("own", "mean"),
                                              lift_2s_mean=("lift2", "mean"),
                                              lift_2s_median=("lift2", "median")).round(4).to_string())
    print("LP fee income g+2..g+300 (share of the pool's value):", pd.Series(lpy).describe().round(5).to_dict())


if __name__ == "__main__":
    main()
