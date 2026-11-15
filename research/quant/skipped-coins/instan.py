import sys; sys.path.insert(0, '..')
import pandas as pd, numpy as np, qlab
f = pd.read_parquet('cache/instfeat.parquet')
df = pd.read_pickle('cache/coins.pkl').drop_duplicates('mint', keep='last')[['mint', 'day', 'g']]
f = f.merge(df, on='mint')
cost = qlab.costs()
def R(a, b): return qlab.net(f[a].values, f[b].values, cost=cost)
pd.set_option('display.width', 250)
for T, ent in [(2, 'p4'), (10, 'p12'), (30, 'p32'), (60, 'p62')]:
    print(f'--- decide at g+{T}, fill {ent}')
    f['act'] = pd.cut(f[f'n{T}'], [-1, 1, 2, 5, 10, 20, 50, 1e9])
    rows = {}
    for x in ['p32', 'p62', 'p122', 'p302', 'p602', 'p900']:
        if int(x[1:]) <= int(ent[1:]): continue
        f['r'] = R(ent, x)
        rows[x] = f.groupby('act', observed=True).r.agg(['mean', 'median']).round(1).astype(str).agg('/'.join, axis=1)
    rows['count'] = f.groupby('act', observed=True).size()
    print(pd.DataFrame(rows).to_string())
