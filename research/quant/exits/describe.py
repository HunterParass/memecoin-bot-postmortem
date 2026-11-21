"""What the buys' paths look like on discovery (no tuning here): the graduates' pool price at fixed moments by the
hybrid's g+30 call, the never-graduates' curve, and how deep the graduates dipped before graduating."""

from __future__ import annotations

import statistics
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import exitsim as xs  # noqa: E402
import qlab as lab  # noqa: E402


def q(v, ps=(10, 25, 50, 75, 90)):
    return " ".join(f"p{p} {np.percentile(v, p):.2f}" for p in ps) if len(v) else "-"


def main():
    coins = xs.load(lab, lab.days())
    G, cost = lab.G, lab.costs()
    grads = [c for c in coins if c["g"] is not None and c["g"] <= c["entry_ts"] + 7200 and len(c["pts"])]
    never = [c for c in coins if c not in grads]
    print(f"{len(coins)} buys: {len(grads)} graduated while held, {len(never)} sold on the curve")
    moments = (2, 10, 20, 32, 60, 120, 180, 240, 302, 360, 450, 600, 750, 900)
    for label, grp in (("all graduates", grads),
                       ("g+30 >= 1.1G (held)", [c for c in grads if (xs.px_at(c["pts"], c["ppx"], c["g"] + 30) or 0) >= 1.1 * G]),
                       ("g+30 < 1.1G (sold)", [c for c in grads if (xs.px_at(c["pts"], c["ppx"], c["g"] + 30) or 0) < 1.1 * G])):
        print(f"\n{label}: {len(grp)}; net % of a sale filled at g+s (mean / median / share > 0)")
        for s in moments:
            # Nov 21: a fill with no swap within FIRST_SWAP_WAIT_S of it is unpriced now (pool-holes): left out
            fills = [(c, xs.pool_fill_px(lab, c, c["g"] + s)) for c in grp]
            v = [lab.net(c["entry_px"], p, "amm", 0, cost) for c, p in fills if p is not None]
            print(f"  g+{s:<4} mean {statistics.mean(v):+7.2f}  median {statistics.median(v):+7.2f}  "
                  f"up {sum(x > 0 for x in v) / len(v):.0%}")
        hi = [max(c["ppx"][c["pts"] <= c["g"] + 898]) / c["entry_px"] for c in grp]
        print(f"  the pool's high to g+898 over the entry: {q(hi)}; share 2x+ {sum(h >= 2 for h in hi) / len(hi):.1%}")
    # the curve phase
    dips = []
    for c in grads:
        m = (c["cts"] > c["entry_ts"]) & (c["cts"] < c["g"])
        dips.append(c["cpx"][m].min() / c["entry_px"] if m.any() else 1.0)
    dips = np.array(dips)
    print(f"\ngraduates: lowest curve trade before graduation over the entry: {q(dips)}")
    for x in (0.95, 0.9, 0.85, 0.8, 0.7, 0.6, 0.5):
        print(f"  dipped to {x}x or under: {np.mean(dips <= x):.1%}")
    wait = np.array([(c["g"] - c["entry_ts"]) / 60 for c in grads])
    print(f"graduates: minutes from the buy to graduation: {q(wait)}")
    nd, nr = [], []
    for c in never:
        m = c["cts"] > c["entry_ts"]
        nd.append(c["cpx"][m].min() / c["entry_px"] if m.any() else 1.0)
    for c in never:
        r = xs.simulate(lab, c, xs.P())
        if r:
            nr.append(r["ret"])
    nd = np.array(nd)
    print(f"\nnever-graduates ({len(never)}): today's 2 h sale nets mean {statistics.mean(nr):+.2f}, "
          f"median {statistics.median(nr):+.2f}; their lowest trade over the entry: {q(nd)}")
    for x in (0.95, 0.9, 0.85, 0.8, 0.7, 0.6, 0.5):
        print(f"  dipped to {x}x or under: {np.mean(nd <= x):.1%}")
    # time to graduation for those that do, vs the share still alive
    for t in (5, 10, 20, 30, 60, 90):
        gone = np.mean(wait <= t)
        print(f"  graduates graduating within {t} min of the buy: {gone:.0%}")


if __name__ == "__main__":
    main()
