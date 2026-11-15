"""Auditor: strat-pool's A7 tp1.5 trades (its own pickle, read only) against my rebuild (late_curve.py), coin by coin."""
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, '/home/user/ClaudeBot/.claude/worktrees/agent-a7e5d21bc4b8c38b4/research/quant')
sys.path.insert(0, str(Path(__file__).resolve().parent))
import qlab  # noqa: E402
import late_curve as L  # noqa: E402

SP = Path('/home/user/ClaudeBot/.claude/worktrees/agent-a075bc3d6a87c17fb/research/quant/strat-pool/cache/ClaudeBot-data')
theirs = pd.DataFrame(pickle.loads((SP / 'trades_A7_eoc_0.99_curve-drop0.20_tp1.5_agent294.pkl').read_bytes()))
E = L.entries()
P = L.pool_paths(E)
mine = pd.DataFrame(L.run(E, P, 1.5, False)[0])
m = theirs.merge(mine, on='mint', how='outer', suffixes=('_t', '_m'), indicator=True)
print(m['_merge'].value_counts().to_dict())
b = m[m['_merge'] == 'both']
d = b.ret_t - b.ret_m
print(f"both {len(b)}: theirs {b.ret_t.mean():+.2f}, mine {b.ret_m.mean():+.2f}; |diff| < 1 pt {np.mean(d.abs() < 1):.0%}, "
      f"median diff {d.median():+.2f}")
lo = m[m['_merge'] == 'left_only']
ro = m[m['_merge'] == 'right_only']
print(f"theirs only {len(lo)} (mean {lo.ret_t.mean():+.2f}); mine only {len(ro)} (mean {ro.ret_m.mean():+.2f}, "
      f"why {ro.why.value_counts().to_dict()})")
big = b.assign(d=d).reindex(d.abs().sort_values(ascending=False).index).head(10)
print(big[['mint', 'day_t', 'ret_t', 'ret_m', 'why']].to_string())
