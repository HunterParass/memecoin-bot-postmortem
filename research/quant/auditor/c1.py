"""Auditor: when is each baseline trade's `ret` known, against its exit_ts? (cross-coin features that use the rule's
closed trades need ret to be known by exit_ts)."""
import sys
sys.path.insert(0, '/home/user/ClaudeBot/.claude/worktrees/agent-a7e5d21bc4b8c38b4/research/quant')
import numpy as np
import qlab
df = qlab.coins()
b = df[df.eligible].copy()
b['x_g'] = b.exit_ts - b.g
b['x_e'] = b.exit_ts - b.entry_ts
b['e_seen'] = b.entry_ts - b.seen_ts
b['e_look'] = b.entry_ts - b.look_ts
b['dec_look'] = b.decision_ts - b.look_ts
b['g_e'] = b.g - b.entry_ts
print(b.groupby(b.g.notna())[['x_g', 'x_e']].describe(percentiles=[.01, .1, .5, .9, .99]).T.to_string())
print('exit_ts nan', b.exit_ts.isna().sum())
print('entry before seen', (b.e_seen < 0).sum(), b.e_seen.describe().to_string())
print('entry - look', b.e_look.describe(percentiles=[.05, .25, .5, .75, .95]).to_string())
print('g - entry', b.g_e.describe(percentiles=[.01, .05, .5]).to_string())
print(b.reason.str.slice(0, 18).value_counts().to_string())
print(b.groupby(b.reason.str.slice(0, 12))['x_g'].median())
