"""Walk-forward stress of the top20 finalist's design: rows rebuilt with another opening reserve or more latency,
then the same weekly walk-forward as train.py (train on earlier weeks, fixed 80th-percentile threshold from train)."""
import sys; sys.path.insert(0, '..'); sys.path.insert(0, '.')
import pandas as pd, numpy as np, qlab, lightgbm as lgb, json, finalists as F
label, x0, lat = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
F.X0_SOL = x0; qlab.LATENCY_S = lat
f = pd.concat([F.day_rows(qlab, d) for d in qlab.days('discovery')])
f = f[f.entry_px.notna() & f.exit_px.notna()].copy()
f['y'] = qlab.net(f.entry_px.values, f.exit_px.values); f['week'] = f.day.map(qlab.week_of)
meta = json.load(open('model_meta.json')); feats, P_ = meta['feats'], meta['params']
weeks = sorted(f.week.unique()); out = []
for w in weeks[2:]:
    tr, te = f[f.week < w], f[f.week == w]
    m = lgb.LGBMRegressor(**P_).fit(tr[feats], tr.y.clip(-100, 200))
    out.append(te.assign(pred=m.predict(te[feats]), thr=np.quantile(m.predict(tr[feats]), .8)))
o = pd.concat(out); s = o[o.pred >= o.thr]
print(qlab.report(f'WF top20 stress {label}', [dict(day=d, ret=r) for d, r in zip(s.day, s.y)], tried=72))
