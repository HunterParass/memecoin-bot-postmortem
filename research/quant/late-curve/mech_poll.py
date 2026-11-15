"""The 5-s look's mechanism on discovery (read for understanding, not for choosing): which of the trade stream's
coins the look keeps; how long the coin has sat at 99%+ when the look buys; the capacity under the bot's 2 slots."""
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import data  # noqa: E402
import lc  # noqa: E402
import qlab  # noqa: E402

POLL = (5.0, 0.0, 1.0)
coins = data.load()
ts = {(r["mint"], r["day"]): r for r in lc.run(coins, lc.params())}
pl = {(r["mint"], r["day"]): r for r in lc.run(coins, lc.params(poll=POLL))}
both = set(ts) & set(pl)
print(f"trade stream {len(ts)}, 5-s look {len(pl)}, both {len(both)}: stream {np.mean([ts[k]['ret'] for k in both]):+.2f}, "
      f"look {np.mean([pl[k]['ret'] for k in both]):+.2f}; stream only {len(set(ts) - both)}: "
      f"{np.mean([ts[k]['ret'] for k in set(ts) - both]):+.2f}; look only {len(set(pl) - both)}")
so = [ts[k] for k in set(ts) - both]
print(f"  stream-only coins: graduated {np.mean([r['grad'] for r in so]):.1%}, fill at a median {np.median([r['x_in'] for r in so]):.3f} G, "
      f"graduation a median {np.nanmedian([r['wait_g'] for r in so]):.0f} s after the fill")
lk = list(pl.values())
print(f"  look's coins: graduated {np.mean([r['grad'] for r in lk]):.1%}, fill at a median {np.median([r['x_in'] for r in lk]):.3f} G, "
      f"graduation a median {np.nanmedian([r['wait_g'] for r in lk]):.0f} s after the fill")
# how long after the first 99% trade the look buys
wait = np.array([pl[k]["dec"] - ts[k]["dec"] for k in both])
for lo, hi in ((0, 2), (2, 4), (4, 6), (6, 15), (15, 60), (60, 1e9)):
    m = [pl[k] for k, w in zip(both, wait) if lo <= w < hi]
    if m:
        print(f"  the look comes {lo:g}-{hi:g} s after the first 99% trade: {len(m)} trades, {lc.mean(m):+.2f}%")
# by fill price
for lo, hi in ((0, 0.95), (0.95, 0.98), (0.98, 0.99), (0.99, 0.995), (0.995, 0.9988), (0.9988, 1.02)):
    m = [r for r in lk if lo <= r["x_in"] < hi]
    a, b = data.halves(m)
    print(f"  fill at {lo:g}-{hi:g} G: {len(m)} trades, {lc.mean(m):+.2f}% (Aug 10-30 {lc.mean(a):+.2f}, Aug 31 - Sep 13 {lc.mean(b):+.2f})")
# capacity
byday = defaultdict(int)
for r in lk:
    byday[r["day"]] += 1
print(f"  trades a day: mean {len(lk) / len(byday):.1f}, min {min(byday.values())}, max {max(byday.values())}; most open {lc.concurrency(lk)}; "
      f"2 slots keep {len(lc.cap_positions(lk, 2))} of {len(lk)}; 1 slot keeps {len(lc.cap_positions(lk, 1))}")
