"""Auditor: the race cut. Which outcomes rows are RACE, are they eligible, and how do the trades the race cut drops
do (strat-curve drops every entry whose coin graduates < 10 s into the fill's minute)."""
import sys
sys.path.insert(0, '/home/user/ClaudeBot/.claude/worktrees/agent-a7e5d21bc4b8c38b4/research/quant')
import qlab
df = qlab.coins()
o = df[df.entry_ts.notna()]
print(o.groupby(['decision', 'eligible']).size())
print(o.groupby('decision')['ret'].agg(['count', 'mean', 'median']))
# the eligible buys whose fill (look+2) falls < 10 s before g measured from the fill's minute start
b = df[df.eligible].copy()
fill = b.look_ts + 2
raced = b.g.notna() & ((b.g - (fill // 60) * 60) < 10)
print('eligible with the race condition at the look:', raced.sum(), b.loc[raced, 'ret'].mean(), b.loc[~raced, 'ret'].mean())
