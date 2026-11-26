"""Is every curve trade there? The reserve-link test on Slinky21/Pumpfun_Memecoin_Corpus (round 4, Nov 26).

pump.fun's curve moves its virtual SOL by exactly each trade's SOL: a buy adds `sol_amount`, a sale takes it away
(fees are paid beside the curve). So in a complete record of a coin, every trade's state BEFORE it (its virtual SOL
after, minus its own move) is some other trade's state AFTER it, or the curve's opening 30 SOL. A missing trade
breaks one link; the order the rows arrived in doesn't matter. The share of linked trades is the record's
completeness, coin by coin, with no outside source. (Calibrated in SOURCES.md against the chain's own transaction
lists on Jul 13-14.) Mayhem curves are left out: their program moves the virtual SOL between trades.

Reads only the columns it needs (mint, event_time, is_buy, sol_amount, v_sol_bonding_curve, curve_pct_depleted),
local files or the dataset's URLs (DuckDB reads only those column chunks). Writes one row a coin.

  python -I corpus_links.py --tokens DIR/tokens.parquet --out coins.parquet FILE_OR_URL [...]
"""

from __future__ import annotations

import argparse
import sys
import time

import duckdb

OPEN_VSOL = 30_000_000_000          # a standard curve's opening virtual SOL, in lamports


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--tokens", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--db", default=None, help="a scratch DuckDB file (default: in memory)")
    ap.add_argument("--min-pct", type=float, default=60.0, help="coins whose curve reached this share")
    a = ap.parse_args()
    c = duckdb.connect(a.db or ":memory:")
    c.execute("SET threads TO 1")
    c.execute("SET memory_limit = '800MB'")
    c.execute("SET preserve_insertion_order = false")
    if any(f.startswith("http") for f in a.files):
        c.execute("LOAD httpfs")
    c.execute(f"""CREATE OR REPLACE TABLE k AS SELECT mint, is_mayhem_mode AS mayhem, detected_at,
                  graduated_at FROM read_parquet('{a.tokens}')""")
    c.execute("""CREATE OR REPLACE TABLE r (mint VARCHAR, ts DOUBLE, post BIGINT, pre BIGINT, pct DOUBLE,
                 nullsol BOOLEAN)""")
    for f in a.files:
        t = time.time()
        c.execute(f"""INSERT INTO r
            SELECT mint, epoch(event_time), CAST(v_sol_bonding_curve AS BIGINT),
                   CAST(v_sol_bonding_curve AS BIGINT)
                     - CASE WHEN is_buy THEN 1 ELSE -1 END * CAST(round(sol_amount * 1e9) AS BIGINT),
                   curve_pct_depleted, sol_amount IS NULL
            FROM read_parquet('{f}')""")
        print(f"read {f.rsplit('/', 1)[-1]} in {time.time() - t:.0f} s", file=sys.stderr, flush=True)
    c.execute(f"""CREATE OR REPLACE TABLE pick AS
        SELECT r.mint FROM r JOIN k USING (mint) WHERE NOT k.mayhem GROUP BY r.mint
        HAVING max(r.pct) >= {a.min_pct}""")
    c.execute("""CREATE OR REPLACE TABLE rr AS SELECT r.* FROM r JOIN pick USING (mint)""")
    # a trade is linked when its "before" is another trade's "after" (or the opening state); each "after" is used
    # once at most (two trades can't both follow the same state), so the links are counted by value
    c.execute(f"""CREATE OR REPLACE TABLE coin AS
        WITH pre AS (SELECT mint, pre AS v, count(*) n FROM rr WHERE NOT nullsol GROUP BY 1, 2),
             post AS (SELECT mint, post AS v, count(*) n FROM rr GROUP BY 1, 2),
             linked AS (SELECT pre.mint, sum(least(pre.n, coalesce(post.n, 0) + CASE WHEN pre.v = {OPEN_VSOL}
                                                                                THEN 1 ELSE 0 END)) l
                        FROM pre LEFT JOIN post ON pre.mint = post.mint AND pre.v = post.v GROUP BY 1),
             agg AS (SELECT mint, count(*) n, sum(nullsol::INT) n_null, min(ts) t0, max(ts) t1, max(pct) pmax,
                            min(ts) FILTER (WHERE pct >= 85) t85, max(ts) FILTER (WHERE pct >= 100) t100,
                            count(*) FILTER (WHERE pct >= 85) n85
                     FROM rr GROUP BY 1)
        SELECT agg.*, coalesce(linked.l, 0) linked, k.detected_at, k.graduated_at
        FROM agg LEFT JOIN linked USING (mint) JOIN k USING (mint)""")
    c.execute(f"COPY coin TO '{a.out}' (FORMAT parquet)")
    tot = c.execute("""SELECT count(*), sum(n), sum(n - n_null), sum(linked),
                       sum(CASE WHEN linked >= 0.99 * (n - n_null) THEN 1 ELSE 0 END) FROM coin""").fetchall()[0]
    print(f"coins {tot[0]}  trades {tot[1]}  with SOL {tot[2]}  linked {tot[3]} ({tot[3] / max(1, tot[2]):.4f})  "
          f"coins 99%+ linked {tot[4]} ({tot[4] / max(1, tot[0]):.3f})")


if __name__ == "__main__":
    main()
