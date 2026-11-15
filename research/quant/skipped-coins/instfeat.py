"""Instant graduates: features from pool swaps up to decision time T (t <= T, t = seconds after g), and the pool price
at later times (last swap at or before). Entry fill = px at T+2."""
import sys; sys.path.insert(0, '..')
import qlab
c = qlab.con(threads=2, memory_gb=2.5)
SW = "read_parquet('cache/swaps_instant.parquet')"
Ts = [2, 5, 10, 20, 30, 60]
X = [4, 7, 12, 22, 32, 62, 92, 122, 182, 242, 302, 452, 602, 900]
cols = []
for T in Ts:
    w = f"t <= {T}"
    cols += [f"count(*) FILTER (WHERE {w}) AS n{T}", f"coalesce(sum(sol) FILTER (WHERE {w} AND is_buy),0) AS b{T}",
             f"coalesce(sum(sol) FILTER (WHERE {w} AND NOT is_buy),0) AS s{T}",
             f"count(DISTINCT wallet) FILTER (WHERE {w}) AS w{T}",
             f"max(px) FILTER (WHERE {w}) AS hi{T}"]
for x in sorted(set(X + Ts)):
    cols.append(f"arg_max(px, t*1e9 + slot*1e3 + tx_index) FILTER (WHERE t <= {x}) AS p{x}")
cols += ["arg_min(px, t*1e9 + slot*1e3 + tx_index) AS p_first", "count(*) AS n_all"]
sql = f"SELECT mint, {', '.join(cols)} FROM {SW} GROUP BY mint"
c.sql(f"COPY ({sql}) TO 'cache/instfeat.parquet' (FORMAT parquet)")
print(c.sql("select count(*) from 'cache/instfeat.parquet'"))
