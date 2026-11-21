"""H1: how much does a curve rule gain by reading the trades stamped at its own decision second? Curve stamps are
whole seconds, so a trade stamped T landed in [T, T+1); a bot deciding at T has seen only ts <= T-1. On x-hazard's
5-s grid from the entry, a rule that misses a trade by that second decides one step (5 s) later.

Two plain crash rules (sell at the first grid time whose last visible trade is under X x the entry), each read both
ways, filled at the curve 2 s after the decision (or in the pool if the curve completed first), paired with today's
hybrid on the same buys (my own sim)."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import xa_bar as B  # noqa: E402
import xa_sim as S  # noqa: E402

L, lab = S.L, S.lab


def crash_rule(c, x, lag):
    e0, ent, g = c["entry_ts"], c["entry_px"], c["g"]
    end = e0 + 7200.0 if g is None else min(e0 + 7200.0, g)
    cts, cpx = c["cts"], c["cpx"]
    T = e0 + 5.0 * np.arange(1, int((end - e0) // 5) + 1)
    if not len(T):
        return None
    i = np.searchsorted(cts, T - lag, side="right") - 1
    ok = (i >= 0) & (cts[np.maximum(i, 0)] > e0)
    hit = ok & (cpx[np.maximum(i, 0)] < x * ent)
    if not hit.any():
        return None
    d = float(T[int(np.argmax(hit))])
    t = d + S.LAT
    if g is not None and t >= g:
        p = S.pool_fill(c, max(d, g - S.LAT)) if len(c["pts"]) else None
        return None if p is None else S.net(ent, p, "amm")
    p = S.last_at(cts, cpx, t)
    return None if p is None else S.net(ent, p, "curve")


def main():
    coins = L.all_coins()
    ref, _ = S.run(coins)
    rb = {r["mint"]: r for r in ref}
    for x in (0.5, 0.7):
        for lag in (0.0, 1.0):
            rows = []
            fired = 0
            for c in coins:
                if c["mint"] not in rb:
                    continue
                r = crash_rule(c, x, lag)
                if r is None:
                    rows.append(dict(rb[c["mint"]]))
                else:
                    fired += 1
                    rows.append({"mint": c["mint"], "day": c["day"], "ret": r})
            p = B.paired(rows, ref)
            print(f"crash at {x}x the entry, reading ts <= T - {lag:g}: fired {fired}, gain {p['gain']:+.3f} "
                  f"(90% {p['lo']:+.2f} to {p['hi']:+.2f}), folds up {p['folds_up']}/8")


if __name__ == "__main__":
    main()
