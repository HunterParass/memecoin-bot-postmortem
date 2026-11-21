"""r2-live: what a stale read costs the tape survivors. Helius's getTransactionsForAddress as the bot calls it today
(data/chain_tape.py) asks for `finalized` transactions, which trail `confirmed` by ~32 slots (~13 s): a read at the look
then misses the last ~13 s of trades. Here the survivors are rebuilt on the old history's eligible buys (all 48 days)
with the window ending `lag` s before the decision, and their lift compared with the fresh read's.

    python stale.py        writes out/stale.txt
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import live_parity as L  # noqa: E402

qlab = L.qlab
LAGS = (1.0, 3.0, 6.0, 13.0)


def main() -> list[str]:
    rows = []
    c = qlab.con()
    for d in qlab.all_days():
        co = qlab.day_coins(d)
        b = co[co["eligible"] & co["decision_ts"].notna()]
        if not len(b):
            continue
        tr = qlab.curve(d, mints=list(b["mint"]), c=c)
        by = {m: x.sort_values("ord") for m, x in tr.groupby("mint")}
        for _, r in b.iterrows():
            t = by.get(r["mint"])
            if t is None:
                continue
            D = float(r["decision_ts"])
            ts, isb = t["ts"].to_numpy(float), t["is_buy"].to_numpy(bool)
            x = {"day": d, "ret": r["ret"], "ret_look": r.get("ret_look")}
            for lag in LAGS:
                now = D - lag
                m1 = (ts <= now) & (ts > now - 60)
                x[f"n_{lag:g}"] = int(m1.sum())
                x[f"b_{lag:g}"] = float(isb[m1].mean()) if m1.any() else np.nan
                x[f"s_{lag:g}"] = int(((ts <= now) & (ts > now - 5) & ~isb).sum())
            rows.append(x)
    df = pd.DataFrame(rows)
    out = [f"The old history's eligible buys: {len(df)}; the read ends `lag` s before the decision (1 s is the "
           "survivors' own; 13 s is a finalized read)"]
    base_q = ~((df["n_1"] < 30) | (df["b_1"] > 0.7))
    base_s = ~(df["s_1"] < 0.5)
    for lag in LAGS:
        q = ~((df[f"n_{lag:g}"] < 30) | (df[f"b_{lag:g}"] > 0.7))
        s = ~(df[f"s_{lag:g}"] < 0.5)
        for col in ("ret", "ret_look"):
            out.append(f"  lag {lag:g} s, {col}: " + L.lift_line("quiet/frenzy", L.lift(df, q.to_numpy(), col)))
            out.append(f"  lag {lag:g} s, {col}: " + L.lift_line("no sell in 5 s", L.lift(df, s.to_numpy(), col)))
        out.append("    " + L.skip_agree(~base_q.to_numpy(), ~q.to_numpy(), "quiet/frenzy skips", "fresh", "stale"))
        out.append("    " + L.skip_agree(~base_s.to_numpy(), ~s.to_numpy(), "no-sell-5s skips", "fresh", "stale"))
    return out


if __name__ == "__main__":
    text = "\n".join(main()) + "\n"
    (HERE / "out" / "stale.txt").write_text(text)
    print(text)
