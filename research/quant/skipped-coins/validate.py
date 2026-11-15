import sys; sys.path.insert(0, '..'); sys.path.insert(0, '.')
import pandas as pd, numpy as np, qlab, sim
df = pd.read_pickle('cache/coins.pkl'); cost = qlab.costs()
b = df[df.eligible]
c = qlab.con(); out = []
for day, s in list(b.groupby('day'))[:6]:
    cv = qlab.curve(day, s.mint, c=c); pl = qlab.pools(s.mint[s.g.notna()], c=c)
    for _, r in s.iterrows():
        cc = cv[cv.mint == r.mint]; pp = pl[pl.mint == r.mint]
        e = qlab.fill_curve(cc.ts.values, cc.px.values, r.entry_ts - 2, r.g if sim.isnum(r.g) else None)
        e2 = r.entry_px
        x = sim.hybrid_exit(e2, r.g, pp.ts.values, pp.px.values, cc.ts.values, cc.px.values, r.entry_ts, cost)
        out.append(dict(mint=r.mint, ret=r.ret, mine=x[1] if x else np.nan, epx_ratio=e / e2 if e else np.nan, reason=r.reason))
o = pd.DataFrame(out)
print(o[['ret','mine']].describe().round(2)); print('corr', o[['ret','mine']].corr().iloc[0,1].round(3))
print('entry px ratio q', o.epx_ratio.quantile([.05,.5,.95]).round(3).tolist())
o['diff'] = (o.mine - o.ret).abs(); print(o.sort_values('diff').tail(8).to_string())
