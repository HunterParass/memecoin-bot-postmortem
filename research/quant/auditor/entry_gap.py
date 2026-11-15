"""Auditor: the book prices 44% of the rule's buys BEFORE the bot's look decides (entry_ts < look_ts). How much
better is the book's price than what the look could get (the curve 2 s after look_ts), and which filter features
track that gap (a filter that keeps early-priced buys earns a book artifact, not a live edge)?"""
import sys
sys.path.insert(0, '/home/user/ClaudeBot/.claude/worktrees/agent-a7e5d21bc4b8c38b4/research/quant')
import numpy as np
import pandas as pd
import qlab

df = qlab.coins()
b = df[df.eligible & df.look_ts.notna()].copy().reset_index(drop=True)
con = qlab.con()
live = []
for d, sub in b.groupby('day'):
    tr = qlab.curve(d, list(sub.mint), c=con)
    tg = {m: g for m, g in tr.groupby('mint')}
    for i, r in sub.iterrows():
        t = tg.get(r.mint)
        g = None if r.g != r.g else r.g
        p = qlab.fill_curve(t.ts.to_numpy(float), t.px.to_numpy(float), r.look_ts, g) if t is not None else None
        live.append((i, p))
lv = pd.Series(dict(live))
b['px_look'] = lv
b['gap_s'] = b.entry_ts - b.look_ts
b['early'] = b.gap_s < -2
b['px_ratio'] = b.px_look / b.entry_px          # > 1: the look would have paid more than the book did
# the same exit, the look's entry: ret_live = (1 + ret) * entry_px / px_look, costs unchanged to first order
b['ret_live'] = ((1 + b.ret / 100) * b.entry_px / b.px_look - 1) * 100
b['bucket'] = pd.cut(b.gap_s, [-1e9, -60, -15, -2, 2, 15, 60, 1e9])
pd.set_option('display.width', 200)
print(b.groupby('bucket', observed=True).agg(n=('ret', 'size'), ret=('ret', 'mean'), ret_live=('ret_live', 'mean'),
                                             px_ratio=('px_ratio', 'median'),
                                             grad=('g', lambda s: s.notna().mean())).to_string())
print(f"all: book {b.ret.mean():+.2f}, at the look's own fill {b.ret_live.mean():+.2f} "
      f"(n {b.ret_live.notna().sum()}); early-priced share {b.early.mean():.0%}")
print(qlab.report('baseline at the look\'s fill', b[b.ret_live.notna()][['day', 'ret_live']]
                  .rename(columns={'ret_live': 'ret'}).to_dict('records')))
b[['mint', 'day', 'gap_s', 'px_ratio', 'ret', 'ret_live']].to_parquet(
    '/home/user/ClaudeBot/.claude/worktrees/agent-a7e5d21bc4b8c38b4/research/quant/auditor/cache/entry_gap.parquet')
