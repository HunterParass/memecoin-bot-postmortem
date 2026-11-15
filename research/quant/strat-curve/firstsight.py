"""First sight of 85% (no 15 s look) split by the climb's shape: buys in the last 30 s, the biggest buy's share of
them, the biggest buy. TUNING weeks only (statemap's looks), to see whether a shape-aware first-sight buy catches the
fast graduators the 15 s look misses without the spike-and-crash coins.

  python research/quant/strat-curve/firstsight.py
"""

from __future__ import annotations

import pickle
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import qlab  # noqa: E402
import scurve_sim as sim  # noqa: E402
from statemap import show  # noqa: E402


def main() -> int:
    L = pickle.loads((sim.CACHE / "statemap_tune.pkl").read_bytes())
    byday: dict = {}
    for lk in L:
        byday.setdefault(lk["day"], {})[lk["mint"]] = lk
    rows = []
    for d, ls in byday.items():
        for c in sim.load_day(qlab, d):
            lk = ls.get(c.mint)
            if lk is None:
                continue
            k = np.flatnonzero(~lk["race"])
            if not len(k) or lk["age"][k[0]] > 10:
                continue
            p = lk["P"][k[0]]
            w = (c.ts <= p - 1) & (c.ts > p - 31)
            bs = c.sol[w & c.buy]
            rows.append({"day": d, "ret": float(lk["R"][k[0]]), "mint": c.mint, "nb": len(bs),
                         "mx": bs.max() if len(bs) else 0.0,
                         "share": bs.max() / bs.sum() if len(bs) and bs.sum() > 0 else 1.0, "grad": c.grad})
    print(len(rows), "first-sight looks (tuning weeks)")

    def sh(n, f):
        r = [x for x in rows if f(x)]
        show(n + (f" pg {np.mean([x['grad'] for x in r]):.2f}" if r else ""), r)

    sh("first sight all", lambda x: True)
    for a, b in ((0, 3), (3, 8), (8, 20), (20, 999)):
        sh(f"nb30 {a}-{b}", lambda x, a=a, b=b: a <= x["nb"] < b)
    for a, b in ((0, 0.2), (0.2, 0.4), (0.4, 0.7), (0.7, 1.01)):
        sh(f"share {a}-{b}", lambda x, a=a, b=b: a <= x["share"] < b)
    for a, b in ((0, 1), (1, 3), (3, 6), (6, 99)):
        sh(f"maxbuy {a}-{b}", lambda x, a=a, b=b: a <= x["mx"] < b)
    # two combinations (an organic climb: some activity, no giant buy)
    sh("nb30 8-20 & maxbuy 1-3", lambda x: 8 <= x["nb"] < 20 and 1 <= x["mx"] < 3)
    sh("share 0.2-0.7 & maxbuy 1-3", lambda x: 0.2 <= x["share"] < 0.7 and 1 <= x["mx"] < 3)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
