import sys; sys.path.insert(0, '..')
import pandas as pd, numpy as np, qlab, lightgbm as lgb
f = pd.read_parquet('cache/instfeat2.parquet')
f = f.merge(pd.read_pickle('cache/coins.pkl').drop_duplicates('mint', keep='last')[['mint', 'day', 'g']], on='mint')
cost = qlab.costs(); G = qlab.G
T = int(sys.argv[1]); X = int(sys.argv[2])
f = f[f[f'n{T}'] > 2].copy()
e = f[f'a{T+2}']
f['y'] = qlab.net(e.values, f[f'a{X}'].values, cost=cost)
f['week'] = f.day.map(qlab.week_of)
feats = []
for t in [2, 5, 10, 20, 30, 60, 120]:
    if t > T: break
    f[f'lv{t}'] = f[f'a{t}'] / G; f[f'net{t}'] = f[f'b{t}'] - f[f's{t}']; f[f'hr{t}'] = f[f'hi{t}'] / f[f'a{t}']
    feats += [f'n{t}', f'b{t}', f's{t}', f'w{t}', f'big{t}', f'lv{t}', f'net{t}', f'hr{t}']
f['mom'] = f[f'a{T}'] / f['a2']; f['hod'] = pd.to_datetime(f.g, unit='s').dt.hour
feats += ['mom', 'hod']
weeks = sorted(f.week.unique()); out = []
for w in weeks[2:]:
    tr, te = f[f.week < w], f[f.week == w]
    m = lgb.LGBMRegressor(n_estimators=200, learning_rate=0.03, num_leaves=15, min_child_samples=100,
                          subsample=0.8, subsample_freq=1, colsample_bytree=0.8, verbose=-1)
    m.fit(tr[feats], tr.y.clip(-100, 200))
    te = te.assign(pred=m.predict(te[feats])); out.append(te)
o = pd.concat(out)
for q in [0.5, 0.8, 0.9, 0.95]:
    s = o[o.pred >= o.groupby('week').pred.transform(lambda x: x.quantile(q))]
    print(f'T{T} X{X} top{1-q:.0%}', qlab.report('x', [dict(day=d, ret=r) for d, r in zip(s.day, s.y)]))
print('all', round(o.y.mean(), 2), 'pred>0', qlab.report('p>0', [dict(day=d, ret=r) for d, r in zip(o[o.pred>0].day, o[o.pred>0].y)]))
# sensitivity: strictly conservative fills for the pred>0 picks (entry max(px,mpx) at T+2, exit min(px,mpx))
raw = pd.read_parquet('cache/instfeat2.parquet', columns=['mint']).merge(
    __import__('duckdb').sql(f"""SELECT mint, arg_max(px, k) FILTER (WHERE t <= {T+2}) pe, arg_max(mpx, k) FILTER (WHERE t <= {T+2}) me,
       arg_max(px, k) FILTER (WHERE t <= {X}) px_, arg_max(mpx, k) FILTER (WHERE t <= {X}) mx,
       arg_max(sol, k) FILTER (WHERE t <= {X}) lastsol FROM 'cache/res_instant.parquet' GROUP BY 1""").df(), on='mint')
p = o[o.pred > 0].merge(raw, on='mint')
p['yc'] = qlab.net(np.fmax(p.pe, p.me).values, np.fmin(p.px_, p.mx).values, cost=cost)
print('exit used mpx (last swap >=1 SOL):', (p.lastsol >= 1).mean().round(3))
print(qlab.report('pred>0 strict fills', [dict(day=d, ret=r) for d, r in zip(p.day, p.yc)]))
print('max concurrent per day (hold g+12..g+302):', o[o.pred > 0].groupby('day').g.apply(lambda s: max(((s >= x) & (s < x + 290)).sum() for x in s)).max())
