import sys; sys.path.insert(0, '..')
import pandas as pd, numpy as np, qlab, lightgbm as lgb
T = 30
f = pd.read_parquet('cache/instfeat2.parquet').merge(pd.read_parquet('cache/wfeat30.parquet').drop(columns=['tsl30', 'tdt30']), on='mint')
f = f.merge(pd.read_parquet('cache/dumpexit.parquet')[['mint', 'hold', 'watch']], on='mint')
f = f.merge(pd.read_pickle('cache/coins.pkl').drop_duplicates('mint', keep='last')[['mint', 'day', 'g']], on='mint')
f = f[f.n30 > 2].copy(); G = qlab.G
f['week'] = f.day.map(qlab.week_of)
feats = ['tb30', 'ts30', 'ns30', 'bs30']
for t in [2, 5, 10, 20, 30]:
    f[f'lv{t}'] = f[f'a{t}'] / G; f[f'net{t}'] = f[f'b{t}'] - f[f's{t}']; f[f'hr{t}'] = f[f'hi{t}'] / f[f'a{t}']
    feats += [f'n{t}', f'b{t}', f's{t}', f'w{t}', f'big{t}', f'lv{t}', f'net{t}', f'hr{t}']
f['mom'] = f.a30 / f.a2; f['hod'] = pd.to_datetime(f.g, unit='s').dt.hour; feats += ['mom', 'hod']
weeks = sorted(f.week.unique())
for target in ['hold', 'watch']:
    out = []
    for w in weeks[2:]:
        tr, te = f[f.week < w], f[f.week == w]
        m = lgb.LGBMRegressor(n_estimators=200, learning_rate=0.03, num_leaves=15, min_child_samples=100,
                              subsample=0.8, subsample_freq=1, colsample_bytree=0.8, verbose=-1, random_state=1)
        m.fit(tr[feats], tr[target].clip(-100, 200)); out.append(te.assign(pred=m.predict(te[feats])))
    o = pd.concat(out)
    for lab_, s in [('pred>0', o[o.pred > 0]), ('top20%', o[o.pred >= o.groupby('week').pred.transform(lambda x: x.quantile(.8))])]:
        print(target, qlab.report(lab_, [dict(day=d, ret=r) for d, r in zip(s.day, s[target])], tried=70))
