"""Instant graduates with honest fills: features at decision T (t <= T) and conservative entry/exit prices:
entry fill at T+2 = max(last px, last rebuilt marginal px); exit fill = min(...)."""
import sys; sys.path.insert(0, '..')
import qlab
c = qlab.con(threads=2, memory_gb=3)
R = "(SELECT *, px * x / (x - IF(is_buy, sol, -sol)) AS mc FROM read_parquet('cache/res_instant.parquet'))"
Ts = [2, 5, 10, 20, 30, 60, 120]
X = sorted(set(Ts + [4, 7, 12, 22, 32, 62, 92, 122, 152, 182, 242, 302, 452, 602, 900] + [t + 2 for t in Ts]))
cols = []
for T in Ts:
    w = f"t <= {T}"
    cols += [f"count(*) FILTER (WHERE {w}) AS n{T}", f"coalesce(sum(sol) FILTER (WHERE {w} AND is_buy),0) AS b{T}",
             f"coalesce(sum(sol) FILTER (WHERE {w} AND NOT is_buy),0) AS s{T}",
             f"count(DISTINCT wallet) FILTER (WHERE {w}) AS w{T}", f"max(mc) FILTER (WHERE {w}) AS hi{T}",
             f"coalesce(max(sol) FILTER (WHERE {w}),0) AS big{T}"]
for x in X:
    cols += [f"arg_max(mc, k) FILTER (WHERE t <= {x}) AS a{x}", f"arg_max(mpx, k) FILTER (WHERE t <= {x}) AS m{x}"]
cols += ["arg_min(mpx, k) AS m_first", "count(*) AS n_all", "max(sol) AS big_all"]
c.sql(f"COPY (SELECT mint, {', '.join(cols)} FROM {R} GROUP BY mint) TO 'cache/instfeat2.parquet' (FORMAT parquet)")
print('ok')
