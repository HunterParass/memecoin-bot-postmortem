"""Pool holes, step 1: the census (round 3, pool-holes). Every eligible buy the rule held into graduation (2,345 on
the 48 days, Aug 10 - Oct 6; nothing later is read), with the gaps in its PumpSwap swaps from g to g+330 s on both
clocks (ph_data.py: the dataset's receive stamps and the chain's block times).

For each held graduate and clock: the first swap's offset and the longest gap in g..g+330 (g itself counts as the
start). For each chain-clock hole: the slots on either side (the RPC check's anchors), the pool, and whether the
whole old dataset (every topic: pool swaps, curve trades, wallets) holds any row inside the hole's slots (none: the
collector itself was down).

Writes out/census.csv and prints the counts.
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import ph_data as D  # noqa: E402

lab = D.lab
WIN = 330.0
HOLE_S = 30.0
OUT = HERE / "out"


def gaps(pts, g, end=WIN):
    """(longest gap, its start, its end) among g, the swaps in [g, g+end] and g+end; the first swap's offset."""
    t = pts[(pts >= g) & (pts <= g + end)]
    edges = np.concatenate([[g], t, [g + end]])
    d = np.diff(edges)
    i = int(np.argmax(d))
    first = float(pts[pts >= g][0] - g) if (pts >= g).any() else float("nan")
    return float(d[i]), float(edges[i] - g), float(edges[i + 1] - g), first


def slot_at(t: float) -> int:
    """The first slot whose block time is t or later (the slot map's inverse)."""
    s, tt = D.slot_map()
    return int(s[min(len(s) - 1, int(np.searchsorted(tt, t, "left")))])


def held(coins):
    return [c for c in coins if c["g"] is not None and c["g"] <= c["entry_ts"] + 7200.0]


def all_slots():
    """Every slot the old dataset holds a row in (any topic, any coin), sorted."""
    f = D.CACHE / "all_slots.npy"
    if f.exists():
        return np.load(f)
    c = lab.con(threads=2)
    parts = []
    for sub, extra in (("pools", ""), ("curve", " WHERE kind = 't'"), ("wallets", "")):
        src = ", ".join(f"'{lab.q(p)}'" for p in sorted((lab.DATA / sub).glob("*.parquet")))
        parts.append(c.sql(f"SELECT DISTINCT slot FROM read_parquet([{src}]){extra}").df()["slot"].to_numpy(np.int64))
    u = np.unique(np.concatenate(parts))
    np.save(f, u)
    return u


def main():
    coins = held(D.all_coins())
    u = all_slots()
    rows = []
    for x in coins:
        g = x["g"]
        r = {"mint": x["mint"], "day": x["day"], "g": g, "pool": x["pool"], "ret": x["ret"], "reason": x["reason"],
             "n_900": int(len(x["s_slot"])), "sol_900": float(x["s_sol"].sum())}
        for clock in ("recv", "chain"):
            y = D.on_clock(x, clock)
            mx, a, b, first = gaps(y["pts"], g)
            r.update({f"{clock}_first": first, f"{clock}_hole": mx, f"{clock}_a": a, f"{clock}_b": b})
            if clock == "chain":
                pts, sl, txi_c = y["pts"], y["pslot"], y["ptxi"]
                before = np.where(pts <= g + a)[0]
                after = np.where(pts >= g + b - 1e-6)[0]
                s0 = int(sl[before[-1]]) if len(before) else None
                s1 = int(sl[after[0]]) if len(after) else None
                r["slot_before"], r["slot_after"] = s0, s1
                r["tx_after"] = int(txi_c[after[0]]) if len(after) and txi_c[after[0]] == txi_c[after[0]] else None
                r["slot_g"] = slot_at(g)
                r["slot_330"] = slot_at(g + WIN)
                # the first and last slot the hole spans (g's own slot when the hole starts at g)
                lo = s0 + 1 if s0 is not None else r["slot_g"]
                hi = s1 - 1 if s1 is not None else None
                if lo is not None and hi is not None and hi >= lo:
                    k = int(np.searchsorted(u, lo, "left")), int(np.searchsorted(u, hi, "right"))
                    r["dataset_slots_in_hole"] = k[1] - k[0]
                    r["hole_slots"] = hi - lo + 1
                # receive lag of the swaps in g..g+330 (chain clock): median and max
                m = (y["pts"] >= g) & (y["pts"] <= g + WIN)
                if m.any():
                    lag = np.asarray(x["s_trecv"], float) - np.asarray(x["s_tchain"], float)
                    inwin = (np.asarray(x["s_tchain"]) >= g) & (np.asarray(x["s_tchain"]) <= g + WIN)
                    r["lag_med"] = float(np.median(lag[inwin])) if inwin.any() else np.nan
                    r["lag_max"] = float(lag[inwin].max()) if inwin.any() else np.nan
                    r["copies_late"] = int(((x["s_copies"] > 1) & (x["s_spread"] > 5) & inwin).sum())
        rows.append(r)
    df = pd.DataFrame(rows)
    OUT.mkdir(exist_ok=True)
    df.to_csv(OUT / "census.csv", index=False)
    for clock in ("recv", "chain"):
        print(f"{clock:5s}: held graduates {len(df)}; first swap after g+30: {(df[clock + '_first'] > 30).sum()}; "
              f"none before g+300: {((df[clock + '_first'] > 300) | df[clock + '_first'].isna()).sum()}; a hole over "
              f"30 s in g..g+330: {(df[clock + '_hole'] > HOLE_S).sum()}; over 60 s: "
              f"{(df[clock + '_hole'] > 60).sum()}")
    h = df[df["chain_hole"] > HOLE_S]
    print("chain-clock holes:", len(h), "| with no row of any topic inside (collector down):",
          int((h["dataset_slots_in_hole"] == 0).sum()), "| starting at g:", int((h["chain_a"] == 0).sum()))
    print("receive lag in g..g+330, all held graduates: median of medians", round(df["lag_med"].median(), 2),
          "| coins with a max lag over 10 s:", int((df["lag_max"] > 10).sum()), "| over 30 s:",
          int((df["lag_max"] > 30).sum()))


if __name__ == "__main__":
    main()
