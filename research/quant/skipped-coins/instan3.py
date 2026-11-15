import sys; sys.path.insert(0, '..')
import pandas as pd, numpy as np, qlab
f = pd.read_parquet('cache/instfeat2.parquet')
f = f.merge(pd.read_pickle('cache/coins.pkl').drop_duplicates('mint', keep='last')[['mint', 'day', 'g']], on='mint')
cost = qlab.costs(); G = qlab.G
T = int(sys.argv[1]) if len(sys.argv) > 1 else 10
f['r302'] = qlab.net(f[f'a{T+2}'].values, f['a302'].values, cost=cost)
f['r900'] = qlab.net(f[f'a{T+2}'].values, f['a900'].values, cost=cost)
f['lvl'] = f[f'a{T+2}'] / G
f = f[f[f'n{T}'] > 2]
pd.set_option('display.width', 250)
for col, bins in [('big2', [0, 1, 10, 50, 100, 300, 600, 1e6]), (f'n{T}', [2, 5, 10, 20, 50, 100, 1e9]),
                  ('lvl', [0, 1, 1.5, 2, 3, 5, 10, 20, 1e9]), (f'w{T}', [0, 3, 5, 10, 20, 40, 1e9])]:
    f['bin'] = pd.cut(f[col], bins)
    print(f.groupby('bin', observed=True).agg(n=('r302', 'size'), m302=('r302', 'mean'), md302=('r302', 'median'),
                                              m900=('r900', 'mean'), md900=('r900', 'median')).round(1).to_string())
f['bs'] = (f[f'b{T}'] - f[f's{T}']); f['bin'] = pd.qcut(f.bs, 6, duplicates='drop')
print(f.groupby('bin', observed=True).agg(n=('r302', 'size'), m302=('r302', 'mean'), md302=('r302', 'median')).round(1))
