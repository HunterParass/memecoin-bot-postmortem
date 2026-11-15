"""Auditor: filter-tape's finalists (skip a buy with no sell in the 10 s / 5 s before the decision), rebuilt from
qlab with my own code: the rule on decision_ts and on the bot's look_ts, by week, by whether the book's priced entry
came before the look, and against random skips of the same share (the same days)."""
import sys
sys.path.insert(0, '/home/user/ClaudeBot/.claude/worktrees/agent-a7e5d21bc4b8c38b4/research/quant')
import numpy as np
import pandas as pd
import qlab

df = qlab.coins()
b = df[df.eligible].copy().reset_index(drop=True)
con = qlab.con()
ns10, ns5, ns10_look, nb10 = [], [], [], []
for d, sub in b.groupby('day', sort=True):
    tr = qlab.curve(d, list(sub.mint), c=con)
    tg = {m: g for m, g in tr.groupby('mint')}
    for i, r in sub.iterrows():
        t = tg.get(r.mint)
        if t is None:
            ns10.append((i, np.nan, np.nan, np.nan, np.nan))
            continue
        ts, sb = t.ts.to_numpy(float), t.is_buy.to_numpy(bool)

        def n_sells(D, w):
            m = (ts > D - 1 - w) & (ts <= D - 1)
            return int((m & ~sb).sum()), int(m.sum())
        a, n = n_sells(r.decision_ts, 10)
        c5, _ = n_sells(r.decision_ts, 5)
        lk, _ = n_sells(r.look_ts, 10) if r.look_ts == r.look_ts else (np.nan, 0)
        ns10.append((i, a, c5, lk, n))
z = pd.DataFrame(ns10, columns=['i', 'ns10', 'ns5', 'ns10_look', 'n10']).set_index('i')
b = b.join(z)
b['week'] = b.day.map(qlab.week_of)
b['early_entry'] = b.entry_ts < b.look_ts - 2
rows = lambda x: x[['day', 'ret', 'mint']].to_dict('records')  # noqa: E731
print(qlab.report('baseline', rows(b)))
for name, skip in (('quiet10 (decision_ts)', b.ns10 == 0), ('quiet5 (decision_ts)', b.ns5 == 0),
                   ('quiet10 at the look', b.ns10_look == 0), ('no trade at all in 10 s', b.n10 == 0)):
    k = b[~skip.fillna(False)]
    print(qlab.report(name, rows(k)), f'| keeps {len(k) / len(b):.0%}')
    print('   gain by week:', {w: round(g[~skip.loc[g.index].fillna(False)].ret.mean() - g.ret.mean(), 2)
                               for w, g in b.groupby('week')})
    for e, g in b.groupby('early_entry'):
        s = skip.loc[g.index].fillna(False)
        print(f'   book entry before the look={e}: n {len(g)}, skip {s.mean():.0%}, skipped mean '
              f'{g[s].ret.mean():+.2f}, kept {g[~s].ret.mean():+.2f}, all {g.ret.mean():+.2f}')
# random skips of the quiet10 share within each day: how often does a random skip gain as much?
s = (b.ns10 == 0).fillna(False).to_numpy()
real = b.ret[~s].mean() - b.ret.mean()
rng = np.random.default_rng(5)
day = b.day.to_numpy()
null = []
for _ in range(2000):
    m = np.zeros(len(b), bool)
    for d in np.unique(day):
        ii = np.flatnonzero(day == d)
        k = int(s[ii].sum())
        m[rng.choice(ii, k, replace=False)] = True
    null.append(b.ret[~m].mean() - b.ret.mean())
null = np.array(null)
print(f'quiet10 gain {real:+.2f} points; random same-share skips: p95 {np.quantile(null, .95):+.2f}, '
      f'share >= real {np.mean(null >= real):.3f}')
trim = lambda x: np.sort(x)[:max(1, len(x) - len(x) // 100)].mean()  # noqa: E731
print(f'without the top 1% of each: kept {trim(b.ret[~s].to_numpy()):+.2f} vs all {trim(b.ret.to_numpy()):+.2f}; '
      f'skipped jackpots (>= +100%) {(b.ret[s] >= 100).sum()} of {(b.ret >= 100).sum()}')
