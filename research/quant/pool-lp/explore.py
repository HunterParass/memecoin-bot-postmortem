"""Mechanism looks on a few discovery days (no strategy returns): the price path after graduation, the agent's
sawtooth, and what follows a sharp drop. Prints only."""

from __future__ import annotations

import sys

import numpy as np
import pandas as pd

import poolmodel as pm


def coin_arrays(df):
    for mint, s in df.groupby("mint", sort=False, observed=True):
        t = s["t"].to_numpy()
        p = (s["k1"] / s["y1"] ** 2).to_numpy()
        yield mint, t, p, s


def px_at(t, p, T, p_pre):
    i = np.searchsorted(t, T, side="right") - 1
    return np.where(i >= 0, p[np.maximum(i, 0)], p_pre)


def main(days):
    paths, drops, saw = [], [], []
    grid = np.array([2, 10, 30, 60, 120, 180, 240, 300, 360, 420, 600, 750, 899])
    for d in days:
        df, info = pm.load_day(d)
        good = set(info[(info.ok_share > 0.97)].mint)
        for mint, t, p, s in coin_arrays(df):
            if mint not in good:
                continue
            p_pre = pm.X0 / pm.Y0
            pg = px_at(t, p, grid, p_pre)
            paths.append(pg / pg[0])
            # sharp drops: price fell >= x% over the last 10 s (from the max of the last 10 s), first such swap,
            # then no new trigger for 10 s
            ag = s["agent"].to_numpy() & s["is_buy"].to_numpy()
            last_ag = np.where(ag)[0]
            agent_end = t[last_ag[-1]] if len(last_ag) else -1
            nxt = 0.0
            for i in range(1, len(t)):
                if t[i] < 2 or t[i] < nxt:
                    continue
                j0 = np.searchsorted(t, t[i] - 10)
                hi = p[j0:i + 1].max()
                dd = p[i] / hi - 1
                if dd <= -0.05:
                    T = t[i] + 2
                    if T + 60 > 900:
                        break
                    base = px_at(t, p, T, p_pre)
                    fw = [px_at(t, p, T + h, p_pre) / base - 1 for h in (5, 15, 30, 60)]
                    drops.append([dd, t[i], t[i] < agent_end] + fw)
                    nxt = t[i] + 10
            # agent sawtooth: price 2 s after each agent buy vs 1 s before it
            for i in last_ag:
                b = px_at(t, p, t[i] - 1, p_pre)
                a2 = px_at(t, p, t[i] + 2, p_pre)
                a8 = px_at(t, p, t[i] + 9, p_pre)
                saw.append([a2 / b - 1, a8 / b - 1])
    P = np.array(paths)
    print("coins", len(P))
    print("median price / price at g+2:", dict(zip(grid.tolist(), np.round(np.median(P, 0), 3).tolist())))
    print("mean:", dict(zip(grid.tolist(), np.round(P.mean(0), 3).tolist())))
    S = np.array(saw)
    print("agent buy: +2 s vs -1 s mean %.4f median %.4f; +9 s mean %.4f" % (S[:, 0].mean(), np.median(S[:, 0]),
                                                                        S[:, 1].mean()))
    D = pd.DataFrame(drops, columns=["dd", "t", "in_agent", "f5", "f15", "f30", "f60"])
    D["bin"] = pd.cut(D.dd, [-1, -0.2, -0.12, -0.08, -0.05])
    print(D.groupby(["in_agent", "bin"], observed=True)[["f5", "f15", "f30", "f60"]].agg(["mean", "count"]).round(4))


if __name__ == "__main__":
    main(sys.argv[1:])
