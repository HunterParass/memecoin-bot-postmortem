"""Stage 0: what the base rule's trades look like on the CHOOSE weeks only (Aug 10-30): the fill against the
trigger, and each tape feature in buckets. Nothing here reads Aug 31 on."""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import data  # noqa: E402
import lc  # noqa: E402

coins = [c for c in data.load() if c["day"] <= data.CHOOSE_TO]
rows = lc.run(coins, lc.params(), feats=True)
print(len(rows), "choose trades, mean", round(lc.mean(rows), 2), "w/o top1%", round(lc.wo_top(rows), 2))


def bucket(name, key, edges):
    v = np.array([key(r) for r in rows], float)
    ret = np.array([r["ret"] for r in rows])
    print(f"\n{name}")
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (v >= lo) & (v < hi)
        if m.sum():
            s = np.sort(ret[m])
            trim = s[:max(1, len(s) - len(s) // 100)].mean()
            print(f"  [{lo:g}, {hi:g}): n {m.sum():4d}  mean {ret[m].mean():+6.2f}  w/o top1% {trim:+6.2f}  median {np.median(ret[m]):+6.2f}"
                  f"  grad {np.mean([r['grad'] for r, k in zip(rows, m) if k]):.2f}")


INF = float("inf")
bucket("fill / trigger price", lambda r: r["x_in"] / r["f"]["trig_x"], [0, 0.8, 0.9, 0.95, 0.98, 0.995, 1.0001, 1.02])
bucket("fill / graduation price", lambda r: r["x_in"], [0, 0.85, 0.9, 0.95, 0.98, 0.99, 1.0, 1.02])
bucket("trigger / graduation price", lambda r: r["f"]["trig_x"], [0.99, 0.993, 0.996, 0.999, 1.02])
bucket("sells in the last 5 s", lambda r: r["f"]["sells5"], [0, 1, 2, 4, INF])
bucket("sells in the last 15 s", lambda r: r["f"]["sells15"], [0, 1, 2, 4, 8, INF])
bucket("trades in the last 5 s", lambda r: r["f"]["n5"], [1, 2, 4, 8, 16, INF])
bucket("trades in the last 60 s", lambda r: r["f"]["n60"], [1, 5, 10, 20, 40, 80, INF])
bucket("buy share in the last 60 s", lambda r: r["f"]["buyshare60"], [0, 0.5, 0.6, 0.7, 0.8, 0.9, 1.01])
bucket("buy SOL in the last 60 s", lambda r: r["f"]["buysol60"], [0, 2, 5, 10, 20, 40, INF])
bucket("net SOL in the last 60 s", lambda r: r["f"]["net60"], [-INF, 0, 2, 5, 10, 20, INF])
bucket("s from 85% to the decision", lambda r: r["f"]["climb85_s"], [0, 5, 15, 60, 300, 1800, INF])
bucket("trigger trade SOL", lambda r: r["f"]["trig_sol"], [0, 0.05, 0.3, 1, 3, INF])
bucket("trigger trade is a buy", lambda r: r["f"]["trig_buy"], [0, 1, 2])
bucket("price before the trigger / graduation", lambda r: r["f"]["prev_x"], [0, 0.85, 0.9, 0.95, 0.98, 0.99, 1.02])
bucket("s since first seen", lambda r: r["f"]["since_seen"], [0, 30, 120, 600, 1800, INF])
bucket("coin age s", lambda r: r["f"]["age_s"], [0, 300, 900, 3600, 4 * 3600, INF])
bucket("past97 at first look", lambda r: r["f"]["past97"], [0, 1, 2])
bucket("under15 at first look", lambda r: r["f"]["under15"], [0, 1, 2])
bucket("s from the fill to graduation", lambda r: r["wait_g"] if r["wait_g"] == r["wait_g"] else 1e9, [0, 2, 5, 15, 60, 300, 7200, INF])
