"""Auditor: does qlab.wallets() hold every trigger coin? The early-universe studies (strat-wild early, strat-curve
early, copy-trade) need the coins that never reached 85% too: a coin missing from wallets() and from curve() drops
out, and the ones that drop are the non-survivors (curve() holds every 85% coin)."""
import sys
sys.path.insert(0, '/home/user/ClaudeBot/.claude/worktrees/agent-a7e5d21bc4b8c38b4/research/quant')
import pandas as pd
import qlab

allc = qlab.coins()
rows = []
con = qlab.con()
for d in qlab.days()[::4]:
    c = allc[(allc.day == d) & allc.seen_ts.notna() & allc.standard]
    w = qlab.wallets(d, c=con)
    have = set(w.mint)
    for r85, sub in c.groupby(c.t85.notna()):
        rows.append({'day': d, 'reached85': r85, 'coins': len(sub), 'in_wallets': sub.mint.isin(have).mean()})
z = pd.DataFrame(rows)
print(z.pivot(index='day', columns='reached85', values='in_wallets').round(3).to_string())
print(z.groupby('reached85').apply(lambda g: (g.coins * g.in_wallets).sum() / g.coins.sum()).round(4).to_dict())
