import sys; sys.path.insert(0, '..')
import pandas as pd, numpy as np, qlab
df = pd.read_pickle('cache/coins.pkl').drop_duplicates('mint', keep='last')
pg = pd.read_parquet('cache/poolgrid.parquet')
d = df.merge(pg, on='mint')
G = qlab.G
d['grp'] = np.select([d.g_instant & d.standard, d.g_instant & ~d.standard, ~d.standard,
                      d.g_badlook & (d.seen_px > .97*G), d.g_badlook, d.g_clean],
                     ['instant_std', 'instant_nonstd', 'nonstd_seen', 'bad_past97', 'bad_underhigh', 'clean'], 'other')
print(d.grp.value_counts())
cst = qlab.costs()
rows = []
for gname, s in d.groupby('grp'):
    r = {'grp': gname, 'n': len(s), 'p0/G': (s.p0 / G).median(), 'first_sw_med': s.first_sw.median()}
    for x in [30, 60, 120, 240, 300, 450, 600, 900]:
        ex = s[f'p{x}'] if x == 900 else s[f'p{min([o for o in [30,45,60,90,120,180,240,300,360,450,600,750,900] if o >= x+2] or [900])}']
        nr = qlab.net(s.p4.values, ex.values, 'amm', cost=cst)
        r[f'ret@{x}'] = np.nanmean(nr); r[f'med@{x}'] = np.nanmedian(nr)
    r['max900/p4'] = (s.max900 / s.p4).median()
    r['buy30_300'] = s.buy30.median(); r['sell30_300'] = s.sell30.median()
    rows.append(r)
pd.set_option('display.width', 250)
print(pd.DataFrame(rows).round(2).to_string())
