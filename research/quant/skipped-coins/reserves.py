"""Rebuild each PumpSwap pool's reserves from its swaps (constant product), to price fills at the pool's marginal price
after the last swap instead of that swap's average price (which, after a huge buy, is far below the real price).
x0 = opening SOL reserve (fit below); y0 from the first swap. Writes mpx (marginal price after each swap)."""
import sys; sys.path.insert(0, '..')
import qlab
X0 = float(sys.argv[2]) if len(sys.argv) > 2 else 85.0
src = sys.argv[1]
c = qlab.con(threads=2, memory_gb=3)
c.sql(f"""
COPY (
WITH s AS (SELECT *, sol / px AS tok, row_number() OVER (PARTITION BY mint ORDER BY t, slot, tx_index) AS k
           FROM read_parquet('cache/swaps_{src}.parquet')),
f AS (SELECT mint, ({X0} + IF(is_buy, sol, -sol)) / px AS y0 FROM s WHERE k = 1),
r AS (SELECT s.*, {X0} + sum(IF(is_buy, sol, -sol)) OVER w AS x, f.y0 - sum(IF(is_buy, tok, -tok)) OVER w AS y
      FROM s JOIN f USING (mint)
      WINDOW w AS (PARTITION BY mint ORDER BY k ROWS UNBOUNDED PRECEDING))
SELECT mint, t, k, is_buy, sol, px, wallet, x, y, x / y AS mpx,
       lag(x / y) OVER (PARTITION BY mint ORDER BY k) AS mpx_before FROM r
) TO 'cache/res_{src}.parquet' (FORMAT parquet)""")
G = qlab.G
print(c.sql(f"""SELECT count(*) n, median(px / mpx_before) med, quantile_cont(px / mpx_before, 0.1) q10,
                quantile_cont(px / mpx_before, 0.9) q90, avg((x < 0 OR y < 0)::int) neg
                FROM 'cache/res_{src}.parquet' WHERE sol < 0.3 AND k > 1"""))
print(c.sql(f"""SELECT is_buy, median(px / mpx_before) med FROM 'cache/res_{src}.parquet' WHERE sol < 0.3 AND k > 1 GROUP BY 1"""))
print(c.sql(f"""SELECT (k > 200) late, median(px / mpx_before) med, quantile_cont(px / mpx_before, 0.1) q10,
                quantile_cont(px / mpx_before, 0.9) q90 FROM 'cache/res_{src}.parquet' WHERE sol < 0.3 AND k > 1 GROUP BY 1"""))
