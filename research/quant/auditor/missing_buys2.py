"""Auditor: missing_buys.py's not-eligible daytime look-buys, split by the scanner's trigger checks (a live bot skips
a coin past 97%, more than 15% under its high, on a non-standard curve, with a creator fee over 1% or older than 12 h
at its first look) and by whether the coin was judged on an earlier day."""
import sys
sys.path.insert(0, '/home/user/ClaudeBot/.claude/worktrees/agent-a7e5d21bc4b8c38b4/research/quant')
import numpy as np
import pandas as pd
import qlab

G = qlab.G
df = qlab.coins()
m = pd.read_parquet('/home/user/ClaudeBot/.claude/worktrees/agent-a7e5d21bc4b8c38b4/research/quant/auditor/cache/missing_buys.parquet')
c = df.sort_values('t60').drop_duplicates('mint').set_index('mint')
m = m.join(c[['seen_px', 'seen_high', 'standard', 'cfee60', 'created', 't60', 'seen_ts']], on='mint')
m['past97'] = m.seen_px > 0.97 * G
m['under15'] = (1 - m.seen_px / m.seen_high) > 0.15
m['nonstd'] = ~m.standard.astype(bool)
m['cfee'] = m.cfee60.fillna(0) > 100
m['old'] = (m.seen_ts - m.created.fillna(m.t60)) > 12 * 3600
# judged the day before: seen on a standard curve on an earlier trigger row (as history_backtest's Replay `judged`)
first_day = df[df.seen_ts.notna() & df.standard].groupby('mint').day.min()
m['judged_before'] = m.mint.map(first_day) < m.day
m['trigger_skip'] = m[['past97', 'under15', 'nonstd', 'cfee', 'old']].any(axis=1)
pd.set_option('display.width', 220)
for k in ('past97', 'under15', 'nonstd', 'cfee', 'old', 'judged_before', 'trigger_skip'):
    print(f"{k:14s} {m[k].sum():5d}  ret_mine {m.loc[m[k], 'ret_mine'].mean():+.2f}")
rest = m[~m.trigger_skip & ~m.judged_before]
print(f"\npassing every trigger check, first judged that day: {len(rest)}")
print(rest.groupby(['cat', 'how']).agg(n=('mint', 'size'), ret=('ret_mine', 'mean'), grad=('grad', 'mean')).to_string())
print(f"their mean at the look's fill {rest.ret_mine.mean():+.2f} on {rest.ret_mine.notna().sum()} priced")
base = df[df.eligible]
both = pd.concat([base.ret, rest.ret_mine.dropna()])
print(f"baseline {base.ret.mean():+.2f} on {len(base)}; with these added {both.mean():+.2f} on {len(both)}")
rest[['mint', 'day', 'cat', 'how', 'grad', 'ret_mine', 'look_ts', 'g', 'seen_ts', 't60']].to_parquet(
    '/home/user/ClaudeBot/.claude/worktrees/agent-a7e5d21bc4b8c38b4/research/quant/auditor/cache/missing_rest.parquet')
