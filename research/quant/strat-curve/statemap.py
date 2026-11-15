"""Where is the money on the curve after the first 85%? Every look (5 s) of every armed trigger coin on the TUNING
weeks (to Aug 30), with its state (level, dip from the high, time since the first 85%, recent flow, range) and the
result of buying at that look under today's exit (hybrid at graduation, else the 2 h time stop). A rule "buy at the
first look in state S" is then scored per coin. Check weeks only with --check (once, at the end).

  python research/quant/strat-curve/statemap.py [--check]
"""

from __future__ import annotations

import math
import pickle
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import qlab  # noqa: E402
import scurve_sim as sim  # noqa: E402
from scurve_run import TUNE_TO  # noqa: E402

G = sim.G


def coin_looks(c):
    end = min(c.t60 + sim.WAIT_S, c.g if c.grad else math.inf, c.end)
    F = sim.feats(c, c.seen, end)
    if F is None:
        return None
    ok = F.armed & sim.entry_ok(c, F.P, F.px)
    if c.grad:
        ok &= F.P + sim.LAT < c.g
    ok &= F.P + 7200 + sim.LAT <= c.end
    if not ok.any():
        return None
    P = F.P[ok]
    fi = np.searchsorted(c.ts, P + sim.LAT, side="right") - 1
    fill = c.px[np.maximum(fi, 0)]
    si = np.searchsorted(c.ts, P + 7200 + sim.LAT, side="right") - 1
    stop_px = c.px[np.maximum(si, 0)]
    cst = qlab.costs()
    if c.grad:
        h = sim.hybrid_exit(c, sim.Exit())
        if h is None:
            return None
        via_pool = c.g <= P + 7200 + sim.LAT
        R = np.where(via_pool, qlab.net(fill, h[0], "amm", cost=cst), qlab.net(fill, stop_px, "curve", cost=cst))
    else:
        R = qlab.net(fill, stop_px, "curve", cost=cst)
    b30, s30, _ = sim.flows(c, P, 30.0)
    b120, s120, _ = sim.flows(c, P, 120.0)
    mx, mn = sim.rolling_range(c, P, 60.0)
    hi_i = np.searchsorted(c.ts, P - 1, side="right")
    lo_i = np.searchsorted(c.ts, P - 61, side="right")
    race = np.array([sim.race(c, p) for p in P])
    return {"mint": c.mint, "day": c.day, "P": P, "R": R, "x": F.px[ok] / G, "dd": 1 - F.px[ok] / F.hi[ok],
            "age": P - F.t_arm[0], "aseen": P - c.seen, "f30": b30 - s30, "f120": b120 - s120, "b30": b30,
            "n60": hi_i - lo_i, "rng60": np.nan_to_num(mx / mn - 1, nan=0.0), "race": race, "grad": c.grad}


def build(ds, tag):
    p = sim.CACHE / f"statemap_{tag}.pkl"
    if p.exists():
        return pickle.loads(p.read_bytes())
    out = []
    for d in ds:
        for c in sim.load_day(qlab, d):
            r = coin_looks(c)
            if r is not None:
                out.append(r)
        print(d, len(out), file=sys.stderr, flush=True)
    p.write_bytes(pickle.dumps(out))
    return out


def first_rule(looks, cond):
    """Per coin: R at the first look where cond(look arrays) holds (race looks skipped)."""
    res = []
    for L in looks:
        m = cond(L) & ~L["race"]
        k = np.flatnonzero(m)
        if len(k):
            res.append({"day": L["day"], "ret": float(L["R"][k[0]]), "mint": L["mint"]})
    return res


def show(name, rows):
    if not rows:
        print(f"{name:42s} none")
        return
    e = qlab.evaluate(rows, boot=300)
    print(f"{name:42s} n {e['n']:5d} mean {e['mean']:+6.2f} wo1% {e['mean_wo_top1pct']:+6.2f} med {e['median']:+6.2f} "
          f"weeks {e['weeks_up']}/{e['weeks']} lo90 {e['lo90']:+6.2f}")


def main() -> int:
    check = "--check" in sys.argv
    ds = [d for d in qlab.days() if (d >= TUNE_TO) == check]
    looks = build(ds, "check" if check else "tune")
    print(f"{len(looks)} armed coins with a buyable look ({'check' if check else 'tuning'} weeks)")
    show("first armed look (any state)", first_rule(looks, lambda L: np.ones(len(L["P"]), bool)))
    for lo, hi in ((0.85, 0.88), (0.88, 0.91), (0.91, 0.94), (0.94, 0.97), (0.75, 0.85), (0.60, 0.75)):
        show(f"x {lo}-{hi}", first_rule(looks, lambda L, lo=lo, hi=hi: (L["x"] >= lo) & (L["x"] < hi)))
    for a0, a1 in ((0, 30), (30, 120), (120, 600), (600, 1800), (1800, 7200)):
        show(f"age since 85% {a0}-{a1}s", first_rule(looks, lambda L, a0=a0, a1=a1: (L["age"] >= a0) & (L["age"] < a1)))
    for q in ("f30", "f120", "n60", "rng60", "dd", "b30"):
        allv = np.concatenate([L[q] for L in looks])
        cuts = np.quantile(allv, [0.2, 0.4, 0.6, 0.8])
        edges = [-np.inf, *cuts, np.inf]
        for i in range(5):
            show(f"{q} q{i + 1} [{edges[i]:.3g},{edges[i + 1]:.3g})",
                 first_rule(looks, lambda L, q=q, a=edges[i], b=edges[i + 1]: (L[q] >= a) & (L[q] < b)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
