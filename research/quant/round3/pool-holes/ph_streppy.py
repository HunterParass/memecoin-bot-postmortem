"""Pool holes, step 5: the second independent source on the overlap days (round 3, pool-holes).

streppy/solana-pump-open (Hugging Face, MIT, no key) holds PumpSwap's own buy and sell events with the block's time,
slot and transaction index. Its daily files overlap the old data on Oct 5 - 6 only. For every held graduate of those
two days (whole window g..g+330 before Oct 7 00:00 UTC), this counts the successful swaps of 0.001 SOL+ in its pool
on both sides, matched exactly by (slot, transaction index), and the old data's receive lag against streppy's block
time. Remote reads with DuckDB: only the columns needed, only the row groups of the windows' times (the files are
in block-time order), nothing saved. Days other than Oct 5 - 6 are refused. Writes out/streppy.txt.
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import duckdb  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import ph_data as D  # noqa: E402

BASE = ("https://huggingface.co/datasets/streppy/solana-pump-open/resolve/"
        "aa5127447b33879ab8fe6356e0018aa2a08ee27d/daily/")
DAYS = ("2026-10-05", "2026-10-06")
END = 1791331200.0                  # 2026-10-07 00:00 UTC: nothing at or after it is read
WIN = 330.0
OUT = HERE / "out"


def remote(c, day: str, pools: list[str], lo: float, hi: float):
    assert day in DAYS and hi <= END
    ps = ", ".join("'" + p + "'" for p in pools)
    parts = []
    for ev, amt in (("buy", "GREATEST(quote_amount_in, user_quote_amount_in)"), ("sell", "user_quote_amount_out")):
        url = f"{BASE}dt={day}/pumpswap/ev-{ev}_event.parquet"
        parts.append(c.sql(f"""SELECT pool, slot, tx_index, block_time, {amt} / 1e9 AS sol, '{ev}' AS side
                               FROM read_parquet('{url}')
                               WHERE block_time >= {int(lo)} AND block_time <= {int(hi)} AND success
                                 AND pool IN ({ps})""").df())
    return pd.concat(parts)


def main():
    cen = pd.read_csv(OUT / "census.csv")
    coins = {x["mint"]: x for x in D.all_coins() if x["g"] is not None}
    rows = cen[cen["day"].isin(DAYS) & (cen["g"] + WIN < END) & cen["pool"].notna()]
    c = duckdb.connect()
    c.sql("LOAD httpfs; SET threads TO 2;")
    lines = [f"held graduates on Oct 5 - 6 with their window before Oct 7: {len(rows)}"]
    tot = {"streppy": 0, "ours": 0, "both": 0, "streppy_sol": 0.0, "missing_sol": 0.0}
    lags, per = [], []
    for day, g in rows.groupby("day"):
        st = remote(c, day, sorted(set(g["pool"])), g["g"].min(), g["g"].max() + WIN)
        st = st[st["sol"] >= D.lab.MIN_POOL_SOL]
        for r in g.itertuples():
            s = st[(st["pool"] == r.pool) & (st["block_time"] >= r.g) & (st["block_time"] <= r.g + WIN)]
            x = coins[r.mint]
            tc = np.asarray(x["s_tchain"], float)
            k = (tc >= r.g - 1) & (tc <= r.g + WIN + 1)
            ours = {(int(a), int(b)) for a, b in zip(x["s_slot"][k], np.nan_to_num(x["s_txi"][k], nan=-1))}
            theirs = {(int(a), int(b)) for a, b in zip(s["slot"], s["tx_index"])}
            both = ours & theirs
            miss = s[[(int(a), int(b)) not in ours for a, b in zip(s["slot"], s["tx_index"])]]
            tot["streppy"] += len(theirs)
            tot["ours"] += len(ours)
            tot["both"] += len(both)
            tot["streppy_sol"] += float(s["sol"].sum())
            tot["missing_sol"] += float(miss["sol"].sum())
            # the receive lag of our swaps against streppy's block time, swap by swap
            bt = {(int(a), int(b)): float(t) for a, b, t in zip(s["slot"], s["tx_index"], s["block_time"])}
            for a, b, tr in zip(x["s_slot"][k], np.nan_to_num(x["s_txi"][k], nan=-1), x["s_trecv"][k]):
                if (int(a), int(b)) in bt:
                    lags.append(float(tr) - bt[(int(a), int(b))])
            per.append((r.mint[:8], day, len(theirs), len(ours), len(both), round(float(miss["sol"].sum()), 2),
                        round(r.recv_hole, 1), round(r.chain_hole, 1)))
    lines.append(f"swaps of 0.001 SOL+ in g..g+330: streppy {tot['streppy']}, the old data {tot['ours']}, in both "
                 f"{tot['both']} ({tot['both'] / max(1, tot['streppy']):.1%} of streppy's); streppy's SOL "
                 f"{tot['streppy_sol']:.0f}, of it missing from the old data {tot['missing_sol']:.1f}")
    if lags:
        q = np.percentile(lags, [5, 50, 95, 99])
        lines.append(f"the old data's receive stamp minus streppy's block time: 5% {q[0]:+.2f} s, median "
                     f"{q[1]:+.2f} s, 95% {q[2]:+.2f} s, 99% {q[3]:+.2f} s ({len(lags)} swaps)")
    lines.append("coin, day, streppy swaps, old-data swaps, both, SOL missing, receive-clock hole s, chain-clock "
                 "hole s:")
    lines += [f"   {p}" for p in sorted(per, key=lambda p: -p[6])[:12]]
    (OUT / "streppy.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
