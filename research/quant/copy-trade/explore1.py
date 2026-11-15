"""Exploration 1: smart / dumb wallet counts at each eligible buy's decision_ts vs its real ret (wallet days only)."""
import sys, pickle; sys.path.insert(0,'.'); sys.path.insert(0,'..')
import run, qlab, ct, numpy as np, pandas as pd
CLS = {'a': dict(nmin=3, smart_mlr=0.1, dumb_mlr=-0.5), 'b': dict(nmin=5, smart_mlr=0.2, dumb_mlr=-0.7),
       'c': dict(nmin=10, smart_mlr=0.1, dumb_mlr=-0.5), 'd': dict(nmin=5, smart_mlr=0.0, smart_wr=0.5, dumb_mlr=-1.0)}
WD = set(p.name[4:14] for p in (qlab.DATA/'wallets').glob('day_*.parquet'))
frames = []
for D, rec in run.walk([d for d in qlab.days() if d in WD]):
    for k, cls in CLS.items():
        f = run.coin_features(D, rec, cls); f['cls'] = k; f['nrec'] = len(rec.ev); frames.append(f)
    print(D.day, len(rec.ev), flush=True)
F = pd.concat(frames); F.to_parquet('cache/explore1.parquet')
for k, f in F.groupby('cls'):
    print('==', k, CLS[k], len(f))
    f = f.assign(sh=f.smart / f.nbuy.clip(lower=1), dh=f.dumb / f.nbuy.clip(lower=1), kh=f.known / f.nbuy.clip(lower=1))
    for col in ['smart', 'dumb', 'sh', 'dh', 'kh', 'nbuy', 'smart_sol', 'mlr_mean']:
        q = pd.qcut(f[col].rank(method='first'), 4, labels=False)
        g = f.groupby(q).agg(x=(col, 'mean'), ret=('ret', 'mean'), med=('ret', 'median'), n=('ret', 'size'))
        print(f'  {col:10s}', ' | '.join(f'{r.x:.3g}: {r.ret:+.1f}/{r.med:+.1f}' for r in g.itertuples()))
