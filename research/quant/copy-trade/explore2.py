"""Exploration 2: the copy rule (entry when the k-th smart wallet has bought, never before seen_ts; bot's exit,
time stop at t60+59 min) on the wallet days, over record kinds x smart cuts x k."""
import sys, itertools, json; sys.path.insert(0,'.'); sys.path.insert(0,'..')
import qlab, ct, run, numpy as np, pandas as pd
from prep import Cached
WD = sorted(set(p.name[4:14] for p in (qlab.DATA/'wallets').glob('day_*.parquet')) & set(qlab.days()))
SM = {'s10_03': dict(nmin=10, smart_mlr=0.3), 's5_05': dict(nmin=5, smart_mlr=0.5), 's20_02': dict(nmin=20, smart_mlr=0.2),
      's10_03w': dict(nmin=10, smart_mlr=0.3, smart_wr=0.6)}
KS = [1, 2, 3, 5]
res = {}
for rk in ['all', 'post']:
    rec = ct.Record()
    for d in WD:
        D = Cached(d)
        ev = D.events
        if rk == 'post':
            ev = ev[ev.rel_buy.astype(float) >= 0]
        rec.add(ev)
        for (sn, cls), k in itertools.product(SM.items(), KS):
            res.setdefault((rk, sn, k), []).extend(run.copy_entries(D, rec, cls, k=k))
    print(rk, 'done', flush=True)
rows = []
for key, r in res.items():
    e = qlab.evaluate(r)
    if e['n']:
        _, top = run.cap_positions(r)
        rows.append(dict(rec=key[0], smart=key[1], k=key[2], n=e['n'], mean=round(e['mean'], 2), med=round(e['median'], 2),
                         wo1=round(e['mean_wo_top1pct'], 2), lo=round(e['lo90'], 2), wu=f"{e['weeks_up']}/{e['weeks']}", top=top,
                         grad=round(np.mean([x['graduated'] for x in r]), 2), lvl=round(np.median([x['lvl'] for x in r]), 2)))
out = pd.DataFrame(rows).sort_values('mean', ascending=False)
print(out.to_string()); out.to_csv('cache/explore2.csv', index=False)
pd.to_pickle(res, 'cache/explore2_rows.pkl')
