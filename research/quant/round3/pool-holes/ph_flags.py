"""Pool holes, step 4: qlab's new hole flag on the 48 days, checked against the census and the RPC sample.

qlab.coins('all', with_pool_flags=True) for the held graduates (the same 2,345 as ph_census.py): how many holes,
how many in a dark feed (missing data) or cut by the files' window, by day and hour; and for every window the RPC
read, the flag against what the chain showed. Writes out/flags.txt (also printed).
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

os.environ.setdefault("QLAB_HOLDOUT_FROM", "2099-12-31")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
import pandas as pd  # noqa: E402
import qlab as lab  # noqa: E402

OUT = HERE / "out"
LINES: list[str] = []


def say(s=""):
    print(s, flush=True)
    LINES.append(s)


def main():
    t0 = time.time()
    df = lab.coins("all")
    df = df[df["eligible"]]
    df = df.merge(lab.pool_flags(df[df["g"].notna()].drop_duplicates("mint")), on="mint", how="left")
    say(f"qlab.pool_flags on the {len(df)} eligible buys: {time.time() - t0:.0f} s")
    e = df[df["eligible"] & df["g"].notna() & (df["g"] <= df["entry_ts"] + 7200)].copy()
    for k in ("pool_hole", "pool_hole_dark", "pool_cut"):
        e[k] = e[k].astype(bool)
    h = e[e["pool_hole"]]
    say(f"held graduates {len(e)}; a 30 s+ gap in g..g+330 on the chain clock: {len(h)}; dark feed (missing): "
        f"{int(h['pool_hole_dark'].sum())}; cut by the files' window: {int(e['pool_cut'].sum())}; live feed "
        f"(quiet pool, not cut): {int((~h['pool_hole_dark'] & ~h['pool_cut']).sum())}")
    say(f"first swap after g+30: {int((e['pool_first_s'] > 30).sum())}; receive lag over 10 s / 30 s / 300 s: "
        f"{int((e['pool_lag_s'] > 10).sum())} / {int((e['pool_lag_s'] > 30).sum())} / "
        f"{int((e['pool_lag_s'] > 300).sum())}")
    cen = pd.read_csv(OUT / "census.csv").set_index("mint")
    m = e.set_index("mint").join(cen[["chain_hole"]], how="inner")
    say(f"agrees with ph_census.py's chain-clock holes on {int(((m['chain_hole'] > 30) == m['pool_hole']).sum())} "
        f"of {len(m)}")
    dark = h[h["pool_hole_dark"]]
    say("dark holes by day: " + ", ".join(f"{d} {n}" for d, n in dark.groupby("day").size().items()))
    hrs = pd.to_datetime(dark["g"], unit="s", utc=True).dt.hour
    say("dark holes by UTC hour: " + ", ".join(f"{k:02d}h {v}" for k, v in hrs.value_counts().sort_index().items()))
    say(f"where the dark gap starts (s after g): median {dark['pool_hole_from_s'].median():.0f}; at g itself: "
        f"{int((dark['pool_hole_from_s'] == 0).sum())}; length median {dark['pool_hole_s'].median():.0f} s, max "
        f"{dark['pool_hole_s'].max():.0f} s")
    f = OUT / "rpc_windows.csv"
    if f.exists():
        r = pd.read_csv(f)
        r = r[~r["group"].isin(["receive-only", "control"])].merge(
            e[["mint", "pool_hole_dark", "pool_cut", "pool_hole_pulse"]], on="mint", how="left")
        r["missing"] = r["chain_swaps_read"] > 0
        say("RPC windows (chain holes): the flag against the chain")
        for (dk, cut), g in r.groupby(["pool_hole_dark", "pool_cut"]):
            say(f"   dark {dk}, cut {cut}: {len(g)} windows, {int(g['missing'].sum())} with real swaps the data "
                f"lacks (~{g['chain_swaps_est'].sum():.0f} swaps, ~{g['chain_sol_est'].sum():.0f} SOL)")
        for x in r.sort_values(["pool_hole_dark", "pool_hole_pulse"]).itertuples():
            say(f"   {x.mint[:8]} {x.day} {x.group:14s} g+{x.t0_off:.0f}..{x.t1_off:.0f} pulse {x.pool_hole_pulse:.2f} "
                f"dark {x.pool_hole_dark} cut {x.pool_cut}: chain ~{x.chain_swaps_est:.0f} swaps, "
                f"{x.chain_sol_est:.1f} SOL (ok txs {x.pool_txs_ok})")
    (OUT / "flags.txt").write_text("\n".join(LINES) + "\n")
    cols = ["mint", "day", "pool_first_s", "pool_hole_s", "pool_hole_from_s", "pool_lag_s", "pool_hole",
            "pool_hole_pulse", "pool_hole_dark", "pool_cut"]
    e[cols].to_csv(OUT / "flags.csv", index=False)


if __name__ == "__main__":
    main()
