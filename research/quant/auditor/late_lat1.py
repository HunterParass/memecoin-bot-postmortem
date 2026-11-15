"""Auditor: the speed agent's ask (FEASIBILITY.md, verdict 2): paper fills sooner than 2 s, so the 5-s finalist at a
1 s fill (the buy and every sale), and at 1 s on the buy only."""
import sys
from pathlib import Path

sys.path.insert(0, '/home/user/ClaudeBot/.claude/worktrees/agent-a7e5d21bc4b8c38b4/research/quant')
sys.path.insert(0, str(Path(__file__).resolve().parent))
import qlab  # noqa: E402
import aud_late as A  # noqa: E402


class Lab:
    def __init__(self, buy_lat, sell_lat):
        self.buy_lat, self.sell_lat = buy_lat, sell_lat

    def fill_curve(self, ts, px, dec, g):
        # A.entry calls fill_curve(look) for the buy; curve_exit calls it at a curve trade for the drop sale
        lat = self.buy_lat if self._buy else self.sell_lat
        return qlab.fill_curve(ts, px, dec - (qlab.LATENCY_S - lat), g)

    @property
    def LATENCY_S(self):
        return self.sell_lat

    def __getattr__(self, k):
        return getattr(qlab, k)


orig_entry = A.entry


def entry(lab, r, ts, px):
    lab._buy = True
    try:
        e = orig_entry(lab, r, ts, px)
    finally:
        lab._buy = False
    return e


A.entry = entry
for b, s in ((1.0, 1.0), (1.0, 2.0)):
    lab = Lab(b, s)
    lab._buy = False
    rows = [t for d in qlab.days() for t in A.day_trades(lab, d)]
    print(qlab.report(f'5-s rule, buy fill {b:g} s, sales {s:g} s', rows, 68), flush=True)
