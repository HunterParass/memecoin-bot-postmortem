"""Per graduated coin: pool price at grid offsets after g, plus flow stats (cached). One qlab.pools() call per chunk."""
import sys, time; sys.path.insert(0, '..')
import numpy as np, pandas as pd, qlab
OFFS = [0, 2, 4, 6, 10, 15, 20, 30, 45, 60, 90, 120, 180, 240, 300, 360, 450, 600, 750, 900]
df = pd.read_pickle('cache/coins.pkl')
gr = df[df.g.notna()].drop_duplicates('mint')
print(len(gr), 'graduated mints')
out = []
c = qlab.con()
mints = list(gr.mint)
gmap = dict(zip(gr.mint, gr.g))
CH = 2500
for i in range(0, len(mints), CH):
    t0 = time.time()
    p = qlab.pools(mints[i:i+CH], c=c)
    for m, s in p.groupby('mint', sort=False):
        g = gmap[m]; ts = s.ts.values; px = s.px.values
        rec = {'mint': m, 'n_sw': len(s), 'first_sw': ts[0] - g}
        for o in OFFS:
            v = qlab.price_at(ts, px, g + o); rec[f'p{o}'] = np.nan if v is None else v
        for a, b in [(0, 30), (30, 300), (300, 900)]:
            w = s[(s.ts >= g + a) & (s.ts < g + b)]
            rec[f'buy{a}'] = w.sol[w.is_buy].sum(); rec[f'sell{a}'] = w.sol[~w.is_buy].sum()
        w = s[s.ts <= g + 2]
        rec['max900'] = px[ts <= g + 900].max(); rec['min900'] = px[ts <= g + 900].min()
        out.append(rec)
    print(i, len(p), f'{time.time()-t0:.0f}s', flush=True)
pd.DataFrame(out).to_parquet('cache/poolgrid.parquet')
