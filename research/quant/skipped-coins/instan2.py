import sys; sys.path.insert(0, '..')
import pandas as pd, numpy as np, qlab
f = pd.read_parquet('cache/instfeat2.parquet')
f = f.merge(pd.read_pickle('cache/coins.pkl').drop_duplicates('mint', keep='last')[['mint', 'day', 'g']], on='mint')
cost = qlab.costs()
ent = lambda x: f[f"a{x}"]; ex = lambda x: f[f"a{x}"]
pd.set_option('display.width', 250)
for T in [2, 10, 30, 60, 120]:
    print(f'--- decide g+{T}')
    f['act'] = pd.cut(f[f'n{T}'], [-1, 2, 5, 10, 20, 50, 100, 1e9])
    rows = {}
    for x in [32, 62, 122, 182, 302, 602, 900]:
        if x <= T + 2: continue
        f['r'] = qlab.net(ent(T + 2).values, ex(x).values, cost=cost)
        rows[x] = f.groupby('act', observed=True).r.agg(['mean', 'median']).round(1).astype(str).agg('/'.join, axis=1)
    rows['n'] = f.groupby('act', observed=True).size()
    print(pd.DataFrame(rows).to_string())
