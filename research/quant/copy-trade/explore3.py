"""Exploration 3: skip an eligible buy when a wallet-share feature is under the q-quantile of the same feature over the
previous N wallet-days' eligible buys (leak-free, adapts as the record grows)."""
import sys; sys.path.insert(0,'.'); sys.path.insert(0,'..')
import qlab, numpy as np, pandas as pd
F = pd.read_parquet('cache/explore1.parquet')
F = F.assign(sh=F.smart / F.nbuy.clip(lower=1), kh=F.known / F.nbuy.clip(lower=1), dh=F.dumb / F.nbuy.clip(lower=1))
out = []
for cls in ['a', 'c']:
    f = F[F.cls == cls]
    days = sorted(f.day.unique())
    for feat in ['kh', 'sh', 'smart', 'nbuy']:
        for q in [0.25, 0.5]:
            for N in [3]:
                rows = []
                for i, d in enumerate(days):
                    if i < N:
                        continue
                    ref = f[f.day.isin(days[i - N:i])][feat]
                    cut = ref.quantile(q)
                    x = f[(f.day == d) & (f[feat] >= cut)]
                    rows += [{'day': d, 'ret': r} for r in x.ret]
                base = [{'day': d, 'ret': r} for d, r in zip(f.day, f.ret) if d in days[N:]]
                e, b = qlab.evaluate(rows), qlab.evaluate(base)
                out.append(dict(cls=cls, feat=feat, q=q, n=e['n'], keep=round(e['n'] / b['n'], 2), mean=round(e['mean'], 2),
                                wo1=round(e['mean_wo_top1pct'], 2), med=round(e['median'], 2), p=e['p_mean_le_0'],
                                wk=e['week_means'], base=round(b['mean'], 2)))
print(pd.DataFrame(out).sort_values('mean', ascending=False).to_string())
