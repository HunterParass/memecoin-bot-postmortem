"""x-audit's own reference: today's hybrid on the eligible buys, written from the bot's code (portfolio/exits.py,
strategy/boost.py), not from exits/exitsim.py.

- On the curve: no graduation by entry + 7200 s: sold on the curve, filled at the last curve trade by the decision +
  2 s (the 2 h stop).
- In the pool (graduated while held): at g+30 the last swap at or before then is the price seen (none: the first
  swap up to g+60, judged at its time; none by then: held, "late"). Under 1.1x G: sold, filled at the last swap by
  the decision + 2 s. Else held to the agent-timed sale: the first buyback-agent buy from g+294 (the bot's causal
  rule, boost._agent_buys_causal: 80% of the wallet's gaps 8-16 s), decided on that swap, filled 2 s later; no such
  buy by g+306: sold at g+306 (+2 s).
- Every price is a fill 2 s after its decision, never the triggering swap unless no swap landed in those 2 s (the
  pool's price stands until the next trade).
- unpriced: returns None and the caller counts it.
"""

from __future__ import annotations

import math
import statistics
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import xa_load as L  # noqa: E402

lab = L.lab
LAT = 2.0
G = lab.G
COST = lab.costs()


def last_at(ts, px, t):
    i = int(np.searchsorted(ts, t, side="right")) - 1
    return None if i < 0 else float(px[i])


def agent_buys(c):
    """Times of the swaps the bot's causal rule tags as the agent's (boost._agent_buys_causal)."""
    if "_agent" in c:
        return c["_agent"]
    g = c["g"]
    by: dict = {}
    out = []
    for t, w, b, s in zip(c["pts"], c["pwal"], c["pbuy"], c["psol"]):
        v = by.setdefault(w, [])
        v.append((t, b, s))
        if len(v) < 3 or v[0][0] - g > 20 or not all(x[1] and 0.1 <= x[2] <= 1.5 for x in v):
            continue
        gaps = [bb[0] - aa[0] for aa, bb in zip(v, v[1:])]
        if sum(8 <= x <= 16 for x in gaps) >= 0.8 * len(gaps):
            out.append(float(t))
    c["_agent"] = np.array(out)
    return c["_agent"]


def net(ent, px, venue, extra=0):
    return lab.net(ent, px, venue, extra, COST)


def pool_fill(c, d):
    """The pool price a decision at d gets: the last swap by d + 2 s (None past the data or before any swap)."""
    t = d + LAT
    if t > c["g"] + lab.POOL_AFTER_S:
        return None
    return last_at(c["pts"], c["ppx"], t)


def curve_fill(c, d):
    t = d + LAT
    if c["g"] is not None and t >= c["g"]:
        return None
    if c["t85"] is not None and t > c["t85"] + 245 * 60:
        return None
    return last_at(c["cts"], c["cpx"], t)


def hybrid(c, hold_x=1.1, ref="G", judge_s=30.0, agent=True, sale_s=306.0, time_stop=7200.0):
    """(ret, why, exit_ts) of today's hybrid, or (None, why, None) when it can't be priced."""
    e0, ent, g = c["entry_ts"], c["entry_px"], c["g"]
    if g is None or g > e0 + time_stop:
        d = e0 + time_stop
        p = curve_fill(c, d)
        if p is None:
            return None, "unpriced curve stop", None
        return net(ent, p, "curve"), "time stop", d + LAT
    if not len(c["pts"]):
        return None, "unpriced: no pool swaps", None
    pts, ppx = c["pts"], c["ppx"]
    j = g + judge_s
    seen, at = last_at(pts, ppx, j), j
    if seen is None:
        k = int(np.searchsorted(pts, j, side="right"))
        if k < len(pts) and pts[k] <= j + 30.0:
            seen, at = float(ppx[k]), float(pts[k])
    bar = hold_x * (G if ref == "G" else ent)
    if seen is not None and seen < bar:
        p = pool_fill(c, at)
        if p is None:
            return None, "unpriced hybrid sell", None
        return net(ent, p, "amm"), "hybrid sell", at + LAT
    d = g + sale_s
    if agent:
        a = agent_buys(c)
        a = a[(a >= g + 294.0) & (a < g + 306.0)]
        if len(a):
            d = float(a[0])
    p = pool_fill(c, d)
    if p is None:
        return None, "unpriced sale", None
    return net(ent, p, "amm"), ("held, agent sale" if d < g + sale_s else "held, g+306") + \
        (" (late)" if seen is None else ""), d + LAT


def run(coins, **kw):
    rows, unp = [], []
    for c in coins:
        r, why, xt = hybrid(c, **kw)
        if r is None:
            unp.append((c["mint"], why))
            continue
        rows.append({"mint": c["mint"], "day": c["day"], "ret": r, "why": why, "entry_ts": c["entry_ts"],
                     "exit_ts": xt})
    return rows, unp


if __name__ == "__main__":
    coins = L.all_coins()
    rows, unp = run(coins)
    by = {c["mint"]: c for c in coins}
    gaps = [r["ret"] - by[r["mint"]]["ret"] for r in rows if by[r["mint"]]["ret"] is not None]
    print(f"buys {len(coins)}, priced {len(rows)}, unpriced {len(unp)}: {sorted(set(w for _, w in unp))}")
    print(f"gap to ret: mean {statistics.mean(gaps):+.2f}, median {statistics.median(gaps):+.2f}, within 5 "
          f"{sum(abs(x) <= 5 for x in gaps) / len(gaps):.1%}, within 1 {sum(abs(x) <= 1 for x in gaps) / len(gaps):.1%}")
    print(lab.report("x-audit hybrid (agent sale)", rows, 1))
    print(lab.report("baseline ret", lab.baseline("all"), 1))
    rows2, _ = run(coins, agent=False, sale_s=300.0)
    print(lab.report("x-audit hybrid (flat g+300)", rows2, 1))
    rows3, _ = run(coins, ref="entry")
    print(lab.report("x-audit hybrid, bar 1.1x ENTRY (the round-1 trap)", rows3, 1))
    import collections
    print(collections.Counter(r["why"] for r in rows))
