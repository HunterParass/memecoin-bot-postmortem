"""Old-history volumes for the free-feed costing: rows a day, counts only (round 3, free-feed).

Reads the old history (Aug 10 - Oct 6 2026, before the blind) at QLAB_DATA. Selects no price column, computes no
return or outcome: only how many trades, wallets, (wallet, coin) pairs and pool swaps a stream-fed recorder would
have stored a day.

  python research/quant/round3/free-feed/ff_oldrates.py
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[4]
# as qlab finds it: QLAB_DATA, else the data repo next to this one (from a worktree, next to the main checkout)
DATA = Path(os.environ.get("QLAB_DATA") or next(
    (p for p in (ROOT.parent / "ClaudeBot-data", *[q / "ClaudeBot-data" for q in ROOT.parents[2:4]]) if p.exists()),
    ROOT.parent / "ClaudeBot-data"))
OUT = Path(__file__).resolve().parent / "out" / "oldrates.json"
WINDOW_S = 330       # B's buyback window, g..g+330 s


def main() -> None:
    con = duckdb.connect()
    con.execute("SET threads=2")
    con.execute("SET memory_limit='3GB'")
    con.execute("SET preserve_insertion_order=false")
    w = str(DATA / "wallets" / "day_*.parquet")
    p = str(DATA / "pools" / "*.parquet")
    c = str(DATA / "curve" / "day_*.parquet")
    res: dict = {}

    # A's registry input: every curve trade of each trigger coin up to 1 h after its trigger, with the wallet
    by_day = con.execute(f"""
        SELECT regexp_extract(filename, 'day_([0-9-]+)', 1) AS day, count(*) AS trades,
               count(DISTINCT mint) AS coins, count(DISTINCT wallet) AS wallets,
               count(DISTINCT wallet || mint) AS wallet_coin
        FROM read_parquet('{w}', filename=true) GROUP BY 1 ORDER BY 1""").fetchall()
    days = len(by_day)
    res["wallets"] = {
        "days": days,
        "trades_per_day": round(sum(r[1] for r in by_day) / days),
        "coins_per_day": round(sum(r[2] for r in by_day) / days),
        "wallets_per_day": round(sum(r[3] for r in by_day) / days),
        "wallet_coin_rows_per_day": round(sum(r[4] for r in by_day) / days),
        "wallet_coin_rows_total": sum(r[4] for r in by_day),
        "trades_per_day_min_max": [min(r[1] for r in by_day), max(r[1] for r in by_day)],
    }

    # E120's tapes: the curve pass's trades of each trigger coin (15 min before the trigger onward)
    cur = con.execute(f"""
        SELECT count(*) FILTER (WHERE kind = 'c'), count(*) FILTER (WHERE kind = 't'),
               count(DISTINCT regexp_extract(filename, 'day_([0-9-]+)', 1))
        FROM read_parquet('{c}', filename=true)""").fetchone()
    res["curve"] = {"trigger_coins_per_day": round(cur[0] / cur[2]), "tape_rows_per_day": round(cur[1] / cur[2])}

    # B's farmer facts: each graduated trigger coin's pool swaps in its first 330 s (from its first swap; the slot
    # length changed from ~0.42 s in August to ~0.27 s by late September, so the time stamps, not the slots)
    pools = con.execute(f"""
        WITH s AS (SELECT mint, ts, is_buy, wallet, min(ts) OVER (PARTITION BY mint) AS t0
                   FROM read_parquet('{p}'))
        SELECT count(DISTINCT mint), count(*),
               count(*) FILTER (WHERE ts <= t0 + {WINDOW_S}),
               count(DISTINCT CASE WHEN ts <= t0 + {WINDOW_S} AND NOT is_buy THEN wallet || mint END)
        FROM s""").fetchone()
    pool_files_days = con.execute(f"""
        SELECT count(DISTINCT substr(regexp_extract(filename, 'swap_([0-9]{{8}})', 1), 1, 8))
        FROM read_parquet('{p}', filename=true)""").fetchone()[0]
    res["pools"] = {
        "graduates": pools[0], "days_with_files": pool_files_days,
        "graduates_per_day": round(pools[0] / max(1, pool_files_days)),
        "swaps_0_15min_per_graduate": round(pools[1] / max(1, pools[0])),
        "swaps_first_330s_per_graduate": round(pools[2] / max(1, pools[0])),
        "seller_coin_rows_first_330s_per_graduate": round(pools[3] / max(1, pools[0]), 1),
    }
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
