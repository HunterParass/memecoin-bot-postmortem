"""Auditor (the lead's question, Nov 15): the bot's look bought these coins in daytime, but the certification's
`eligible` doesn't hold them. What are they, how do they do at the look's own fill (my engine: the curve 2 s after
look_ts; the bot's hybrid at graduation, 1.1x G at g+30 else g+302; else the 2 h curve stop), and would a live bot
skip them too?"""
import math
import sys
sys.path.insert(0, '/home/user/ClaudeBot/.claude/worktrees/agent-a7e5d21bc4b8c38b4/research/quant')
import numpy as np
import pandas as pd
import qlab

G = qlab.G
df = qlab.coins()
lk = df[(df.look == 'bought') & df.look_ts.notna()].copy()
lk['hour'] = ((lk.look_ts // 3600) % 24).astype(int)
lk = lk[lk.hour >= 6]
# the outcome joined to the coin (on any of its trigger rows), and whether this row is the one it sits on
out = pd.read_parquet(qlab.DATA / 'outcomes_discovery.parquet')
o = out.set_index('mint')
lk['in_outcomes'] = lk.mint.isin(o.index)
lk['o_decision'] = lk.mint.map(o['decision'])
lk['o_eligible'] = lk.mint.map(o['eligible'])
lk['o_bought'] = lk.mint.map(o['bought'])
el_mints = set(df.loc[df.eligible, 'mint'])
lk['eligible_any_row'] = lk.mint.isin(el_mints)
lk = lk.sort_values('t60').drop_duplicates('mint')
miss = lk[~lk.eligible_any_row].copy()


def cat(r):
    if not r.in_outcomes:
        return 'no outcome row (no entry / not closed / no pool data)'
    if r.o_decision != 'bought':
        return f'replay: {r.o_decision}'
    return 'replay bought, not eligible (rule_skips / rule_check)'


miss['cat'] = [cat(r) for r in miss.itertuples()]
print(f'daytime coins the look bought: {len(lk)}; eligible {lk.eligible_any_row.sum()}; not eligible {len(miss)}')
con = qlab.con()
rets = {}
for d, sub in miss.groupby('day'):
    tr = qlab.curve(d, list(sub.mint), c=con)
    tg = {m: g for m, g in tr.groupby('mint')}
    gm = [m for m, g in zip(sub.mint, sub.g) if g == g]
    pl = qlab.pools(gm, c=con) if gm else None
    pg = {m: g for m, g in pl.groupby('mint')} if pl is not None and len(pl) else {}
    for r in sub.itertuples():
        t = tg.get(r.mint)
        if t is None:
            rets[r.mint] = (np.nan, 'no curve')
            continue
        ts, px = t.ts.to_numpy(float), t.px.to_numpy(float)
        g = None if r.g != r.g else float(r.g)
        e = qlab.fill_curve(ts, px, r.look_ts, g)
        if e is None:
            rets[r.mint] = (np.nan, 'curve completed before the fill')
            continue
        stop = r.look_ts + 7200.0
        if g is not None and g <= stop + 2:
            p = pg.get(r.mint)
            if p is None:
                rets[r.mint] = (np.nan, 'no pool data')
                continue
            pts, ppx = p.ts.to_numpy(float), p.px.to_numpy(float)
            s = qlab.price_at(pts, ppx, g + 30.0 - 1e-6)
            x = qlab.price_at(pts, ppx, g + 32.0) if (s is not None and s < 1.1 * G) else qlab.price_at(pts, ppx, g + 302.0)
            rets[r.mint] = (qlab.net(e, x, 'amm') if x else np.nan, 'pool')
        else:
            rets[r.mint] = (qlab.net(e, qlab.price_at(ts, px, stop + 2.0), 'curve'), 'curve stop')
miss['ret_mine'] = miss.mint.map(lambda m: rets.get(m, (np.nan,))[0])
miss['how'] = miss.mint.map(lambda m: rets.get(m, (None, None))[1])
miss['grad'] = miss.g.notna()
pd.set_option('display.width', 220)
pd.set_option('display.max_colwidth', 80)
print(miss.groupby('cat').agg(n=('mint', 'size'), grad=('grad', 'mean'), priced=('ret_mine', lambda s: s.notna().sum()),
                              ret_mine=('ret_mine', 'mean'), book_ret=('ret', 'mean')).to_string())
print(miss.groupby(['cat', 'how']).size().to_string())
print(f"all not-eligible: mine {miss.ret_mine.mean():+.2f} on {miss.ret_mine.notna().sum()}")
miss[['mint', 'day', 'cat', 'how', 'grad', 'ret_mine', 'look_ts', 'g', 'o_decision']].to_parquet(
    '/home/user/ClaudeBot/.claude/worktrees/agent-a7e5d21bc4b8c38b4/research/quant/auditor/cache/missing_buys.parquet')
