import sys; sys.path.insert(0, '..')
import qlab, pandas as pd, numpy as np
T = 30
c = qlab.con(threads=2, memory_gb=3)
d = c.sql(f"""
WITH s AS (SELECT *, px * x / (x - IF(is_buy, sol, -sol)) AS mc FROM read_parquet('cache/res_instant.parquet')),
wb AS (SELECT mint, wallet, sum(IF(is_buy, sol, 0)) bought FROM s WHERE t <= {T} GROUP BY 1, 2),
top AS (SELECT mint, arg_max(wallet, bought) tw FROM wb GROUP BY 1),
fs AS (SELECT s.mint, min(t) FILTER (WHERE NOT is_buy AND t > {T} AND t <= 300) t_exit FROM s JOIN top ON s.mint = top.mint AND s.wallet = top.tw GROUP BY 1),
px AS (SELECT s.mint, arg_max(mc, k) FILTER (WHERE t <= {T + 2}) pe, arg_max(mc, k) FILTER (WHERE t <= 302) p302,
       arg_max(mc, k) FILTER (WHERE t <= fs.t_exit + 2) pdx, any_value(fs.t_exit) t_exit FROM s JOIN fs USING (mint) GROUP BY 1)
SELECT * FROM px""").df()
d['hold'] = qlab.net(d.pe.values, d.p302.values)
d['watch'] = qlab.net(d.pe.values, np.where(d.t_exit.notna(), d.pdx, d.p302))
f = pd.read_parquet('cache/instfeat2.parquet', columns=['mint', 'n30']).merge(d, on='mint')
f = f[f.n30 > 2]
print('top sells before 300:', f.t_exit.notna().mean().round(3))
print(f[['hold', 'watch']].agg(['mean', 'median']).round(2))
f.to_parquet('cache/dumpexit.parquet')
