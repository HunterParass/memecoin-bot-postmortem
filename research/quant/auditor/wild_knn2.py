"""Auditor: strat-wild's finalist wild_knn_look (knn25>0 with the bot's 2 slots: 490 trades, +9.09%), with my own
kNN (wild_knn.py) and my own 2-slot simulation: the claim, a purge, daytime only, a label-shuffle null, and its exit's
look-ahead (a missing pool price taken from a swap up to 15 s later, wild.py:104-106)."""
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, '/home/user/ClaudeBot/.claude/worktrees/agent-a7e5d21bc4b8c38b4/research/quant')
sys.path.insert(0, str(Path(__file__).resolve().parent))
import qlab  # noqa: E402
import wild_knn as K  # noqa: E402


def sim(E, enter, cap=2, day_only=False):
    """One entry a coin at its first signal in time; at most `cap` open (a slot frees at the exit)."""
    ok = enter & E['ret'].notna().to_numpy()
    if day_only:
        ok &= (((E['q'] + 2) // 3600) % 24 >= 6).to_numpy()
    idx = np.flatnonzero(ok)
    idx = idx[np.argsort(E['q'].to_numpy()[idx], kind='stable')]
    q, xt = E['q'].to_numpy(float), E['exit_ts'].to_numpy(float)
    rows, open_ = [], []
    for i in idx:
        open_ = [x for x in open_ if x > q[i]]
        if cap and len(open_) >= cap:
            continue
        open_.append(xt[i])
        rows.append(i)
    return E.iloc[rows]


def rep(name, z, tried=35):
    return qlab.report(name, z[['day', 'ret', 'mint']].to_dict('records'), tried)


E = K.events()
X = K.space(E)
ret = E['ret'].to_numpy(float)
ok = ~np.isnan(ret)
y = np.clip(np.where(ok, ret, 0.0), -100, 200)
inr = ((E['x'] >= 0.85) & (E['x'] <= 0.97)).to_numpy()
sc = K.knn_scores(E, X, y, ok)
oos = ~np.isnan(sc)
sel = oos & inr & (sc > 0)
z = sim(E, sel)
print(rep('mine knn25>0 cap2', z))
zp = sim(E, oos & inr & (K.knn_scores(E, X, y, ok, purge=True) > 0))
print(rep('mine knn25>0 cap2, purged', zp))
zd = sim(E, sel, day_only=True)
print(rep('mine knn25>0 cap2, daytime fills only (the baseline\'s hours)', zd))
night = (((z['q'] + 2) // 3600) % 24 < 6)
print(f"  of the cap2 trades {night.mean():.0%} fill at night (00-05 UTC): mean {z[night].ret.mean():+.2f} vs day "
      f"{z[~night].ret.mean():+.2f}")
rz = sim(E, oos & inr)
print(rep('replica (every look at 85-97%) cap2', rz, 1))
print(rep('replica cap2, daytime', sim(E, oos & inr, day_only=True), 1))
# the exit's fallback: graduates whose pool has no swap by g+30 (or by g+302)
c = qlab.coins().drop_duplicates('mint').set_index('mint')
gm = [m for m in z.mint if c.loc[m, 'g'] == c.loc[m, 'g']]
pl = qlab.pools(gm)
first = pl.groupby('mint').ts.min()
gap30 = [m for m in gm if m not in first.index or first[m] > c.loc[m, 'g'] + 30]
print(f"  cap2 graduates {len(gm)}; pool with no swap by g+30: {len(gap30)} (their mean "
      f"{z[z.mint.isin(gap30)].ret.mean():+.2f}; exit tags {z[z.mint.isin(gap30)].exit_tag.value_counts().to_dict()})")
# the null on the cap2 line
rng = np.random.default_rng(29)
day = E['day'].to_numpy()
by = [np.flatnonzero(day == d) for d in sorted(set(day))]
nm, nw = [], []
for i in range(100):
    perm = np.arange(len(E))
    for ii in by:
        perm[ii] = rng.permutation(ii)
    s0 = K.knn_scores(E, X, y, ok, perm=perm)
    zz = sim(E, oos & inr & (s0 > 0))
    r = np.sort(zz.ret.to_numpy())
    nm.append(r.mean())
    nw.append(r[:max(1, len(r) - len(r) // 100)].mean())
nm, nw = np.array(nm), np.array(nw)
e = qlab.evaluate(z[['day', 'ret']].to_dict('records'), boot=200)
print(f"null cap2 (100 within-day label shuffles): mean {nm.mean():+.2f}, p95 {np.quantile(nm, .95):+.2f}, share >= "
      f"real {e['mean']:+.2f}: {np.mean(nm >= e['mean']):.2f}; without the top 1% p95 {np.quantile(nw, .95):+.2f}, "
      f"share >= real {e['mean_wo_top1pct']:+.2f}: {np.mean(nw >= e['mean_wo_top1pct']):.2f}")
by_day = z.groupby('day').ret.agg(['size', 'sum']).sort_values('sum', ascending=False)
print(f"days: the best 3 carry {by_day['sum'].head(3).sum() / 100:+.1f} of {by_day['sum'].sum() / 100:+.1f} stakes; "
      f"without the best day {(by_day['sum'].sum() - by_day['sum'].iloc[0]) / (by_day['size'].sum() - by_day['size'].iloc[0]):+.2f}%")
