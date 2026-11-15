"""Per instant graduate at decision T: the top buyer's (by SOL bought by T) net SOL and whether it sold by T; and
(outcome, for diagnosis only) whether it sold >= 50 SOL in (T, 302]."""
import sys; sys.path.insert(0, '..')
import qlab
c = qlab.con(threads=2, memory_gb=3)
out = []
for T in (10, 30):
    c.sql(f"""COPY (
    WITH s AS (SELECT * FROM read_parquet('cache/res_instant.parquet')),
    wb AS (SELECT mint, wallet, sum(IF(is_buy, sol, 0)) bought, sum(IF(is_buy, 0, sol)) sold FROM s WHERE t <= {T} GROUP BY 1, 2),
    top AS (SELECT mint, arg_max(wallet, bought) tw, max(bought) tb, arg_max(sold, bought) ts FROM wb GROUP BY 1),
    later AS (SELECT s.mint, sum(IF(NOT is_buy, sol, 0)) top_sold_later, min(IF(NOT is_buy AND sol >= 20, t, NULL)) top_dump_t
              FROM s JOIN top ON s.mint = top.mint AND s.wallet = top.tw WHERE t > {T} AND t <= 302 GROUP BY 1),
    sellers AS (SELECT mint, count(DISTINCT wallet) FILTER (WHERE NOT is_buy) nsellers, max(IF(NOT is_buy, sol, 0)) bigsell FROM s WHERE t <= {T} GROUP BY 1)
    SELECT top.mint, tb AS tb{T}, ts AS ts{T}, nsellers AS ns{T}, bigsell AS bs{T}, coalesce(top_sold_later, 0) AS tsl{T}, top_dump_t AS tdt{T}
    FROM top LEFT JOIN later USING (mint) LEFT JOIN sellers USING (mint)) TO 'cache/wfeat{T}.parquet' (FORMAT parquet)""")
print('ok')
