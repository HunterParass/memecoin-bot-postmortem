"""x-entry: the fixed wait on coins no choice here ever saw. The bot's look bought them and the shadow book traded
them, but they sit outside the eligible set (mostly 00-06 UTC, which the rule skips; and the race cut). Same
engine, same pairing with the look's own buy. Writes out/night.txt.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import xdata
import xpol
import xscan
import xsim

HERE = Path(__file__).resolve().parent
KS = [1, 2, 3, 4, 5, 6, 8, 12, 24]


def main():
    coins = [xsim.prep(c) for c in xdata.load(which="night")]
    ct = xscan.coin_table(coins).set_index("ci")
    ct["week"] = ct["day"].map(xpol.week_of)
    st = xscan.build(coins, k_max=24)
    k0 = st[st["k"] == 0].set_index("ci")
    ct["ref"] = k0["ret"]
    ok = (k0["priced"] & ~k0["missed"]).reindex(ct.index).fillna(False).astype(bool) & ct["ref"].notna()
    ct = ct[ok]
    lines = [f"night/other look-bought coins: {len(ct)} priced at the look, today's buy {ct['ref'].mean():+.2f}% a buy, "
             f"graduated {ct['grad'].mean():.0%}"]
    for k in KS:
        s = st[st["k"] == k].set_index("ci").reindex(ct.index)
        m = s["ret"].notna() & ~s["missed"].fillna(True).astype(bool)
        pol = pd.Series(np.where(m, s["ret"], 0.0), index=ct.index)
        p = xpol.paired(ct, pol)
        lines.append("  " + xpol.fmt(f"wait{k}", p, f", bought {m.mean():.0%}") + "  weeks " +
                     json.dumps(list(p["by_week"].values())))
    txt = "\n".join(lines)
    (HERE / "out" / "night.txt").write_text(txt + "\n")
    print(txt)


if __name__ == "__main__":
    sys.exit(main())
