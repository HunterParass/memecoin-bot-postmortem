"""The reference against `ret` on all 48 days, by period and kind, and exits/exitsim.py's P() run on the same coins
(my loader's data in exitsim's coin layout), so an agent's exitsim reference can be checked against mine."""

from __future__ import annotations

import collections
import statistics
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "exits"))
import xa_sim as S  # noqa: E402
import exitsim as xs  # noqa: E402

L, lab = S.L, S.lab


def to_xs(c):
    """My coin in exitsim's layout."""
    d = dict(c)
    d["curve_end"] = (c["t85"] + xs.CURVE_AFTER_T85_S) if c["t85"] else None
    if c["g"] is not None and len(c["pts"]):
        fl, sp, ag = xs.agent_flags(c["pts"], c["pwal"], c["pbuy"], c["psol"], c["g"])
        d["pagent"], d["pspent"] = fl, sp
        d["pisagent"] = (c["pwal"] == ag) if ag is not None else np.zeros(len(c["pts"]), bool)
    else:
        d["pagent"] = d["pisagent"] = np.zeros(len(c["pts"]), bool)
        d["pspent"] = np.zeros(len(c["pts"]))
    return d


def stats(g):
    g = [x for x in g if x is not None]
    if not g:
        return "none"
    return (f"n {len(g)}, mean {statistics.mean(g):+.2f}, median {statistics.median(g):+.2f}, within 5 "
            f"{sum(abs(x) <= 5 for x in g) / len(g):.1%}")


if __name__ == "__main__":
    coins = L.all_coins()
    rows, unp = S.run(coins)
    mine = {r["mint"]: r for r in rows}
    by = {c["mint"]: c for c in coins}
    per = collections.defaultdict(list)
    for r in rows:
        c = by[r["mint"]]
        if c["ret"] is None:
            continue
        gap = r["ret"] - c["ret"]
        half = "Aug10-Sep13" if c["day"] < "2026-09-14" else "Sep14-Oct6"
        kind = r["why"].split(" (")[0]
        per[(half, kind)].append(gap)
        per[(half, "all")].append(gap)
        per[("all", kind)].append(gap)
    for k in sorted(per):
        print(k, stats(per[k]))
    # exitsim's P() and its agent-timed variant on the same coins
    xc = [to_xs(c) for c in coins]
    for name, p in (("exitsim P() flat g+300", xs.P()),
                    ("exitsim agent sale 294-306", xs.P(sale_agent=True, agent_from_s=294.0, sale_s=306.0))):
        xr = xs.run(lab, xc, p)
        print(lab.report(name, xr, 1))
        g = [r["ret"] - mine[r["mint"]]["ret"] for r in xr if r["mint"] in mine]
        print("   vs x-audit's hybrid:", stats(g), "| priced", len(xr), "of", len(xc))
    print(lab.report("x-audit hybrid", rows, 1))
    worst = sorted(((r["ret"] - by[r["mint"]]["ret"], r["mint"][:8], r["day"], r["why"], by[r["mint"]]["reason"])
                    for r in rows if by[r["mint"]]["ret"] is not None), key=lambda x: -abs(x[0]))[:12]
    for w in worst:
        print("  worst", round(w[0], 1), w[1:])
    print("unpriced", unp)
