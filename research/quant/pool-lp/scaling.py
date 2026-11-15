"""How the other families scale with size (0.07 to 1 SOL; our own impact replayed through the other swaps):
today's hybrid on the rebuilt pool, the ladder into the agent's buys, a resting sell at 2x the entry, the deepest
dip buy and the LP. Reported, not chosen from.

  python scaling.py
"""

from __future__ import annotations

import mm
import qlab
import strategies as st
from grid import eligible

SIZES = (0.07, 0.25, 1.0)


def main():
    cases = {}
    for s in SIZES:
        cases[f"boost hyb @{s:g}"] = lambda cs, d, s=s: st.boost_exit(cs, d, eligible(d), "hyb", size=s)
        cases[f"boost agent n5 @{s:g}"] = lambda cs, d, s=s: st.boost_exit(cs, d, eligible(d), "agent", size=s, n=5)
        cases[f"boost limit 2 @{s:g}"] = lambda cs, d, s=s: st.boost_exit(cs, d, eligible(d), "limit", size=s,
                                                                           levels=(2.0,))
        cases[f"dip d0.40 m4 @{s:g}"] = lambda cs, d, s=s: st.dip_buy(cs, d, 0.40, m_exit=4, size=s)
        cases[f"lp t30-300 @{s:g}"] = lambda cs, d, s=s: st.lp(cs, d, 30, 300, size=s)
    rows = {k: [] for k in cases}
    for d in qlab.days("discovery"):
        cs = mm.load(d)
        for k, fn in cases.items():
            rows[k] += fn(cs, d)
    for k, r in rows.items():
        print(qlab.report(k, r, 1), f"| at most {mm.most_open(r)} open", flush=True)


if __name__ == "__main__":
    main()
