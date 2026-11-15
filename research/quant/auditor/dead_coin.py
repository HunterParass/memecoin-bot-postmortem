"""Auditor: exits' dead_coin finalist (the bot's exit plus a curve sale once the curve has stayed 70%+ under the entry
for 180 s), rebuilt with my own code from qlab: the buys it changes, and the paired gain against the book's `ret`."""
import math
import sys
sys.path.insert(0, '/home/user/ClaudeBot/.claude/worktrees/agent-a7e5d21bc4b8c38b4/research/quant')
import numpy as np
import pandas as pd
import qlab

LINE, HOLD = 0.30, 180.0
df = qlab.coins()
b = df[df.eligible].copy()
con = qlab.con()
rows = []
for d, sub in b.groupby('day'):
    tr = qlab.curve(d, list(sub.mint), c=con)
    tg = {m: g for m, g in tr.groupby('mint')}
    for r in sub.itertuples():
        t = tg.get(r.mint)
        new = r.ret
        fired = False
        if t is not None:
            ts, px = t.ts.to_numpy(float), t.px.to_numpy(float)
            end = r.entry_ts + 7200.0
            if r.g == r.g:
                end = min(end, r.g)
            m = (ts > r.entry_ts) & (ts < end)
            ts2, px2 = ts[m], px[m]
            below = px2 <= LINE * r.entry_px
            # the first run under the line that lasts HOLD s with no trade back above it, decided at its start + HOLD
            i = 0
            while i < len(ts2):
                if below[i]:
                    j = i
                    while j < len(ts2) and below[j]:
                        j += 1
                    nxt = ts2[j] if j < len(ts2) else math.inf
                    if nxt - ts2[i] >= HOLD and ts2[i] + HOLD < end:
                        dec = ts2[i] + HOLD
                        g = None if r.g != r.g else r.g
                        p = qlab.fill_curve(ts, px, dec, g)
                        if p is not None:
                            new = qlab.net(r.entry_px, p, 'curve')
                            fired = True
                        break
                    i = j
                else:
                    i += 1
        rows.append({'day': r.day, 'mint': r.mint, 'ret': r.ret, 'new': new, 'fired': fired})
z = pd.DataFrame(rows)
z['d'] = z.new - z.ret
f = z[z.fired]
print(f"dead_coin fires on {len(f)} of {len(z)} buys; their book ret {f.ret.mean():+.2f}, the dead-coin sale "
      f"{f.new.mean():+.2f}; paired gain a buy {z.d.mean():+.2f}")
by = z.groupby('day').d.mean()
rng = np.random.default_rng(1)
days = by.index.to_numpy()
bs = [z[z.day.isin(rng.choice(days, len(days)))].d.mean() for _ in range(1000)]
print(f"  90% by day {np.quantile(bs, .05):+.2f} to {np.quantile(bs, .95):+.2f}; by week "
      f"{z.assign(w=z.day.map(qlab.week_of)).groupby('w').d.mean().round(2).to_dict()}")
print(qlab.report('dead_coin on the book', z[['day', 'mint', 'new']].rename(columns={'new': 'ret'}).to_dict('records')))
print(f"  of the fired, later graduated: {df.set_index('mint').loc[f.mint, 'g'].notna().mean():.0%}; "
      f"book ret <= -60 for {np.mean(f.ret <= -60):.0%}")
