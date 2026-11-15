import sys
sys.path.insert(0, '/home/user/ClaudeBot/.claude/worktrees/agent-a7e5d21bc4b8c38b4/research/quant')
import qlab
df = qlab.coins()
print(df.shape); print(df.dtypes.to_string())
print(df[['seen_ts', 'look_ts', 'decision_ts', 'entry_ts', 't60', 't85', 'g']].describe().T)
print(df.bought.sum(), df.eligible.sum(), df.entry_ts.notna().sum())
print(qlab.report('BASELINE', qlab.baseline()))
print(qlab.costs())
print(qlab.days()[:3], qlab.days()[-3:], len(qlab.days()))
print(df['reason'].value_counts().head(20))
print(df['look'].value_counts().head(20))
