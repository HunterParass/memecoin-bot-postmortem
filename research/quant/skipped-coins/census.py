import sys; sys.path.insert(0, '..'); sys.path.insert(0, '.')
import pandas as pd, numpy as np, qlab, groups
df = groups.label(qlab.coins())
df.to_pickle('cache/coins.pkl')
G = qlab.G
print(len(df), 'trigger rows', df.day.nunique(), 'days')
rows = []
for gname in [c for c in df if c.startswith('g_')]:
    s = df[df[gname]]
    rows.append(dict(group=gname, n=len(s), seen=s.seen_ts.notna().mean(), t85=s.t85.notna().mean(),
                     grad=s.g.notna().mean(), grad_given85=s[s.t85.notna()].g.notna().mean(),
                     bought=s.bought.mean(), elig=s.eligible.mean(), ret_mean=s.ret.mean()))
print(pd.DataFrame(rows).round(3).to_string())
r85 = df[df.t85.notna()]
print('of 85%-ers: nonstd share', (~r85.standard).mean().round(3))
