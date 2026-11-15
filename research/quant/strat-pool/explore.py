"""strat-pool's first look at the data: the mechanism (the agent's buys, the pool's opening) and the shape of the
curve's end and the pool's first 15 minutes, by walk-forward half (the earlier half chooses, the later checks).

  python research/quant/strat-pool/explore.py [--days N]
"""

from __future__ import annotations

import argparse
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import poolsim as ps  # noqa: E402
import qlab  # noqa: E402

G = ps.G


def q(xs, ps_=(10, 25, 50, 75, 90)):
    xs = [x for x in xs if x is not None and x == x]
    if not xs:
        return "n 0"
    return f"n {len(xs)}: " + " ".join(f"p{p} {np.percentile(xs, p):.3g}" for p in ps_) + f" mean {st.mean(xs):.3g}"


def agent_raw(coin):
    """The agent, found from the whole 15 minutes with a loose filter (mechanism only: to calibrate the band)."""
    pts, psol, pbuy, pwal = coin["pts"], coin["psol"], coin["pbuy"], coin["pwal"]
    best = None
    for w in np.unique(pwal):
        m = pwal == w
        n = int(m.sum())
        if n < 8 or not pbuy[m].all():
            continue
        if best is None or n > best[1]:
            best = (w, n)
    if best is None:
        return None
    m = pwal == best[0]
    return pts[m] - coin["g"], psol[m]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=0)
    a = ap.parse_args(argv)
    ds = qlab.days("discovery")
    if a.days:
        ds = ds[:a.days]
    train, test = ps.split_days(ds)
    half = {d: "train" for d in train} | {d: "test" for d in test}
    S = defaultdict(lambda: defaultdict(list))
    n_coins = defaultdict(int)
    for d in ds:
        h = half[d]
        for c in ps.load_day(d):
            n_coins[h] += 1
            r = c["row"]
            cts, cpx = c["cts"], c["cpx"]
            t0 = float(r["seen_ts"])
            t1 = min(float(r["t60"]), t0) + ps.WAIT_S
            seg = (cts >= t0) & (cts <= t1)
            # the curve's end: reached x after the look (within the wait), graduated?, time to g
            for x in (0.85, 0.90, 0.95, 0.97, 0.99):
                hit = np.nonzero(seg & (cpx >= x * G))[0]
                if len(hit):
                    S[h][f"reach{x}"].append(1)
                    S[h][f"grad|{x}"].append(c["g"] is not None)
                    if c["g"] is not None:
                        S[h][f"t_to_g|{x}"].append(c["g"] - cts[hit[0]])
            S[h]["graduated"].append(c["g"] is not None)
            if c["g"] is None:
                continue
            S[h]["has_pool"].append(c.get("pts") is not None)
            if c.get("pts") is None:
                continue
            g = c["g"]
            S[h]["curve_last_x"].append(cpx[-1] / G)
            S[h]["pool_first_dt"].append(c["pts"][0] - g)
            S[h]["pool_first_x"].append(c["ppx"][0] / G)
            S[h]["pool_n"].append(len(c["pts"]))
            ag = agent_raw(c)
            S[h]["agent_raw_found"].append(ag is not None)
            if ag is not None:
                t, sol = ag
                S[h]["agent_n"].append(len(t))
                S[h]["agent_sol_total"].append(float(sol.sum()))
                S[h]["agent_sol_each"] += list(sol)
                S[h]["agent_first"].append(float(t[0]))
                S[h]["agent_last"].append(float(t[-1]))
                if len(t) > 1:
                    S[h]["agent_gap"] += list(np.diff(t))
            idx = ps.agent_index(c)
            S[h]["agent_causal_found"].append(len(idx) > 0)
            for T in (2, 10, 30, 60, 120, 200, 294, 330, 400, 600, 898):
                px = ps.pool_px(c, g + T)
                if px is not None:
                    S[h][f"x@g+{T}"].append(px / G)
    for h in ("train", "test"):
        print(f"===== {h}: {n_coins[h]} universe coins")
        for k, v in S[h].items():
            if isinstance(v[0], (bool, np.bool_)) or k.startswith("reach"):
                print(f"  {k}: {sum(v)}/{len(v)} = {sum(v) / len(v):.3f}" if not k.startswith("reach")
                      else f"  {k}: {len(v)}")
            else:
                print(f"  {k}: {q(v)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
