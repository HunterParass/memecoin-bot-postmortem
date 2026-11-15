"""Auditor: the 3 strat-pool trades my rebuild lacks (Sep 3, +64% to +72%): what pool swaps does qlab hold for them?"""
import pickle
import sys
sys.path.insert(0, '/home/user/ClaudeBot/.claude/worktrees/agent-a7e5d21bc4b8c38b4/research/quant')
import pandas as pd
import qlab

ms = ['74it738ZJJ5Lfthf5Rb5nzdr1263xx5Lhc13Z5oUpump', '8b4sBUgf1cmtuRsRJ27KkEmXERNLizHWC79XgWNZpump',
      'Fa4xG765c2TsCCaMvBNa6eqM8Av3r3zY9CD3AVuYpump']
P = pd.read_pickle('/home/user/ClaudeBot/.claude/worktrees/agent-a7e5d21bc4b8c38b4/research/quant/auditor/cache/late_pools.pkl')
print('in my pool cache:', [m in P for m in ms])
pl = qlab.pools(ms)
c = qlab.coins().drop_duplicates('mint').set_index('mint')
for m in ms:
    s = pl[pl.mint == m]
    g = c.loc[m, 'g']
    print(m[:8], len(s), 'swaps; first at g+%.0f s, last at g+%.0f s' % (s.ts.min() - g, s.ts.max() - g) if len(s) else '')
blob = pickle.loads(open('/home/user/ClaudeBot/.claude/worktrees/agent-a075bc3d6a87c17fb/research/quant/strat-pool/cache/'
                         'arr3_2026-09-03_ClaudeBot-data.pkl', 'rb').read())
for co in blob['coins']:
    if co['mint'] in ms:
        pts = co.get('pts')
        print(co['mint'][:8], 'strat-pool cache: pool swaps', None if pts is None else len(pts),
              'first at g+%.0f' % (pts[0] - co['g']) if pts is not None else '')
