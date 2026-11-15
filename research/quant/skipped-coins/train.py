"""Builds the training rows through finalists.day_rows (the exam's own code path), checks walk-forward by week, then
fits the frozen model on every discovery day and saves model_t30.txt + model_meta.json."""
import sys, json, time; sys.path.insert(0, '..'); sys.path.insert(0, '.')
from pathlib import Path
import pandas as pd, numpy as np, qlab, lightgbm as lgb
import finalists as F
P = Path('cache/train_rows.parquet')
if not P.exists():
    parts = []
    for d in qlab.days('discovery'):
        t0 = time.time(); r = F.day_rows(qlab, d); parts.append(r); print(d, len(r), f'{time.time()-t0:.0f}s', flush=True)
    pd.concat(parts).to_parquet(P)
f = pd.read_parquet(P)
f = f[f.entry_px.notna() & f.exit_px.notna()].copy()
f['y'] = qlab.net(f.entry_px.values, f.exit_px.values)
f['week'] = f.day.map(qlab.week_of)
feats = ['tb30', 'ts30', 'ns30', 'bs30', 'mom', 'hod'] + [f'{k}{t}' for t in F.FEAT_TS for k in ('n', 'b', 's', 'w', 'big', 'lv', 'net', 'hr')]
print(len(f), 'rows; feats', feats)
P_ = dict(n_estimators=200, learning_rate=0.03, num_leaves=15, min_child_samples=100, subsample=0.8, subsample_freq=1,
          colsample_bytree=0.8, verbose=-1, random_state=1)
weeks = sorted(f.week.unique()); out = []
for w in weeks[2:]:
    tr, te = f[f.week < w], f[f.week == w]
    m = lgb.LGBMRegressor(**P_).fit(tr[feats], tr.y.clip(-100, 200))
    trp = m.predict(tr[feats])
    out.append(te.assign(pred=m.predict(te[feats]), thr20=np.quantile(trp, .8)))
o = pd.concat(out)
TRIED = 72
print('walk-forward (train on earlier weeks, test each later week):')
print(qlab.report('WF instant_pool_top20 (fixed thr from train)', [dict(day=d, ret=r) for d, r in zip(o[o.pred >= o.thr20].day, o[o.pred >= o.thr20].y)], tried=TRIED))
print(qlab.report('WF instant_pool_pos', [dict(day=d, ret=r) for d, r in zip(o[o.pred > 0].day, o[o.pred > 0].y)], tried=TRIED))
print(qlab.report('WF all instant graduates (n30>2)', [dict(day=d, ret=r) for d, r in zip(o.day, o.y)], tried=TRIED))
o.to_parquet('cache/wf_preds.parquet')
m = lgb.LGBMRegressor(**P_).fit(f[feats], f.y.clip(-100, 200))
m.booster_.save_model('model_t30.txt')
pr = m.predict(f[feats])
meta = {'feats': feats, 'thr_top20': float(np.quantile(pr, .8)), 'thr_pos': 0.0, 'params': P_, 'n_train': len(f),
        'target': 'net % g+32 -> g+302, clipped to [-100, 200]', 'trained_on': 'discovery days (before 2026-09-14)'}
Path('model_meta.json').write_text(json.dumps(meta, indent=1))
print('saved; thr_top20', meta['thr_top20'])
