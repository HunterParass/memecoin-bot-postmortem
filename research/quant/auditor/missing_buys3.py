"""Auditor: why do 592 daytime look-buys that pass every trigger check have no outcome row? The replay marks a
graduate NO_POOL when the day file's minute bars hold no pool bar (history_backtest.py:611-616), and drops a trade
with no entry or not closed. Compare the day files' bars of those coins with the eligible buys'."""
import sys
sys.path.insert(0, '/home/user/ClaudeBot/.claude/worktrees/agent-a7e5d21bc4b8c38b4/research/quant')
import numpy as np
import pandas as pd
import qlab

rest = pd.read_parquet('/home/user/ClaudeBot/.claude/worktrees/agent-a7e5d21bc4b8c38b4/research/quant/auditor/cache/missing_rest.parquet')
rest = rest[rest.cat.str.startswith('no outcome')]
df = qlab.coins()
el = df[df.eligible]
rows = []
for d in sorted(set(rest.day)):
    coins, minutes, seconds = qlab.bars(d)
    for grp, ms in (('missing', rest[rest.day == d].mint), ('eligible', el[el.day == d].mint)):
        for m in ms:
            mb = minutes.get(m, [])
            rows.append({'grp': grp, 'day': d, 'mint': m, 'in_coins': m in coins, 'n_min': len(mb),
                         'pool_bars': sum(1 for b in mb if len(b) > 6 and b[6]), 'n_sec': len(seconds.get(m, []))})
z = pd.DataFrame(rows).merge(rest[['mint', 'how', 'grad', 'ret_mine']], on='mint', how='left')
z['grad'] = z.mint.map(df.drop_duplicates('mint').set_index('mint').g.notna())
pd.set_option('display.width', 200)
print(z.groupby(['grp', 'grad']).agg(n=('mint', 'size'), in_coins=('in_coins', 'mean'), has_min=('n_min', lambda s: (s > 0).mean()),
                                     has_pool_bar=('pool_bars', lambda s: (s > 0).mean()),
                                     has_sec=('n_sec', lambda s: (s > 0).mean())).to_string())
mz = z[z.grp == 'missing']
print(mz.groupby(['grad', mz.pool_bars > 0, mz.n_min > 0]).agg(n=('mint', 'size'), ret=('ret_mine', 'mean')).to_string())
