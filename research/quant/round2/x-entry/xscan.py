"""x-entry: the scan table. For every eligible buy whose look bought it, one row per 5-s scan from the bot's look
(k = 0, today's buy) to 10 minutes after it (k = 120), while the coin is still on its curve and within the rule's
2 h wait from the trigger. Each row: what the bot can see at that scan (xsim.state) and what a buy decided there
would make under today's hybrid (xsim.ret_at; 'missed' when the curve completes before the fill).

An entry before the look is not allowed: the universe is the coins the look bought, so an earlier entry would know
the look's verdict in advance.
"""

from __future__ import annotations

import sys

import numpy as np
import pandas as pd

import xsim

K_MAX = 120
WAIT_S = 7200.0


def build(coins, k_max: int = K_MAX) -> pd.DataFrame:
    rows = []
    for ci, c in enumerate(coins):
        if c["look"] != "bought" or c["look_ts"] is None:
            continue
        p0 = c["look_ts"]
        for k in range(k_max + 1):
            p = p0 + 5.0 * k
            if xsim.completed_by(c, p) or p > c["t60"] + WAIT_S:
                break
            r = xsim.ret_at(c, p)
            st = xsim.state(c, p)
            if not st:
                continue
            row = {"ci": ci, "k": k, "p": p, **st}
            if r == "missed":
                row.update(ret=np.nan, missed=True, priced=True, fill=np.nan)
            elif r is None:
                row.update(ret=np.nan, missed=False, priced=False, fill=np.nan)
            else:
                row.update(ret=r[0], missed=False, priced=True, fill=r[1] / xsim.G)
            rows.append(row)
    return pd.DataFrame(rows)


def coin_table(coins) -> pd.DataFrame:
    out = []
    for ci, c in enumerate(coins):
        out.append({"ci": ci, "mint": c["mint"], "day": c["day"], "look": c["look"], "look_ts": c["look_ts"],
                    "g": c["g"], "grad": c["g"] is not None, "ret": c["ret"], "ret_look": c["ret_look"],
                    "t60": c["t60"], "t85": c["t85"], "X": c["X"],
                    "g_after_look": (c["g"] - c["look_ts"]) if c["g"] is not None and c["look_ts"] else np.nan})
    return pd.DataFrame(out)


if __name__ == "__main__":
    coins = xsim.load(verbose=False)
    print("engine vs exitsim:", xsim.check(coins, 3000), flush=True)
    ct = coin_table(coins)
    ct.to_parquet(xsim.xdata.CACHE / "coin_table.parquet")
    st = build(coins)
    st.to_parquet(xsim.xdata.CACHE / "scans.parquet")
    print(len(ct), "coins,", len(st), "scan rows", file=sys.stderr)
