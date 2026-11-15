"""Auditor's independent re-pricing of the rule's eligible buys after graduation: the bot's hybrid (at g+30 sell if
the pool is under 1.1x the GRADUATION price, else sell at g+300) against strat-pool's TODAY spec (under 1.1x the
ENTRY price, else the agent's buy at g+294..306), both from the book's own entry, against the book's `ret`.

Only graduated buys that were held into the graduation (entry < g) and closed after g are compared."""
import sys
sys.path.insert(0, '/home/user/ClaudeBot/.claude/worktrees/agent-a7e5d21bc4b8c38b4/research/quant')
import numpy as np
import qlab

G = qlab.G
df = qlab.coins()
b = df[df.eligible & df.g.notna() & (df.entry_ts < df.g) & (df.exit_ts >= df.g)].copy()
c = qlab.con()
pl = qlab.pools(list(b.mint), c=c)
by = {m: (g.ts.to_numpy(float), g.px.to_numpy(float)) for m, g in pl.groupby('mint', sort=False)}
rows = []
for r in b.itertuples():
    p = by.get(r.mint)
    if p is None:
        continue
    pts, ppx = p
    seen = qlab.price_at(pts, ppx, r.g + 30.0)
    s300 = qlab.price_at(pts, ppx, r.g + 302.0)
    s30 = qlab.price_at(pts, ppx, r.g + 32.0)
    if seen is None or s300 is None or s30 is None:
        continue
    bot = s30 if seen < 1.1 * G else s300
    pool_spec = s30 if seen / r.entry_px < 1.1 else s300
    rows.append((r.day, r.ret, qlab.net(r.entry_px, bot), qlab.net(r.entry_px, pool_spec), seen / G,
                 r.entry_px / G))
a = np.array([x[1:] for x in rows], float)
print(f"{len(a)} graduated buys held into g with pool prices")
print(f"book ret mean {a[:, 0].mean():+.2f}; bot hybrid (1.1x grad) {a[:, 1].mean():+.2f}; "
      f"1.1x entry bar {a[:, 2].mean():+.2f}")
print(f"entry/G median {np.median(a[:, 4]):.3f}; share where the two bars disagree "
      f"{np.mean((a[:, 3] < 1.1) != (a[:, 3] / a[:, 4] < 1.1)):.2%}")
print(f"book minus bot-hybrid: median {np.median(a[:, 0] - a[:, 1]):+.2f}, mean {np.mean(a[:, 0] - a[:, 1]):+.2f}")
