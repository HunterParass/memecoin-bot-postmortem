"""Auditor: does the 5-s rule depend on where its 5-s grid falls? The looks sit on multiples of 5 s (the history
replay's grid); a live scanner's grid has any phase. The rule re-run with every look shifted by 1-4 s, and with a
10-s look (a slower scanner)."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, '/home/user/ClaudeBot/.claude/worktrees/agent-a7e5d21bc4b8c38b4/research/quant')
sys.path.insert(0, str(Path(__file__).resolve().parent))
import qlab  # noqa: E402
import aud_late as A  # noqa: E402

ORIG_POLL = A.POLL_S


def make_entry(offset, poll):
    def entry(lab, r, ts, px):
        G = lab.G
        t0, t1 = float(r.seen_ts), min(float(r.t60), float(r.seen_ts)) + A.WAIT_S
        g = None if A._nan(r.g) else float(r.g)
        m = (ts >= t0) & (ts <= t1) & (px >= A.X_LO * G) & (px <= A.X_HI * G)
        if not m.any():
            return None
        look = math.ceil((ts[np.flatnonzero(m)[0]] + A.LAG_S - offset) / poll) * poll + offset
        while look <= t1 + 1e-9:
            if g is not None and look - A.LAG_S >= g:
                return None
            x = lab.price_at(ts, px, look - A.LAG_S)
            if x is not None and A.X_LO * G <= x <= A.X_HI * G:
                return look, lab.fill_curve(ts, px, look, g)
            look += poll
        return None
    return entry


for offset, poll in ((0, 5.0), (1, 5.0), (2, 5.0), (3, 5.0), (4, 5.0), (0, 10.0)):
    A.entry = make_entry(offset, poll)
    rows = [t for d in qlab.days() for t in A.day_trades(qlab, d)]
    print(qlab.report(f'grid every {poll:g} s at +{offset} s', rows, 68), flush=True)
