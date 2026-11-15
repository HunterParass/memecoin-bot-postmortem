"""Auditor: the 5-s clock version by hand. For 8 random trades, every curve trade from the first 0.99 touch to
the fill, the look, what it saw and the fill. And the overlap with the trade-stream version: which coins each buys,
and how the shared coins and the others do."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, '/home/user/ClaudeBot/.claude/worktrees/agent-a7e5d21bc4b8c38b4/research/quant')
sys.path.insert(0, str(Path(__file__).resolve().parent))
import qlab  # noqa: E402
import late_curve as L  # noqa: E402
import late_poll as LP  # noqa: E402

G = qlab.G
E5 = LP.entries_poll()
E0 = L.entries()
P = L.pool_paths(E0)
for m in sorted(set(E5.loc[E5.fill.notna() & E5.g.notna() & E5.cx_why.isna(), 'mint']) - set(P)):
    pass
r5 = pd.DataFrame(L.run(E5, P, 1.7, False)[0])
r0 = pd.DataFrame(L.run(E0, P, 1.7, False)[0])
both = r5.merge(r0, on=['mint', 'day'], suffixes=('_5s', '_ts'))
only5 = r5[~r5.mint.isin(r0.mint)]
only0 = r0[~r0.mint.isin(r5.mint)]
print(f"5-s {len(r5)}, trade-stream {len(r0)}, both {len(both)}: 5-s {both.ret_5s.mean():+.2f} vs stream {both.ret_ts.mean():+.2f}; "
      f"5-s only {len(only5)} {only5.ret.mean():+.2f}; stream only {len(only0)} {only0.ret.mean():+.2f}")
rng = np.random.default_rng(4)
con = qlab.con()
for i in rng.choice(len(r5), 8, replace=False):
    t = r5.iloc[i]
    e = E5[(E5.mint == t.mint) & (E5.day == t.day)].iloc[0]
    tr = qlab.curve(t.day, [t.mint], c=con)
    ts, px = tr.ts.to_numpy(float), tr.px.to_numpy(float)
    first = ts[np.flatnonzero(px >= 0.99 * G)[0]]
    w = (ts >= first) & (ts <= e.dec + 2)
    seq = ' '.join(f"{ts[j] - e.dec:+.0f}:{px[j] / G:.3f}" for j in np.flatnonzero(w)[:14])
    print(f"  {t.mint[:8]} look at {e.dec - first:+.0f}s after the first 0.99 trade; trades (s from the look: x) {seq}"
          f"{' ...' if w.sum() > 14 else ''}; fill x{e.fill / G:.3f}; g at look+{e.g - e.dec:.0f}s; ret {t.ret:+.1f} ({t.why})")
