import sys; sys.path.insert(0, '..')
import pandas as pd, numpy as np, qlab
df = pd.read_pickle('cache/coins.pkl').drop_duplicates('mint', keep='last')
grp = sys.argv[1]
if grp == 'instant':
    s = df[df.g_instant & df.standard & df.g.notna()]
else:  # all other graduated coins (seen), for comparison/other groups
    s = df[~df.g_instant & df.g.notna()]
gmap = dict(zip(s.mint, s.g)); ms = list(gmap)
c = qlab.con(); parts = []
for i in range(0, len(ms), 2500):
    p = qlab.pools(ms[i:i+2500], c=c)
    p['t'] = p.ts - p.mint.map(gmap)
    parts.append(p[['mint', 't', 'slot', 'tx_index', 'is_buy', 'sol', 'px', 'wallet']].astype({'t': 'float32', 'sol': 'float32'}))
    print(i, flush=True)
pd.concat(parts).to_parquet(f'cache/swaps_{grp}.parquet')
